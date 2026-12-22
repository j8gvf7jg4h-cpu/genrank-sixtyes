"""한도 상수·일요일 KST 분기·개발 트랙 기한·QuotaTracker 가드 테스트."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from sixeyes.config import (
    CONTEST_DEADLINE,
    DEV_TRACK_SUNDAY_LIMITS,
    DEV_TRACK_UNTIL,
    DEV_TRACK_WEEKDAY_LIMITS,
    SITE_KEY_LIMITS,
    Settings,
    dev_track_active,
    edition_number,
    is_sunday_kst,
    limits_for,
)
from sixeyes.genrank.quota import QuotaTracker
from tests.conftest import kst


def test_개발트랙_평일_한도는_분30_일1000_월10000():
    limits = limits_for(kst(2026, 12, 21, 10, 0))
    assert limits.per_minute == 30
    assert limits.per_day == 1_000
    assert limits.per_month == 10_000
    assert limits == DEV_TRACK_WEEKDAY_LIMITS


def test_개발트랙_일요일_한도는_분10_일100_월10000_유지():
    sunday = kst(2026, 12, 20, 10, 0)
    assert is_sunday_kst(sunday)
    limits = limits_for(sunday)
    assert limits.per_minute == 10
    assert limits.per_day == 100
    assert limits.per_month == 10_000
    assert limits == DEV_TRACK_SUNDAY_LIMITS


def test_일요일_판정은_UTC가_아니라_KST_기준이다():
    # UTC 2026-12-19 15:00 = KST 2026-12-20 00:00 (일요일)
    utc_sunday_start = datetime(2026, 12, 19, 15, 0, tzinfo=timezone.utc)
    assert is_sunday_kst(utc_sunday_start)
    assert limits_for(utc_sunday_start).per_day == 100
    # UTC 2026-12-20 15:00 = KST 2026-12-21 00:00 (월요일)
    utc_monday_start = datetime(2026, 12, 20, 15, 0, tzinfo=timezone.utc)
    assert not is_sunday_kst(utc_monday_start)
    assert limits_for(utc_monday_start).per_day == 1_000


def test_개발트랙_기한은_2027_01_19_KST까지다():
    assert DEV_TRACK_UNTIL.isoformat() == "2027-01-19"
    assert dev_track_active(kst(2027, 1, 19, 23, 59))
    assert not dev_track_active(kst(2027, 1, 20, 0, 0))
    assert CONTEST_DEADLINE.date().isoformat() == "2027-01-11"
    assert (CONTEST_DEADLINE.hour, CONTEST_DEADLINE.minute) == (23, 59)


def test_개발트랙_기한이_지나면_기본키_한도로_돌아간다():
    after = kst(2027, 1, 20, 10, 0)
    limits = limits_for(after)
    assert limits == SITE_KEY_LIMITS
    assert (limits.per_minute, limits.per_day, limits.per_month) == (10, 100, 1_000)
    # 기한 지난 뒤 일요일도 기본키 한도
    sunday_after = kst(2027, 1, 24, 10, 0)
    assert limits_for(sunday_after) == SITE_KEY_LIMITS


def test_에디션_번호_계산():
    assert edition_number("2026-12-20") == "2026-52"
    assert edition_number("2026-12-27") == "2026-53"
    assert edition_number("2026-11-29") == "2026-49"
    assert edition_number("2027-01-03") == "2027-02"
    assert edition_number("2026-12-13") == "2026-51"


def test_설정은_키없으면_fixture_모드이고_repr에_키가_없다():
    settings = Settings(api_key=None, mode="auto")
    assert settings.effective_mode == "fixture"
    assert settings.configured is False
    secret = "grk_test_secret_value_1234567890"
    live = Settings(api_key=secret, mode="auto")
    assert live.effective_mode == "live"
    assert live.configured is True
    assert secret not in repr(live)
    assert live.key_format_ok()
    assert not Settings(api_key="not-a-key").key_format_ok()


def test_환경변수에서_설정을_읽는다(monkeypatch):
    monkeypatch.setenv("GENRANK_API_KEY", "grk_test_env_1234567890")
    monkeypatch.setenv("GENRANK_MODE", "live")
    monkeypatch.setenv("GENRANK_BASE_URL", "https://example.test/api/v2/")
    settings = Settings.from_env()
    assert settings.configured
    assert settings.mode == "live"
    assert settings.base_url == "https://example.test/api/v2"
    assert "grk_test_env" not in repr(settings)


def test_헤더로_남은_한도를_기록한다():
    tracker = QuotaTracker(clock=lambda: kst(2026, 12, 21, 10, 0))
    headers = {
        "X-RateLimit-Limit": "30",
        "X-RateLimit-Remaining": "26",
        "X-Quota-Limit": "1000",
        "X-Quota-Remaining": "950",
        "X-Quota-Month-Limit": "10000",
        "X-Quota-Month-Remaining": "9800",
    }
    state = tracker.update_from_headers(headers, kst(2026, 12, 21, 10, 0))
    assert (state.minute_limit, state.minute_remaining) == (30, 26)
    assert (state.day_limit, state.day_remaining) == (1000, 950)
    assert (state.month_limit, state.month_remaining) == (10000, 9800)
    snap = tracker.snapshot(kst(2026, 12, 21, 10, 0))
    assert snap["limits"] == {"perMinute": 30, "perDay": 1000, "perMonth": 10000}
    assert snap["remaining"] == {"minute": 26, "day": 950, "month": 9800}
    assert snap["sundayMode"] is False


def test_평일_일한도_잔여가_20이하면_새_호출을_막는다():
    tracker = QuotaTracker(clock=lambda: kst(2026, 12, 21, 10, 0))
    tracker.update_from_headers({"X-Quota-Remaining": "20", "X-Quota-Limit": "1000"}, kst(2026, 12, 21, 10, 0))
    decision = tracker.can_call(kst(2026, 12, 21, 10, 0))
    assert decision.blocked
    assert decision.reason == "DAY_RESERVE"
    # 캐시 적중은 항상 허용
    assert tracker.can_call(kst(2026, 12, 21, 10, 0), cache_hit=True).allowed


def test_일요일_일한도_잔여_기준은_25다():
    sunday = kst(2026, 12, 20, 10, 0)
    tracker = QuotaTracker(clock=lambda: sunday)
    tracker.update_from_headers({"X-Quota-Remaining": "24", "X-Quota-Limit": "100"}, sunday)
    assert tracker.can_call(sunday).reason == "DAY_RESERVE"
    tracker2 = QuotaTracker(clock=lambda: sunday)
    tracker2.update_from_headers({"X-Quota-Remaining": "26", "X-Quota-Limit": "100"}, sunday)
    assert tracker2.can_call(sunday).allowed


def test_월한도_잔여가_300이하면_새_호출을_막는다():
    now = kst(2026, 12, 21, 10, 0)
    tracker = QuotaTracker(clock=lambda: now)
    tracker.update_from_headers({"X-Quota-Month-Remaining": "300"}, now)
    decision = tracker.can_call(now)
    assert decision.blocked
    assert decision.reason == "MONTH_RESERVE"


def test_일요일에는_새_호출을_30회까지만_받는다():
    sunday = kst(2026, 12, 20, 10, 0)
    tracker = QuotaTracker(clock=lambda: sunday)
    tracker.update_from_headers({"X-Quota-Remaining": "90", "X-RateLimit-Remaining": "9"}, sunday)
    for _ in range(30):
        tracker.record_call(sunday)
    decision = tracker.can_call(sunday)
    assert decision.blocked
    assert decision.reason == "SUNDAY_NEW_CALL_CAP"


def test_평일_분당_내부상한은_28_일요일은_8이다():
    from sixeyes.genrank.quota import INTERNAL_MINUTE_CAP_SUNDAY, INTERNAL_MINUTE_CAP_WEEKDAY

    assert INTERNAL_MINUTE_CAP_WEEKDAY == 28
    assert INTERNAL_MINUTE_CAP_SUNDAY == 8
    monday = kst(2026, 12, 21, 10, 0)
    tracker = QuotaTracker(clock=lambda: monday)
    for _ in range(27):
        tracker.record_call(monday)
    assert tracker.can_call(monday).allowed
    tracker.record_call(monday)
    assert tracker.can_call(monday).reason == "MINUTE_CAP"

    sunday = kst(2026, 12, 20, 10, 0)
    st = QuotaTracker(clock=lambda: sunday)
    for _ in range(8):
        st.record_call(sunday)
    assert st.can_call(sunday).reason == "MINUTE_CAP"


def test_분_창은_다음_분에_초기화된다():
    minute1 = kst(2026, 12, 21, 10, 1)
    tracker = QuotaTracker(clock=lambda: minute1)
    for _ in range(28):
        tracker.record_call(kst(2026, 12, 21, 10, 1))
    assert tracker.can_call(kst(2026, 12, 21, 10, 2)).allowed


def test_일_창은_날짜가_바뀌면_소진_플래그가_풀린다():
    day1 = kst(2026, 12, 21, 23, 0)
    day2 = kst(2026, 12, 22, 0, 1)
    tracker = QuotaTracker(clock=lambda: day1)
    tracker.mark_quota_exceeded(scope="day")
    assert tracker.can_call(day1).reason == "QUOTA_EXCEEDED_DAY"
    decision = tracker.can_call(day2)
    assert decision.allowed
    assert tracker.sunday_new_calls == 0


def test_월_소진은_월이_바뀔_때까지_유지된다():
    day1 = kst(2026, 12, 31, 23, 0)
    day2 = kst(2027, 1, 1, 0, 1)
    tracker = QuotaTracker(clock=lambda: day1)
    tracker.mark_quota_exceeded(scope="month")
    assert tracker.can_call(day1).reason == "QUOTA_EXCEEDED_MONTH"
    assert tracker.can_call(day2).reason == "QUOTA_EXCEEDED_MONTH"


def test_일요일_runs_확인은_5분에_1회로_제한된다():
    sunday = kst(2026, 12, 20, 10, 0)
    tracker = QuotaTracker(clock=lambda: sunday)
    assert tracker.should_check_runs(sunday)
    tracker.note_runs_checked(sunday)
    assert not tracker.should_check_runs(kst(2026, 12, 20, 10, 4))
    assert tracker.should_check_runs(kst(2026, 12, 20, 10, 5))
    assert tracker.can_call(sunday, runs_check=True).reason == "RUNS_REFRESH_THROTTLED"
    # 월요일은 제한 없음
    monday = kst(2026, 12, 21, 10, 0)
    tracker.note_runs_checked(monday)
    assert tracker.should_check_runs(kst(2026, 12, 21, 10, 1))


def test_일요일_스냅샷은_월10000을_유지한_분10_일100을_보여준다():
    sunday = kst(2026, 12, 20, 10, 0)
    tracker = QuotaTracker(clock=lambda: sunday)
    snap = tracker.snapshot(sunday)
    assert snap["sundayMode"] is True
    assert snap["limits"] == {"perMinute": 10, "perDay": 100, "perMonth": 10000}
