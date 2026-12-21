"""GenRankClient(live 경로) + 감사 번들 통합 테스트.

httpx.MockTransport가 fixture JSON을 실서버 응답처럼 돌려주므로,
실서버에서 쓰는 GenRankClient·캐시·한도 추적·번들·판정 경로 전체를 검증한다.
"""

from __future__ import annotations

import random
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient

from sixeyes.audit.bundle import load_audit
from sixeyes.audit.input import parse_audit_input
from sixeyes.audit.verdict import evaluate
from sixeyes.config import Settings
from sixeyes.genrank.cache import WeekCache
from sixeyes.genrank.client import GenRankClient
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.genrank.quota import QuotaTracker
from sixeyes.web.app import create_app
from tests.conftest import POHANG_REGION_ID, kst

LIVE_KEY = "grk_test_live_integration_1234567890"
BASE = "https://example.test/api/v2"
POHANG = POHANG_REGION_ID


class LiveHarness:
    def __init__(self):
        self.fx = FixtureClient()
        self.now = kst(2026, 12, 21, 20, 53)
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []
        self.fail_once: set[str] = set()

        def handler(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            path = request.url.path.replace("/api/v2", "")
            params = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
            if path in self.fail_once:
                self.fail_once.remove(path)
                return httpx.Response(503, json={"error": "busy", "code": "UNAVAILABLE"}, headers={"Retry-After": "1"}, request=request)
            try:
                data = self._dispatch(path, params)
            except GenRankError as exc:
                return httpx.Response(exc.status or 404, json={"error": exc.message, "code": exc.code}, request=request)
            headers = {
                "ETag": f'W/"{abs(hash((path, tuple(sorted(params.items()))))) % 100000}"',
                "X-RateLimit-Limit": "30",
                "X-RateLimit-Remaining": "25",
                "X-Quota-Limit": "1000",
                "X-Quota-Remaining": "900",
                "X-Quota-Month-Limit": "10000",
                "X-Quota-Month-Remaining": "9800",
            }
            return httpx.Response(200, json=data, headers=headers, request=request)

        self.http = httpx.Client(base_url=BASE, transport=httpx.MockTransport(handler), follow_redirects=False)
        self.settings = Settings(api_key=LIVE_KEY, mode="live", base_url=BASE)
        self.cache = WeekCache(clock=lambda: self.now)
        self.quota = QuotaTracker(clock=lambda: self.now)
        self.client = GenRankClient(
            self.settings,
            http_client=self.http,
            cache=self.cache,
            quota=self.quota,
            clock=lambda: self.now,
            sleep=self.sleeps.append,
            rng=random.Random(0),
        )

    def _dispatch(self, path: str, params: dict):
        fx = self.fx
        if path == "/runs":
            return fx.runs(scope=params.get("scope", "national"), weeks=int(params.get("weeks", 4))).data
        if path == "/categories":
            data = fx.categories_search(q=params.get("q"), limit=int(params.get("limit", 50))).data
            return {
                "meta": data.get("meta", {}),
                "total": 1,
                "categories": [{"key": params["q"], "name_ko": next(c["name_ko"] for c in data["categories"] if c["key"] == params["q"])}]
                if any(c["key"] == params["q"] for c in data["categories"])
                else [],
            }
        if path == "/categories/services-home-electrical/rankings":
            return fx.rankings("services-home-electrical", limit=int(params.get("limit", 100))).data
        if path == "/categories/services-home-electrical/history":
            return fx.history("services-home-electrical", weeks=int(params.get("weeks", 8)), top=int(params.get("top", 10)), entity=params.get("entity")).data
        if path == "/categories/services-home-electrical/matrix":
            return fx.matrix("services-home-electrical", limit=int(params.get("limit", 15)), pin=params.get("pin")).data
        if path == "/categories/services-home-electrical/questions":
            return fx.questions("services-home-electrical", region_id=params.get("region_id")).data
        if path == "/categories/services-home-electrical/citations":
            return fx.citations("services-home-electrical", limit=int(params.get("limit", 20))).data
        if path == "/questions/home-electrical-best-commercial-electrical-2/results":
            return fx.question_results("home-electrical-best-commercial-electrical-2").data
        if path == "/questions/services-home-electrical--pohang/results":
            return fx.question_results("services-home-electrical--pohang").data
        if path == "/entities/search":
            return fx.entity_search(params.get("q", "")).data
        if path.startswith("/entities/") and path.endswith("/overview"):
            token = path.split("/")[2]
            return fx.entity_overview(token, params.get("region_id")).data
        if path == "/models":
            return fx.models().data
        if path == "/methodology":
            return fx.methodology().data
        if path == "/regions":
            return fx.regions().data
        raise GenRankError("NOT_FOUND", status=404)

    def count(self, path: str) -> int:
        return sum(1 for r in self.requests if r.url.path == "/api/v2" + path)


def test_live_클라이언트와_번들이_한라전기_지역1위를_조건부로_판정한다():
    h = LiveHarness()
    audit_input = parse_audit_input(
        {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}
    )
    bundle = load_audit(h.client, audit_input, now=h.now)
    verdict = evaluate(bundle)
    assert verdict.verdict == "conditional"
    assert bundle.meta.fixture_mode is False
    assert bundle.entity.name == "한라전기"
    assert bundle.regional.rank == 1
    assert bundle.regional.score == 62.8999
    assert bundle.surfaces.consensus_count == 6
    assert (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) == (18, 24)
    # 응답 헤더에서 한도를 읽었다
    assert h.quota.state.day_remaining == 900
    assert h.quota.state.month_remaining == 9800
    assert h.quota.state.day_limit == 1000
    # 캐시에 저장되었다
    assert h.cache.stats()["entries"] > 0
    assert h.cache.stats()["misses"] == len(h.requests)


def test_live_같은_입력_두번째는_캐시로_HTTP를_다시_부르지_않는다():
    h = LiveHarness()
    audit_input = parse_audit_input(
        {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}
    )
    first = load_audit(h.client, audit_input, now=h.now)
    calls_after_first = len(h.requests)
    second = load_audit(h.client, audit_input, now=h.now)
    assert len(h.requests) == calls_after_first
    assert h.cache.stats()["hits"] > 0
    assert evaluate(first).verdict == evaluate(second).verdict == "conditional"
    assert h.quota.day_calls == calls_after_first


def test_live_일시적_503은_재시도로_회복한다():
    h = LiveHarness()
    h.fail_once.add("/runs")
    audit_input = parse_audit_input({"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    bundle = load_audit(h.client, audit_input, now=h.now)
    verdict = evaluate(bundle)
    assert verdict.verdict == "confirmed"
    assert h.sleeps  # 1회 백오프
    assert h.count("/runs") == 2


def test_live_앱에서_health가_configured_true와_남은한도를_보여준다():
    h = LiveHarness()
    app = create_app(h.settings, client=h.client, clock=lambda: h.now)
    web = TestClient(app)
    before = web.get("/api/health").json()
    assert before["configured"] is True
    assert before["mode"] == "live"
    assert before["fixtureMode"] is False
    assert before["quota"]["limits"] == {"perMinute": 30, "perDay": 1000, "perMonth": 10000}
    resp = web.get("/audit", params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"})
    assert resp.status_code == 200
    assert "조건부" in resp.text
    assert "예시 데이터(fixture)" not in resp.text
    after = web.get("/api/health").json()
    assert after["quota"]["remaining"]["day"] == 900
    assert after["cache"]["entries"] > 0
    assert LIVE_KEY not in resp.text
    assert "grk_" not in resp.text
    assert LIVE_KEY not in str(after)
