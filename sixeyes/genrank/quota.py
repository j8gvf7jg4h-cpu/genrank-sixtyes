"""한도 추적·가드 — 응답 헤더로 남은 한도를 기록하고, 바닥 닿기 전에 캐시·안내로 전환한다.

2026-12-21 기준(API v2.11.2 · v2.12.0):
- 개발 트랙: 분 30 · 일 1,000 · 월 10,000 (2027-01-19 KST까지)
- 일요일 KST: 분 10 · 일 100 · 월 10,000 (월 한도는 유지)
- 기본 키: 분 10 · 일 100 · 월 1,000
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone

from ..config import (
    KST,
    RESERVE_DAY_SUNDAY,
    RESERVE_DAY_WEEKDAY,
    RESERVE_MONTH,
    SUNDAY_MAX_NEW_CALLS,
    LimitSet,
    as_kst,
    is_sunday_kst,
    limits_for,
    now_kst,
)

# 내부 안전 상한 (설계: 동시 8개, 분당 상한은 공식 한도 30/분보다 낮게)
# v3: 평일 15 → 28. 예시 3건(감사 1건당 6~8회 × 3 ≈ 22~25회)을 1분 안에 연달아 열어도
# 공식 한도 30/분 안에서 2회 여유를 남기고 전부 처리되도록 상향했다. 일요일 8회는 유지.
INTERNAL_MINUTE_CAP_WEEKDAY = 28
INTERNAL_MINUTE_CAP_SUNDAY = 8
MAX_CONCURRENT = 8


@dataclass
class GuardDecision:
    allowed: bool
    reason: str | None = None

    @property
    def blocked(self) -> bool:
        return not self.allowed


@dataclass
class QuotaState:
    day_remaining: int | None = None
    month_remaining: int | None = None
    minute_remaining: int | None = None
    day_limit: int | None = None
    month_limit: int | None = None
    minute_limit: int | None = None
    updated_at: datetime | None = None
    day_exhausted: bool = False
    month_exhausted: bool = False
    retry_after_seconds: int | None = None


def kst_day_key(value: datetime) -> str:
    return as_kst(value).strftime("%Y-%m-%d")


def kst_minute_key(value: datetime) -> str:
    return as_kst(value).strftime("%Y-%m-%dT%H:%M")


def _header_int(headers: dict[str, str], name: str) -> int | None:
    for key, value in headers.items():
        if key.lower() == name.lower():
            try:
                return int(str(value).strip())
            except (TypeError, ValueError):
                return None
    return None


class QuotaTracker:
    """헤더 기반 한도 상태 + 자체 호출 카운터 + 가드."""

    def __init__(self, clock=now_kst) -> None:
        self._clock = clock
        self.state = QuotaState()
        self._day_key: str | None = None
        self._minute_key: str | None = None
        self.day_calls = 0  # 헤더와 무관한 자체 카운터(보수적 추정)
        self.minute_calls = 0
        self.sunday_new_calls = 0
        self.last_runs_check_at: datetime | None = None

    def _roll_windows(self, now: datetime) -> None:
        day_key = kst_day_key(now)
        minute_key = kst_minute_key(now)
        if self._day_key is None:
            self._day_key = day_key
        elif day_key != self._day_key:
            self._day_key = day_key
            self.day_calls = 0
            self.sunday_new_calls = 0
            # 새 KST 날짜가 되면 일 한도 소진 플래그를 푼다.
            self.state.day_exhausted = False
        if self._minute_key is None:
            self._minute_key = minute_key
        elif minute_key != self._minute_key:
            self._minute_key = minute_key
            self.minute_calls = 0

    def update_from_headers(self, headers: dict[str, str], now: datetime | None = None) -> QuotaState:
        now = now or self._clock()
        self._roll_windows(now)
        state = self.state
        rl_limit = _header_int(headers, "X-RateLimit-Limit")
        rl_remaining = _header_int(headers, "X-RateLimit-Remaining")
        q_limit = _header_int(headers, "X-Quota-Limit")
        q_remaining = _header_int(headers, "X-Quota-Remaining")
        qm_limit = _header_int(headers, "X-Quota-Month-Limit")
        qm_remaining = _header_int(headers, "X-Quota-Month-Remaining")
        retry_after = _header_int(headers, "Retry-After")

        if rl_limit is not None:
            state.minute_limit = rl_limit
        if rl_remaining is not None:
            state.minute_remaining = rl_remaining
        if q_limit is not None:
            state.day_limit = q_limit
        if q_remaining is not None:
            state.day_remaining = q_remaining
        if qm_limit is not None:
            state.month_limit = qm_limit
        if qm_remaining is not None:
            state.month_remaining = qm_remaining
        if retry_after is not None:
            state.retry_after_seconds = retry_after
        state.updated_at = as_kst(now)
        return state

    def record_call(self, now: datetime | None = None, *, cache_hit: bool = False) -> None:
        now = now or self._clock()
        self._roll_windows(now)
        if cache_hit:
            return
        self.day_calls += 1
        self.minute_calls += 1
        if is_sunday_kst(now):
            self.sunday_new_calls += 1

    def record_cache_hit(self, now: datetime | None = None) -> None:
        self.record_call(now, cache_hit=True)

    def mark_rate_limited(self, retry_after_seconds: int | None = None) -> None:
        if retry_after_seconds is not None:
            self.state.retry_after_seconds = retry_after_seconds

    def mark_quota_exceeded(self, *, scope: str = "day", retry_after_seconds: int | None = None) -> None:
        if scope == "month":
            self.state.month_exhausted = True
        else:
            self.state.day_exhausted = True
        if retry_after_seconds is not None:
            self.state.retry_after_seconds = retry_after_seconds

    def should_check_runs(self, now: datetime | None = None) -> bool:
        """일요일에는 /runs 확인을 5분에 1회로 제한한다."""
        now = now or self._clock()
        self._roll_windows(now)
        if not is_sunday_kst(now):
            return True
        if self.last_runs_check_at is None:
            return True
        elapsed = (as_kst(now) - self.last_runs_check_at).total_seconds()
        return elapsed >= 300

    def note_runs_checked(self, now: datetime | None = None) -> None:
        self.last_runs_check_at = as_kst(now or self._clock())

    def can_call(
        self,
        now: datetime | None = None,
        dev_track: bool = True,
        *,
        cache_hit: bool = False,
        runs_check: bool = False,
    ) -> GuardDecision:
        """새 호출을 해도 되는지. 캐시 적중은 항상 허용."""
        if cache_hit:
            return GuardDecision(True)
        now = now or self._clock()
        self._roll_windows(now)
        limits: LimitSet = limits_for(now, dev_track=dev_track)
        sunday = is_sunday_kst(now)
        state = self.state

        if state.day_exhausted and self._day_key == kst_day_key(now):
            return GuardDecision(False, "QUOTA_EXCEEDED_DAY")
        if state.month_exhausted:
            return GuardDecision(False, "QUOTA_EXCEEDED_MONTH")
        if sunday and self.sunday_new_calls >= SUNDAY_MAX_NEW_CALLS:
            return GuardDecision(False, "SUNDAY_NEW_CALL_CAP")
        if runs_check and not self.should_check_runs(now):
            return GuardDecision(False, "RUNS_REFRESH_THROTTLED")

        reserve_day = RESERVE_DAY_SUNDAY if sunday else RESERVE_DAY_WEEKDAY
        if state.day_remaining is not None and state.day_remaining <= reserve_day:
            return GuardDecision(False, "DAY_RESERVE")
        if state.month_remaining is not None and state.month_remaining <= RESERVE_MONTH:
            return GuardDecision(False, "MONTH_RESERVE")

        # 헤더가 없을 때를 대비한 보수적 상한
        minute_cap = INTERNAL_MINUTE_CAP_SUNDAY if sunday else INTERNAL_MINUTE_CAP_WEEKDAY
        minute_cap = min(minute_cap, limits.per_minute)
        if self.minute_calls >= minute_cap:
            return GuardDecision(False, "MINUTE_CAP")
        if self.day_calls >= limits.per_day - (reserve_day if state.day_remaining is None else 0):
            return GuardDecision(False, "DAY_CAP")
        return GuardDecision(True)

    def snapshot(self, now: datetime | None = None, dev_track: bool = True) -> dict:
        now = now or self._clock()
        self._roll_windows(now)
        limits = limits_for(now, dev_track=dev_track)
        state = self.state
        return {
            "sundayMode": is_sunday_kst(now),
            "devTrackActive": dev_track,
            "kstDate": kst_day_key(now),
            "limits": {
                "perMinute": limits.per_minute,
                "perDay": limits.per_day,
                "perMonth": limits.per_month,
            },
            "remaining": {
                "minute": state.minute_remaining,
                "day": state.day_remaining,
                "month": state.month_remaining,
            },
            "localCounters": {
                "dayCalls": self.day_calls,
                "minuteCalls": self.minute_calls,
                "sundayNewCalls": self.sunday_new_calls,
            },
            "exhausted": {"day": state.day_exhausted, "month": state.month_exhausted},
            "updatedAt": state.updated_at.isoformat() if state.updated_at else None,
        }


def retry_after_to_ms(retry_after_seconds: int | None) -> int:
    if not retry_after_seconds or retry_after_seconds <= 0:
        return 0
    return int(retry_after_seconds * 1000)


def utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()
