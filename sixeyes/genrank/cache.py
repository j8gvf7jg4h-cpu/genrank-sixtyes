"""L1 주간 캐시 — 같은 (주, 경로, 파라미터) 조합은 두 번 부르지 않는다.

- 키에 주(`week`)를 넣어 새 에디션이 오면 자연히 새로 받는다.
- 주간 데이터 TTL은 다음 일요일 00:00 KST + 30분 (최소 1시간, 최대 7일).
- ETag를 저장해 만료 뒤 조건부 GET(If-None-Match → 304)에 재사용한다.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from ..config import KST, now_kst


@dataclass
class CacheEntry:
    key: str
    payload: Any
    expires_at: datetime
    etag: str | None = None
    stored_at: datetime | None = None


def next_sunday_midnight(now: datetime) -> datetime:
    """now(KST) 이후 다음 일요일 00:00 KST."""
    local = now.astimezone(KST)
    days_ahead = (6 - local.weekday()) % 7
    if days_ahead == 0:
        # 오늘이 일요일이면 다음 주 일요일이 아니라 오늘 00:00이 기준 다음 전환점이다.
        days_ahead = 7
    next_day = (local + timedelta(days=days_ahead)).date()
    return datetime(next_day.year, next_day.month, next_day.day, tzinfo=KST)


def weekly_ttl_seconds(now: datetime) -> int:
    """다음 일요일 00:00 KST + 30분까지. 최소 1시간, 최대 7일."""
    target = next_sunday_midnight(now) + timedelta(minutes=30)
    seconds = int((target - now.astimezone(KST)).total_seconds())
    return max(3_600, min(604_800, seconds))


def ttl_for(kind: str, now: datetime | None = None) -> int:
    """종류별 TTL(초). ARCHITECTURE_AND_API_SPEC §8.1 표."""
    now = now or now_kst()
    if kind == "runs":
        return 60
    if kind == "search":
        return 6 * 3600
    if kind == "categories":
        return 24 * 3600
    if kind == "static":
        return 7 * 24 * 3600
    return weekly_ttl_seconds(now)


def make_key(
    route: str,
    language: str,
    path_params: str,
    query: dict[str, Any] | None = None,
    week_or_window: str | None = None,
) -> str:
    """`{route}:{language}:{path params}:{sorted query}:{weekOrWindow}` 형식."""
    query = query or {}
    query_part = "&".join(f"{k}={query[k]}" for k in sorted(query) if k not in {"language"})
    parts = [route, language, path_params, query_part or "-"]
    if week_or_window:
        parts.append(week_or_window)
    return ":".join(parts)


class WeekCache:
    """프로세스 메모리 캐시(최대 200개, 오래된 것부터 삭제)."""

    def __init__(self, max_entries: int = 200, clock=now_kst) -> None:
        self._entries: dict[str, CacheEntry] = {}
        self._max_entries = max_entries
        self._clock = clock
        self.hits = 0
        self.misses = 0

    def _now(self, now: datetime | None) -> datetime:
        return (now or self._clock()).astimezone(KST)

    def get_fresh(self, key: str, now: datetime | None = None) -> CacheEntry | None:
        entry = self._entries.get(key)
        current = self._now(now)
        if entry is None or entry.expires_at <= current:
            self.misses += 1
            return None
        self.hits += 1
        return entry

    def peek(self, key: str) -> CacheEntry | None:
        """만료 여부와 상관없이 저장된 항목(304 재사용·stale-if-error용)."""
        return self._entries.get(key)

    def iter_fresh(self, now: datetime | None = None, prefix: str | None = None) -> list[CacheEntry]:
        """v8.3.1 핫픽스 — 만료되지 않은(신선한) 주간 캐시 항목만 API 0회로 들여다본다.

        `hits`/`misses` 카운터를 움직이지 않는 읽기 전용 peek다. prefix가 있으면 키가 그 경로로
        시작하는 항목만 돌려준다(예: `/categories/services-home-electrical/questions:`).
        """
        current = self._now(now)
        out: list[CacheEntry] = []
        for key, entry in self._entries.items():
            if prefix and not key.startswith(prefix):
                continue
            if entry.expires_at > current:
                out.append(entry)
        return out

    def set(
        self,
        key: str,
        payload: Any,
        ttl_seconds: int,
        etag: str | None = None,
        now: datetime | None = None,
    ) -> CacheEntry:
        current = self._now(now)
        entry = CacheEntry(
            key=key,
            payload=payload,
            expires_at=current + timedelta(seconds=ttl_seconds),
            etag=etag,
            stored_at=current,
        )
        if key in self._entries:
            del self._entries[key]
        self._entries[key] = entry
        while len(self._entries) > self._max_entries:
            oldest = next(iter(self._entries))
            del self._entries[oldest]
        return entry

    def refresh(self, key: str, ttl_seconds: int, now: datetime | None = None) -> CacheEntry | None:
        """304 응답 시 저장된 본문의 만료 시각만 연장한다."""
        entry = self._entries.get(key)
        if entry is None:
            return None
        current = self._now(now)
        entry.expires_at = current + timedelta(seconds=ttl_seconds)
        entry.stored_at = current
        return entry

    def delete(self, key: str) -> None:
        self._entries.pop(key, None)

    def stats(self) -> dict[str, int]:
        return {"hits": self.hits, "misses": self.misses, "entries": len(self._entries)}

    def clear(self) -> None:
        self._entries.clear()
        self.hits = 0
        self.misses = 0
