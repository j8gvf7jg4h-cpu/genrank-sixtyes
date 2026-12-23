"""v8.1 핫픽스 회귀 테스트 — live `/regions` 일시 실패(429)가 주간 캐시에 굳어 '미발행'에 갇히던 문제.

v8 registry(`a68390f`)에서 `_slip_regions`가 `fx-region-…` 가짜 region_id 목록을 그 주 동안
캐시해, 기동 직후 한 번의 `/regions` 실패(분당 한도)로 그 주 내내 모든 영수증이
UNKNOWN_REGION → 미발행으로 굳었다. v8.1은 (1) `fx-` 지역 목록을 캐시하지 않고 다음 요청에서
재시도하고, (2) 그동안의 상태를 '미발행'이 아니라 일시 DEMO FALLBACK(60초 TTL)으로 표시한다.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from sixeyes.config import KST, Settings
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.web.app import create_app

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=KST)

# 실제 live `/regions`가 돌려주는 4대 광역시 region_id (2026-12-23 실측 형태의 UUID)
REAL_IDS = {
    "busan": "168563b7-d8a6-4eb8-940a-2784b655a9bf",
    "daegu": "e5209511-c45a-4d3e-93e6-f592e4c900e1",
    "daejeon": "bdb9edaa-46d8-4577-9343-13507f5206fd",
    "gwangju": "45c2bb9c-f3a7-4b13-b719-632badae4325",
}


class LiveFixtureClient(FixtureClient):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"


class FlakyRegionsClient(LiveFixtureClient):
    """live: 첫 `/regions` 호출은 429(분당 한도), 이후에는 실측 UUID region_id를 돌려준다."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fail_regions = True
        self.region_calls = 0

    def regions(self):
        self.region_calls += 1
        if self.fail_regions:
            raise GenRankError("RATE_LIMITED", status=429, retry_after_ms=60000)
        resp = super().regions()
        for region in resp.data["regions"]:
            if region.get("slug") in REAL_IDS:
                region["id"] = REAL_IDS[region["slug"]]
        return resp

    def _region_slug(self, region_id: str):
        for slug, rid in REAL_IDS.items():
            if region_id == rid:
                return slug
        return super()._region_slug(region_id)


def _app(client, now, **kw):
    return create_app(
        Settings(api_key="grk_test_v81_hotfix_1234567890", mode="live"),
        client=client,
        clock=lambda: now[0],
        **kw,
    )


def test_v8_1_live_regions_실패_시_fx_지역을_주간_캐시하지_않고_다음_요청에서_복구한다():
    now = [NOW]
    client = FlakyRegionsClient(clock=lambda: now[0])
    app = _app(client, now)
    web = TestClient(app)

    html = web.get("/").text
    # /regions 429 → fx- 가짜 region_id. '미발행'이 아니라 일시 DEMO FALLBACK으로 표시한다.
    assert "DEMO FALLBACK" in html
    assert 'data-demo="1"' in html
    assert 'data-state="unpublished"' not in html
    # 그리고 이 가짜 지역 목록을 주간 캐시에 굳히지 않는다(다음 요청에서 재시도).
    assert app.state.slip_regions is None
    assert client.region_calls == 1

    # 같은 분 안에 다음 요청이 와도 /regions를 다시 조회한다(캐시 금지).
    html_same_minute = web.get("/").text
    assert client.region_calls == 2
    assert app.state.slip_regions is None
    assert 'data-demo="1"' in html_same_minute

    # 분당 한도가 풀려 /regions가 실측 UUID를 주면 -> 실측 live 영수증으로 전환 + 이번에는 주간 캐시.
    client.fail_regions = False
    now[0] += timedelta(seconds=61)
    html2 = web.get("/").text
    assert 'data-demo="0"' in html2
    assert "LIVE · GenRank.com API v2" in html2
    assert "DEMO FALLBACK" not in html2
    assert app.state.slip_regions is not None
    cached_regions = app.state.slip_regions[1]
    assert all(not str(r.get("region_id") or "").startswith("fx-") for r in cached_regions)
    assert all("region_id_fallback" not in r for r in cached_regions)
    calls_after_recovery = client.region_calls
    web.get("/")
    assert client.region_calls == calls_after_recovery  # 회복 뒤에는 주간 캐시 사용


def test_v8_1_live_regions_성공_응답에_남은_fx_id도_캐시하지_않는다():
    """v7.1 원칙 유지: live `/regions`가 성공(응답 있음)했더라도 fx- id가 섞여 있으면 캐시하지 않는다."""

    class FixtureIdRegionsClient(LiveFixtureClient):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.region_calls = 0

        def regions(self):
            self.region_calls += 1
            return super().regions()  # fixture 지역 id = fx-region-… (live 응답에 fx- 가 섞인 상황)

    now = [NOW]
    client = FixtureIdRegionsClient(clock=lambda: now[0])
    app = _app(client, now)
    web = TestClient(app)
    web.get("/")
    assert app.state.slip_regions is None
    web.get("/")
    assert client.region_calls == 2


def test_v8_1_health_hotfix_목록에_v8_1이_있다():
    now = [NOW]
    client = FlakyRegionsClient(clock=lambda: now[0])
    client.fail_regions = False
    app = _app(client, now)
    web = TestClient(app)
    health = web.get("/api/health").json()
    assert "v8.1-live-regions-fx-not-cached" in health["callslip"]["hotfixes"]
    # v7.1/v7.2 핫픽스 보존
    for name in (
        "v7.1-fx-not-cached",
        "v7.1-fallback-ttl-60s",
        "v7.1-four-metros-fixed",
        "v7.2-entities-uuid-restore",
        "v7.2-unpublished-gwangju-plumbing",
    ):
        assert name in health["callslip"]["hotfixes"]
