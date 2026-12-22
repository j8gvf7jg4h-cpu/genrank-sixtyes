"""여섯눈 FastAPI 앱.

- `/` 접수 화면, `/audit` 검증서(서버 렌더링), `/docket` 대장, `/about` 원칙,
  `/api/health` 운영 상태 JSON
- GenRank 호출은 `sixeyes.genrank.client.GenRankClient` 한 곳에서만 나간다.
- API 키는 환경변수 `GENRANK_API_KEY`로만 읽고 화면·JSON·로그에 넣지 않는다.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from ..audit.bundle import AuditBundle, load_audit
from ..audit.fit import order_questions_by_keyword
from ..audit.format import fmt_kst
from ..audit.input import InputError, parse_audit_input
from ..audit.verdict import evaluate
from ..config import (
    CONTEST_DEADLINE,
    DEV_TRACK_UNTIL,
    LATEST_COMPLETED_WEEK,
    LATEST_EDITION,
    LATEST_METHODOLOGY,
    NEXT_METHODOLOGY,
    NEXT_METHODOLOGY_EFFECTIVE,
    POHANG_REGION_ID,
    POHANG_REGION_SLUG,
    PUBLIC_BASE_URL,
    REPRESENTATIVE_CATEGORIES,
    Settings,
    edition_number,
    limits_for,
    now_kst,
)
from ..genrank import FixtureClient, GenRankClient, GenRankError, endpoints
from ..genrank.quota import QuotaTracker
from ..genrank.types import CategoriesResponse, QuestionsResponse, RegionsResponse
from . import render

STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_CATEGORY = "services-home-electrical"
FALLBACK_REGIONS = [
    {
        "id": POHANG_REGION_ID,
        "slug": POHANG_REGION_SLUG,
        "name_ko": "포항시",
        "leaves": [{"key": "services-home-electrical", "published": True, "weeks_measured": 12}],
    }
]


def _safe_regions(client) -> list[dict[str, Any]]:
    try:
        response = client.regions()
        regions = RegionsResponse.model_validate(response.data).regions
        return [
            {
                "id": r.id,
                "slug": r.slug,
                "name_ko": r.name_ko or r.slug,
                "leaves": [
                    {"key": leaf.key, "published": leaf.published, "weeks_measured": leaf.weeks_measured}
                    for leaf in r.leaves
                ],
            }
            for r in regions
        ]
    except Exception:
        return list(FALLBACK_REGIONS)


def _safe_questions(client, category: str, keyword: str | None = None) -> list[Any]:
    try:
        response = client.questions(category)
        questions = QuestionsResponse.model_validate(response.data).questions
        return order_questions_by_keyword(questions, keyword)
    except Exception:
        return []


def _category_exists(client, key: str) -> bool:
    try:
        response = client.categories_search(q=key, limit=10)
        data = CategoriesResponse.model_validate(response.data)
        return any(c.key == key for c in data.categories)
    except Exception:
        # 카테고리 검색을 못 해도(한도 등) 요청 자체는 진행하고 번들 단계에서 판단한다.
        return True


def _health_payload(app: FastAPI) -> dict[str, Any]:
    settings: Settings = app.state.settings
    client = app.state.client
    now: datetime = app.state.clock()
    mode: str = app.state.mode
    tracker = getattr(client, "quota", None)
    if tracker is None:
        tracker = QuotaTracker(clock=app.state.clock)
    snapshot = tracker.snapshot(now, dev_track=settings.dev_track)
    cache = getattr(client, "cache", None)
    cache_stats = cache.stats() if cache is not None and hasattr(cache, "stats") else {"hits": 0, "misses": 0, "entries": 0}
    last_meta = app.state.last_meta
    week_start = last_meta.get("week_start", LATEST_COMPLETED_WEEK)
    return {
        "configured": bool(settings.configured) and mode == "live",
        "mode": mode,
        "fixtureMode": mode == "fixture",
        "week": week_start,
        "edition": edition_number(week_start),
        "runInProgressWeek": last_meta.get("run_in_progress_week"),
        "methodologyVersion": last_meta.get("methodology_version", LATEST_METHODOLOGY),
        "nextMethodology": {"version": NEXT_METHODOLOGY, "effectiveFrom": NEXT_METHODOLOGY_EFFECTIVE},
        "sundayMode": snapshot["sundayMode"],
        "devTrackActive": bool(settings.dev_track and snapshot["devTrackActive"]),
        "devTrackUntil": DEV_TRACK_UNTIL.isoformat(),
        "contestDeadline": CONTEST_DEADLINE.isoformat(),
        "quota": {
            "limits": snapshot["limits"],
            "remaining": snapshot["remaining"],
            "localCounters": snapshot["localCounters"],
            "exhausted": snapshot["exhausted"],
            "updatedAt": snapshot["updatedAt"],
        },
        "cache": cache_stats,
        "lastFetchedAt": last_meta.get("fetched_at"),
    }


def create_app(
    settings: Settings | None = None,
    client: Any = None,
    clock=now_kst,
) -> FastAPI:
    settings = settings or Settings.from_env()
    if client is None:
        client = FixtureClient(clock=clock) if settings.effective_mode == "fixture" else GenRankClient(settings, clock=clock)
    mode = getattr(client, "source", settings.effective_mode)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        yield
        close_handler = getattr(client, "close", None)
        if callable(close_handler):
            close_handler()

    app = FastAPI(title="여섯눈 (SixEyes) — AI 추천 주장 검증서", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings
    app.state.client = client
    app.state.clock = clock
    app.state.mode = mode
    app.state.last_meta = {
        "week_start": LATEST_COMPLETED_WEEK,
        "methodology_version": LATEST_METHODOLOGY,
        "run_in_progress_week": None,
        "fetched_at": None,
    }
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    logger = logging.getLogger("sixeyes.web")

    def _remember(bundle: AuditBundle) -> None:
        if bundle.entity is None:
            return
        app.state.last_meta = {
            "week_start": bundle.meta.week_start,
            "methodology_version": bundle.meta.methodology_version,
            "run_in_progress_week": bundle.meta.run_in_progress_week,
            "fetched_at": fmt_kst(bundle.meta.fetched_at),
        }

    @app.get("/", response_class=HTMLResponse)
    def home(request: Request, category: str | None = None, keyword: str | None = None) -> HTMLResponse:
        selected = category or DEFAULT_CATEGORY
        valid_keys = {c["key"] for c in REPRESENTATIVE_CATEGORIES}
        if selected not in valid_keys:
            selected = DEFAULT_CATEGORY
        regions = _safe_regions(app.state.client)
        questions = _safe_questions(app.state.client, selected, keyword)
        html = render.render_home(
            mode=mode,
            categories=render.category_cards(),
            regions=regions,
            questions=questions,
            selected_category=selected,
            keyword=keyword or "",
        )
        return HTMLResponse(html)

    @app.get("/audit", response_class=HTMLResponse)
    def audit(request: Request) -> HTMLResponse:
        try:
            audit_input = parse_audit_input(request.query_params)
        except InputError as exc:
            if exc.field == "category":
                return HTMLResponse(
                    render.render_error(
                        "업종을 찾을 수 없습니다",
                        "업종 값이 없거나 올바르지 않습니다. 처음 화면에서 업종을 다시 골라 주세요.",
                        mode=mode,
                        status=404,
                    ),
                    status_code=404,
                )
            return HTMLResponse(
                render.render_error("입력을 확인해 주세요", exc.message, mode=mode, status=400),
                status_code=400,
            )

        if not _category_exists(app.state.client, audit_input.category):
            return HTMLResponse(
                render.render_error(
                    "업종을 찾을 수 없습니다",
                    "GenRank.com 한국어 지수에 그 업종 key가 없습니다. 처음 화면에서 업종을 다시 골라 주세요.",
                    mode=mode,
                    status=404,
                ),
                status_code=404,
            )

        try:
            bundle = load_audit(app.state.client, audit_input, now=app.state.clock())
        except GenRankError as exc:
            if exc.code == "QUOTA_EXCEEDED" or exc.code.startswith("QUOTA_EXCEEDED") or exc.code in {"DAY_RESERVE", "MONTH_RESERVE", "DAY_CAP", "MINUTE_CAP", "SUNDAY_NEW_CALL_CAP"}:
                return HTMLResponse(
                    render.render_error(
                        "오늘 API 한도를 다 썼습니다",
                        "저장된 같은 조합이 있으면 그것으로 보여 드리고, 없으면 내일 00:00(KST) 이후 다시 열립니다. 대표 예시는 계속 볼 수 있습니다.",
                        mode=mode,
                        status=429,
                    ),
                    status_code=429,
                )
            if exc.code in {"MISSING_KEY", "UNAUTHORIZED", "FORBIDDEN"}:
                return HTMLResponse(
                    render.render_error(
                        "GenRank 연결 설정을 확인해 주세요",
                        "서버 환경변수 GENRANK_API_KEY가 없거나 이 키로 호출할 수 없습니다. 키 값은 화면에 표시하지 않습니다.",
                        mode=mode,
                        status=503,
                    ),
                    status_code=503,
                )
            logger.warning("audit failed code=%s status=%s", exc.code, exc.status)
            return HTMLResponse(
                render.render_error(
                    "지금 GenRank.com 데이터를 불러오지 못했습니다",
                    "잠시 후 다시 시도해 주세요. 문제가 계속되면 /api/health에서 한도와 설정을 확인할 수 있습니다.",
                    mode=mode,
                    status=502,
                ),
                status_code=502,
            )

        _remember(bundle)
        if bundle.needs_choice:
            return HTMLResponse(render.render_candidates(bundle, mode=mode))
        verdict = evaluate(bundle)
        return HTMLResponse(render.render_report(bundle, verdict, mode=mode))

    @app.get("/docket", response_class=HTMLResponse)
    def docket() -> HTMLResponse:
        return HTMLResponse(render.render_docket(mode=mode))

    @app.get("/about", response_class=HTMLResponse)
    def about() -> HTMLResponse:
        return HTMLResponse(render.render_about(mode=mode))

    @app.get("/api/health")
    def health() -> JSONResponse:
        return JSONResponse(_health_payload(app))

    @app.get("/c/{category}", response_class=HTMLResponse)
    def category_page(category: str) -> HTMLResponse:
        key = category.lower()
        try:
            endpoints.validate_category_key(key)
        except ValueError:
            return HTMLResponse(
                render.render_error("업종을 찾을 수 없습니다", "업종 주소가 올바르지 않습니다. 접수 화면에서 업종을 다시 골라 주세요.", mode=mode, status=404),
                status_code=404,
            )
        meta = next((c for c in REPRESENTATIVE_CATEGORIES if c["key"] == key), None)
        questions = _safe_questions(app.state.client, key)
        if meta is None and not questions:
            return HTMLResponse(
                render.render_error("업종을 찾을 수 없습니다", "이 주소의 업종을 찾지 못했습니다. 접수 화면에서 업종을 다시 골라 주세요.", mode=mode, status=404),
                status_code=404,
            )
        name_ko = meta["name_ko"] if meta else key
        return HTMLResponse(render.render_category_page(key, name_ko, questions, mode=mode))

    @app.get("/q/{slug}", response_class=HTMLResponse)
    def question_page(slug: str) -> HTMLResponse:
        try:
            endpoints.validate_question_slug(slug)
        except ValueError:
            return HTMLResponse(
                render.render_error("질문을 찾을 수 없습니다", "질문 주소가 올바르지 않습니다.", mode=mode, status=404),
                status_code=404,
            )
        for cat in REPRESENTATIVE_CATEGORIES:
            questions = _safe_questions(app.state.client, cat["key"])
            for q in questions:
                if getattr(q, "slug", None) == slug:
                    return HTMLResponse(render.render_question_page(cat["key"], cat["name_ko"], q, mode=mode))
        return HTMLResponse(
            render.render_error("질문을 찾을 수 없습니다", "이 주소의 질문을 찾지 못했습니다. 접수 화면에서 업종과 질문을 다시 골라 주세요.", mode=mode, status=404),
            status_code=404,
        )

    @app.get("/b/{category}/{entity}")
    def brand_page(category: str, entity: str, region: str | None = None, need: str | None = None, n: str | None = None) -> RedirectResponse:
        params: dict[str, str] = {"entity": entity, "category": category.lower(), "claim": "national_1st"}
        if region:
            params["region"] = region
        if need:
            params["need"] = need
        if n:
            params["n"] = n
        return RedirectResponse("/audit?" + urlencode(params), status_code=302)

    @app.get("/sitemap.xml", response_class=HTMLResponse)
    def sitemap() -> HTMLResponse:
        urls = [f"{PUBLIC_BASE_URL}/", f"{PUBLIC_BASE_URL}/about", f"{PUBLIC_BASE_URL}/docket"]
        for cat in REPRESENTATIVE_CATEGORIES:
            urls.append(f"{PUBLIC_BASE_URL}/c/{cat['key']}")
            for q in _safe_questions(app.state.client, cat["key"]):
                urls.append(f"{PUBLIC_BASE_URL}/q/{q.slug}")
        body = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc></url>\n" for u in urls)
            + "</urlset>\n"
        )
        return HTMLResponse(body, media_type="application/xml")

    @app.get("/robots.txt", response_class=HTMLResponse)
    def robots() -> HTMLResponse:
        return HTMLResponse(
            f"User-agent: *\nAllow: /\nSitemap: {PUBLIC_BASE_URL}/sitemap.xml\n",
            media_type="text/plain",
        )

    return app


def app() -> FastAPI:  # uvicorn sixeyes.web.app:app --factory
    return create_app()
