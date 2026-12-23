"""v8.3.1 핫픽스 — live `/q/{slug}` 전기공사 질문 페이지 복원(주간 캐시 peek, API 0회).

- v8.3(0feb157)은 `/q/{slug}`를 번들 fixture 질문 목록(`ELECTRICAL_QUESTION_SLUGS` 13개)으로만 허용해서,
  사이트맵이 안내하는 **최신 live 전기공사 질문 slug**(예: `home-electrical-transactional-leakage-repair`,
  2026-12-24 실측 8개 중 7개)가 `대조 준비 중` 안내 페이지로 떨어지는 회귀가 있었다.
- 핫픽스: live에서 fixture 목록에 없는 slug는 **이미 받아 둔(신선한 주간 캐시) 전기공사 질문 목록**만 읽어
  (GenRank.com API 호출 0회) 일치하면 질문 페이지로 렌더하고, 없으면 그대로 `대조 준비 중`을 돌려준다.
- 비전기 업종 slug는 캐시에 없으므로 여전히 API 0회 · `대조 준비 중`이다.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime

from fastapi.testclient import TestClient

from sixeyes.config import KST, Settings
from sixeyes.genrank.cache import WeekCache, make_key
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT

NOW = datetime(2026, 12, 24, 4, 0, tzinfo=KST)
TEST_KEY = "grk_test_v831_q_1234567890"
ELECTRICAL = "services-home-electrical"
LIVE_Q_SLUG = "home-electrical-transactional-leakage-repair"
Q_PATH = f"/categories/{ELECTRICAL}/questions"
Q_PARAMS = {"language": "ko", "limit": 200}


class CachedSpyClient(FixtureClient):
    """live 클라이언트 대역 — 주간 캐시(WeekCache)를 갖고 호출을 기록한다."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"
        self.calls: list[tuple] = []
        self.cache = WeekCache(clock=lambda: NOW)

    def questions(self, *args, **kwargs):  # noqa: D401 — 호출 기록용
        self.calls.append(("questions", args, kwargs))
        return super().questions(*args, **kwargs)


def _make(seed: bool = False):
    client = CachedSpyClient(clock=lambda: NOW)
    if seed:
        data = json.loads(
            (PROJECT_ROOT / "fixtures" / "questions_services-home-electrical.json").read_text(encoding="utf-8")
        )
        payload = copy.deepcopy(data)
        new_q = copy.deepcopy(payload["questions"][0])
        new_q.update({
            "id": "fx-q-live-99",
            "slug": LIVE_Q_SLUG,
            "text": "집 전기 누전·차단기 고장 급할 때 어디에 맡겨?",
            "intent": "transactional",
        })
        payload["questions"].append(new_q)
        key = make_key(route=Q_PATH, language="ko", path_params=Q_PATH, query=Q_PARAMS, week_or_window=None)
        client.cache.set(key, payload, 3600, now=NOW)
    app = create_app(Settings(api_key=TEST_KEY, mode="live"), client=client, clock=lambda: NOW)
    return client, TestClient(app)


def test_캐시된_전기공사_질문_slug는_live에서_API_0회로_질문_페이지를_렌더한다():
    client, web = _make(seed=True)
    r = web.get(f"/q/{LIVE_Q_SLUG}")
    assert r.status_code == 200
    assert "대조 준비 중" not in r.text
    assert "<title>" in r.text and 'name="description"' in r.text
    assert "집 전기 누전" in r.text
    assert client.calls == [], client.calls


def test_캐시에_없는_live_전기공사_slug는_대조_준비_중_API_0회다():
    client, web = _make(seed=False)
    r = web.get(f"/q/{LIVE_Q_SLUG}")
    assert r.status_code == 200 and "대조 준비 중" in r.text
    assert client.calls == [], client.calls


def test_비전기_업종_질문_slug는_캐시가_있어도_대조_준비_중_API_0회다():
    client, web = _make(seed=True)
    for slug in ("plumbing-question-1", "hvac-question-1"):
        r = web.get(f"/q/{slug}")
        assert r.status_code == 200 and "대조 준비 중" in r.text
    assert client.calls == [], client.calls


def test_health가_v8_3_1_핫픽스를_기록한다():
    client, web = _make(seed=False)
    health = web.get("/api/health").json()
    assert health["appVersion"] == "v8.3"
    hot = health["callslip"]["hotfixes"]
    assert "v8.3.1-q-live-slug-cache-peek" in hot
    for key in ("v8.3-non-electrical-api-block-0feb157", "v8.3-mobile-nowrap-keepall", "v8.2-market-gap-audit"):
        assert key in hot, key
