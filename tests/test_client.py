"""GenRank 클라이언트 테스트 — 헤더·오류·재시도·301·304·stale·한도 가드 (httpx.MockTransport)."""

from __future__ import annotations

import logging
import random
from datetime import timedelta
from urllib.parse import parse_qs

import httpx
import pytest

from sixeyes.config import KST, Settings
from sixeyes.genrank.cache import WeekCache, make_key
from sixeyes.genrank.client import GenRankClient
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.quota import QuotaTracker
from tests.conftest import kst

FAKE_KEY = "grk_test_client_key_1234567890"
BASE = "https://example.test/api/v2"


class Harness:
    def __init__(self, handler, now=None):
        self.now = now or kst(2026, 12, 21, 10, 0)
        self.requests: list[httpx.Request] = []
        self.sleeps: list[float] = []

        def wrapped(request: httpx.Request) -> httpx.Response:
            self.requests.append(request)
            return handler(request, self)

        self.http = httpx.Client(base_url=BASE, transport=httpx.MockTransport(wrapped), follow_redirects=False)
        self.settings = Settings(api_key=FAKE_KEY, mode="live", base_url=BASE)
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


def json_response(request: httpx.Request, status: int, payload, headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status, json=payload, headers=headers or {}, request=request)


def test_요청에_Bearer_헤더와_language를_보낸다():
    def handler(request, h):
        return json_response(request, 200, {"runs": []})

    h = Harness(handler)
    resp = h.client.runs()
    assert resp.status == 200
    req = h.requests[0]
    assert req.headers["authorization"] == f"Bearer {FAKE_KEY}"
    assert req.url.params["language"] == "ko"
    assert str(req.url).startswith(BASE + "/runs")


def test_로그에_API_키가_남지_않는다(caplog):
    def handler(request, h):
        return json_response(request, 200, {"runs": []})

    h = Harness(handler)
    with caplog.at_level(logging.INFO, logger="sixeyes.genrank"):
        h.client.runs()
    assert "genrank request" in caplog.text
    assert FAKE_KEY not in caplog.text
    assert "Bearer" not in caplog.text


def test_같은_호출은_캐시되어_두_번_부르지_않는다():
    def handler(request, h):
        return json_response(request, 200, {"runs": [], "n": len(h.requests)})

    h = Harness(handler)
    first = h.client.runs()
    second = h.client.runs()
    assert first.from_cache is False
    assert second.from_cache is True
    assert len(h.requests) == 1
    assert h.cache.stats() == {"hits": 1, "misses": 1, "entries": 1}


def test_만료_뒤_304를_받으면_저장본을_재사용한다():
    def handler(request, h):
        if request.headers.get("if-none-match") == 'W/"abc"':
            return httpx.Response(304, request=request)
        return json_response(request, 200, {"runs": [{"week_start": "2026-12-20"}]}, {"ETag": 'W/"abc"'})

    h = Harness(handler)
    first = h.client.runs()
    assert first.data == {"runs": [{"week_start": "2026-12-20"}]}
    h.now = h.now + timedelta(minutes=5)  # runs TTL 60초 초과
    second = h.client.runs()
    assert second.status == 304
    assert second.from_cache is True
    assert second.data == first.data
    assert len(h.requests) == 2
    assert h.requests[1].headers["if-none-match"] == 'W/"abc"'


def test_301_엔티티_병합은_새_id로_1회_재요청한다():
    def handler(request, h):
        if "/entities/old-id/" in request.url.path:
            return json_response(request, 301, {"redirected_to": {"id": "new-id", "slug": "new-entity"}})
        if "/entities/new-id/" in request.url.path:
            return json_response(request, 200, {"entity": {"id": "new-id", "name": "새 업체"}})
        return json_response(request, 404, {"error": "no", "code": "NOT_FOUND"})

    h = Harness(handler)
    resp = h.client.entity_overview("old-id")
    assert resp.data["entity"]["id"] == "new-id"
    assert resp.redirected_from == "/entities/old-id/overview"
    assert [r.url.path for r in h.requests] == [
        "/api/v2/entities/old-id/overview",
        "/api/v2/entities/new-id/overview",
    ]


@pytest.mark.parametrize(
    "status,code",
    [
        (400, "UNKNOWN_REGION"),
        (401, "UNAUTHORIZED"),
        (403, "FORBIDDEN"),
        (404, "NOT_FOUND"),
        (404, "WEEK_NOT_MEASURED"),
        (410, "GONE"),
    ],
)
def test_4xx_오류는_코드와_상태를_그대로_올린다(status, code):
    def handler(request, h):
        return json_response(request, status, {"error": "msg", "code": code})

    h = Harness(handler)
    with pytest.raises(GenRankError) as exc_info:
        h.client.rankings("services-home-electrical")
    assert exc_info.value.code == code
    assert exc_info.value.status == status
    assert FAKE_KEY not in str(exc_info.value)
    assert len(h.requests) == 1


def test_429_RATE_LIMITED는_RetryAfter가_2초_이하면_1회_재시도한다():
    def handler(request, h):
        if len(h.requests) == 1:
            return json_response(request, 429, {"error": "slow", "code": "RATE_LIMITED"}, {"Retry-After": "1"})
        return json_response(request, 200, {"ok": True})

    h = Harness(handler)
    resp = h.client.runs()
    assert resp.status == 200
    assert len(h.requests) == 2
    assert len(h.sleeps) == 1
    assert 1.0 <= h.sleeps[0] <= 1.3


def test_429_RATE_LIMITED_RetryAfter가_길면_재시도하지_않는다():
    def handler(request, h):
        return json_response(request, 429, {"error": "slow", "code": "RATE_LIMITED"}, {"Retry-After": "30"})

    h = Harness(handler)
    with pytest.raises(GenRankError) as exc_info:
        h.client.runs()
    assert exc_info.value.code == "RATE_LIMITED"
    assert exc_info.value.retry_after_ms == 30000
    assert len(h.requests) == 1
    assert h.sleeps == []


def test_429_QUOTA_EXCEEDED는_재시도하지_않고_한도소진을_기록한다():
    def handler(request, h):
        return json_response(
            request,
            429,
            {
                "error": "daily quota",
                "code": "QUOTA_EXCEEDED",
                "retry_after_seconds": 3600,
                "limits": {"per_minute": 30, "per_day": 1000, "per_month": 10000},
                "remaining": {"day": 0, "month": 9000},
            },
            {"Retry-After": "3600"},
        )

    h = Harness(handler)
    with pytest.raises(GenRankError) as exc_info:
        h.client.runs()
    assert exc_info.value.code == "QUOTA_EXCEEDED"
    assert h.quota.state.day_exhausted is True
    assert len(h.requests) == 1
    # 이후 새 호출은 HTTP조차 나가지 않고 막힌다
    with pytest.raises(GenRankError) as exc_info2:
        h.client.rankings("services-home-electrical")
    assert exc_info2.value.code == "QUOTA_EXCEEDED_DAY"
    assert len(h.requests) == 1


def test_503은_백오프_1회_후_성공하면_이어간다():
    def handler(request, h):
        if len(h.requests) == 1:
            return json_response(request, 503, {"error": "down", "code": "UNAVAILABLE"}, {"Retry-After": "1"})
        return json_response(request, 200, {"ok": True})

    h = Harness(handler)
    resp = h.client.runs()
    assert resp.data == {"ok": True}
    assert len(h.requests) == 2
    assert len(h.sleeps) == 1


def test_503이_두_번이면_UNAVAILABLE로_끝난다():
    def handler(request, h):
        return json_response(request, 503, {"error": "down", "code": "UNAVAILABLE"}, {"Retry-After": "1"})

    h = Harness(handler)
    with pytest.raises(GenRankError) as exc_info:
        h.client.runs()
    assert exc_info.value.code == "UNAVAILABLE"
    assert exc_info.value.status == 503
    assert len(h.requests) == 2


def test_타임아웃은_1회_재시도하고_두_번이면_TIMEOUT이다():
    state = {"n": 0}

    def handler(request, h):
        state["n"] += 1
        if state["n"] == 1:
            raise httpx.ReadTimeout("timeout", request=request)
        return json_response(request, 200, {"ok": True})

    h = Harness(handler)
    assert h.client.runs().data == {"ok": True}
    assert len(h.requests) == 2

    def always_timeout(request, h):
        raise httpx.ReadTimeout("timeout", request=request)

    h2 = Harness(always_timeout)
    with pytest.raises(GenRankError) as exc_info:
        h2.client.runs()
    assert exc_info.value.code == "TIMEOUT"
    assert len(h2.requests) == 2


def test_네트워크_오류_두_번이면_NETWORK다():
    def handler(request, h):
        raise httpx.ConnectError("refused", request=request)

    h = Harness(handler)
    with pytest.raises(GenRankError) as exc_info:
        h.client.runs()
    assert exc_info.value.code == "NETWORK"


def test_지연_대체_응답_X_GenRank_Stale을_기록한다():
    def handler(request, h):
        return json_response(request, 200, {"ok": True}, {"X-GenRank-Stale": "2026-12-20T01:00:00Z"})

    h = Harness(handler)
    resp = h.client.runs()
    assert resp.stale_at == "2026-12-20T01:00:00Z"


def test_키가_없거나_형식이_틀리면_HTTP_전에_거절한다():
    def handler(request, h):
        return json_response(request, 200, {})

    h = Harness(handler)
    h.client.settings = Settings(api_key=None, mode="live")
    with pytest.raises(GenRankError) as exc_info:
        h.client.runs()
    assert exc_info.value.code == "MISSING_KEY"
    assert h.requests == []

    h.client.settings = Settings(api_key="bad-format", mode="live")
    with pytest.raises(GenRankError) as exc_info2:
        h.client.runs()
    assert exc_info2.value.code == "UNAUTHORIZED"
    assert h.requests == []


def test_실패시_만료된_캐시가_있으면_stale로_대신_쓴다():
    def handler(request, h):
        return json_response(request, 503, {"error": "down", "code": "UNAVAILABLE"}, {"Retry-After": "1"})

    h = Harness(handler)
    key = make_key(
        route="/runs",
        language="ko",
        path_params="/runs",
        query={"language": "ko", "scope": "national", "weeks": 4},
        week_or_window=None,
    )
    h.cache.set(key, {"runs": ["stale"]}, ttl_seconds=-1, now=h.now)
    resp = h.client.runs()
    assert resp.from_cache is True
    assert resp.data == {"runs": ["stale"]}
    assert resp.stale_at is not None


def test_응답_헤더로_한도를_갱신한다():
    def handler(request, h):
        return json_response(
            request,
            200,
            {"ok": True},
            {
                "X-RateLimit-Limit": "30",
                "X-RateLimit-Remaining": "29",
                "X-Quota-Limit": "1000",
                "X-Quota-Remaining": "998",
                "X-Quota-Month-Limit": "10000",
                "X-Quota-Month-Remaining": "9997",
            },
        )

    h = Harness(handler)
    h.client.runs()
    assert h.quota.state.minute_remaining == 29
    assert h.quota.state.day_remaining == 998
    assert h.quota.state.month_remaining == 9997


def test_경로_파라미터_주입은_HTTP_전에_거절된다():
    def handler(request, h):
        return json_response(request, 200, {})

    h = Harness(handler)
    with pytest.raises(ValueError):
        h.client.rankings("../evil")
    with pytest.raises(ValueError):
        h.client.entity_overview("a b/c")
    with pytest.raises(ValueError):
        h.client.question_results("../../x")
    assert h.requests == []


def test_각_래퍼가_문서의_경로와_쿼리를_만든다():
    def handler(request, h):
        return json_response(request, 200, {})

    h = Harness(handler)
    h.client.rankings("services-home-electrical", limit=100)
    h.client.history("services-home-electrical", weeks=8, top=10, entity="fx-ent-wool")
    h.client.matrix("services-home-electrical", limit=15, pin="fx-ent-wool")
    h.client.questions("services-home-electrical", region_id="44972680-30c1-4b92-9561-a584159d8a69")
    h.client.question_results("home-electrical-best-commercial-electrical-2", week="2026-12-20")
    h.client.entity_search("한라전기")
    h.client.entity_overview("fx-ent-wool", region_id="44972680-30c1-4b92-9561-a584159d8a69")
    h.client.citations("services-home-electrical")
    h.client.regions()
    h.client.models()
    h.client.methodology()
    paths = [r.url.path.replace("/api/v2", "") for r in h.requests]
    assert paths == [
        "/categories/services-home-electrical/rankings",
        "/categories/services-home-electrical/history",
        "/categories/services-home-electrical/matrix",
        "/categories/services-home-electrical/questions",
        "/questions/home-electrical-best-commercial-electrical-2/results",
        "/entities/search",
        "/entities/fx-ent-wool/overview",
        "/categories/services-home-electrical/citations",
        "/regions",
        "/models",
        "/methodology",
    ]
    qs = [parse_qs(r.url.query.decode()) for r in h.requests]
    assert qs[0]["limit"] == ["100"]
    assert qs[1]["entity"] == ["fx-ent-wool"] and qs[1]["weeks"] == ["8"] and qs[1]["top"] == ["10"]
    assert qs[2]["pin"] == ["fx-ent-wool"]
    assert qs[3]["region_id"] == ["44972680-30c1-4b92-9561-a584159d8a69"]
    assert qs[4]["week"] == ["2026-12-20"]
    assert qs[5]["q"] == ["한라전기"]
    assert qs[6]["region_id"] == ["44972680-30c1-4b92-9561-a584159d8a69"]
