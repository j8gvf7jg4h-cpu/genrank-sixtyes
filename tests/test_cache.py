"""L1 주간 캐시 테스트."""

from __future__ import annotations

from datetime import timedelta

from sixeyes.genrank.cache import (
    WeekCache,
    make_key,
    next_sunday_midnight,
    ttl_for,
    weekly_ttl_seconds,
)
from tests.conftest import kst


def test_다음_일요일_자정과_주간_TTL():
    monday = kst(2026, 12, 21, 10, 0)
    nxt = next_sunday_midnight(monday)
    assert nxt.isoformat() == "2026-12-27T00:00:00+09:00"
    ttl = weekly_ttl_seconds(monday)
    expected = int((nxt - monday).total_seconds()) + 1800
    assert ttl == expected
    # 일요일에는 오늘 00:00이 아니라 다음 주 일요일이 기준이다
    sunday = kst(2026, 12, 20, 10, 0)
    assert next_sunday_midnight(sunday).isoformat() == "2026-12-27T00:00:00+09:00"
    # 최대 7일 제한
    assert weekly_ttl_seconds(kst(2026, 12, 19, 23, 0)) <= 604_800
    assert weekly_ttl_seconds(kst(2026, 12, 26, 23, 59)) >= 3_600


def test_종류별_TTL():
    now = kst(2026, 12, 21, 10, 0)
    assert ttl_for("runs", now) == 60
    assert ttl_for("search", now) == 6 * 3600
    assert ttl_for("categories", now) == 24 * 3600
    assert ttl_for("static", now) == 7 * 24 * 3600
    assert ttl_for("weekly", now) == weekly_ttl_seconds(now)


def test_캐시_키는_정렬된_쿼리와_주를_포함한다():
    key = make_key("rankings", "ko", "/categories/x/rankings", {"limit": 100, "language": "ko", "week": "2026-12-20"}, "2026-12-20")
    assert key.startswith("rankings:ko:/categories/x/rankings:")
    assert "language" not in key
    assert "2026-12-20" in key
    assert key.endswith(":2026-12-20")
    key2 = make_key("rankings", "ko", "/categories/x/rankings", {"week": "2026-12-20", "limit": 100}, "2026-12-20")
    assert key == key2


def test_적중_미스_카운터와_만료():
    now = kst(2026, 12, 21, 10, 0)
    cache = WeekCache(clock=lambda: now)
    cache.set("k", {"a": 1}, 60, etag='W/"1"', now=now)
    entry = cache.get_fresh("k", now)
    assert entry is not None and entry.payload == {"a": 1}
    assert cache.stats()["hits"] == 1
    assert cache.get_fresh("k", now + timedelta(seconds=61)) is None
    assert cache.stats()["misses"] == 1
    # 만료돼도 peek로는 남아 있다(304·stale-if-error용)
    assert cache.peek("k") is not None


def test_304_refresh는_만료를_연장한다():
    now = kst(2026, 12, 21, 10, 0)
    cache = WeekCache(clock=lambda: now)
    cache.set("k", {"a": 1}, 10, now=now)
    refreshed = cache.refresh("k", 600, now=now + timedelta(seconds=20))
    assert refreshed is not None
    assert cache.get_fresh("k", now + timedelta(seconds=100)) is not None


def test_최대_개수_초과시_오래된_것부터_삭제():
    now = kst(2026, 12, 21, 10, 0)
    cache = WeekCache(max_entries=3, clock=lambda: now)
    for i in range(5):
        cache.set(f"k{i}", i, 600, now=now)
    assert cache.stats()["entries"] == 3
    assert cache.peek("k0") is None
    assert cache.peek("k4") is not None


def test_clear는_카운터와_항목을_비운다():
    now = kst(2026, 12, 21, 10, 0)
    cache = WeekCache(clock=lambda: now)
    cache.set("k", 1, 600, now=now)
    cache.get_fresh("k", now)
    cache.clear()
    assert cache.stats() == {"hits": 0, "misses": 0, "entries": 0}
