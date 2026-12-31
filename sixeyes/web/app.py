"""CallSlip (전화 전 10초 확인증) FastAPI 앱 (v7 피벗).

- `/` CallSlip 첫 화면(SSR 영수증 1장 + 통화 기록/재확인 패드), `/slips` 내 통화 이력 패드,
  `/slip/{region}/{job}` 영수증 전용 페이지, `/api/slips/{region}/{job}.json|.ics`
- 기존 라우트 보존(영수증 톤 스킨): `/audit` 검증서, `/board`, `/compare`, `/passport/{doc_id}`,
  `/resilience`, `/docket`, `/about`, `/c/{category}`, `/q/{slug}`, `/b/{category}/{entity}`,
  `/api/health`, `/api/insights/{category}.json`, `/api/export/rfp`, `/api/calendar/{edition}.ics`,
  `/sitemap.xml`, `/robots.txt`, `/og.png`
- GenRank 호출은 `sixeyes.genrank.client.GenRankClient` 한 곳에서만 나간다.
- API 키는 환경변수 `GENRANK_API_KEY`로만 읽고 화면·JSON·로그에 넣지 않는다.
- v7: CallSlip은 부산·대구·대전·광주 4대 광역시 × 4개 고장·시공 항목만 노출한다.
  live 응답이 없거나 키가 없으면 명시적 DEMO FALLBACK 스냅샷(배지 표시)으로 동작한다.
"""

from __future__ import annotations

import csv
import io
import json
import logging
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlencode

from xml.sax.saxutils import escape as xml_escape

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from ..audit.bundle import AuditBundle, load_audit
from ..audit.export import _ics_fold, build_ics, export_filename, rfp_json, rfp_markdown
from ..audit.fit import order_questions_by_keyword
from ..audit.format import fmt_kst
from ..audit.input import AuditInput, InputError, parse_audit_input
from ..audit.passport import (
    ALGORITHM,
    PASSPORT_SCHEMA,
    parse_doc_id,
    passport_epoch,
    valid_doc_id,
    verify_prefix,
)
from ..audit.verdict import evaluate
from ..insight.callslip import (
    DEFAULT_JOB_KEY,
    SLIP_JOBS,
    SLIP_REGIONS,
    base_regions,
    build_call_slip,
    job_by_category,
    job_by_key,
    load_call_slip_spot,
    load_call_slip_source,
    load_contrast_question,
    load_regions_metros,
    region_by_slug,
    slip_ics,
    slip_payload,
)
from ..insight.metrics import CategoryInsights, insights_payload, load_insights
from ..config import (
    APP_VERSION,
    CONTEST_DEADLINE,
    DEV_TRACK_UNTIL,
    KST,
    LATEST_COMPLETED_WEEK,
    LATEST_EDITION,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    NEXT_EDITION_START,
    NEXT_METHODOLOGY,
    NEXT_METHODOLOGY_EFFECTIVE,
    PUBLIC_BASE_URL,
    REPRESENTATIVE_CATEGORIES,
    Settings,
    edition_number,
    limits_for,
    now_kst,
)
from ..genrank import FixtureClient, GenRankClient, GenRankError, endpoints
from app import discovery as discovery_engine
from app import domain_data as domain_data_engine
from app import registry as registry_engine
from app import market_audit as market_audit_engine
from ..genrank.quota import (
    INTERNAL_MINUTE_CAP_SUNDAY,
    INTERNAL_MINUTE_CAP_WEEKDAY,
    QuotaTracker,
)
from ..genrank.types import (
    CategoriesResponse,
    QuestionResultsResponse,
    QuestionsResponse,
    RankingsResponse,
    RegionsResponse,
)
from .. import outage as outage_engine
from . import issue as issue_state
from . import outage as outage_web
from . import render, render_callslip, render_v6

BASELINE_PATH = Path(__file__).resolve().parents[2] / "data" / "week_baseline.json"
# v9.0 — sitemap을 120+ URL로 확장: /c/ 7 + /q/ 전기공사(live 8 + 번들 13 + 번들 비전기 63) + /b/ 35+ + /slip/ 16
SITEMAP_BRAND_LIMIT_LIVE = 35
SITEMAP_EXTRA_BRAND_LIMIT = 5

STATIC_DIR = Path(__file__).resolve().parent / "static"
OG_IMAGE_FILE = STATIC_DIR / "og.png"
DEFAULT_CATEGORY = "services-home-electrical"
SITEMAP_BRAND_LIMIT = 5
# 프리워밍은 분당 상한에서 이만큼을 남겨 두고 멈춘다(사용자 새 감사 1건이 들어올 여유).
PREWARM_MINUTE_ROOM = 8
# v7.1 핫픽스: fallback(오류·미발행) 응답은 짧은 60초 TTL만 캐시해 장애 복구 시 즉시 live 전환.
FALLBACK_TTL_SECONDS = 60

# v8.3 핫픽스(0feb157) — 비전기 업종 API 헛호출 차단(일일 1,000회 한도 보호).
# live GenRank.com API 조회는 전기공사업(services-home-electrical)만 허용하고, 비전기 업종은
# 질문·결과·목록 API를 전혀 부르지 않고 즉시 `대조 준비 중` 상태만 캐시·반환한다.
ELECTRICAL_CATEGORY = DEFAULT_CATEGORY  # services-home-electrical
PENDING_STATE = "pending"
PENDING_LINE = registry_engine.PENDING_REASON


def _load_electrical_question_slugs() -> frozenset[str]:
    """번들 fixture의 전기공사 질문 slug 목록 — /q/ 비전기 slug 판별용(오프라인 · API 0회)."""
    path = Path(__file__).resolve().parents[2] / "fixtures" / "questions_services-home-electrical.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return frozenset()
    return frozenset(str(q.get("slug") or "") for q in data.get("questions", []) if q.get("slug"))


def _load_non_electrical_question_slugs() -> frozenset[str]:
    """v9.0 — 번들 fixture의 비전기 업종 질문 slug 목록(API 0회로 `대조 준비 중` 판정)."""
    root = Path(__file__).resolve().parents[2] / "fixtures"
    out: set[str] = set()
    try:
        for path in sorted(root.glob("questions_*.json")):
            name = path.name
            if name.startswith("questions_services-home-electrical"):
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            for q in data.get("questions", []):
                slug = str(q.get("slug") or "")
                if slug:
                    out.add(slug)
    except Exception:
        pass
    return frozenset(out)


def _bundled_brand_tokens(category: str, limit: int = 20) -> list[str]:
    """v9.0 — 번들 fixture 순위의 업체 토큰(API 0회). 비전기 업종 /b/ 사이트맵 URL용."""
    path = Path(__file__).resolve().parents[2] / "fixtures" / f"rankings_{category}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    out: list[str] = []
    for row in (data.get("rankings") or [])[:limit]:
        token = row.get("slug") or row.get("id") or ""
        if token:
            out.append(str(token))
    return out


def _bundled_question_text(slug: str) -> str:
    """번들 fixture에서 질문 문구 찾기(OG 카드용 · API 0회)."""
    root = Path(__file__).resolve().parents[2] / "fixtures"
    for path in sorted(root.glob("questions_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        for q in data.get("questions", []):
            if str(q.get("slug") or "") == slug and q.get("text"):
                return str(q["text"])
    return ""


ELECTRICAL_QUESTION_SLUGS = _load_electrical_question_slugs()
NON_ELECTRICAL_QUESTION_SLUGS = _load_non_electrical_question_slugs() - ELECTRICAL_QUESTION_SLUGS


def _bundled_electrical_question(slug: str) -> Any | None:
    """v12.0 — 번들 fixture 의 전기공사 질문 하나(오프라인 · API 0회). `/q/` 404 방지용."""
    path = Path(__file__).resolve().parents[2] / "fixtures" / "questions_services-home-electrical.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None
    for q in data.get("questions") or []:
        if str(q.get("slug") or "") == slug:
            return SimpleNamespace(
                slug=str(q.get("slug") or ""),
                text=str(q.get("text") or ""),
                status=str(q.get("status") or "active"),
            )
    return None


def _fresh_electrical_questions(app: FastAPI) -> list[Any]:
    """v8.3.1(0d7443c) 핫픽스 — 신선한 주간 캐시의 전기공사 질문 목록을 API 0회로 peek.

    `/q/{slug}`가 번들 fixture 13개 slug만 허용하면 live 전기공사 질문 8개 중 7개가
    `대조 준비 중`으로 떨어지던 회귀를 고친다. GenRankClient.cache(WeekCache)의 만료 전 항목 중
    `/categories/services-home-electrical/questions:` 경로(전국·지역 질문 목록)만 읽는다.
    캐시 미스 카운터·쿼터·HTTP 호출을 건드리지 않는 순수 peek다.
    """
    client = app.state.client
    cache = getattr(client, "cache", None)
    if cache is None or not hasattr(cache, "iter_fresh"):
        return []
    now = app.state.clock()
    prefix = f"/categories/{ELECTRICAL_CATEGORY}/questions:"
    out: list[Any] = []
    seen: set[str] = set()
    for entry in cache.iter_fresh(now, prefix=prefix):
        payload = entry.payload if isinstance(entry.payload, dict) else {}
        try:
            data = QuestionsResponse.model_validate(payload)
        except Exception:
            continue
        for q in data.questions:
            if q.slug and q.slug not in seen:
                seen.add(q.slug)
                out.append(q)
    return out


def _fresh_electrical_question_slugs(app: FastAPI) -> frozenset[str]:
    """신선한 주간 캐시에서 읽은 live 전기공사 질문 slug 집합(API 0회)."""
    return frozenset(q.slug for q in _fresh_electrical_questions(app) if getattr(q, "slug", None))


def _job_supported(job: dict[str, str] | None) -> bool:
    """v8.3: live API 조회가 허용되는 업종인지 — 전기공사업(electrical)만 True."""
    return bool(job) and registry_engine.is_supported_job((job or {}).get("key"))


def _category_supported(category: str | None) -> bool:
    """v8.3: live API 조회가 허용되는 업종인지 — 전기공사업(services-home-electrical)만 True."""
    return str(category or "").strip().lower() == ELECTRICAL_CATEGORY


def _has_fixture_ids(spot: Any) -> bool:
    """fixture fallback ID(`fx-`)가 섞였는지 — live 캐시에 영구 저장 금지(v7.1)."""
    if spot is None:
        return False
    if str(getattr(spot, "region_id", "") or "").startswith("fx-"):
        return True
    return any(str(getattr(b, "id", "") or "").startswith("fx-") for b in (getattr(spot, "brands", []) or []))

# 대표 예시 3건(검증 리포트 `/audit` 접수 예시) — 4대 광역시·전국 지수에서 고른 조합.
# 이 입력들은 기동 시 미리 계산해 example_cache에 둔다.
EXAMPLE_INPUTS: tuple[dict[str, str], ...] = (
    {"entity": "우일이엔씨", "category": DEFAULT_CATEGORY, "claim": "national_1st"},
    {"entity": "숨고", "category": DEFAULT_CATEGORY, "claim": "national_1st"},
    {"entity": "없는업체xyz", "category": DEFAULT_CATEGORY, "claim": "national_1st"},
)
# 프리워밍 순서: 가장 싼 '없는 업체' 먼저, 다음에 업종 공유 호출을 채우는 우일이엔씨, 마지막으로 캐시 적중이 많은 숨고.
PREWARM_ORDER: tuple[dict[str, str], ...] = (
    EXAMPLE_INPUTS[2],
    EXAMPLE_INPUTS[0],
    EXAMPLE_INPUTS[1],
)


def _example_key(
    entity: str,
    category: str,
    claim: str,
    region_id: str | None = None,
    claim_n: int | None = None,
    need: str | None = None,
    week: str | None = None,
) -> tuple[str, str, str, str, str, str, str]:
    return (
        str(entity or "").strip().casefold(),
        str(category or "").lower(),
        str(claim or ""),
        str(region_id or ""),
        "" if claim_n is None else str(claim_n),
        str(need or ""),
        str(week or ""),
    )


def _example_key_of(audit_input: AuditInput) -> tuple[str, str, str, str, str, str, str]:
    return _example_key(
        audit_input.entity,
        audit_input.category,
        audit_input.claim,
        audit_input.region_id,
        audit_input.claim_n,
        audit_input.need,
        audit_input.week,
    )


EXAMPLE_KEYS = frozenset(
    _example_key(
        raw["entity"],
        raw["category"],
        raw.get("claim", "national_1st"),
        raw.get("region"),
    )
    for raw in EXAMPLE_INPUTS
)


def _week_start_kst(value: datetime) -> str:
    """KST 기준 그 주의 일요일 날짜(ISO). GenRank 주간 에디션 전환점과 같다."""
    day = value.astimezone(KST).date()
    return (day - timedelta(days=(day.weekday() + 1) % 7)).isoformat()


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
        # 실패해도 포항 등 엉뚱한 기본 지역으로 떨어지지 않는다 — 빈 목록이면 호출자가 4대 광역시 기본값을 쓴다.
        return []


def _safe_questions(client, category: str, keyword: str | None = None) -> list[Any]:
    try:
        response = client.questions(category)
        questions = QuestionsResponse.model_validate(response.data).questions
        return order_questions_by_keyword(questions, keyword)
    except Exception:
        return []


def _safe_rankings(client, category: str, limit: int = 100, top: int | None = None) -> list[Any]:
    """사이트맵용 대표 브랜드 목록. 실패해도 사이트맵의 나머지 URL은 그대로 만든다."""
    try:
        response = client.rankings(category, limit=limit, week_key=LATEST_COMPLETED_WEEK)
        data = RankingsResponse.model_validate(response.data)
        return data.rankings[: (SITEMAP_BRAND_LIMIT if top is None else top)]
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


def _handled_error_response(exc: GenRankError, *, mode: str, snapshot: dict[str, Any] | None = None) -> HTMLResponse | None:
    """한도·설정 오류를 화면 문구와 상태 코드로 분기한다.

    - MINUTE_CAP: 이번 분 안의 처리 한도 → 429 + Retry-After: 60, "1분 뒤 다시 시도"
    - SUNDAY_NEW_CALL_CAP: 일요일 새 호출 상한 → 429 + Retry-After: 60
    - QUOTA_EXCEEDED*/DAY_RESERVE/MONTH_RESERVE/DAY_CAP: 오늘·이번 달 한도 소진 → 429, 내일 00:00(KST) 안내
    - 키 문제: 503
    """
    if exc.code == "MINUTE_CAP":
        return HTMLResponse(
            render.render_error(
                "잠시 요청이 몰렸습니다",
                "1분에 처리할 수 있는 조회를 넘었습니다. 잠시 후 1분 뒤 다시 시도해 주세요. "
                "대표 예시는 저장된 결과로 계속 볼 수 있고, 저장된 같은 조합의 검증서도 그대로 열립니다.",
                mode=mode,
                status=429,
                snapshot=snapshot,
                state="rate-limit-minute",
            ),
            status_code=429,
            headers={"Retry-After": "60"},
        )
    if exc.code == "SUNDAY_NEW_CALL_CAP":
        return HTMLResponse(
            render.render_error(
                "일요일 새 호출을 잠시 줄였습니다",
                "일요일은 주간 측정일이라 새 호출을 줄입니다. 저장된 검증서는 계속 열립니다. 잠시 후 다시 시도해 주세요.",
                mode=mode,
                status=429,
                snapshot=snapshot,
                state="rate-limit-sunday",
            ),
            status_code=429,
            headers={"Retry-After": "60"},
        )
    if exc.code == "QUOTA_EXCEEDED" or exc.code.startswith("QUOTA_EXCEEDED") or exc.code in {
        "DAY_RESERVE",
        "MONTH_RESERVE",
        "DAY_CAP",
    }:
        return HTMLResponse(
            render.render_error(
                "오늘 API 한도를 다 썼습니다",
                "저장된 같은 조합이 있으면 그것으로 보여 드리고, 없으면 내일 00:00(KST) 이후 다시 열립니다. 대표 예시는 계속 볼 수 있습니다.",
                mode=mode,
                status=429,
                snapshot=snapshot,
                state="rate-limit-day",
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
                snapshot=snapshot,
                state="config",
            ),
            status_code=503,
        )
    return None


def is_failure_bundle(bundle: AuditBundle) -> bool:
    """일시 실패로 끝난 번들(entity=None) — 캐시 금지.

    진짜 "이 업체 없음"(ENTITY_NOT_FOUND만 있고 일시 실패 제한이 없는 번들)만 캐시한다.
    검색 실패(SEARCH_FAILED)·레이트리밋 등으로 entity=None이 된 번들을 캐시에 넣으면,
    다음 요청이 정상 복구되어도 실패 결과를 계속 보여 주게 된다.
    """
    if bundle.entity is not None or bundle.needs_choice:
        return False
    kinds = {item.get("kind") for item in bundle.limits}
    if "SEARCH_FAILED" in kinds:
        return True
    if "ENTITY_NOT_FOUND" in kinds:
        return False
    return True


def _load_week_baseline() -> dict[str, Any]:
    """v9.0 — 전주 대비 변동 기준선(2026-52 live 실측 스냅샷, data/week_baseline.json)."""
    try:
        return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _prev_week_live_confirmed(app: FastAPI, job: dict[str, str], prev_week: str) -> dict[str, dict[str, int]] | None:
    """v9.0 — 기준선이 아닌 전주는 live API 1회(지역별)로 불러와 등록 확인 수를 센다. 실패 시 None(숫자 0건)."""
    if not _job_supported(job) or app.state.mode != "live":
        return None
    from ..insight.blindspot import build_region_spot

    try:
        regions = _slip_regions(app)
    except Exception:
        return None
    out: dict[str, dict[str, int]] = {}
    for region in regions[:4]:
        rid = region.get("region_id")
        if not rid:
            return None
        try:
            q_resp = app.state.client.questions(job["category"], region_id=rid)
            data = q_resp.data if isinstance(q_resp.data, dict) else {}
            active = [q for q in (data.get("questions") or []) if (q.get("status") or "active") == "active"]
            if not active:
                return None
            primary = next((q for q in active if str(q.get("slug") or "").endswith(f"--{region['slug']}")), active[0])
            slug = primary.get("slug")
            if not slug:
                return None
            r_resp = app.state.client.question_results(slug, region_id=rid, week=prev_week)
            results = QuestionResultsResponse.model_validate(r_resp.data)
            spot = build_region_spot(
                slug=region["slug"],
                name_ko=region.get("full_name") or region["name_ko"],
                level="sido",
                lat=None,
                lon=None,
                region_id=rid,
                parent_slug=None,
                results=results,
                category_key=job["category"],
            )
            rows = registry_engine.candidate_rows(spot, region["slug"], job["key"])
            seen: dict[str, dict[str, Any]] = {}
            for it in rows:
                norm = registry_engine.normalize_name(it.get("name"))
                if norm and norm not in seen:
                    seen[norm] = it
            uniq = list(seen.values())
            out[region["slug"]] = {
                "confirmed": sum(1 for i in uniq if i.get("stampCode") == "confirmed"),
                "aiMentioned": len(uniq),
            }
        except Exception:
            return None
    return out or None


def _week_delta_for(app: FastAPI, gap_regions: list[dict[str, Any]], *, week: str, basis: str, job: dict[str, str]) -> dict[str, Any]:
    """v9.0 — 전주 대비 변동(weekDelta). 전주 실측이 없으면 숫자를 만들지 않고 available=False."""
    try:
        cur = date.fromisoformat(week)
    except Exception:
        return {"available": False, "line": "전주 실측값이 없어 변동을 계산하지 않았습니다"}
    prev = (cur - timedelta(days=7)).isoformat()
    common = dict(
        current_week=week,
        current_edition=edition_number(week),
        previous_week=prev,
        previous_edition=edition_number(prev),
    )
    if basis != "live":
        return market_audit_engine.compute_week_delta(
            gap_regions,
            previous=None,
            reason="fixture 모드에서는 전주 실측 스냅샷이 없어 변동을 비교하지 않습니다",
            **common,
        )
    baseline = _load_week_baseline()
    previous: dict[str, dict[str, int]] | None = None
    source = ""
    if baseline.get("weekStart") == prev and baseline.get("job") == job.get("key"):
        previous = baseline.get("regions") or None
        source = f"baseline-live-{baseline.get('edition') or prev}"
    else:
        previous = _prev_week_live_confirmed(app, job, prev)
        source = "live" if previous else ""
    return market_audit_engine.compute_week_delta(
        gap_regions,
        previous=previous,
        source=source,
        reason="전주 실측값을 불러오지 못해 변동을 계산하지 않았습니다",
        **common,
    )


def _error_snapshot(app: FastAPI) -> dict[str, Any]:
    """오류 화면에 붙는 마지막 정상 스냅샷 정보."""
    last = getattr(app.state, "last_meta", {}) or {}
    week = last.get("week_start") or LATEST_COMPLETED_WEEK
    return {
        "week_start": week,
        "edition": edition_number(week),
        "fetched_at": last.get("fetched_at") or week,
    }


def _prewarm_examples(app: FastAPI) -> int:
    """대표 예시 3건을 기동 시 한 번 계산해 `app.state.example_cache`에 둔다.

    - 외부 API 폭주 방지: 순서대로 한 번씩만, 실패하면 즉시 중단하고 재시도하지 않는다.
    - 분당 상한에서 PREWARM_MINUTE_ROOM 만큼 남겨 두고, 부족해지면 남은 예시는 건너뛴다.
    - fixture 모드는 외부 호출이 없어 항상 3건이 채워진다.
    """
    settings: Settings = app.state.settings
    if not getattr(settings, "prewarm", True):
        return 0
    client = app.state.client
    clock = app.state.clock
    quota = getattr(client, "quota", None)
    store: dict[tuple[str, ...], tuple[AuditBundle, Any, datetime]] = app.state.example_cache
    warmed = 0
    for raw in PREWARM_ORDER:
        if quota is not None and getattr(quota, "minute_calls", 0) >= max(
            INTERNAL_MINUTE_CAP_WEEKDAY - PREWARM_MINUTE_ROOM, 1
        ):
            break
        try:
            audit_input = parse_audit_input(raw)
            bundle = load_audit(client, audit_input, now=clock())
            verdict = evaluate(bundle)
        except Exception:
            break
        if is_failure_bundle(bundle):
            # 일시 실패(entity=None) 번들은 캐시에 넣지 않고 중단한다.
            break
        store[_example_key_of(audit_input)] = (bundle, verdict, clock())
        warmed += 1
    return warmed


def _warm_insights(app: FastAPI) -> int:
    """v5 교차 통계(맞대결·괴리·균열)를 기동 시 한 번 계산해 캐시에 둔다.

    환영: 홈 첫 요청에서 추가 API 호출이 늘지 않도록 lifespan에서 미리 채운다.
    실패해도 앱은 그대로 뜨고, 홈은 인사이트 섹션 없이(폴백 문구와 함께) 렌더한다.
    """
    settings: Settings = app.state.settings
    if not getattr(settings, "prewarm", True):
        return 0
    client = app.state.client
    quota = getattr(client, "quota", None)
    if quota is not None and getattr(quota, "minute_calls", 0) >= max(
        INTERNAL_MINUTE_CAP_WEEKDAY - PREWARM_MINUTE_ROOM, 1
    ):
        return 0
    pin: str | None = None
    try:
        sample_input = parse_audit_input(EXAMPLE_INPUTS[0])
        cached = _lookup_example(app, sample_input)
        if cached is not None and cached[0].entity is not None:
            pin = cached[0].entity.id
    except Exception:
        pin = None
    try:
        insights = load_insights(client, DEFAULT_CATEGORY, pin=pin, week_key=LATEST_COMPLETED_WEEK)
    except Exception:
        insights = None
    if insights is None:
        return 0
    app.state.insights_cache[(DEFAULT_CATEGORY, pin or "")] = (insights, app.state.clock())
    return 1


def _home_insights(app: FastAPI, category: str, pin: str | None) -> CategoryInsights | None:
    """홈·보드용 교차 통계. 캐시가 없으면 한 번 계산하고, 실패하면 None(폴백 렌더).

    v8.3(0feb157): live 모드에서 비전기 업종은 API를 호출하지 않고 즉시 None.
    """
    if app.state.mode == "live" and not _category_supported(category):
        return None
    store: dict[tuple[str, str], tuple[CategoryInsights, datetime]] = app.state.insights_cache
    key = (category.lower(), pin or "")
    cur_week = _week_start_kst(app.state.clock())
    entry = store.get(key)
    if entry is not None:
        insights, _at = entry
        if insights.week_start == cur_week:
            return insights
        store.pop(key, None)
    try:
        insights = load_insights(app.state.client, key[0], pin=pin, week_key=cur_week)
    except Exception:
        return None
    if insights is not None:
        store[key] = (insights, app.state.clock())
    return insights


def _fixture_region(region_slug: str) -> dict[str, str]:
    """DEMO FALLBACK 스냅샷용 지역 항목(fixture region id)."""
    base = region_by_slug(region_slug) or dict(SLIP_REGIONS[0])
    base = dict(base)
    if not base.get("region_id") or not str(base["region_id"]).startswith("fx-"):
        base["region_id"] = f"fx-region-{base['slug']}"
    return base


def _pending_regions(app: FastAPI) -> list[dict[str, str]]:
    """v8.3 — 비전기 업종 `대조 준비 중` 화면용 지역 목록: `/regions` API 호출 0회.

    이미 주간 캐시된 지역 목록이 있으면 재사용하고, 없으면 4대 광역시 기본 목록을 그대로 쓴다.
    """
    cached = getattr(app.state, "slip_regions", None)
    if cached is not None:
        return cached[1]
    return base_regions()


def _slip_regions(app: FastAPI) -> list[dict[str, str]]:
    """CallSlip 선택기 지역 목록 — v7.1 핫픽스: UI 지역 선택기는 4대 광역시(부산·대구·대전·광주) 고정.

    live `/regions`가 다른 광역시를 발행해도 선택기에는 넣지 않는다(`load_regions_metros(dynamic=True)`는
    테스트·확장 준비용으로만 남겨 둔다). fixture·실패 시에도 정확히 4곳이다.

    v8.1 핫픽스: `/regions` raw가 비었거나 해당 광역시가 없어 `region_id_fallback=True`
    (SLIP_REGIONS의 `fx-region-*` fixture ID)로 폴백한 경우, 그 폴백 ID를 주간 캐시에
    영구 저장하지 않는다. 다음 요청에서 다시 `/regions`를 조회해 live ID로 갱신한다.
    """
    week = _week_start_kst(app.state.clock())
    cached = getattr(app.state, "slip_regions", None)
    if cached is not None and cached[0] == week:
        return cached[1]
    raw: list[Any] = []
    region_id_fallback = False
    try:
        regions, raw = load_regions_metros(app.state.client, dynamic=False)
        region_id_fallback = not raw
    except Exception:
        regions = base_regions()
        region_id_fallback = True
    regions = list(regions)[:4] if regions else base_regions()
    if any(r.get("region_id_fallback") for r in regions):
        region_id_fallback = True
    if not region_id_fallback:
        app.state.slip_regions = (week, regions)
    return regions


def _slip_contrast_for(app: FastAPI, job: dict[str, str]):
    """질문 의도 사각지대(Intent Gap)용 전국 대조 질문 — (업종, 주) 단위 캐시. 실패는 None."""
    week = _week_start_kst(app.state.clock())
    key = (job["category"], week)
    store = getattr(app.state, "slip_contrast_cache", None)
    if store is None:
        store = {}
        app.state.slip_contrast_cache = store
    if key in store:
        return store[key]
    try:
        contrast = load_contrast_question(app.state.client, job)
    except Exception:
        contrast = None
    store[key] = contrast
    return contrast


def _slip_spot_for(
    app: FastAPI,
    region: dict[str, str],
    job: dict[str, str],
    *,
    with_contrast: bool = True,
):
    """(지역, 고장 항목) → (spot | None, status, reason, contrast).

    status:
      - "ok": 실측(live 또는 fixture 스냅샷) 성공 — 그 주 동안 캐시
      - "unpublished": live 응답은 왔지만 이 조합이 발행되지 않음 → 가짜 데이터로 덮지 않고 미발행 UI
      - "fallback": live 오류 → DEMO FALLBACK 스냅샷(60초 TTL, 복구 즉시 live 전환 — v7.1)
      - "pending": v8.3(0feb157) 비전기 업종 live 요청 → API 호출 0회, `대조 준비 중`만 주간 캐시

    v7.1 핫픽스:
      - `fx-` 접두사 fixture ID를 가진 스팟은 live 캐시에 영구 저장하지 않는다(60초 TTL만).
      - fallback/오류·미발행 응답은 `FALLBACK_TTL_SECONDS`(60초)만 캐시한다.
    """
    now = app.state.clock()
    week = _week_start_kst(now)
    key = (job["category"], region["slug"], week)
    store = getattr(app.state, "slip_cache", None)
    if store is None:
        store = {}
        app.state.slip_cache = store
    if app.state.mode == "live" and not _job_supported(job):
        # v8.3 핫픽스(0feb157): 비전기 업종은 GenRank.com API를 호출하지 않는다 — 호출 0회 · 즉시 캐시.
        store[key] = {
            "spot": None,
            "status": PENDING_STATE,
            "reason": PENDING_LINE,
            "contrast": None,
            "expires_at": None,
        }
        return None, PENDING_STATE, PENDING_LINE, None
    entry = store.get(key)
    if entry is not None:
        expires_at = entry.get("expires_at")
        if expires_at is None or expires_at > now:
            return entry["spot"], entry["status"], entry["reason"], entry.get("contrast")
        store.pop(key, None)

    src = load_call_slip_source(app.state.client, region, job, week_key=week, with_contrast=False)
    spot, status = src["spot"], src["status"]

    if app.state.mode == "fixture":
        # 4대 광역시 × 4항목 명시적 DEMO FALLBACK 스냅샷(키 미설정)
        if spot is not None and status == "ok":
            contrast = _slip_contrast_for(app, job) if with_contrast else None
            store[key] = {"spot": spot, "status": "ok", "reason": None, "contrast": contrast, "expires_at": None}
            return spot, "ok", None, contrast
        return None, "unpublished", "fixture 스냅샷 없음", None

    # --- live 모드 -------------------------------------------------------------
    contrast = None
    if status == "ok" and spot is not None:
        contrast = _slip_contrast_for(app, job) if with_contrast else None
        if _has_fixture_ids(spot):
            # v7.1 핫픽스: live 응답에 `fx-` 접두사 fixture ID가 있으면 캐시에 영구 저장하지 않는다.
            # 화면에는 그대로 보여 주되 60초 TTL만 두고, 다음 요청은 다시 조회해 실측으로 갱신한다.
            store[key] = {
                "spot": spot,
                "status": "ok",
                "reason": None,
                "contrast": contrast,
                "expires_at": now + timedelta(seconds=FALLBACK_TTL_SECONDS),
                "fixtureIds": True,
            }
            return spot, "ok", None, contrast
        store[key] = {"spot": spot, "status": "ok", "reason": None, "contrast": contrast, "expires_at": None}
        return spot, "ok", None, contrast

    if status == "unpublished":
        reason = "live 실측 응답 없음 — 이 지역·항목 질문이 아직 발행되지 않았습니다(미발행)"
        store[key] = {
            "spot": None,
            "status": "unpublished",
            "reason": reason,
            "contrast": None,
            "expires_at": now + timedelta(seconds=FALLBACK_TTL_SECONDS),
        }
        return None, "unpublished", reason, None

    # error(또는 fx- 섞인 live 응답) → 명시적 DEMO FALLBACK 스냅샷 + 60초 TTL
    fx_spot = None
    try:
        fx_client = FixtureClient(clock=app.state.clock)
        fx_job = job_by_category(job["category"]) or job
        fx_res = load_call_slip_source(fx_client, _fixture_region(region["slug"]), fx_job, with_contrast=False)
        fx_spot = fx_res.get("spot")
    except Exception:
        fx_spot = None
    reason = "live 실측 응답 없음 — 임시 DEMO FALLBACK(60초 뒤 자동 재시도)"
    if fx_spot is not None:
        store[key] = {
            "spot": fx_spot,
            "status": "fallback",
            "reason": reason,
            "contrast": None,
            "expires_at": now + timedelta(seconds=FALLBACK_TTL_SECONDS),
        }
    return fx_spot, "fallback", reason, None


def _market_gap_for(app: FastAPI, job: dict[str, str], *, allow_fetch: bool = True) -> dict[str, Any]:
    """v8.2 「AI 착시 vs 실제 등록 시장」 — 4대 광역시 AI 언급 후보 × 등록 명부 교차 감사.

    - fixture 모드: 4대 광역시 fixture 스냅샷으로 계산(basis="fixture").
    - live 모드: 캐시된 live spot이 있으면 재사용하고, 없으면 `load_call_slip_source`로 조회한다.
      오류·미발행·DEMO FALLBACK(fixture) spot은 그 지역 '실측 없음'으로 표시하고 숫자를 지어내지 않는다.
    - 결과는 (category, week) 단위로 캐시한다. live에서 일부 지역이 비어 있으면 60초 뒤 재시도한다.
    - v8.3(0feb157): 비전기 업종은 4대 광역시 spot을 전혀 조회하지 않고(API 호출 0회)
      즉시 `대조 준비 중`(supported=False) 상태만 캐시·반환한다.
    """
    now = app.state.clock()
    week = _week_start_kst(now)
    store = getattr(app.state, "market_gap_cache", None)
    if store is None:
        store = {}
        app.state.market_gap_cache = store
    key = (job["category"], week)
    cached = store.get(key)
    if cached is not None:
        expires_at = cached.get("expiresAt")
        if expires_at is None or expires_at > now:
            return cached["gap"]
        store.pop(key, None)

    if not _job_supported(job):
        # v8.3 핫픽스(0feb157): 비전기 업종은 GenRank.com API 호출 0회 — `대조 준비 중`만 캐시.
        gap = market_audit_engine.compute_market_gap(
            {},
            job_key=job["key"],
            job=job,
            basis=("live" if app.state.mode == "live" else "fixture"),
            week_key=week,
            computed_at=now.isoformat(),
        )
        store[key] = {"gap": gap, "expiresAt": None}
        return gap

    basis = "live" if app.state.mode == "live" else "fixture"
    regions = _slip_regions(app)[:4]
    spots: dict[str, Any] = {}
    unavailable: dict[str, str] = {}
    slip_cache = getattr(app.state, "slip_cache", {}) or {}
    spot_cache = getattr(app.state, "market_spot_cache", None)
    if spot_cache is None:
        spot_cache = {}
        app.state.market_spot_cache = spot_cache

    for region in regions:
        slug = region["slug"]
        entry = slip_cache.get((job["category"], slug, week))
        spot = None
        if entry is not None:
            exp = entry.get("expires_at")
            if (exp is None or exp > now) and entry.get("status") == "ok" and entry.get("spot") is not None:
                spot = entry["spot"]
        if spot is None:
            s_entry = spot_cache.get((job["category"], slug, week))
            if s_entry is not None and (s_entry.get("expires_at") is None or s_entry["expires_at"] > now):
                if s_entry.get("spot") is not None:
                    spot = s_entry["spot"]
                else:
                    unavailable[slug] = s_entry.get("reason") or "실측 없음"
            elif basis == "fixture" or allow_fetch:
                if basis == "fixture":
                    spot_try, status_try, reason_try, _contrast = _slip_spot_for(
                        app, region, job, with_contrast=False
                    )
                else:
                    src = load_call_slip_source(
                        app.state.client, region, job, week_key=week, with_contrast=False
                    )
                    spot_try, status_try = src.get("spot"), src.get("status")
                    reason_try = "live 실측 응답 없음 — 이 지역 AI 답변을 불러오지 못했습니다" if status_try != "ok" else None
                if status_try == "ok" and spot_try is not None:
                    spot = spot_try
                    if basis == "live":
                        spot_cache[(job["category"], slug, week)] = {
                            "spot": spot,
                            "expires_at": None,
                        }
                else:
                    unavailable[slug] = reason_try or "실측 없음 — 이 지역 AI 답변을 불러오지 못해 숫자를 집계하지 않습니다"
                    if basis == "live":
                        spot_cache[(job["category"], slug, week)] = {
                            "spot": None,
                            "reason": unavailable[slug],
                            "expires_at": now + timedelta(seconds=FALLBACK_TTL_SECONDS),
                        }
            else:
                unavailable[slug] = "실측 없음 — 기본 지역 응답이 지연·오류 상태여서 이번 요청에서는 교차 감사를 다시 조회하지 않았습니다"
        if spot is not None:
            spots[slug] = spot

    gap = market_audit_engine.compute_market_gap(
        spots,
        job_key=job["key"],
        job=job,
        basis=basis,
        week_key=week,
        computed_at=now.isoformat(),
        unavailable=unavailable,
    )
    # v9.0 — 전주 대비 변동(weekDelta): 2026-52 기준선 또는 직전 주 live 실측과 비교
    gap["weekDelta"] = _week_delta_for(app, gap.get("regions") or [], week=week, basis=basis, job=job)
    complete = len(spots) == len(regions) and len(regions) == 4
    if basis == "fixture" or complete:
        store[key] = {"gap": gap, "expiresAt": None}
    else:
        store[key] = {"gap": gap, "expiresAt": now + timedelta(seconds=FALLBACK_TTL_SECONDS)}
    return gap


def _warm_slips(app: FastAPI) -> int:
    """기동 시 기본 영수증(부산·전기공사/수리)을 한 번 계산해 캐시에 둔다.

    fixture 모드는 16조합(4대 광역시 × 4항목) 전부를 미리 계산해 둔다(외부 호출 없음).
    live는 기본 1조합만 데워 첫 요청 지연을 줄인다.
    """
    settings: Settings = app.state.settings
    if not getattr(settings, "prewarm", True):
        return 0
    client = app.state.client
    quota = getattr(client, "quota", None)
    if quota is not None and getattr(quota, "minute_calls", 0) >= max(
        INTERNAL_MINUTE_CAP_WEEKDAY - PREWARM_MINUTE_ROOM, 1
    ):
        return 0
    regions = _slip_regions(app)
    combos = [(r, j) for r in regions for j in SLIP_JOBS] if app.state.mode == "fixture" else [(regions[0], SLIP_JOBS[0])]
    warmed = 0
    for region, job in combos:
        spot, _status, _reason, _contrast = _slip_spot_for(app, region, job)
        if spot is not None:
            warmed += 1
    return warmed


def _callslip_context(
    app: FastAPI,
    region_slug: str | None = None,
    job_key: str | None = None,
    biz_key: str | None = None,
    bizname: str | None = None,
):
    """요청 파라미터 → (CallSlip, 문맥). 잘못된 지역·항목은 기본값(부산·전기공사/수리)으로 떨어진다.

    v8.3(0feb157): live 모드에서 비전기 업종(hvac·plumbing·facility)은 `/regions`조차 조회하지 않고(API 0회)
    즉시 `대조 준비 중` CallSlip(status=pending)을 반환한다.
    """
    job = job_by_key(job_key) or job_by_key(DEFAULT_JOB_KEY) or SLIP_JOBS[0]
    live_pending = app.state.mode == "live" and not _job_supported(job)
    regions = _pending_regions(app) if live_pending else _slip_regions(app)
    wanted_region = (region_slug or "").lower()
    region = next((r for r in regions if r["slug"] == wanted_region), None) or regions[0]
    spot, status, fallback_reason, contrast = _slip_spot_for(app, region, job)
    if app.state.mode == "fixture":
        demo, reason = True, "GENRANK_API_KEY 미설정"
    elif status == "fallback":
        demo, reason = True, fallback_reason or "live 실측 응답 없음"
    else:
        demo, reason = False, ""
    unpublished = app.state.mode == "live" and status == "unpublished"
    pending = status == PENDING_STATE
    now_kst = app.state.clock().astimezone(KST)
    market_gap = _market_gap_for(
        app,
        job,
        allow_fetch=(app.state.mode == "fixture" or status == "ok"),
    )
    slip = build_call_slip(
        spot,
        region=region,
        job=job,
        biz_key=biz_key,
        bizname=(bizname or "").strip() or None,
        demo=demo,
        demo_reason=reason,
        today=now_kst.date(),
        month=now_kst.month,
        contrast=contrast,
        unpublished=unpublished,
        unpublished_reason=(fallback_reason or "") if unpublished else "",
        status=("pending" if pending else ("unpublished" if unpublished else ("fallback" if status == "fallback" else "ok"))),
        market_gap=market_gap,
    )
    # v12.0 — 화면·푸터·/api/health 가 같은 측정 주·에디션·방법론을 말하도록 실제 렌더 값을 기록한다.
    issue_state.set_served(week_start=slip.week_start, edition=slip.edition, methodology=slip.methodology)
    return slip, {
        "regions": regions,
        "spot": spot,
        "demo": demo,
        "demo_reason": reason,
        "status": ("pending" if pending else ("unpublished" if unpublished else status)),
        "contrast": contrast,
    }


def _category_insights(app: FastAPI, category: str) -> CategoryInsights | None:
    """업종 전국 교차 통계 — 같은 업종의 캐시(어느 pin이든)를 먼저 재사용한다."""
    store = getattr(app.state, "insights_cache", {}) or {}
    cur = _week_start_kst(app.state.clock())
    for (cat, _pin), (ins, _at) in list(store.items()):
        if cat == category.lower() and ins.week_start == cur:
            return ins
    return _home_insights(app, category, None)


def _passport_lookup(app: FastAPI, doc_id: str, params: dict[str, str]) -> tuple[AuditBundle, Any, dict[str, Any]] | None:
    """발급번호로 검증서를 재계산해 봉인을 대조한다(예시 캐시 우선)."""
    parsed = parse_doc_id(doc_id)
    if parsed is None:
        return None
    week, cat, slug = parsed
    q: dict[str, str] = {
        "entity": (params.get("entity") or slug).strip(),
        "category": (params.get("category") or cat).lower(),
        "claim": params.get("claim") or "national_1st",
    }
    for extra_key in ("region", "n", "need"):
        if params.get(extra_key):
            q[extra_key] = str(params[extra_key])
    try:
        base_input = parse_audit_input(q)
    except InputError:
        return None
    # 1) 입력 그대로의 예시 캐시(사용자가 입력한 원문 이름)
    cached = _lookup_example(app, base_input)
    if cached is not None and cached[0].doc_id == doc_id:
        bundle, verdict = cached
        return bundle, verdict, passport_epoch(bundle, verdict)
    # 2) 발급번호가 같은 예시 캐시(발급번호로 찾은 경우 — 입력 표기 차이 흡수)
    for entry in (getattr(app.state, "example_cache", None) or {}).values():
        bundle, verdict, warmed_at = entry
        if bundle.doc_id != doc_id or bundle.entity is None:
            continue
        if _week_start_kst(warmed_at) != _week_start_kst(app.state.clock()):
            continue
        if bundle.input.claim != q["claim"]:
            continue
        if (bundle.input.region_id or "") != q.get("region", ""):
            continue
        if (bundle.input.need or "") != q.get("need", ""):
            continue
        if q.get("n") and str(bundle.input.claim_n or "") != q["n"]:
            continue
        return bundle, verdict, passport_epoch(bundle, verdict)
    # 3) 직접 재계산(발급 주를 고정해 조회)
    pinned = dict(q)
    pinned["week"] = week
    try:
        pinned_input = parse_audit_input(pinned)
        bundle = load_audit(app.state.client, pinned_input, now=app.state.clock())
    except Exception:
        return None
    if bundle.entity is None or bundle.needs_choice or bundle.doc_id != doc_id:
        return None
    verdict = evaluate(bundle)
    return bundle, verdict, passport_epoch(bundle, verdict)


def _lookup_example(app: FastAPI, audit_input: AuditInput) -> tuple[AuditBundle, Any] | None:
    """예시 캐시에서 같은 입력의 저장본을 찾는다. 주가 바뀌거나 실패 번들이면 버린다."""
    store = getattr(app.state, "example_cache", None)
    if not store:
        return None
    key = _example_key_of(audit_input)
    entry = store.get(key)
    if entry is None:
        return None
    bundle, verdict, warmed_at = entry
    if _week_start_kst(warmed_at) != _week_start_kst(app.state.clock()):
        store.pop(key, None)
        return None
    if is_failure_bundle(bundle):
        store.pop(key, None)
        return None
    return bundle, verdict


def _remember_example(app: FastAPI, audit_input: AuditInput, bundle: AuditBundle, verdict: Any) -> None:
    """예시 입력이 실제로 열렸을 때도 저장해 둔다(프리워밍이 건너뛴 경우 대비).

    entity=None인 일시 실패 번들은 저장하지 않는다(진짜 ENTITY_NOT_FOUND만 저장 허용).
    """
    if audit_input.note is not None:
        return
    if is_failure_bundle(bundle):
        return
    key = _example_key_of(audit_input)
    if key in EXAMPLE_KEYS:
        app.state.example_cache[key] = (bundle, verdict, app.state.clock())


def _home_sample(app: FastAPI) -> tuple[AuditBundle, Any] | None:
    """첫 화면에 바로 그릴 2026-52 / v7.2 실측 샘플(예시 1: 한라전기·포항시·지역 1위).

    - 예시 캐시(프리워밍)에 있으면 그대로 쓴다.
    - 없으면 한 번 계산해 캐시에 넣는다(TestClient 비-컨텍스트·프리워밍 비활성 대비).
    - live 호출이 실패해도 홈은 500을 내지 않고 샘플 카드 없이 렌더한다.
    """
    try:
        audit_input = parse_audit_input(EXAMPLE_INPUTS[0])
    except Exception:
        return None
    cached = _lookup_example(app, audit_input)
    if cached is not None:
        return cached
    try:
        bundle = load_audit(app.state.client, audit_input, now=app.state.clock())
        if bundle.needs_choice or bundle.entity is None:
            return None
        verdict = evaluate(bundle)
    except Exception:
        return None
    _remember_example(app, audit_input, bundle, verdict)
    return bundle, verdict


def _health_market_gap(app: FastAPI, mode: str) -> dict[str, Any]:
    """v8.2 교차 감사 상태 — fixture면 기본 전기 업종을 실제 계산, live면 캐시된 값만 요약."""
    gap = None
    week = _week_start_kst(app.state.clock())
    for (cat, wk), item in (getattr(app.state, "market_gap_cache", {}) or {}).items():
        if cat == DEFAULT_CATEGORY and wk == week and isinstance(item, dict):
            gap = item.get("gap")
            break
    if gap is None and mode == "fixture":
        gap = _market_gap_for(app, SLIP_JOBS[0])
    out: dict[str, Any] = {
        "schema": market_audit_engine.SCHEMA,
        "computed": gap is not None,
        "basis": (gap or {}).get("basis", mode),
        "liveRecompute": True,
        "noFakeNumbers": True,
        "headline": (gap or {}).get("headline"),
        "gapLine": (gap or {}).get("gapLine"),
        "regions": [
            {
                k: r.get(k)
                for k in (
                    "region",
                    "regionName",
                    "registeredCount",
                    "aiMentionedCount",
                    "registryConfirmedCount",
                    "confirmRatePct",
                    "invisiblePct",
                    "sourceBasisDate",
                )
            }
            for r in (gap or {}).get("regions", [])
        ],
        "totals": (gap or {}).get("totals", {}),
    }
    return out


def _served_passport_path(app: FastAPI) -> str | None:
    """이미 계산해 둔 예시(프리워밍·직전 요청)에서 실제 발급되는 `/passport/{doc_id}`(API 호출 0회).

    v12.0 — sitemap 에 문서번호를 하드코딩해 404 가 나던 결함을 고친다. sitemap 은 API 를 부르지 않으므로
    캐시에 있는 표본만 쓰고, 없으면 이 URL 을 넣지 않는다(404 링크 0).
    """
    store = getattr(app.state, "example_cache", {}) or {}
    for key in EXAMPLE_KEYS:
        entry = store.get(key)
        if not entry:
            continue
        try:
            bundle, verdict = entry[0], entry[1]
            from ..audit.passport import passport_epoch

            epoch = passport_epoch(bundle, verdict)
            doc_id = str(epoch.get("doc_id") or "")
            if doc_id:
                return f"/passport/{doc_id}"
        except Exception:
            continue
    # fixture 모드(키 없음·테스트)에서는 번들 fixture 로 표본 1건을 계산한다 — 외부 API 호출 0.
    if getattr(app.state, "mode", "fixture") != "live":
        try:
            from ..audit.bundle import load_audit
            from ..audit.input import parse_audit_input
            from ..audit.passport import passport_epoch
            from ..audit.verdict import evaluate
            from ..genrank.fixture_client import FixtureClient

            now = app.state.clock()
            client = FixtureClient(clock=app.state.clock)
            audit_input = parse_audit_input({"entity": "한라전기", "category": ELECTRICAL_CATEGORY, "claim": "national_1st"})
            bundle = load_audit(client, audit_input, now=now)
            epoch = passport_epoch(bundle, evaluate(bundle))
            doc_id = str(epoch.get("doc_id") or "")
            if doc_id:
                return f"/passport/{doc_id}"
        except Exception:
            return None
    return None


def _sync_served_issue_from_snapshot() -> dict[str, str]:
    """v12.0 — 첫 화면이 서빙하는 정전 스냅샷의 측정 주·에디션·방법론을 단일 소스로 기록한다.

    스냅샷이 없으면 설정 기본값을 그대로 둔다(500 금지). 주 1회 스냅샷을 갱신하면 화면·푸터·`/api/health`가
    함께 새 주로 바뀐다.
    """
    model = outage_web.model_or_none()
    if model is None:
        return issue_state.served()
    return issue_state.set_served(week_start=model.week_start, edition=model.edition, methodology=model.methodology)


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
    served = _sync_served_issue_from_snapshot()
    week_start = served["weekStart"]
    return {
        "configured": bool(settings.configured) and mode == "live",
        "mode": mode,
        "fixtureMode": mode == "fixture",
        "week": week_start,
        "edition": served["edition"],
        "runInProgressWeek": last_meta.get("run_in_progress_week"),
        "methodologyVersion": served["methodologyVersion"],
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
        "internalMinuteCap": {"weekday": INTERNAL_MINUTE_CAP_WEEKDAY, "sunday": INTERNAL_MINUTE_CAP_SUNDAY},
        "cache": cache_stats,
        "prewarmedExamples": len(getattr(app.state, "example_cache", {}) or {}),
        "insightsCache": len(getattr(app.state, "insights_cache", {}) or {}),
        "slipCache": [
            {
                "category": cat,
                "region": reg,
                "week": wk,
                "demoFallback": bool(entry.get("reason")),
                "status": entry.get("status"),
                "ttlSeconds": FALLBACK_TTL_SECONDS if entry.get("expires_at") is not None else None,
            }
            for (cat, reg, wk), entry in (getattr(app.state, "slip_cache", {}) or {}).items()
            if isinstance(entry, dict)
        ],
        "callslip": {
            "regions": [r["slug"] for r in base_regions()],
            "jobs": [j["key"] for j in SLIP_JOBS],
            "routes": ["/", "/slips", "/slip/{region}/{job}", "/api/slips/{region}/{job}.json", "/api/slips/{region}/{job}.ics", "/api/market-gap.json", "/api/market-gap.csv", "/api/changes.xml", "/api/recheck.ics"],
            "regionsFixed": [r["slug"] for r in base_regions()],
            "fallbackTtlSeconds": FALLBACK_TTL_SECONDS,
            "hotfixes": [
                "v7.1-fx-not-cached",
                "v7.1-fallback-ttl-60s",
                "v7.1-four-metros-fixed",
                "v7.2-entities-uuid-restore",
                "v7.2-unpublished-gwangju-plumbing",
                "v8.1-region-id-fallback-not-cached",
                "v8.2-market-gap-audit",
                "v8.3-non-electrical-api-block-0feb157",
                "v8.3-mobile-nowrap-keepall",
                "v8.3.1-q-slug-weekly-cache-peek-0d7443c",
                "v8.4-reversal-headline-svg-share",
                "v8.4-deadend-zero-next-actions",
                "v8.4-responsive-2col-mobile-1col",
                "v9.0-keepalive-static-snapshot",
                "v9.0-critical-css-inline",
                "v9.0-first-screen-5-elements",
                "v9.0-situation-sentence-title",
                "v9.0-simulate-states",
                "v9.0-sitemap-120-per-page-og",
                "v9.0-by-surface-week-delta",
                "v9.0-entity-e-links",
                "v9.0-q-cache-miss-lookup",
                "v10.0-breaker-experience",
                "v10.0-breaker-evidence-card",
                "v10.0-breaker-4city-tabs",
                "v10.0-breaker-web-audio-mute",
                "v10.0-breaker-safe-wording",
                "v10.0-breaker-static-snapshot-inline",
                "v11.0-readme-top15-quickstart-api",
                "v11.0-entity-page-links-b-e",
                "v11.0-og-meta-canonical-jsonld",
                "v11.0-next-actions-compare-cart",
                "v11.0-call-checklist-localstorage",
                "v11.0-revisit-snapshot-ics-rss",
                "v11.0-market-gap-csv-export",
                "v11.0-twitter-meta-rss-alternate",
                "v12.0-outage-plug-experience",
                "v12.0-outage-citation-recompute",
                "v12.0-outage-snapshot-api-csv",
                "v12.0-health-served-issue-single-source",
                "v12.0-q-live-bundle-fallback-200",
                "v12.0-neutral-market-wording",
        "v12.0-brand-snapshot-fallback-200",
            ],
            "discovery": [
                "climate-kma-normals",
                "dispute-ftc-kca-laws",
                "platform-skew",
                "hidden-direct-contractor",
                "intent-gap",
                "outlier",
            ],
            "registry": {
                "datasets": [
                    {
                        "id": d.get("id"),
                        "title": d.get("title"),
                        "url": d.get("url"),
                        "asOf": d.get("as_of"),
                        "rows": d.get("rows"),
                        "hasPhone": d.get("has_phone"),
                    }
                    for d in registry_engine.datasets()
                ],
                "rows": registry_engine.registry_rows_total(),
                "stamps": [v["label"] for v in registry_engine.STAMPS.values()],
                "jobsSupported": sorted(registry_engine.SUPPORTED_JOBS),
                "regionalSearch": {
                    k: {"phoneDatasetFound": v.get("phone_dataset_found")}
                    for k, v in registry_engine.regional_search().items()
                },
            },
            "marketGap": _health_market_gap(app, mode),
            "externalSources": len(domain_data_engine.all_sources()),
            "version": APP_VERSION,
        },
        "appVersion": APP_VERSION,
        "passport": {"schema": PASSPORT_SCHEMA, "algorithm": ALGORITHM},
        "calendar": {"nextEdition": NEXT_EDITION, "recheckAt": f"{NEXT_EDITION_START} 00:30 KST"},
        "lastFetchedAt": last_meta.get("fetched_at"),
    }


def _og_content(app: FastAPI, kind: str, slug: str) -> dict[str, str] | None:
    """v9.0 — `/og/{kind}/{slug}.png` 카드 내용(1200×630). 모르는 종류·slug는 None(기본 og.png 폴백)."""
    kind = (kind or "").lower()
    raw = unquote(slug or "").strip()
    if not raw or len(raw) > 160:
        return None
    if kind == "slip":
        if "-" not in raw:
            return None
        region_slug, job_key = raw.rsplit("-", 1)
        region = region_by_slug(region_slug)
        job = job_by_key(job_key)
        if region is None or job is None:
            return None
        return {
            "kicker": "REGION · JOB RECEIPT",
            "title": f"{region['name_ko']} {job['label']} — AI 추천 × 등록 명부 확인증",
            "subtitle": "AI가 추천한 상위 업체를 data.go.kr 전기공사업 등록 명부와 대조한 영수증 · 출처: GenRank.com · data.go.kr",
        }
    if kind == "c":
        try:
            endpoints.validate_category_key(raw.lower())
        except ValueError:
            return None
        meta = next((c for c in REPRESENTATIVE_CATEGORIES if c["key"] == raw.lower()), None)
        name = meta["name_ko"] if meta else render.category_display_name(raw.lower())
        return {
            "kicker": "CATEGORY",
            "title": f"{name} — AI 추천 × 등록 명부 대조",
            "subtitle": f"업종별 AI 추천 확인증 · 측정 주 {LATEST_EDITION} · 출처: GenRank.com · data.go.kr",
        }
    if kind == "q":
        try:
            endpoints.validate_question_slug(raw.lower())
        except ValueError:
            return None
        slug_l = raw.lower()
        text = _bundled_question_text(slug_l)
        if not text:
            for q in _fresh_electrical_questions(app):
                if getattr(q, "slug", None) == slug_l:
                    text = getattr(q, "text", "") or ""
                    break
        return {
            "kicker": "QUESTION",
            "title": text or slug_l,
            "subtitle": f"GenRank.com 질문 · AI 6곳 답변 대조 · 측정 주 {LATEST_EDITION}",
        }
    if kind == "b":
        if not raw:
            return None
        display = raw.replace("-", " ") if " " not in raw else raw
        return {
            "kicker": "BUSINESS",
            "title": display,
            "subtitle": "업체별 AI 추천 확인증 · 출처: GenRank.com · data.go.kr 전기공사업 등록 명부",
        }
    if kind == "home":
        return {
            "kicker": "GENRANK 2027 · 0248",
            "title": render_callslip.SITUATION_TITLE,
            "subtitle": f"{render_callslip.SITUATION_SUBTITLE} — 부산·대구·대전·광주 전기공사/수리 · 출처: GenRank.com · data.go.kr",
        }
    return None




def _gap_edition(gap: dict[str, Any]) -> str:
    """시장 격차 응답의 weekStart → 에디션 번호(없으면 LATEST_EDITION)."""
    ws = str(gap.get("weekStart") or "").strip()
    try:
        return edition_number(ws) if ws else LATEST_EDITION
    except Exception:
        return LATEST_EDITION


def _gap_local_entity_url(token: str) -> str:
    token = (token or "").strip()
    return f"{PUBLIC_BASE_URL}/b/{render_callslip_breaker_category()}/{quote(token, safe='')}" if token else ""


def render_callslip_breaker_category() -> str:
    from .breaker import ENTITY_CATEGORY

    return ENTITY_CATEGORY


def _market_gap_csv_text(gap: dict[str, Any]) -> str:
    """v11.0 — /api/market-gap.csv: 24곳 교차 대조 + 계산식·출처 헤더(재현 가능)."""
    edition = _gap_edition(gap)
    rev = gap.get("reversal") or {}
    buf = io.StringIO()
    # 주석 헤더는 csv 인용 없이 원문 그대로(줄 시작 '#' 고정)
    comments = [
        f"# CallSlip v11.0 — AI 추천 × 전기공사업 등록 명부 교차 대조 24행 · 측정 주 {edition}",
        "# 계산식: 명부 미확인 = AI 추천 수 − 명부 등록 확인 수 · 미확인 비율 = 미확인 ÷ AI 추천 × 100 "
        f"(이번 주: {rev.get('aiRecommendedCount', '')} − {rev.get('confirmedCount', '')} = {rev.get('unconfirmedCount', '')} · {rev.get('unconfirmedPct', '')}%)",
        "# 방법: 상호 정규화(공백·(주)·주식회사·유한회사·특수문자·지점 제거) + 광역시 일치 · 완전 일치 우선 · 부분 일치·동일 상호 2건 이상은 자동 확정하지 않음",
        "# AI 언급: GenRank.com 한국어 지수 API v2 (측정 주 " + str(gap.get("weekStart") or "") + " · 방법론 v7.2) · 등록 명부: data.go.kr 전국 전기공사업 등록업체 리스트(2026-08-11 · 22,181행) + 전남광주통합특별시(2025-10-31 · 727행)",
        "# 원자료: https://www.genrank.com/ko-kr · https://www.data.go.kr/data/15157295/fileData.do · https://www.data.go.kr/data/15043913/fileData.do",
        "# 가짜·추정 숫자 0건 — 실행 시점 계산 · 출처: GenRank.com · data.go.kr · " + str(gap.get("computedAt") or ""),
    ]
    for line in comments:
        buf.write(line + "\r\n")
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow([
        "측정주", "도시", "도시명", "AI순위", "업체명", "명부확인상태", "등록번호", "소재지", "명부기준일",
        "일치방식", "대조근거", "도시등록업체수", "도시AI추천수", "도시명부확인수", "업체상세페이지", "GenRank원문", "명부출처",
    ])
    for reg in gap.get("regions") or []:
        if not reg.get("available"):
            continue
        slug = str(reg.get("region") or "")
        for it in reg.get("items") or []:
            tok = str(it.get("token") or "")
            w.writerow([
                edition, slug, str(reg.get("regionName") or ""), it.get("rank") or "", it.get("name") or "",
                it.get("stampLabel") or it.get("stampCode") or "", it.get("regNo") or "", it.get("address") or "",
                it.get("asOf") or "", it.get("matchKind") or "", it.get("reason") or "",
                reg.get("registeredCount") or 0, reg.get("aiMentionedCount") or 0, reg.get("registryConfirmedCount") or 0,
                _gap_local_entity_url(tok), it.get("entityUrl") or "",
                "https://www.data.go.kr/data/15043913/fileData.do" if slug == "gwangju" else "https://www.data.go.kr/data/15157295/fileData.do",
            ])
    return "\ufeff" + buf.getvalue()


def _rfc822(dt: datetime) -> str:
    from email.utils import format_datetime

    return format_datetime(dt.astimezone(KST), usegmt=False)


def _changes_rss_xml(gap: dict[str, Any], *, now: datetime, base: str) -> str:
    """v11.0 — /api/changes.xml: 측정 주별 명부 미확인·변화 알림 RSS 2.0 (실측 계산값만)."""
    edition = _gap_edition(gap)
    rev = gap.get("reversal") or {}
    week = str(gap.get("weekStart") or "")
    pub = _rfc822(now)
    base = base.rstrip("/")

    def item(title: str, link: str, guid: str, desc: str) -> str:
        return (
            "<item>"
            f"<title>{xml_escape(title)}</title>"
            f"<link>{xml_escape(link)}</link>"
            f'<guid isPermaLink="false">{xml_escape(guid)}</guid>'
            f"<pubDate>{xml_escape(pub)}</pubDate>"
            f"<description>{xml_escape(desc)}</description>"
            "</item>"
        )

    items: list[str] = []
    if rev.get("available"):
        items.append(
            item(
                f"{edition} 4대 광역시 AI 추천 {rev.get('aiRecommendedCount')}곳 중 {rev.get('unconfirmedCount')}곳({rev.get('unconfirmedPct')}%) 명부 미확인",
                f"{base}/",
                f"callslip-{edition}-reversal",
                f"{rev.get('headline', '')} · 계산식: {rev.get('formula', '')} · 출처: GenRank.com · data.go.kr",
            )
        )
    wd = gap.get("weekDelta") or {}
    if wd.get("available"):
        items.append(
            item(
                f"{edition} 전주 대비 변동 — {wd.get('line', '')}",
                f"{base}/#breaker-panel",
                f"callslip-{edition}-weekdelta",
                f"전주({wd.get('previousEdition') or wd.get('previousWeek') or ''}) 대비 명부 등록 확인 수 변화 · 출처: GenRank.com",
            )
        )
    for reg in gap.get("regions") or []:
        if not reg.get("available"):
            continue
        slug = str(reg.get("region") or "")
        short = str(reg.get("regionName") or slug).replace("광역시", "")
        ai = int(reg.get("aiMentionedCount") or 0)
        conf = int(reg.get("registryConfirmedCount") or 0)
        unc = max(ai - conf, 0)
        pct = round(unc / ai * 100, 1) if ai else None
        items.append(
            item(
                f"{short} — AI 추천 {ai}곳 중 {unc}곳({pct}%) 명부 미확인 ({edition})",
                f"{base}/slip/{slug}/electrical",
                f"callslip-{edition}-{slug}",
                f"{short} 등록 전기공사업체 {int(reg.get('registeredCount') or 0):,}곳 · AI 언급 {ai}곳 · 명부 확인 {conf}곳 · 명부 미확인 {unc}곳 · 출처: GenRank.com (2026-53) · data.go.kr (2026-08-11)",
            )
        )
        for it in reg.get("items") or []:
            tok = str(it.get("token") or "")
            link = _gap_local_entity_url(tok) or f"{base}/slip/{slug}/electrical"
            items.append(
                item(
                    f"{short} {it.get('rank')}위 {it.get('name')} — {it.get('stampLabel') or it.get('stampCode')} ({edition})",
                    link,
                    f"callslip-{edition}-{slug}-{tok or it.get('rank')}",
                    f"{it.get('reason') or ''} · 기준일 {it.get('asOf') or '2026-08-11'} · 원문 {it.get('entityUrl') or ''} · 출처: GenRank.com · data.go.kr",
                )
            )
    title = "CallSlip — AI 추천 × 전기공사업 등록 명부 변화 알림"
    desc = (
        f"측정 주 {edition} 기준 4대 광역시 AI 추천 24곳과 data.go.kr 전기공사업 등록 명부를 교차 대조한 결과와 "
        "업체별 미확인 근거를 알립니다. 숫자는 모두 실행 시점 계산이며 GenRank.com·정부의 공식 견해가 아닙니다."
    )
    body = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0"><channel>'
        f"<title>{xml_escape(title)}</title>"
        f"<link>{xml_escape(base + '/')}</link>"
        f"<description>{xml_escape(desc)}</description>"
        "<language>ko</language>"
        f"<lastBuildDate>{xml_escape(pub)}</lastBuildDate>"
        f'<atom:link xmlns:atom="http://www.w3.org/2005/Atom" href="{xml_escape(base + "/api/changes.xml")}" rel="self" type="application/rss+xml"/>'
        + "".join(items)
        + "</channel></rss>\n"
    )
    return body


def _recheck_ics(*, week_start: str, edition: str, now: datetime) -> str:
    """v11.0 — 다음 측정 주 재확인 일정(.ics) — 다음 주 일요일 00:30 KST, 15분 전 알림."""
    ws = date.fromisoformat(week_start)
    next_start = ws + timedelta(days=7)
    next_edition = edition_number(next_start)
    dtstart = datetime(next_start.year, next_start.month, next_start.day, 0, 30, tzinfo=KST)
    dtstamp = now.astimezone(KST)

    def z(dt: datetime) -> str:
        return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    summary = f"[CallSlip] GenRank {next_edition} 측정 주 재확인 — AI 추천 24곳 명부 대조"
    description = (
        f"GenRank {next_edition} 측정 주({next_start.isoformat()})가 시작됩니다. "
        f"{next_start.isoformat()} 00:30 KST 이후 CallSlip 첫 화면에서 24곳의 명부 확인 상태가 바뀌었는지 다시 대조하세요. "
        f"이번 측정 주: {edition} · 출처: GenRank.com · data.go.kr"
    )
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CallSlip//GenRank 2027 v11//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:callslip-recheck-{next_edition}@genrank-sixtyes.onrender.com",
        f"DTSTAMP:{z(dtstamp)}",
        f"DTSTART:{z(dtstart)}",
        f"DTEND:{z(dtstart + timedelta(minutes=15))}",
        f"SUMMARY:{summary}",
        f"DESCRIPTION:{description}",
        f"URL:{PUBLIC_BASE_URL}/#breaker-panel",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{summary}",
        "TRIGGER:-PT15M",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    folded: list[str] = [_ics_fold(line) for line in lines]
    return "\r\n".join(folded) + "\r\n"


def create_app(
    settings: Settings | None = None,
    client: Any = None,
    clock=now_kst,
) -> FastAPI:
    settings = settings or Settings.from_env()
    if client is None:
        client = FixtureClient(clock=clock) if settings.effective_mode == "fixture" else GenRankClient(settings, clock=clock)
    mode = getattr(client, "source", settings.effective_mode)
    # v12.0 — 앱 인스턴스마다 측정 주·에디션 기록을 새로 시작한다(테스트·다중 앱 간 누수 방지).
    issue_state.reset()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        _sync_served_issue_from_snapshot()
        _prewarm_examples(_app)
        _warm_insights(_app)
        _warm_slips(_app)
        yield
        close_handler = getattr(client, "close", None)
        if callable(close_handler):
            close_handler()

    app = FastAPI(title="CallSlip — 전화 전 10초 확인증", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.settings = settings
    app.state.client = client
    app.state.clock = clock
    app.state.mode = mode
    app.state.example_cache = {}
    app.state.insights_cache = {}
    app.state.slip_cache = {}
    app.state.slip_contrast_cache = {}
    app.state.slip_regions = None
    app.state.market_gap_cache = {}
    app.state.market_spot_cache = {}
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
    def home(request: Request, region: str | None = None, job: str | None = None, biz: str | None = None, bizname: str | None = None, simulate: str | None = None) -> HTMLResponse:
        """CallSlip 첫 화면 — 첫 GET HTML에 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」이 통째로 들어 있다(SSR).

        v9.0: `?simulate=slow|empty|error` → 실제 상태 UI를 HTTP 200으로 보여 준다(API 호출 0회).
        """
        if simulate in render_callslip.SIMULATE_KINDS:
            return HTMLResponse(render_callslip.render_simulate_page(simulate, mode=mode))
        slip, ctx = _callslip_context(app, region, job, biz, bizname)
        html = render_callslip.render_home(slip, regions=ctx["regions"], jobs=SLIP_JOBS, mode=mode)
        return HTMLResponse(html)

    @app.get("/slips", response_class=HTMLResponse)
    def slips_page() -> HTMLResponse:
        """내 통화 이력 패드 — localStorage 이력을 현재 AI 답변과 재확인(Re-check)."""
        regions = _slip_regions(app)
        return HTMLResponse(render_callslip.render_slips_page(mode=mode, regions=regions, jobs=SLIP_JOBS))

    @app.get("/slip/{region_slug}/{job_key}", response_class=HTMLResponse)
    def slip_detail(region_slug: str, job_key: str, biz: str | None = None, bizname: str | None = None) -> HTMLResponse:
        """영수증 전용 페이지(SSR) — 인쇄 1장 최적화, 고유 canonical·title·meta.

        v8.3(0feb157): live 모드 비전기 업종은 `/regions`·질문·결과 API를 호출하지 않고(0회)
        즉시 `대조 준비 중` 영수증을 렌더한다.
        """
        job = job_by_key(job_key)
        live_pending = app.state.mode == "live" and job is not None and not _job_supported(job)
        regions = _pending_regions(app) if live_pending else _slip_regions(app)
        known_region = region_by_slug(region_slug)
        available = {r["slug"] for r in regions}
        if known_region is None or known_region["slug"] not in available or job is None:
            return HTMLResponse(
                render_callslip.render_error_page(
                    "영수증을 찾을 수 없습니다",
                    "지역은 부산·대구·대전·광주, 고장·시공 항목은 전기공사/수리·에어컨·냉난방·보일러·배관·설비/기타 중에서 골라 주세요.",
                    mode=mode,
                    status=404,
                ),
                status_code=404,
            )
        slip, ctx = _callslip_context(app, region_slug, job_key, biz, bizname)
        return HTMLResponse(render_callslip.render_slip_detail(slip, regions=ctx["regions"], jobs=SLIP_JOBS, mode=mode))

    @app.get("/api/slips/{region_slug}/{job_key}.json")
    def slip_json(region_slug: str, job_key: str, biz: str | None = None, bizname: str | None = None) -> JSONResponse:
        """영수증 데이터 JSON — /slips 재확인(Re-check)이 같은 출처로 호출한다.

        v8.3(0feb157): 비전기 업종 live 요청은 API 호출 0회 — `status:"pending"`·`apiCalls:0`·`대조 준비 중`만 반환.
        """
        job = job_by_key(job_key)
        live_pending = app.state.mode == "live" and job is not None and not _job_supported(job)
        available = {r["slug"] for r in (_pending_regions(app) if live_pending else _slip_regions(app))}
        if region_by_slug(region_slug) is None or region_slug.lower() not in available or job is None:
            return JSONResponse({"error": "not_found", "region": region_slug, "job": job_key}, status_code=404)
        slip, _ctx = _callslip_context(app, region_slug, job_key, biz, bizname)
        if slip.status == PENDING_STATE:
            payload = slip_payload(slip, base_url=PUBLIC_BASE_URL)
            payload["pending"] = True
            payload["message"] = PENDING_LINE
            payload["apiCalls"] = 0
            return JSONResponse(payload, headers={"Cache-Control": "no-store"})
        if not slip.brand_name:
            return JSONResponse({"error": "slip_unavailable", "region": region_slug, "job": job_key}, status_code=503)
        return JSONResponse(slip_payload(slip, base_url=PUBLIC_BASE_URL), headers={"Cache-Control": "no-store"})

    @app.get("/api/market-gap.json")
    def market_gap_json(job: str | None = None) -> JSONResponse:
        """v8.2 「AI 착시 vs 실제 등록 시장」 4대 광역시 교차 감사 JSON — 실측 계산값."""
        key = (job or DEFAULT_JOB_KEY).lower()
        j = job_by_key(key)
        if j is None:
            return JSONResponse({"error": "unknown_job", "job": key}, status_code=404)
        gap = _market_gap_for(app, j)
        return JSONResponse(gap, headers={"Cache-Control": "no-store"})

    @app.get("/api/market-gap.csv")
    def market_gap_csv(job: str | None = None) -> Response:
        """v11.0 — 24곳 교차 대조 CSV(계산식·출처 헤더 포함) — 데이터 새 쓰임: 내려받아 재현·검증."""
        key = (job or DEFAULT_JOB_KEY).lower()
        j = job_by_key(key)
        if j is None:
            return JSONResponse({"error": "unknown_job", "job": key}, status_code=404)
        gap = _market_gap_for(app, j)
        edition = _gap_edition(gap)
        return Response(
            content=_market_gap_csv_text(gap),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="callslip-market-gap-{edition}.csv"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/outage.json")
    def outage_json() -> JSONResponse:
        """v12.0 — 「AI 추천 정전」 계산 전체(답변 24 · 인용 134 · 도메인 35 · 전구 24 + 도메인별 단독 효과).

        화면과 같은 스냅샷·같은 산식으로 계산해 내려준다(재현·검증용). API 키·쿼터 호출 0회.
        """
        model = outage_web.model_or_none()
        if model is None:
            return JSONResponse({"error": "outage_snapshot_missing"}, status_code=503)
        return JSONResponse(outage_engine.api_payload(model), headers={"Cache-Control": "no-store"})

    @app.get("/api/outage.csv")
    def outage_csv() -> Response:
        """v12.0 — 도메인 35행 · 전구 24행 · 묶음 3행 CSV(계산식·측정 주·출처 헤더 포함)."""
        model = outage_web.model_or_none()
        if model is None:
            return JSONResponse({"error": "outage_snapshot_missing"}, status_code=503)
        return Response(
            content=outage_engine.csv_text(model),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="callslip-outage-{model.edition}.csv"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/changes.xml")
    def changes_rss() -> Response:
        """v11.0 — 변화 알림 RSS 2.0 — 측정 주별 명부 미확인·지역별·업체별(24곳) 항목."""
        j = job_by_key(DEFAULT_JOB_KEY)
        gap = _market_gap_for(app, j) if j is not None else {}
        xml = _changes_rss_xml(gap, now=app.state.clock(), base=PUBLIC_BASE_URL)
        return Response(
            content=xml,
            media_type="application/rss+xml; charset=utf-8",
            headers={"Cache-Control": "public, max-age=300"},
        )

    @app.get("/api/recheck.ics")
    def recheck_ics() -> Response:
        """v11.0 — 다음 측정 주 재확인 일정 .ics — 다음 주 일요일 00:30 KST, 15분 전 알림."""
        j = job_by_key(DEFAULT_JOB_KEY)
        gap = _market_gap_for(app, j) if j is not None else {}
        ws = str(gap.get("weekStart") or "").strip()
        if not ws:
            ws = (date.fromisoformat(LATEST_COMPLETED_WEEK) + timedelta(days=7)).isoformat()
        try:
            ics = _recheck_ics(week_start=ws, edition=_gap_edition(gap), now=app.state.clock())
        except Exception:
            return JSONResponse({"error": "recheck_unavailable"}, status_code=503)
        return Response(
            content=ics,
            media_type="text/calendar; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="callslip-recheck-next-week.ics"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/api/slips/{region_slug}/{job_key}.ics")
    def slip_ics_route(region_slug: str, job_key: str, biz: str | None = None) -> Response:
        """다음 분기 점검 일정 — RFC 5545 VCALENDAR, 파일명 callslip-next-check.ics."""
        job = job_by_key(job_key)
        live_pending = app.state.mode == "live" and job is not None and not _job_supported(job)
        available = {r["slug"] for r in (_pending_regions(app) if live_pending else _slip_regions(app))}
        if region_by_slug(region_slug) is None or region_slug.lower() not in available or job is None:
            return JSONResponse({"error": "not_found", "region": region_slug, "job": job_key}, status_code=404)
        slip, _ctx = _callslip_context(app, region_slug, job_key, biz)
        if slip.status == PENDING_STATE:
            return JSONResponse(
                {"error": "pending", "pending": True, "message": PENDING_LINE, "apiCalls": 0, "region": region_slug, "job": job_key},
                status_code=503,
            )
        if not slip.brand_name:
            return JSONResponse({"error": "slip_unavailable"}, status_code=503)
        ics = slip_ics(slip, base_url=PUBLIC_BASE_URL, dtstamp=app.state.clock())
        return Response(
            content=ics,
            media_type="text/calendar; charset=utf-8",
            headers={
                "Content-Disposition": 'attachment; filename="callslip-next-check.ics"',
                "Cache-Control": "no-store",
            },
        )

    @app.get("/compare", response_class=HTMLResponse)
    def compare(
        category: str | None = None,
        a: str | None = None,
        b: str | None = None,
        region: str | None = None,
    ) -> HTMLResponse:
        """두 업체 1초 나란히 비교(기존 라우트 보존 · 영수증 톤 스킨)."""
        selected = category or DEFAULT_CATEGORY
        valid_keys = {c["key"] for c in REPRESENTATIVE_CATEGORIES}
        if selected not in valid_keys:
            selected = DEFAULT_CATEGORY
        insights = _category_insights(app, selected)
        region_name = None
        if region:
            rg = next((r for r in _slip_regions(app) if r["slug"] == region.lower()), None)
            region_name = rg["full_name"] if rg is not None else None
        html = render_v6.render_compare_page(
            mode=mode,
            category=selected,
            category_name=render.category_display_name(selected),
            insights=insights,
            a_key=a,
            b_key=b,
            region=region,
            region_name=region_name,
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

        # 대표 예시 3건은 저장된 결과(프리워밍·예시 캐시)로 연다 — 분당 상한과 무관하다.
        cached_example = _lookup_example(app, audit_input)
        if cached_example is not None:
            bundle, verdict = cached_example
            if audit_input.note is not None and bundle.input.note != audit_input.note:
                bundle = replace(bundle, input=audit_input)
            _remember(bundle)
            return HTMLResponse(render.render_report(bundle, verdict, mode=mode))

        if mode == "live" and not _category_supported(audit_input.category):
            # v8.3(0feb157): 비전기 업종 live 검증서 — GenRank.com API 호출 0회, `대조 준비 중` 안내만.
            return HTMLResponse(
                render_callslip.render_pending_page(
                    name_ko=render.category_display_name(audit_input.category),
                    kind="audit",
                    category_key=audit_input.category,
                    mode=mode,
                    path="/audit",
                ),
                status_code=200,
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
            handled = _handled_error_response(exc, mode=mode, snapshot=_error_snapshot(app))
            if handled is not None:
                return handled
            logger.warning("audit failed code=%s status=%s", exc.code, exc.status)
            return HTMLResponse(
                render.render_error(
                    "지금 GenRank.com 데이터를 불러오지 못했습니다",
                    "잠시 후 다시 시도해 주세요. 문제가 계속되면 /api/health에서 한도와 설정을 확인할 수 있습니다.",
                    mode=mode,
                    status=502,
                    snapshot=_error_snapshot(app),
                    state="server-error",
                ),
                status_code=502,
            )

        _remember(bundle)
        if bundle.needs_choice:
            return HTMLResponse(render.render_candidates(bundle, mode=mode))
        verdict = evaluate(bundle)
        _remember_example(app, audit_input, bundle, verdict)
        return HTMLResponse(render.render_report(bundle, verdict, mode=mode))

    @app.get("/docket", response_class=HTMLResponse)
    def docket() -> HTMLResponse:
        return HTMLResponse(render.render_docket(mode=mode))

    @app.get("/about", response_class=HTMLResponse)
    def about() -> HTMLResponse:
        return HTMLResponse(render.render_about(mode=mode))

    @app.get("/principles", response_class=HTMLResponse)
    def principles() -> HTMLResponse:
        """디자인 원칙 — 390×844 첫 화면 완결·16px/≥13px/44px/8px 배수·전화 버튼 안전 규칙과 이유."""
        return HTMLResponse(render_callslip.render_principles_page(mode=mode))

    # --- v5 라우트 -----------------------------------------------------------
    @app.get("/board", response_class=HTMLResponse)
    def board(category: str | None = None) -> HTMLResponse:
        """교차 통계 보드(v7) — 6표면 합의·괴리·누락 편향을 영수증 줄로(기존 링크 보존)."""
        selected = category or DEFAULT_CATEGORY
        valid_keys = {c["key"] for c in REPRESENTATIVE_CATEGORIES}
        if selected not in valid_keys:
            selected = DEFAULT_CATEGORY
        insights = _home_insights(app, selected, None)
        return HTMLResponse(
            render_callslip.render_board_page_v7(
                insights, mode=mode, category_name=render.category_display_name(selected)
            )
        )

    @app.get("/resilience", response_class=HTMLResponse)
    def resilience(simulate: str | None = None) -> HTMLResponse:
        """상태별 폴백 UI 데모 — 빈 결과 · 느린 응답 · 429 분기 · 5xx · 미발행(gwangju/plumbing) v8 미리보기.

        v9.0: `?simulate=slow|empty|error` → 실제 상태 UI를 HTTP 200으로 보여 준다.
        """
        if simulate in render_callslip.SIMULATE_KINDS:
            return HTMLResponse(render_callslip.render_simulate_page(simulate, mode=mode))
        legacy = render.render_resilience_page(mode=mode)
        section = render_callslip.render_resilience_v8_section(mode=mode)
        html = legacy.replace(
            "</head>",
            '<link rel="stylesheet" href="/static/callslip.css">\n'
            "<style>header.site-header a, main .wrap a, footer.site-footer a, .fallback-card a { display: inline-flex; align-items: center; min-height: 44px; } main .wrap small, main .wrap .tiny, main .wrap .badge, main .wrap code, main .wrap .muted { font-size: 13px; }</style>\n"
            "</head>",
            1,
        )
        html = html.replace('<footer class="site-footer">', section + '\n<footer class="site-footer">', 1)
        return HTMLResponse(html)

    @app.get("/passport/{doc_id}", response_class=HTMLResponse)
    def passport_page(
        doc_id: str,
        entity: str | None = None,
        category: str | None = None,
        claim: str | None = None,
        region: str | None = None,
        n: str | None = None,
        need: str | None = None,
        h: str | None = None,
    ) -> HTMLResponse:
        """공개 재검증 패스포트 — 발급번호로 검증서를 다시 계산해 SHA-256 봉인을 대조한다."""
        if not valid_doc_id(doc_id):
            return HTMLResponse(
                render.render_error("패스포트를 찾을 수 없습니다", "발급번호 형식이 올바르지 않습니다. 검증서에 찍힌 링크를 그대로 열어 주세요.", mode=mode, status=404),
                status_code=404,
            )
        params = {
            k: v for k, v in {"entity": entity, "category": category, "claim": claim, "region": region, "n": n, "need": need}.items() if v
        }
        found = _passport_lookup(app, doc_id, params)
        if found is None:
            return HTMLResponse(
                render.render_error(
                    "패스포트를 찾을 수 없습니다",
                    "발급번호에 해당하는 검증서를 다시 계산하지 못했습니다. 검증서에서 발급한 링크를 그대로 다시 열어 주세요.",
                    mode=mode,
                    status=404,
                ),
                status_code=404,
            )
        bundle, verdict, epoch = found
        verification = verify_prefix(epoch["seal"], h)
        return HTMLResponse(
            render.render_passport_page(bundle, verdict, epoch, mode=mode, h=h, verification=verification)
        )

    @app.get("/api/passport/{doc_id}.json")
    def passport_json(
        doc_id: str,
        entity: str | None = None,
        category: str | None = None,
        claim: str | None = None,
        region: str | None = None,
        n: str | None = None,
        need: str | None = None,
        h: str | None = None,
    ) -> JSONResponse:
        if not valid_doc_id(doc_id):
            return JSONResponse({"error": "invalid_doc_id"}, status_code=404)
        params = {
            k: v for k, v in {"entity": entity, "category": category, "claim": claim, "region": region, "n": n, "need": need}.items() if v
        }
        found = _passport_lookup(app, doc_id, params)
        if found is None:
            return JSONResponse({"error": "passport_not_found"}, status_code=404)
        bundle, verdict, epoch = found
        return JSONResponse(
            {
                "schema": epoch["schema"],
                "doc_id": epoch["doc_id"],
                "algorithm": epoch["algorithm"],
                "seal": epoch["seal"],
                "seal_short": epoch["seal_short"],
                "seal_prefix": epoch["seal_prefix"],
                "verification": verify_prefix(epoch["seal"], h),
                "recompute": "sha256(canonical_json utf-8)",
                "canonical_json": epoch["canonical_json"],
                "payload": epoch["payload"],
                "passport_path": f"/passport/{epoch['doc_id']}",
                "source": "출처: GenRank.com — 판정·봉인은 블라인드 스팟 맵 자체 계산(공식 견해 아님)",
            },
            headers={"Cache-Control": "public, max-age=300"},
        )

    @app.get("/api/insights/{category}.json")
    def insights_json(category: str) -> JSONResponse:
        key = category.lower()
        try:
            endpoints.validate_category_key(key)
        except ValueError:
            return JSONResponse({"error": "invalid_category"}, status_code=404)
        if mode == "live" and not _category_supported(key):
            # v8.3(0feb157): 비전기 업종 live 조회 — API 호출 0회, `대조 준비 중`만 반환.
            return JSONResponse(
                {"schema": "callslip.pending/v1", "status": PENDING_STATE, "pending": True, "category": key, "message": PENDING_LINE, "apiCalls": 0},
                headers={"Cache-Control": "no-store"},
            )
        insights = _home_insights(app, key, None)
        if insights is None:
            if not _category_exists(app.state.client, key):
                return JSONResponse({"error": "unknown_category", "category": key}, status_code=404)
            return JSONResponse({"error": "insights_unavailable", "category": key}, status_code=503)
        return JSONResponse(insights_payload(insights), headers={"Cache-Control": "public, max-age=300"})

    @app.get("/api/export/rfp")
    def export_rfp(
        entity: str | None = None,
        category: str | None = None,
        claim: str | None = None,
        region: str | None = None,
        n: str | None = None,
        need: str | None = None,
        week: str | None = None,
        format: str = "md",
    ) -> Response:
        """RFP·제안서 첨부용 증빙 Export — Markdown 또는 JSON(같은 SHA-256 봉인 포함)."""
        fmt = (format or "md").lower()
        if fmt not in {"md", "json"}:
            return JSONResponse({"error": "unsupported_format", "supported": ["md", "json"]}, status_code=400)
        params = {
            k: v
            for k, v in {
                "entity": entity,
                "category": category,
                "claim": claim,
                "region": region,
                "n": n,
                "need": need,
                "week": week,
            }.items()
            if v
        }
        try:
            audit_input = parse_audit_input(params)
        except InputError as exc:
            return JSONResponse({"error": "invalid_input", "message": exc.message}, status_code=400)
        if mode == "live" and not _category_supported(audit_input.category):
            # v8.3(0feb157): 비전기 업종 live Export — API 호출 0회, `대조 준비 중`만 반환.
            return JSONResponse(
                {"schema": "callslip.pending/v1", "status": PENDING_STATE, "pending": True, "category": audit_input.category, "message": PENDING_LINE, "apiCalls": 0},
                headers={"Cache-Control": "no-store"},
            )
        cached = _lookup_example(app, audit_input)
        if cached is not None:
            bundle, verdict = cached
        else:
            try:
                bundle = load_audit(app.state.client, audit_input, now=app.state.clock())
            except GenRankError as exc:
                if exc.code in {"MINUTE_CAP", "SUNDAY_NEW_CALL_CAP"} or exc.code.startswith("QUOTA") or exc.code in {"DAY_RESERVE", "MONTH_RESERVE", "DAY_CAP"}:
                    return JSONResponse({"error": exc.code}, status_code=429)
                if exc.code in {"MISSING_KEY", "UNAUTHORIZED", "FORBIDDEN"}:
                    return JSONResponse({"error": exc.code}, status_code=503)
                return JSONResponse({"error": exc.code}, status_code=502)
            if bundle.needs_choice or bundle.entity is None:
                return JSONResponse({"error": "entity_not_found", "doc_id": bundle.doc_id}, status_code=404)
            verdict = evaluate(bundle)
            _remember(bundle)
        filename = export_filename(bundle, verdict, fmt)
        if fmt == "json":
            return JSONResponse(
                rfp_json(bundle, verdict),
                headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
            )
        return Response(
            content=rfp_markdown(bundle, verdict),
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{filename}"', "Cache-Control": "no-store"},
        )

    @app.get("/api/calendar/{edition}.ics")
    def calendar_ics(edition: str, entity: str | None = None) -> Response:
        """다음 에디션(2026-53) 재확인 일정 ICS — 2026-12-27 00:30 KST, 15분 전 알림."""
        if edition != NEXT_EDITION:
            return JSONResponse({"error": "unknown_edition", "next": NEXT_EDITION}, status_code=404)
        ics = build_ics(entity_label=entity, url_path="/board")
        return Response(
            content=ics,
            media_type="text/calendar; charset=utf-8",
            headers={
                "Content-Disposition": f'inline; filename="sixeyes-recheck-{NEXT_EDITION}.ics"',
                "Cache-Control": "public, max-age=3600",
            },
        )

    @app.get("/api/health")
    def health() -> JSONResponse:
        return JSONResponse(_health_payload(app))

    @app.get("/og.png", include_in_schema=False)
    def og_image() -> FileResponse:
        # 공유 그림(1200×630)을 루트 경로에서도 직접 서빙한다. `/static/og.png`도 그대로 200.
        return FileResponse(OG_IMAGE_FILE, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/og/{kind}/{slug}.png", include_in_schema=False)
    def og_page_image(kind: str, slug: str) -> Response:
        """v9.0 — 페이지별 og:image(1200×630 PNG) 동적 생성. 모르면 기본 /og.png 폴백."""
        content = _og_content(app, kind, slug)
        if content is not None:
            from . import og as og_engine

            png = og_engine.render_og_png(content["kicker"], content["title"], content["subtitle"])
            if png is not None:
                return Response(content=png, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
        return FileResponse(OG_IMAGE_FILE, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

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
        if mode == "live" and not _category_supported(key):
            # v8.3(0feb157): 비전기 업종 live 조회 — GenRank.com API 호출 0회, `대조 준비 중`만 반환.
            return HTMLResponse(
                render_callslip.render_pending_page(
                    name_ko=render.category_display_name(key), kind="category", category_key=key, mode=mode, path=f"/c/{key}"
                ),
                status_code=200,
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
        if mode == "live":
            # v8.3.1(0d7443c) 핫픽스 — 번들 fixture 13개만 허용해 live 전기공사 질문 8개 중 7개가
            # `대조 준비 중`으로 떨어지던 회귀를 고쳤다. 신선한 주간 캐시의 전기공사 질문 목록을
            # API 0회로 peek해 유효한 live 전기공사 질문 슬러그면 추가 호출 없이 바로 렌더한다.
            fresh_by_slug = {q.slug: q for q in _fresh_electrical_questions(app) if getattr(q, "slug", None)}
            if slug in fresh_by_slug:
                cat_meta = next((c for c in REPRESENTATIVE_CATEGORIES if c["key"] == ELECTRICAL_CATEGORY), None)
                return HTMLResponse(
                    render.render_question_page(
                        ELECTRICAL_CATEGORY,
                        cat_meta["name_ko"] if cat_meta else ELECTRICAL_CATEGORY,
                        fresh_by_slug[slug],
                        mode=mode,
                    )
                )
            if slug not in ELECTRICAL_QUESTION_SLUGS:
                if slug in NON_ELECTRICAL_QUESTION_SLUGS:
                    # 비전기 업종으로 번들에 알려진 질문 slug — API 호출 0회로 `대조 준비 중` 안내만.
                    return HTMLResponse(
                        render_callslip.render_pending_page(
                            name_ko="질문", kind="question", category_key=slug, mode=mode, path=f"/q/{slug}"
                        ),
                        status_code=200,
                    )
                # v9.0 — 캐시 미스: 주간 캐시 질문 목록 1회 조회(GenRankClient 주간 캐시 TTL)로
                # 전기공사 질문인지 확인해 `대조 준비 중`을 줄인다. 여전히 없으면 기존처럼 안내 페이지.
                try:
                    fetched = _safe_questions(app.state.client, ELECTRICAL_CATEGORY)
                except Exception:
                    fetched = []
                found = next((q for q in fetched if getattr(q, "slug", None) == slug), None)
                if found is not None:
                    cat_meta = next((c for c in REPRESENTATIVE_CATEGORIES if c["key"] == ELECTRICAL_CATEGORY), None)
                    return HTMLResponse(
                        render.render_question_page(
                            ELECTRICAL_CATEGORY,
                            cat_meta["name_ko"] if cat_meta else ELECTRICAL_CATEGORY,
                            found,
                            mode=mode,
                        )
                    )
                return HTMLResponse(
                    render_callslip.render_pending_page(
                        name_ko="질문", kind="question", category_key=slug, mode=mode, path=f"/q/{slug}"
                    ),
                    status_code=200,
                )
        cats = [c for c in REPRESENTATIVE_CATEGORIES if (mode != "live" or c["key"] == ELECTRICAL_CATEGORY)]
        for cat in cats:
            questions = _safe_questions(app.state.client, cat["key"])
            for q in questions:
                if getattr(q, "slug", None) == slug:
                    return HTMLResponse(render.render_question_page(cat["key"], cat["name_ko"], q, mode=mode))
        # v12.0 결함 수정(쭈니 레드팀 2026-12-31): live 전국 질문 목록에 없는 번들 질문 slug
        # (`/q/electrical-callout-repair-cheap` 등 3개)가 404 였다. 번들에 실제로 있는 전기공사 질문이면
        # 질문 페이지를 200으로 보여 주고(질문 원문 + GenRank.com 원문 링크), 정말 없는 slug 만 404 로 남긴다.
        bundled = _bundled_electrical_question(slug)
        if bundled is not None:
            cat_meta = next((c for c in REPRESENTATIVE_CATEGORIES if c["key"] == ELECTRICAL_CATEGORY), None)
            return HTMLResponse(
                render.render_question_page(
                    ELECTRICAL_CATEGORY,
                    cat_meta["name_ko"] if cat_meta else ELECTRICAL_CATEGORY,
                    bundled,
                    mode=mode,
                ),
                status_code=200,
            )
        if slug in ELECTRICAL_QUESTION_SLUGS or slug in NON_ELECTRICAL_QUESTION_SLUGS:
            return HTMLResponse(
                render_callslip.render_pending_page(
                    name_ko="질문", kind="question", category_key=slug, mode=mode, path=f"/q/{slug}"
                ),
                status_code=200,
            )
        return HTMLResponse(
            render.render_error("질문을 찾을 수 없습니다", "이 주소의 질문을 찾지 못했습니다. 접수 화면에서 업종과 질문을 다시 골라 주세요.", mode=mode, status=404),
            status_code=404,
        )

    @app.get("/b/{category}/{entity}", response_class=HTMLResponse)
    def brand_page(category: str, entity: str, region: str | None = None, need: str | None = None, n: str | None = None) -> HTMLResponse:
        """브랜드 전용 200 SSR 페이지(v3). 예전 302 /audit 리다이렉트를 대체한다."""
        key = category.lower()
        try:
            endpoints.validate_category_key(key)
            audit_input = parse_audit_input({"entity": entity.strip(), "category": key, "claim": "national_1st"})
        except ValueError:
            return HTMLResponse(
                render.render_error("업체를 찾을 수 없습니다", "업체 주소가 올바르지 않습니다. 접수 화면에서 업체를 다시 검색해 주세요.", mode=mode, status=404),
                status_code=404,
            )
        if mode == "live" and not _category_supported(key):
            # v8.3(0feb157): 비전기 업종 브랜드 페이지 — 카테고리 확인·감사 번들 API 호출 0회.
            return HTMLResponse(
                render_callslip.render_pending_page(
                    name_ko=render.category_display_name(key), kind="brand", category_key=key, mode=mode, path=f"/b/{key}/{quote(entity, safe='')}"
                ),
                status_code=200,
            )
        if not _category_exists(app.state.client, key):
            return HTMLResponse(
                render.render_error("업종을 찾을 수 없습니다", "GenRank.com 한국어 지수에 그 업종 key가 없습니다. 접수 화면에서 업종을 다시 골라 주세요.", mode=mode, status=404),
                status_code=404,
            )
        try:
            # 경로의 entity는 slug/id다(한글 slug 포함: 한라전기-pohang, lg전자, 세이클).
            # 먼저 overview로 바로 조회하고, 없으면 이름 검색으로 떨어진다.
            bundle = load_audit(app.state.client, audit_input, now=app.state.clock(), assume_token=True)
        except GenRankError as exc:
            # v12.0 — API 한도·일시 장애로 업체 페이지를 못 만들면 저장 스냅샷(2026-53)으로 200 을 유지한다.
            #          24곳 직링크가 429/502 로 죽어 dead-end 가 되지 않게 한다(가짜 데이터 0 — 스냅샷 값·측정일 명시).
            snap_model = outage_web.model_or_none()
            snap_page = outage_web.render_entity_page(snap_model, entity) if snap_model is not None else None
            if snap_page is not None:
                return HTMLResponse(
                    render_callslip.layout(
                        f"{render.category_display_name(key)} 업체 · 저장 스냅샷 — CallSlip",
                        snap_page,
                        description="GenRank.com API를 불러오지 못해 저장한 실측 스냅샷으로 보여 줍니다. AI 언급 횟수이며 품질·순위가 아닙니다.",
                        path=f"/b/{key}/{quote(entity, safe='')}",
                        mode_badge=f"저장 스냅샷 · {mode}",
                    ),
                    status_code=200,
                )
            handled = _handled_error_response(exc, mode=mode, snapshot=_error_snapshot(app))
            if handled is not None:
                return handled
            logger.warning("brand page failed code=%s status=%s", exc.code, exc.status)
            return HTMLResponse(
                render.render_error(
                    "지금 GenRank.com 데이터를 불러오지 못했습니다",
                    "잠시 후 다시 시도해 주세요. 문제가 계속되면 /api/health에서 한도와 설정을 확인할 수 있습니다.",
                    mode=mode,
                    status=502,
                    snapshot=_error_snapshot(app),
                    state="server-error",
                ),
                status_code=502,
            )
        _remember(bundle)
        if bundle.not_found or bundle.needs_choice or bundle.entity is None:
            return HTMLResponse(
                render.render_error("업체를 찾을 수 없습니다", "GenRank.com 한국어 지수에서 이 업체를 찾지 못했습니다. 접수 화면에서 업체 이름을 검색해 주세요.", mode=mode, status=404),
                status_code=404,
            )
        verdict = evaluate(bundle)
        extra: dict[str, str] = {}
        if region:
            extra["region"] = region
        if need:
            extra["need"] = need
        if n:
            extra["n"] = n
        return HTMLResponse(render.render_brand_page(bundle, verdict, category=key, mode=mode, audit_extra=extra))

    @app.get("/sitemap.xml", response_class=HTMLResponse)
    def sitemap() -> HTMLResponse:
        """v9.0 — sitemap 120+ URL. 전기공사는 주간 캐시(API 0회 peek) + 번들 fixture, 비전기는 번들 fixture만(live API 0회)."""
        urls: list[str] = []
        seen: set[str] = set()

        def add(loc: str) -> None:
            if loc in seen:
                return
            seen.add(loc)
            urls.append(
                f"  <url><loc>{render.esc(loc)}</loc><lastmod>{render.esc(LATEST_COMPLETED_WEEK)}</lastmod></url>\n"
            )

        base = PUBLIC_BASE_URL
        for p in ("/", "/slips", "/about", "/docket", "/board", "/compare", "/resilience", "/principles"):
            add(f"{base}{p}")
        # CallSlip 영수증 전용 주소 — 4대 광역시 × 4개 고장·시공 항목 (16)
        for r in SLIP_REGIONS:
            for j in SLIP_JOBS:
                add(f"{base}/slip/{r['slug']}/{j['key']}")
        # v12.0 결함 수정(쭈니 레드팀 2026-12-31): 하드코딩한 문서번호(`YS-2026-12-20-…`)는 실제 발급본이 있는
        # 주에만 200 이었다. 지금 서빙하는 표본에서 실제 발급 경로를 계산해 넣고, 없으면 넣지 않는다(404 링크 0).
        passport_loc = _served_passport_path(app)
        if passport_loc:
            add(f"{base}{passport_loc}")
        # /c/ — 대표 7업종
        for cat in REPRESENTATIVE_CATEGORIES:
            add(f"{base}/c/{cat['key']}")
        # /q/ — 전기공사: 신선한 주간 캐시(0회 peek) + 번들 fixture / 비전기: 번들 fixture만(API 0회)
        q_slugs: list[str] = []
        for q in _fresh_electrical_questions(app):
            s = getattr(q, "slug", None)
            if s:
                q_slugs.append(str(s))
        q_slugs.extend(sorted(ELECTRICAL_QUESTION_SLUGS))
        q_slugs.extend(sorted(NON_ELECTRICAL_QUESTION_SLUGS))
        for s in q_slugs:
            add(f"{base}/q/{quote(str(s), safe='')}")
        # /b/ — 전기공사: live 상위 35곳(주간 캐시) + 번들 fixture / 비전기: 번들 fixture 토큰만(API 0회)
        brand_pairs: list[tuple[str, str]] = []
        for row in _safe_rankings(app.state.client, ELECTRICAL_CATEGORY, limit=100, top=SITEMAP_BRAND_LIMIT_LIVE):
            token = row.slug or row.id
            if token:
                brand_pairs.append((ELECTRICAL_CATEGORY, str(token)))
        for cat in REPRESENTATIVE_CATEGORIES:
            key = cat["key"]
            for token in _bundled_brand_tokens(key, limit=20):
                brand_pairs.append((key, token))
        for key, token in brand_pairs:
            add(f"{base}/b/{key}/{quote(token, safe='')}")
        body = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(urls)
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
