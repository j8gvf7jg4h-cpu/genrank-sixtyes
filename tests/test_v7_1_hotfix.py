"""v7.1 핫픽스 회귀 테스트 — live 기동 직후 일시 429가 세션 내내 굳지 않게.

- live `/regions` 실패 시 `fx-…` 가짜 region_id 목록을 주 단위로 캐시하지 않는다(다음 요청 재시도).
- live DEMO FALLBACK 은 60초만 재사용하고 다시 live 를 시도한다.
- live 선택기는 `/regions` 가 추가 광역시를 발행해도 4대 광역시만 노출한다.
"""

from __future__ import annotations

from datetime import timedelta

from fastapi.testclient import TestClient

from sixeyes.config import Settings
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.web import app as app_module
from sixeyes.web.app import create_app
from tests.conftest import kst

NOW = kst(2026, 12, 23, 10, 0)
KEY = "grk_test_v7_1_hotfix_1234567890"


class LiveFixtureClient(FixtureClient):
    """live 모드 시뮬레이션 — 같은 fixture 응답을 live 소스로 돌려준다."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"
        self.fail = False
        self.regions_calls = 0

    def regions(self):
        self.regions_calls += 1
        if self.fail:
            raise GenRankError("RATE_LIMITED", status=429)
        return super().regions()

    def questions(self, *args, **kwargs):
        if self.fail:
            raise GenRankError("RATE_LIMITED", status=429)
        return super().questions(*args, **kwargs)

    def question_results(self, *args, **kwargs):
        if self.fail:
            raise GenRankError("RATE_LIMITED", status=429)
        return super().question_results(*args, **kwargs)


def test_live_regions_실패는_캐시되지_않고_다음_호출에서_재시도한다():
    client = LiveFixtureClient(clock=lambda: NOW)
    client.fail = True
    app = create_app(Settings(api_key=KEY, mode="live"), client=client, clock=lambda: NOW)

    first = app_module._slip_regions(app)
    assert [r["slug"] for r in first] == ["busan", "daegu", "daejeon", "gwangju"]
    assert all(str(r["region_id"]).startswith("fx-") for r in first)
    # 실패 시 받은 가짜 id 목록은 주 단위 캐시에 남기지 않는다 → 다음 요청에서 다시 /regions 호출
    assert app.state.slip_regions is None
    assert client.regions_calls == 1

    client.fail = False
    second = app_module._slip_regions(app)
    assert client.regions_calls == 2
    assert [r["slug"] for r in second] == ["busan", "daegu", "daejeon", "gwangju"]


def test_live_DEMO_FALLBACK은_60초_뒤_다시_live로_회복한다():
    now = [NOW]
    client = LiveFixtureClient(clock=lambda: now[0])
    client.fail = True
    app = create_app(Settings(api_key=KEY, mode="live"), client=client, clock=lambda: now[0])
    web = TestClient(app)

    html1 = web.get("/").text
    assert "DEMO FALLBACK" in html1

    client.fail = False
    now[0] = NOW + timedelta(seconds=61)
    html2 = web.get("/").text
    assert "DEMO FALLBACK" not in html2
    assert "LIVE · GenRank.com API v2" in html2
    assert 'id="callslip-receipt"' in html2


def test_live_선택기에는_4대_광역시만_노출한다():
    client = LiveFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=KEY, mode="live"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    html = web.get("/").text
    assert html.count('data-pick="region"') == 4
    for banned in ("인천", "울산", "세종", "서울", "포항"):
        assert banned not in html
