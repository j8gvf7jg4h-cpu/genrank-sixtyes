"""CallSlip (전화 전 10초 확인증) — v7 피벗의 데이터 계층.

부산·대구·대전·광주 4대 광역시에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기
10초 전인 건물·시설 관리자와 1인 자영업자를 위해, GenRank.com 한국어 지수의 지역
질문 결과(6개 AI 표면 `cells_4w`)에서 **한 업체를 6곳 중 몇 곳이 언급했는지**를
계산해 영수증(CallSlip) 한 장으로 만든다.

- 모든 수치·업체명·표면명은 GenRank.com API v2 응답(또는 명시적 DEMO FALLBACK
  스냅샷)에서 실행 시점에 계산한다. 렌더러·문서에 박아 둔 실적 수치는 없다.
- 지도·순위표·4타일 KPI 격자를 만들지 않는다. 산출물은 영수증 데이터 모델뿐이다.
- 전화번호는 API 응답에 있을 때만 `tel:` 링크로 쓰고, 없으면 절대 지어내지 않는다.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any

from ..config import (
    KST,
    LATEST_COMPLETED_WEEK,
    LATEST_EDITION,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    SURFACE_DISPLAY_NAMES,
    SURFACE_ORDER,
    canonical_surface_name,
    edition_number,
)
from ..genrank.types import QuestionResultsResponse, RegionsResponse
from .blindspot import RegionBrand, RegionSpot, build_region_spot

# v8: 외부 공개 기준(기상청·공정위·소비자원·법령)과 「여기서만 알 수 있는 사실 3가지」 발견 엔진
from app import discovery as discovery_engine
from app import domain_data
# v8 registry: data.go.kr 전기공사업 등록 명부 대조 엔진(「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」)
from app import registry as registry_engine

# --- 4대 광역시 (v7 기본 선택기 — 정확히 이 4곳만 노출) ----------------------
SLIP_REGIONS: tuple[dict[str, str], ...] = (
    {"slug": "busan", "name_ko": "부산", "full_name": "부산광역시", "code": "BSN", "region_id": "fx-region-busan"},
    {"slug": "daegu", "name_ko": "대구", "full_name": "대구광역시", "code": "DGU", "region_id": "fx-region-daegu"},
    {"slug": "daejeon", "name_ko": "대전", "full_name": "대전광역시", "code": "DJN", "region_id": "fx-region-daejeon"},
    {"slug": "gwangju", "name_ko": "광주", "full_name": "광주광역시", "code": "GWJ", "region_id": "fx-region-gwangju"},
)
# live `/regions`가 다른 광역시를 발행하면 선택기에 동적으로 추가할 수 있는 코드표
EXTRA_METRO_REGIONS: dict[str, dict[str, str]] = {
    "seoul": {"slug": "seoul", "name_ko": "서울", "full_name": "서울특별시", "code": "SEO"},
    "incheon": {"slug": "incheon", "name_ko": "인천", "full_name": "인천광역시", "code": "ICN"},
    "ulsan": {"slug": "ulsan", "name_ko": "울산", "full_name": "울산광역시", "code": "ULS"},
    "sejong": {"slug": "sejong", "name_ko": "세종", "full_name": "세종특별자치시", "code": "SJN"},
}

# --- 고장·시공 4항목 → GenRank 업종 key --------------------------------------
SLIP_JOBS: tuple[dict[str, str], ...] = (
    {
        "key": "electrical",
        "label": "전기공사/수리",
        "short": "전기",
        "category": "services-home-electrical",
        "category_name": "전기 공사업체",
        "cost_item": "출장비·기본 점검료와 차단기·배선 자재비",
        "scope_item": "차단기 점검과 배선 시공 범위",
        "demand": "전기 고장·수리",
    },
    {
        "key": "hvac",
        "label": "에어컨·냉난방",
        "short": "냉난방",
        "category": "services-home-hvac",
        "category_name": "냉난방 및 에어컨 설치업체",
        "cost_item": "출장비·기본 점검료와 냉매 충전·실외기 자재비",
        "scope_item": "실내기·실외기 설치와 냉매·배수 작업 범위",
        "demand": "에어컨·냉난방 고장",
    },
    {
        "key": "plumbing",
        "label": "보일러·배관",
        "short": "배관",
        "category": "services-home-plumbing",
        "category_name": "배관 및 수도 설비업체",
        "cost_item": "출장비·누수 탐지비와 보일러·배관 자재비",
        "scope_item": "누수 위치 탐지와 보일러 교체·배관 보수 범위",
        "demand": "보일러·배관 고장",
    },
    {
        "key": "facility",
        "label": "설비/기타",
        "short": "설비",
        "category": "services-home-roofing",
        "category_name": "지붕·방수 설비업체",
        "cost_item": "출장비·기본 점검료와 철거·방수 자재비",
        "scope_item": "지붕·방수·옥상 설비의 보수 범위와 양중 장비",
        "demand": "설비·방수 고장",
    },
)
SURFACE_TOTAL = 6
DEFAULT_REGION_SLUG = "busan"
DEFAULT_JOB_KEY = "electrical"

# 가짜 전화번호 패턴(테스트·검수용): 010-1234-5678, 051-123-4567 류
PHONE_PATTERN = re.compile(r"\b0\d{1,2}-\d{3,4}-\d{4}\b")


def region_by_slug(slug: str | None) -> dict[str, str] | None:
    for r in SLIP_REGIONS:
        if r["slug"] == (slug or "").lower():
            return dict(r)
    for slug_key, r in EXTRA_METRO_REGIONS.items():
        if slug_key == (slug or "").lower():
            return dict(r)
    return None


def job_by_key(key: str | None) -> dict[str, str] | None:
    for j in SLIP_JOBS:
        if j["key"] == (key or "").lower():
            return dict(j)
    return None


def job_by_category(category: str | None) -> dict[str, str] | None:
    for j in SLIP_JOBS:
        if j["category"] == (category or "").lower():
            return dict(j)
    return None


def base_regions() -> list[dict[str, str]]:
    return [dict(r) for r in SLIP_REGIONS]


# --- v8.3 핫픽스(0feb157) — 비전기 업종 live API 헛호출 차단 ---------------------
def client_is_live(client: Any) -> bool:
    """이 클라이언트가 실제 GenRank.com live API로 나가는지 — fixture 클라이언트는 False."""
    return getattr(client, "source", "live") == "live"


def job_live_api_allowed(job: dict[str, str] | None) -> bool:
    """v8.3: live GenRank.com API 조회는 전기공사업(electrical)만 허용한다.

    비전기 업종(hvac·plumbing·facility=roofing)은 live API를 절대 호출하지 않고
    즉시 `대조 준비 중`(status="pending")만 반환한다 — 일일 1,000회 한도 보호.
    오프라인 fixture 모드(source="fixture")는 이 차단을 적용하지 않는다.
    """
    return bool(job) and registry_engine.is_supported_job(job.get("key"))

# --- 합의 도장 규칙 -----------------------------------------------------------
def josa(word: str, kind: str = "을") -> str:
    """받침에 맞는 조사(을/를, 은/는, 이/가)를 돌려준다."""
    pairs = {"을": ("을", "를"), "은": ("은", "는"), "이": ("이", "가")}
    pair = pairs.get(kind, ("을", "를"))
    w = (word or "").strip()
    if not w:
        return pair[1]
    ch = w[-1]
    if "가" <= ch <= "힣":
        return pair[0] if (ord(ch) - 0xAC00) % 28 != 0 else pair[1]
    if ch.isdigit():
        return pair[0] if ch in "013678" else pair[1]
    return pair[1]


def consensus_stamp(consensus: int, total: int = SURFACE_TOTAL) -> dict[str, str]:
    """AI 표면 몇 곳이 그 업체를 언급했는지 → 도장 배지.

    - 1~2/6: 붉은 도장 `[합의 부족 · 꼭 물어볼 것]`
    - 3~4/6: `[확인 권장 · 합의 엇갈림]`
    - 5~6/6: `[다수 일치]`
    - 0/6:   `[AI 언급 없음 · 확인 필수]`
    """
    c = max(0, min(int(consensus), total))
    if c >= 5:
        return {
            "code": "high",
            "label": "다수 일치",
            "bracket": "[다수 일치]",
            "short": "다수 일치",
            "tone": "ink",
            "suffix": "다수 일치 · 당일 대응·추가비 확인",
        }
    if c >= 3:
        return {
            "code": "split",
            "label": "확인 권장 · 합의 엇갈림",
            "bracket": "[확인 권장 · 합의 엇갈림]",
            "short": "확인 권장",
            "tone": "warn",
            "suffix": "전화 확인 권장",
        }
    if c >= 1:
        return {
            "code": "low",
            "label": "합의 부족 · 꼭 물어볼 것",
            "bracket": "[합의 부족 · 꼭 물어볼 것]",
            "short": "합의 부족",
            "tone": "danger",
            "suffix": "합의 부족 · 꼭 물어볼 것",
        }
    return {
        "code": "none",
        "label": "AI 언급 없음 · 확인 필수",
        "bracket": "[AI 언급 없음 · 확인 필수]",
        "short": "언급 없음",
        "tone": "danger",
        "suffix": "AI 언급 없음 · 다른 후보 확인",
    }


def meter_blocks(consensus: int, total: int = SURFACE_TOTAL) -> str:
    """`■ ■ ■ □ □ □` — 숫자 KPI 타일 대신 쓰는 영수증 체크 줄."""
    c = max(0, min(int(consensus), total))
    return " ".join(["■"] * c + ["□"] * (total - c))


def meter_line(consensus: int, total: int = SURFACE_TOTAL) -> str:
    c = max(0, min(int(consensus), total))
    stamp = consensus_stamp(c, total)
    return f"[{meter_blocks(c, total)}] {c}/{total} 언급 — {stamp['suffix']}"


# --- 업체 선택 ----------------------------------------------------------------
def pick_default_brand(brands: list[RegionBrand]) -> RegionBrand | None:
    """기본 영수증 업체 — v8 registry: AI 언급 상위 1위(rank 1) 업체.

    「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」의 주인공은 AI가 가장 많이 언급한
    1위 업체 — 그 업체가 정말 이 지역 전기공사업 등록업체인지 명부와 대조한다.
    """
    if not brands:
        return None
    return brands[0]


_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _public_token(brand: Any) -> str:
    """화면·링크용 공개 토큰 — UUID 형태의 entity_id는 노출하지 않는다(v7.2 핫픽스)."""
    slug = (getattr(brand, "slug", None) or "").strip()
    if slug and not _UUID_RE.match(slug):
        return slug
    bid = (getattr(brand, "id", None) or "").strip()
    if bid and not _UUID_RE.match(bid):
        return bid
    return ""


def _find_brand(brands: list[RegionBrand], biz_key: str | None) -> RegionBrand | None:
    if not brands:
        return None
    if biz_key:
        key = str(biz_key).strip().lower()
        for b in brands:
            if key in {(b.slug or "").lower(), (b.id or "").lower(), (b.name or "").lower()}:
                return b
        if key.isdigit():
            idx = int(key)
            if 1 <= idx <= len(brands):
                return brands[idx - 1]
    return pick_default_brand(brands)


# --- 질문 3개 자동 맞춤 --------------------------------------------------------
def build_call_questions(
    *,
    region: dict[str, str],
    job: dict[str, str],
    brand_name: str,
    consensus: int,
    omitted_names: list[str],
    month: int | None = None,
) -> list[dict[str, str]]:
    """전화해서 반드시 물어볼 3가지 — 선택 업체·고장 항목·AI 합의 상태에 맞춰 생성.

    v8: 질문마다 공공 분쟁 기준(`basis`·`basis_short`)·발주 전 행동(`action`)·출처(`sources`)·
    확인 도장(`stamp`)을 붙여, 각 질문 카드가 "왜 이 질문을 해야 하는지" 근거를 함께 보여 준다.
    """
    total = SURFACE_TOTAL
    points = domain_data.dispute_points(job["key"])
    climate = domain_data.climate_risk(region.get("slug", "busan"), job["key"], month)
    missing = max(0, total - consensus)
    omitted_text = ", ".join(omitted_names[:3]) if omitted_names else ""
    q1 = (
        f"{job['cost_item']}가 견적에 포함인지, 부르기 전에 총액 상한과 추가비 항목을 문자로 받을 수 있는지"
    )
    q2 = (
        f"{region['name_ko']} 현장 당일 대응과 야간·긴급 출동이 가능한지 "
        f"(가능 시간대와 도착까지 걸리는 시간)"
    )
    if omitted_names:
        q3 = (
            f"AI 응답에 나온 영업시간·시공 범위({job['scope_item']})가 현재도 맞는지 — "
            f"AI 6곳 중 {missing}곳({omitted_text})의 답변에 이 업체가 언급되지 않은 이유가 영업 종료·지역 제한은 아닌지, "
            f"세금계산서 발급과 하자보증 기간까지 확인"
        )
    else:
        q3 = (
            f"AI 6곳 모두 {brand_name}{josa(brand_name, '이')} — 지금도 {job['scope_item']}가 가능한지, "
            f"AI 답변에 나온 영업시간·시공 범위가 현재도 맞는지, 세금계산서·하자보증 기간은 어떻게 주는지"
        )
    why1 = "추가비·상한은 AI 답변에 없는 정보입니다." if consensus < 5 else "다수 일치여도 가격은 전화로 확정합니다."
    why2 = f"같은 {region['name_ko']} 질문이어도 AI 답변마다 대응 시간대가 다릅니다."
    if omitted_names:
        why3 = f"AI 6곳 중 {consensus}곳만 언급 — {omitted_text} 누락."
    else:
        why3 = f"AI 6곳 중 {consensus}곳이 언급한 다수 일치 — 그래도 보증·발급은 확인."
    return [
        {
            "no": 1,
            "text": q1,
            "why": why1,
            "basis": points[0]["basis"],
            "basis_short": points[0]["basisShort"],
            "action": points[0]["action"],
            "sources": points[0]["sources"],
            "stamp": "확인됨",
        },
        {
            "no": 2,
            "text": q2,
            "why": why2,
            "basis": climate["sourceLine"],
            "basis_short": "기상청 기후평년값(1991~2020)",
            "action": climate["actions"][0],
            "sources": domain_data.source_refs(["kma_normals_2020", "kma_normals_press"]),
            "stamp": "확인됨",
        },
        {
            "no": 3,
            "text": q3,
            "why": why3,
            "basis": points[2]["basis"],
            "basis_short": points[2]["basisShort"],
            "action": points[2]["action"],
            "sources": points[2]["sources"] + points[1]["sources"][:1],
            "stamp": "확인됨",
        },
    ]


def _surface_rows(brand: RegionBrand, spot: RegionSpot) -> list[dict[str, Any]]:
    """6개 AI 표면별 언급 여부/횟수·4주 시행 수."""
    rows: list[dict[str, Any]] = []
    per = {mid: (m, t) for mid, m, t in brand.per_surface}
    for s in spot.surfaces:
        m, t = per.get(s.model_id, (0, 0))
        rows.append(
            {
                "model_id": s.model_id,
                "name": canonical_surface_name(s.model_id, s.name) if s.model_id in SURFACE_DISPLAY_NAMES else s.name,
                "mentioned": m > 0,
                "mentions": m,
                "trials": t,
                "bars": "■" * m + "□" * max(0, t - m) if t else "□□□□",
                "primary_pick": (s.picks[0] if s.picks else None),
            }
        )
    # 표면 순서 고정(정식 6표면 순서)
    order = {mid: i for i, mid in enumerate(SURFACE_ORDER)}
    rows.sort(key=lambda r: order.get(r["model_id"], 99))
    return rows


# --- 영수증 번호·다음 분기 점검 -------------------------------------------------
def _edition_tag(edition: str | None) -> str:
    ed = edition or LATEST_EDITION
    parts = ed.split("-")
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{parts[0]}W{parts[1]}"
    return ed.replace("-", "W")


def slip_number(region: dict[str, str], edition: str | None, rank: int) -> str:
    """`SLIP-2026W52-BSN-005`."""
    code = region.get("code") or (region.get("slug") or "XXX")[:3].upper()
    return f"SLIP-{_edition_tag(edition)}-{code}-{max(1, int(rank)):03d}"


def next_quarter_check(today: date | None = None) -> dict[str, str]:
    """다음 분기 첫 월요일 09:00 KST — 같은 지역·항목을 다시 확인할 날."""
    d = today or datetime.now(tz=KST).date()
    q = (d.month - 1) // 3 + 1
    if q == 4:
        year, month = d.year + 1, 1
    else:
        year, month = d.year, q * 3 + 1
    first = date(year, month, 1)
    monday = first + timedelta(days=(7 - first.weekday()) % 7)
    weekday = "월화수목금토일"[monday.weekday()]
    start_utc = datetime(monday.year, monday.month, monday.day, 9, 0, tzinfo=KST).astimezone(timezone.utc)
    end_utc = datetime(monday.year, monday.month, monday.day, 9, 30, tzinfo=KST).astimezone(timezone.utc)
    return {
        "date": monday.isoformat(),
        "weekday": weekday,
        "time": "09:00",
        "timezone": "KST",
        "label": f"{monday.isoformat()} ({weekday}) 09:00 KST",
        "quarter": f"{year} Q{(month - 1) // 3 + 1}",
        "dtstart_utc": start_utc.strftime("%Y%m%dT%H%M%SZ"),
        "dtend_utc": end_utc.strftime("%Y%m%dT%H%M%SZ"),
    }


# --- CallSlip 데이터 모델 ------------------------------------------------------
@dataclass
class CallSlip:
    region: dict[str, str]
    job: dict[str, str]
    slip_no: str
    edition: str
    week_start: str
    methodology: str
    question_slug: str
    question_text: str
    brand_id: str
    brand_slug: str
    brand_name: str
    brand_rank: int
    brands_count: int
    consensus: int
    total_surfaces: int
    meter_blocks: str
    meter_line: str
    stamp: dict[str, str]
    surfaces: list[dict[str, Any]]
    omitted_names: list[str]
    alternatives: list[dict[str, Any]]
    questions: list[dict[str, str]]
    links: dict[str, str]
    copy_text: str
    next_check: dict[str, str]
    demo: bool = False
    demo_reason: str = ""
    phone: str | None = None
    mentions: int = 0
    trials: int = 0
    # v8 registry — AI 추천 × 전기공사업 등록 명부 대조 결과(도장 3종 + 준비 중)
    registry: dict[str, Any] = field(default_factory=dict)
    registry_summary: dict[str, Any] = field(default_factory=dict)
    # v8.2 — 「AI 착시 vs 실제 등록 시장」 4대 광역시 교차 감사(실측 계산)
    market_gap: dict[str, Any] = field(default_factory=dict)
    # v8 — 외부 데이터 결합 발견 엔진·재방문 이유·미발행 상태
    discoveries: dict[str, Any] = field(default_factory=dict)
    contrast: dict[str, Any] | None = None
    status: str = "ok"  # ok | fallback | unpublished | pending
    unpublished: bool = False
    unpublished_reason: str = ""
    # v8.3(0feb157) — 비전기 업종 live 요청: API 호출 0회 · `대조 준비 중` 상태
    pending: bool = False
    pending_reason: str = ""
    reuse: dict[str, str] = field(default_factory=dict)

    @property
    def available(self) -> bool:
        return bool(self.brand_name)


def _links(region: dict[str, str], job: dict[str, str], brand_slug: str, question_slug: str, brand_name: str) -> dict[str, str]:
    from urllib.parse import quote

    query = f"{region['name_ko']} {brand_name} {job['label']}"
    q = quote(query)
    return {
        "naver_map": f"https://map.naver.com/p/search/{q}",
        "kakao_map": f"https://map.kakao.com/?q={q}",
        "genrank_question": f"https://www.genrank.com/ko-kr/q/{question_slug}",
        "genrank_category": f"https://www.genrank.com/ko-kr/c/{job['category']}",
        "genrank_category_region": f"https://www.genrank.com/ko-kr/c/{job['category']}/r/{region['slug']}",
        "genrank_entity": f"https://www.genrank.com/ko-kr/e/{brand_slug}" if brand_slug else "",
        "slip_path": f"/slip/{region['slug']}/{job['key']}?biz={brand_slug or brand_slug}",
        "ics_path": f"/api/slips/{region['slug']}/{job['key']}.ics?biz={brand_slug}",
        "json_path": f"/api/slips/{region['slug']}/{job['key']}.json?biz={brand_slug}",
    }


def _month_of(today: date | None) -> int:
    d = today or datetime.now(tz=KST).date()
    return int(d.month)


def build_call_slip(
    spot: RegionSpot | None,
    *,
    region: dict[str, str],
    job: dict[str, str],
    biz_key: str | None = None,
    demo: bool = False,
    demo_reason: str = "",
    fetched_at: str | None = None,
    phone: str | None = None,
    today: date | None = None,
    month: int | None = None,
    contrast: dict[str, Any] | None = None,
    unpublished: bool = False,
    unpublished_reason: str = "",
    status: str = "ok",
    bizname: str | None = None,
    market_gap: dict[str, Any] | None = None,
) -> CallSlip:
    """지역 스팟(6표면 `cells_4w` 계산값) → 영수증 1장(+ v8 발견 엔진 3가지 사실)."""
    edition = (spot.edition if spot is not None and spot.edition else LATEST_EDITION)
    next_check = next_quarter_check(today)
    clean_phone = _clean_phone(phone)
    month_value = month if month is not None else _month_of(today)
    reuse = discovery_engine.reuse_reason(next_check["date"])
    if spot is None or not spot.brands:
        stamp = consensus_stamp(0)
        questions = build_call_questions(
            region=region, job=job, brand_name="업체", consensus=0, omitted_names=[], month=month_value
        )
        links = _links(region, job, "", "", "업체")
        discoveries = discovery_engine.build_discoveries(
            None,
            region=region,
            job=job,
            selected_brand=None,
            question_slug="",
            question_text="",
            month=month_value,
            contrast=contrast,
        )
        # v8.3(0feb157): 비전기 업종 `대조 준비 중` — 등록 명부 대조도 pending만(등록 수 미추정 · API 0회).
        if not job_live_api_allowed(job):
            registry_hit = registry_engine.lookup("", region["slug"], job["key"])
            registry_summary = registry_engine.region_summary(None, region["slug"], job["key"])
        else:
            registry_hit, registry_summary = {}, {}
        return CallSlip(
            region=region,
            job=job,
            slip_no=slip_number(region, edition, 1),
            edition=edition,
            week_start=spot.week_start if spot is not None and spot.week_start else LATEST_COMPLETED_WEEK,
            methodology=spot.methodology if spot is not None and spot.methodology else LATEST_METHODOLOGY,
            question_slug=spot.question_slug if spot is not None and spot.question_slug else "",
            question_text=spot.question_text if spot is not None and spot.question_text else "",
            brand_id="",
            brand_slug="",
            brand_name="",
            brand_rank=0,
            brands_count=0,
            consensus=0,
            total_surfaces=SURFACE_TOTAL,
            meter_blocks=meter_blocks(0),
            meter_line=meter_line(0),
            stamp=stamp,
            surfaces=[],
            omitted_names=[],
            alternatives=[],
            questions=questions,
            links=links,
            copy_text="",
            next_check=next_check,
            demo=demo,
            demo_reason=demo_reason,
            phone=clean_phone,
            registry=registry_hit,
            registry_summary=registry_summary,
            market_gap=market_gap or {},
            discoveries=discoveries,
            contrast=contrast,
            status=("unpublished" if unpublished else status),
            unpublished=unpublished,
            unpublished_reason=unpublished_reason,
            pending=(status == "pending"),
            pending_reason=(registry_engine.PENDING_REASON if status == "pending" else ""),
            reuse=reuse,
        )

    brand = _find_brand(spot.brands, biz_key) or spot.brands[0]
    consensus = int(brand.consensus)
    stamp = consensus_stamp(consensus)
    surfaces = _surface_rows(brand, spot)
    omitted_names = [s["name"] for s in surfaces if not s["mentioned"]]
    questions = build_call_questions(
        region=region,
        job=job,
        brand_name=brand.name,
        consensus=consensus,
        omitted_names=omitted_names,
        month=month_value,
    )
    public_token = _public_token(brand) or f"cand-{brand.rank}"
    links = _links(region, job, public_token if not public_token.startswith("cand-") else "", spot.question_slug or "", brand.name)
    discoveries = discovery_engine.build_discoveries(
        spot,
        region=region,
        job=job,
        selected_brand=brand,
        question_slug=spot.question_slug or "",
        question_text=spot.question_text or "",
        month=month_value,
        contrast=contrast,
    )

    alternatives: list[dict[str, Any]] = []
    for b in spot.brands[:6]:
        c = int(b.consensus)
        st = consensus_stamp(c)
        token = _public_token(b) or f"cand-{b.rank}"
        reg_hit = registry_engine.lookup(b.name, region["slug"], job["key"])
        reg_entry = reg_hit.get("entry") or {}
        alternatives.append(
            {
                "rank": b.rank,
                "name": b.name,
                "slug": token,
                "id": token,
                "consensus": c,
                "meter_blocks": meter_blocks(c),
                "meter_short": f"{meter_blocks(c)} {c}/{SURFACE_TOTAL}",
                "stamp_code": st["code"],
                "stamp_short": st["short"],
                "stamp_label": st["label"],
                "selected": b.id == brand.id,
                "href": f"/?region={region['slug']}&job={job['key']}&biz={token}",
                "slip_href": f"/slip/{region['slug']}/{job['key']}?biz={token}",
                "genrank_entity": f"https://www.genrank.com/ko-kr/e/{token}" if not token.startswith("cand-") else "",
                "registry_code": reg_hit["stampCode"],
                "registry_label": reg_hit["stampLabel"],
                "registry_tone": reg_hit["stampTone"],
                "reg_no": reg_entry.get("regNo"),
                "reg_address": reg_entry.get("address"),
                "reg_as_of": reg_entry.get("asOf"),
                "match_kind": reg_hit.get("matchKind"),
                "phone_confirmed": reg_hit["phoneConfirmed"],
            }
        )

    # v8 registry — 선택 업체(또는 직접 입력한 업체명)의 등록 명부 대조 + 지역 요약
    registry_query = (bizname or "").strip() or brand.name
    registry_hit = registry_engine.lookup(registry_query, region["slug"], job["key"])
    registry_summary = registry_engine.region_summary(spot, region["slug"], job["key"])

    slip = CallSlip(
        region=region,
        job=job,
        slip_no=slip_number(region, edition, brand.rank),
        edition=edition,
        week_start=spot.week_start or LATEST_COMPLETED_WEEK,
        methodology=spot.methodology or LATEST_METHODOLOGY,
        question_slug=spot.question_slug or "",
        question_text=spot.question_text or "",
        brand_id=public_token,
        brand_slug=public_token,
        brand_name=brand.name,
        brand_rank=brand.rank,
        brands_count=len(spot.brands),
        consensus=consensus,
        total_surfaces=SURFACE_TOTAL,
        meter_blocks=meter_blocks(consensus),
        meter_line=meter_line(consensus),
        stamp=stamp,
        surfaces=surfaces,
        omitted_names=omitted_names,
        alternatives=alternatives,
        questions=questions,
        links=links,
        copy_text="",
        next_check=next_check,
        demo=demo,
        demo_reason=demo_reason,
        phone=clean_phone,
        mentions=int(brand.mentions),
        trials=int(brand.trials),
        registry=registry_hit,
        registry_summary=registry_summary,
        market_gap=market_gap or {},
        discoveries=discoveries,
        contrast=contrast,
        status=status,
        unpublished=unpublished,
        unpublished_reason=unpublished_reason,
        reuse=reuse,
    )
    slip.copy_text = slip_copy_text(slip)
    return slip


def _clean_phone(value: str | None) -> str | None:
    """API가 준 전화번호만 받는다 — 없으면 None. 숫자·하이픈·+ 외 문자는 버린다."""
    if not value:
        return None
    raw = str(value).strip()
    if not re.fullmatch(r"\+?[0-9][0-9\- ]{6,19}", raw):
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 8:
        return None
    return raw


def slip_copy_text(slip: CallSlip) -> str:
    if not slip.brand_name:
        return ""
    climate = slip.discoveries.get("climate", {})
    skew = slip.discoveries.get("skew", {})
    reg = slip.registry or {}
    reg_line = f"""[{reg.get('stampBracket', '[대조 불가]')}] 업체명 {reg.get('queriedName', slip.brand_name)}"""
    lines = [
        f"[CallSlip 전화 전 10초 확인증] {slip.slip_no}",
        f"{slip.region['name_ko']} · {slip.job['label']} — {slip.brand_name}",
        reg_line,
        f"{climate.get('levelBadge', '')} {climate.get('title', '')}".strip(),
        f"{skew.get('warning', '')}".strip(),
        f"보조 근거: {slip.meter_line}",
        "전화로 꼭 물어볼 것:",
    ]
    for q in slip.questions:
        lines.append(f"{q['no']}. {q['text']}")
    lines.append(f"네이버 지도: {slip.links['naver_map']}")
    lines.append(f"GenRank 원문: {slip.links['genrank_question']}")
    lines.append(f"다음 분기 점검({slip.next_check['date']}): {slip.reuse.get('short', '')}")
    lines.append(f"출처: GenRank.com · 측정 주 {slip.edition} · 방법론 v{slip.methodology}")
    return "\n".join(lines)


def slip_share_text(slip: CallSlip, *, base_url: str = "") -> str:
    """v8.4 — 1탭 공유/카톡 복사용 요약 카드 문구.

    인과 반전 헤드라인(실행 시점 계산값) + 이 영수증의 확인 결과 + 짧은 출처와 링크만 담는다.
    """
    if not slip.brand_name:
        return ""
    rev = (slip.market_gap or {}).get("reversal") or {}
    reg = slip.registry or {}
    summary = slip.registry_summary or {}
    lines: list[str] = []
    if rev.get("available") and rev.get("headline"):
        lines.append(rev["headline"])
    lines.append(
        f"{reg.get('stampBracket', '[대조 불가]')} {reg.get('queriedName') or slip.brand_name}"
        f" — {slip.region['name_ko']} {slip.job['label']}"
    )
    if summary.get("line"):
        lines.append(summary["line"])
    base = (base_url or "").rstrip("/")
    link = f"{base}/?region={slip.region['slug']}&job={slip.job['key']}" if base else ""
    lines.append(f"전화 전 10초 확인증 CallSlip · 출처 GenRank.com · data.go.kr{(' · ' + link) if link else ''}")
    return "\n".join(lines)


def slip_payload(slip: CallSlip, *, base_url: str = "") -> dict[str, Any]:
    base = (base_url or "").rstrip("/")
    return {
        "schema": "callslip/v1",
        "slipNo": slip.slip_no,
        "edition": slip.edition,
        "weekStart": slip.week_start,
        "methodology": slip.methodology,
        "region": {
            "slug": slip.region["slug"],
            "name": slip.region["name_ko"],
            "fullName": slip.region.get("full_name", slip.region["name_ko"]),
            "code": slip.region.get("code", ""),
        },
        "job": {
            "key": slip.job["key"],
            "label": slip.job["label"],
            "category": slip.job["category"],
            "categoryName": slip.job["category_name"],
        },
        "question": {"slug": slip.question_slug, "text": slip.question_text},
        "business": {
            "id": slip.brand_id,
            "slug": slip.brand_slug,
            "name": slip.brand_name,
            "rank": slip.brand_rank,
            "brandsCount": slip.brands_count,
            "consensus": slip.consensus,
            "totalSurfaces": slip.total_surfaces,
            "mentions": slip.mentions,
            "trials": slip.trials,
            "meterBlocks": slip.meter_blocks,
            "meterLine": slip.meter_line,
            "stamp": slip.stamp,
            "surfaces": slip.surfaces,
            "omittedNames": slip.omitted_names,
            "phone": slip.phone,
        },
        "questions": slip.questions,
        "alternatives": slip.alternatives,
        "links": slip.links,
        "nextCheck": slip.next_check,
        "copyText": slip.copy_text,
        "shareText": slip_share_text(slip, base_url=base),
        "demo": slip.demo,
        "demoReason": slip.demo_reason,
        "status": slip.status,
        "unpublished": slip.unpublished,
        "unpublishedReason": slip.unpublished_reason,
        "pending": slip.pending,
        "pendingReason": slip.pending_reason,
        "discoveries": slip.discoveries,
        "reuse": slip.reuse,
        "registry": slip.registry,
        "registrySummary": slip.registry_summary,
        "registryQuery": (slip.registry or {}).get("queriedName") or slip.brand_name,
        "marketGap": slip.market_gap,
        "visibilityAudit": slip.market_gap,
        "externalSources": [s.get("id") for s in slip.discoveries.get("sources", []) if s.get("id")],
        "slipUrl": f"{base}/slip/{slip.region['slug']}/{slip.job['key']}?biz={slip.brand_slug}" if base else slip.links["slip_path"],
        "icsUrl": slip.links["ics_path"],
        "source": "출처: GenRank.com — 합의 수·도장은 CallSlip 자체 계산(공식 지표 아님)",
    }


# --- RFC 5545 .ics ------------------------------------------------------------
def _ics_escape(text: str) -> str:
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r", "")
        .replace("\n", "\\n")
    )


def _ics_fold(line: str, limit: int = 75) -> list[str]:
    """RFC 5545 75 octet 줄 접기(UTF-8 바이트 기준, 연속 줄은 공백으로 시작)."""
    out: list[str] = []
    cur = ""
    cur_len = 0
    max_len = limit
    for ch in line:
        b = len(ch.encode("utf-8"))
        if cur_len + b > max_len and cur:
            out.append(cur)
            cur = " " + ch
            cur_len = 1 + b
            max_len = limit
        else:
            cur += ch
            cur_len += b
    out.append(cur)
    return out


def slip_ics(
    slip: CallSlip,
    *,
    base_url: str = "https://genrank-sixtyos.onrender.com",
    dtstamp: datetime | None = None,
) -> str:
    """다음 분기 점검 일정 — RFC 5545 VCALENDAR (분기마다 반복, 1시간 전 알림)."""
    base = (base_url or "").rstrip("/")
    stamp_time = (dtstamp or datetime.now(tz=timezone.utc)).astimezone(timezone.utc)
    dtstamp_text = stamp_time.strftime("%Y%m%dT%H%M%SZ")
    nc = slip.next_check
    uid_seed = f"{slip.slip_no}|{slip.region['slug']}|{slip.job['key']}|{slip.brand_slug}"
    uid = hashlib.sha1(uid_seed.encode("utf-8")).hexdigest()[:24]
    url = f"{base}/slip/{slip.region['slug']}/{slip.job['key']}?biz={slip.brand_slug}"
    climate = slip.discoveries.get("climate", {})
    skew = slip.discoveries.get("skew", {})
    summary = (
        f"[CallSlip] {slip.region['name_ko']}·{slip.job['label']} 재확인 — "
        f"{climate.get('levelBadge', '')} {slip.brand_name} AI 추천 변화 점검"
    )
    desc_lines = [
        f"다음 분기 첫 월요일 점검: {climate.get('levelBadge', '')} {climate.get('title', '')}".strip(),
        f"{slip.edition} 기준 보조 근거: AI 6표면 중 {slip.consensus}곳이 {slip.brand_name}{josa(slip.brand_name, '을')} 언급(도장 [{slip.stamp['label']}]).",
        f"플랫폼 편중: {skew.get('warning', '')}",
        "오늘 같은 지역·항목으로 영수증을 다시 찍어 견적·AI 추천·플랫폼 편중이 달라졌는지 비교하세요.",
        f"영수증: {url}",
        f"질문: {slip.question_text}",
        "출처: GenRank.com — CallSlip 자체 계산(공식 지표 아님)",
    ]
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CallSlip//GenRank 2027 CallSlip v8//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:callslip-{uid}@callslip.genrank",
        f"DTSTAMP:{dtstamp_text}",
        f"DTSTART:{nc['dtstart_utc']}",
        f"DTEND:{nc['dtend_utc']}",
        f"SUMMARY:{_ics_escape(summary)}",
        f"DESCRIPTION:{_ics_escape(chr(10).join(desc_lines))}",
        f"LOCATION:{_ics_escape(slip.region.get('full_name', slip.region['name_ko']))}",
        f"URL:{url}",
        "RRULE:FREQ=MONTHLY;INTERVAL=3;COUNT=4",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_ics_escape('[CallSlip] 다음 분기 점검 — ' + slip.region['name_ko'] + ' ' + slip.job['label'])}",
        "TRIGGER:-PT60M",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    folded: list[str] = []
    for line in lines:
        folded.extend(_ics_fold(line))
    return "\r\n".join(folded) + "\r\n"


# --- 클라이언트 로딩 -----------------------------------------------------------
def load_regions_metros(client, *, dynamic: bool = False) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
    """`/regions` 응답에서 CallSlip 지역 목록을 만든다(실패해도 예외 없음).

    - 기본: SLIP_REGIONS 4대 광역시(부산·대구·대전·광주)만. fixture 모드에서는 이것으로 고정.
    - dynamic=True(live): 4곳 외에 `/regions`가 발행한 다른 광역시(서울·인천·울산·세종)도
      그 업종이 published이면 선택기에 동적으로 추가한다.
    """
    raw_regions: list[dict[str, Any]] = []
    try:
        resp = client.regions()
        parsed = RegionsResponse.model_validate(resp.data)
        raw_regions = [
            {
                "id": r.id,
                "slug": r.slug,
                "name_ko": r.name_ko or r.slug,
                "leaves": [{"key": l.key, "published": l.published} for l in r.leaves],
            }
            for r in parsed.regions
        ]
    except Exception:
        raw_regions = []
    by_slug = {str(r.get("slug") or "").lower(): r for r in raw_regions}

    # v8.1 핫픽스: `/regions` raw가 비었거나 해당 광역시가 없으면 SLIP_REGIONS의 fixture ID
    # (`fx-region-*`)로 폴백한다. 이때 `region_id_fallback=True`를 표시해 호출자(_slip_regions)가
    # 폴백 ID를 주간 캐시에 영구 저장하지 않게 한다.
    out: list[dict[str, Any]] = []
    for base in SLIP_REGIONS:
        entry = dict(base)
        api = by_slug.get(base["slug"])
        if api is not None:
            entry["region_id"] = api["id"]
            entry["full_name"] = api.get("name_ko") or base["full_name"]
            entry["region_id_fallback"] = False
        else:
            entry["region_id_fallback"] = True
        out.append(entry)

    if dynamic:
        job_cats = {j["category"] for j in SLIP_JOBS}
        for slug_key, extra in EXTRA_METRO_REGIONS.items():
            api = by_slug.get(slug_key)
            if api is None:
                continue
            published = any(l["key"] in job_cats and l.get("published") is not False for l in api.get("leaves", []))
            if not published:
                continue
            entry = dict(extra)
            entry["region_id"] = api["id"]
            entry["full_name"] = api.get("name_ko") or extra["full_name"]
            entry["region_id_fallback"] = False
            out.append(entry)
    return out, raw_regions


def _is_unpublished_error(exc: Exception) -> bool:
    """발행되지 않은 조합(404·NOT_FOUND·UNKNOWN_REGION·WEEK_NOT_MEASURED)인지 구분한다."""
    code = str(getattr(exc, "code", "") or "")
    status = getattr(exc, "status", None)
    return status == 404 or code in {"NOT_FOUND", "UNKNOWN_REGION", "WEEK_NOT_MEASURED", "QUESTION_NOT_FOUND", "EMPTY"}


def load_contrast_question(client, job: dict[str, str], *, exclude_slug: str | None = None) -> dict[str, Any] | None:
    """질문 의도 사각지대(Intent Gap)용 — 같은 업종의 다른 의도(긴급·저렴 출장수리 등) 질문 결과.

    - 전국 질문(`/questions/{category}` → `/questions/{slug}/results`)에서 transactional·repair
      의도 질문을 하나 골라 각 AI 표면의 1순위 픽만 모은다. 지역 표기는 없다(scope=national).
    - 실패·후보 없음은 조용히 None → 발견 엔진이 이상치(Outlier) 카드로 대체한다.
    - v8.3(0feb157): 비전기 업종 live 요청은 API를 호출하지 않고 즉시 None(호출 0회).
    """
    if client_is_live(client) and not job_live_api_allowed(job):
        return None
    try:
        resp = client.questions(job["category"])
        data = resp.data if isinstance(resp.data, dict) else {}
        questions = data.get("questions", []) or []
    except Exception:
        return None
    candidates: list[tuple[int, dict[str, Any]]] = []
    for q in questions:
        if (q.get("status") or "active") != "active":
            continue
        slug = str(q.get("slug") or "")
        if not slug or slug == exclude_slug:
            continue
        intent = str(q.get("intent") or "").lower()
        topic = str(q.get("topic") or "").lower()
        score = 0
        if intent == "transactional":
            score += 3
        if topic in {"repair", "emergency"}:
            score += 2
        if any(k in slug for k in ("callout", "emergency", "night", "cheap", "repair")):
            score += 1
        if score > 0:
            candidates.append((score, q))
    if not candidates:
        return None
    candidates.sort(key=lambda item: (-item[0], str(item[1].get("slug") or "")))
    chosen = candidates[0][1]
    try:
        r = client.question_results(chosen["slug"])
        results = QuestionResultsResponse.model_validate(r.data)
    except Exception:
        return None
    picks: list[dict[str, str]] = []
    for item in results.responses:
        ents = sorted(item.entities or [], key=lambda e: (e.rank or 99))
        name = next((e.name for e in ents if e.name), "")
        picks.append(
            {
                "model_id": item.model_id,
                "surface": canonical_surface_name(item.model_id, item.model_id),
                "pick": name,
            }
        )
    if not picks:
        return None
    return {
        "slug": chosen["slug"],
        "text": chosen.get("text") or "",
        "intent": chosen.get("intent") or "",
        "topic": chosen.get("topic") or "",
        "scope": "national",
        "first_picks": picks,
    }


def load_call_slip_source(
    client,
    region: dict[str, str],
    job: dict[str, str],
    *,
    week_key: str | None = None,
    with_contrast: bool = True,
) -> dict[str, Any]:
    """지역 1곳 × 고장 항목 1개 → {spot, status, contrast}.

    status:
      - "ok": 응답으로 RegionSpot 계산 성공(live 실측 또는 fixture 스냅샷)
      - "unpublished": 응답은 왔지만 이 지역·항목 질문이 발행되지 않음 → 가짜 데이터로 덮지 않고
        화면은 「미발행 · 빈 결과 안내 UI」를 보여 준다(v7.2 핫픽스, 예: live `gwangju/plumbing`)
      - "error": 업스트림 오류·한도·연결 실패 → 호출자가 DEMO FALLBACK(60초 TTL)으로 처리
      - "pending": v8.3(0feb157) 비전기 업종 live 요청 → API 호출 0회, `대조 준비 중` 상태만 반환
    """
    if client_is_live(client) and not job_live_api_allowed(job):
        return {"spot": None, "status": "pending", "contrast": None}
    region_id = region.get("region_id")
    if not region_id:
        return {"spot": None, "status": "unpublished", "contrast": None}
    try:
        q_resp = client.questions(job["category"], region_id=region_id)
    except Exception as exc:
        return {"spot": None, "status": "unpublished" if _is_unpublished_error(exc) else "error", "contrast": None}
    data = q_resp.data if isinstance(q_resp.data, dict) else {}
    questions = data.get("questions", []) or []
    active = [q for q in questions if (q.get("status") or "active") == "active"]
    if not active:
        return {"spot": None, "status": "unpublished", "contrast": None}
    # 지역 질문 우선(슬러그가 `...--{region}`로 끝나는 질문), 없으면 첫 active
    primary = next((q for q in active if str(q.get("slug") or "").endswith(f"--{region['slug']}")), active[0])
    q_slug = primary.get("slug")
    if not q_slug:
        return {"spot": None, "status": "unpublished", "contrast": None}
    try:
        r_resp = client.question_results(q_slug, region_id=region_id)
        results = QuestionResultsResponse.model_validate(r_resp.data)
    except Exception as exc:
        return {"spot": None, "status": "unpublished" if _is_unpublished_error(exc) else "error", "contrast": None}
    try:
        spot = build_region_spot(
            slug=region["slug"],
            name_ko=region.get("full_name") or region["name_ko"],
            level="sido",
            lat=None,
            lon=None,
            region_id=region_id,
            parent_slug=None,
            results=results,
            category_key=job["category"],
        )
    except Exception:
        return {"spot": None, "status": "error", "contrast": None}
    if not spot.brands:
        return {"spot": None, "status": "unpublished", "contrast": None}
    contrast = load_contrast_question(client, job, exclude_slug=str(q_slug)) if with_contrast else None
    return {"spot": spot, "status": "ok", "contrast": contrast}


def load_call_slip_spot(client, region: dict[str, str], job: dict[str, str], *, week_key: str | None = None) -> RegionSpot | None:
    """v7 호환 래퍼 — spot만 돌려준다(실패·미발행은 None). v8 내부는 `load_call_slip_source`를 쓴다."""
    return load_call_slip_source(client, region, job, week_key=week_key)["spot"]


def edition_of_week(week_start: str | None) -> str:
    try:
        return edition_number(week_start or LATEST_COMPLETED_WEEK)
    except Exception:
        return LATEST_EDITION


__all__ = [
    "SLIP_REGIONS",
    "EXTRA_METRO_REGIONS",
    "SLIP_JOBS",
    "SURFACE_TOTAL",
    "CallSlip",
    "PHONE_PATTERN",
    "josa",
    "region_by_slug",
    "job_by_key",
    "job_by_category",
    "base_regions",
    "consensus_stamp",
    "meter_blocks",
    "meter_line",
    "pick_default_brand",
    "build_call_questions",
    "slip_number",
    "next_quarter_check",
    "build_call_slip",
    "slip_copy_text",
    "slip_share_text",
    "slip_payload",
    "slip_ics",
    "load_regions_metros",
    "load_call_slip_source",
    "load_contrast_question",
    "load_call_slip_spot",
    "edition_of_week",
    "NEXT_EDITION",
]
