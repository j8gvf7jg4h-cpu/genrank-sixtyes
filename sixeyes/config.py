"""AI 블라인드 스팟 맵 전역 설정 — API v2.11.2 / v2.12.0 한도 상수, 기한, 환경변수.

화면·코드·테스트가 모두 이 파일의 상수 하나만 본다.
한도는 2026-12-21 발급 개발 트랙 기준이다.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

KST = ZoneInfo("Asia/Seoul")

LANGUAGE = "ko"
BASE_URL_DEFAULT = "https://www.genrank.com/api/v2"
# 공개 배포 주소 (canonical·og:image·sitemap용). 환경변수 GENRANK_PUBLIC_URL로 덮어쓸 수 있다.
PUBLIC_BASE_URL = os.environ.get("GENRANK_PUBLIC_URL", "https://genrank-sixtyes.onrender.com").rstrip("/")

# --- 기한·기준 에디션 (2026-12-21 실측) -------------------------------------
CONTEST_DEADLINE = datetime(2027, 1, 11, 23, 59, tzinfo=KST)  # 공모전 제출 마감
DEV_TRACK_UNTIL = date(2027, 1, 19)  # 개발 트랙 한도 종료일 (KST, 이날까지 상향 유지)
LATEST_COMPLETED_WEEK = "2026-12-20"  # 최신 완료 주
LATEST_EDITION = "2026-52"  # week_start 2026-12-20 = 에디션 2026-52
LATEST_METHODOLOGY = "7.2"
NEXT_METHODOLOGY = "7.3"
NEXT_METHODOLOGY_EFFECTIVE = "2026-12-27"
# v4: 다음 에디션 재확인 안내(다음 일요일 00:00 KST 에디션 전환, 00:30 KST 이후 확인 권장)
NEXT_EDITION = "2026-53"  # edition_number("2026-12-27") == "2026-53"
NEXT_EDITION_START = "2026-12-27"
NEXT_EDITION_CHECK_AT = "2026-12-27 00:30 KST"
# v6 피벗 표기(README·SUBMISSION 문서와 일치)
APP_VERSION = "v12.0"
CONTEST_ENTRY_NO = "0248"
# 2026-52 live 표면명 6종(정식) — fixture·live 응답의 model_id를 화면 표시명으로 통일한다.
SURFACE_DISPLAY_NAMES: dict[str, str] = {
    "chatgpt": "GPT-6 Luna",
    "naver_ai_briefing": "Naver AI Briefing",
    "claude": "Claude Haiku 5.5",
    "gemini": "Gemini 3.5 Flash-Lite",
    "google_ai_overview": "Google AI Overviews",
    "naver_ai_tab": "Naver AI Tab",
}
SURFACE_ORDER: tuple[str, ...] = (
    "chatgpt",
    "naver_ai_briefing",
    "claude",
    "gemini",
    "google_ai_overview",
    "naver_ai_tab",
)


def canonical_surface_name(model_id: str | None, fallback: str | None = None) -> str:
    """6개 점수 표면의 2026-52 정식 표면명. 모르는 id는 fallback을 그대로 쓴다."""
    if model_id and model_id in SURFACE_DISPLAY_NAMES:
        return SURFACE_DISPLAY_NAMES[model_id]
    return fallback or model_id or ""
# v5: 교차 통계·균열 신호 임계값 표기(계산은 sixeyes/insight/metrics.py)
INSIGHT_FRACTURE_SCORE_DROP_PCT = 10.0
INSIGHT_RISING_SCORE_GAIN_PCT = 10.0

# --- 한도 상수 (API v2.11.2 · v2.12.0) --------------------------------------
@dataclass(frozen=True)
class LimitSet:
    per_minute: int
    per_day: int
    per_month: int


SITE_KEY_LIMITS = LimitSet(per_minute=10, per_day=100, per_month=1_000)
DEV_TRACK_WEEKDAY_LIMITS = LimitSet(per_minute=30, per_day=1_000, per_month=10_000)
# 일요일 KST에는 분·일 한도만 기본으로 내려가고 월 10,000은 그대로 유지된다.
DEV_TRACK_SUNDAY_LIMITS = LimitSet(per_minute=10, per_day=100, per_month=10_000)

RESERVE_DAY_WEEKDAY = 20
RESERVE_DAY_SUNDAY = 25
RESERVE_MONTH = 300
SUNDAY_MAX_NEW_CALLS = 30
SUNDAY_RUNS_REFRESH_SECONDS = 300

KEY_PATTERN = re.compile(r"^grk_[A-Za-z0-9_]+$")


def now_kst() -> datetime:
    """현재 시각(KST). 테스트에서는 인자로 시각을 주입한다."""
    return datetime.now(tz=KST)


def as_kst(value: datetime) -> datetime:
    """aware/naive datetime을 KST aware로 맞춘다. naive는 KST로 해석한다."""
    if value.tzinfo is None:
        return value.replace(tzinfo=KST)
    return value.astimezone(KST)


def is_sunday_kst(value: datetime) -> bool:
    """KST 기준 일요일인지 돌려준다."""
    return as_kst(value).weekday() == 6


def dev_track_active(value: datetime) -> bool:
    """개발 트랙 한도 상향 기간(2027-01-19 KST 포함)인지."""
    return as_kst(value).date() <= DEV_TRACK_UNTIL


def limits_for(value: datetime, dev_track: bool = True) -> LimitSet:
    """그 시각(KST)에 적용되는 한도 묶음.

    - 개발 트랙 기간 평일: 30 / 1,000 / 10,000
    - 개발 트랙 기간 일요일: 10 / 100 / 10,000 (월 한도는 유지)
    - 개발 트랙 기간이 끝난 뒤: 사이트 기본 키 10 / 100 / 1,000
    """
    if not (dev_track and dev_track_active(value)):
        return SITE_KEY_LIMITS
    if is_sunday_kst(value):
        return DEV_TRACK_SUNDAY_LIMITS
    return DEV_TRACK_WEEKDAY_LIMITS


def edition_number(week_start: date | str) -> str:
    """week_start(일요일)를 GenRank 에디션 번호 `YYYY-NN`으로 바꾼다.

    GenRank 주는 일요일 시작이며, 한 해의 첫 주는 1월 1일이 속한 주다.
    2026-12-20 → 2026-52, 2026-12-27 → 2026-53.
    """
    if isinstance(week_start, str):
        week_start = date.fromisoformat(week_start)
    jan1 = date(week_start.year, 1, 1)
    days_since_sunday = (jan1.weekday() + 1) % 7  # 월=0 … 일=6 → 일요일까지의 일수
    first_sunday = jan1 - timedelta(days=days_since_sunday)
    week_index = (week_start - first_sunday).days // 7 + 1
    return f"{week_start.year}-{week_index:02d}"


@dataclass(frozen=True)
class Settings:
    """환경변수에서 읽은 실행 설정. API 키는 repr에 드러나지 않는다."""

    api_key: str | None = field(default=None, repr=False)
    mode: str = "auto"  # auto | live | fixture
    base_url: str = BASE_URL_DEFAULT
    dev_track: bool = True
    # 기동 시 대표 예시 3건을 메모리(예시 캐시)에 미리 계산해 둘지 여부. SIXEYES_PREWARM=0 이면 끈다.
    prewarm: bool = True

    @classmethod
    def from_env(cls) -> "Settings":
        raw_key = os.environ.get("GENRANK_API_KEY", "").strip()
        api_key = raw_key or None
        mode = os.environ.get("GENRANK_MODE", "auto").strip().lower() or "auto"
        base_url = os.environ.get("GENRANK_BASE_URL", BASE_URL_DEFAULT).rstrip("/")
        dev_track = os.environ.get("GENRANK_DEV_TRACK", "1").strip().lower() not in {"0", "false", "no"}
        prewarm = os.environ.get("SIXEYES_PREWARM", "1").strip().lower() not in {"0", "false", "no"}
        return cls(api_key=api_key, mode=mode, base_url=base_url, dev_track=dev_track, prewarm=prewarm)

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    @property
    def effective_mode(self) -> str:
        """실제 동작 모드: fixture | live."""
        if self.mode == "fixture":
            return "fixture"
        if self.mode == "live":
            return "live"
        return "live" if self.configured else "fixture"

    def key_format_ok(self) -> bool:
        """키가 있는데 형식이 `grk_…`가 아니면 False."""
        if self.api_key is None:
            return True
        return bool(KEY_PATTERN.match(self.api_key))


# 대표 6개 업종 + 참고 1개 (2026-12-21 실측 key)
REPRESENTATIVE_CATEGORIES: tuple[dict, ...] = (
    {"key": "services-home-electrical", "name_ko": "전기 공사업체", "brands": 188, "questions": 8},
    {"key": "services-home-plumbing", "name_ko": "배관 및 수도 설비업체", "brands": 190, "questions": 8},
    {"key": "services-home-roofing", "name_ko": "지붕 공사업체", "brands": 182, "questions": 8},
    {"key": "services-home-hvac", "name_ko": "냉난방 및 에어컨 설치업체", "brands": 208, "questions": 8, "is_new": True},
    {"key": "products-home-tools", "name_ko": "공구 및 DIY 장비", "brands": 438, "questions": 8},
    {"key": "software-industry", "name_ko": "산업별 전문 소프트웨어", "brands": 859, "questions": 23},
    {"key": "services-home-pest-control", "name_ko": "방역·소독업체", "brands": 132, "questions": 8, "reference": True},
)

POHANG_REGION_ID = "44972680-30c1-4b92-9561-a584159d8a69"
POHANG_REGION_SLUG = "pohang"
POHANG_REGION_NAME = "포항시"
