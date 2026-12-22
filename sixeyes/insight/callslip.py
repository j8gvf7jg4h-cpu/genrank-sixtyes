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
        "scope_item": "누전·차단기 점검과 배선 시공 범위",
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
    """기본 영수증 업체 — AI 합의가 가장 약한(1~3/6) 상위 후보, 없으면 4/6, 없으면 1순위."""
    if not brands:
        return None
    for thresh in (3, 4):
        for b in brands:
            if 1 <= b.consensus <= thresh:
                return b
    return brands[0]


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
) -> list[dict[str, str]]:
    """전화해서 반드시 물어볼 3가지 — 선택 업체·고장 항목·AI 합의 상태에 맞춰 생성."""
    total = SURFACE_TOTAL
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
            f"AI 6곳 중 {missing}곳({omitted_text})이 빠뜨린 이유가 영업 종료·지역 제한은 아닌지, "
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
        {"no": 1, "text": q1, "why": why1},
        {"no": 2, "text": q2, "why": why2},
        {"no": 3, "text": q3, "why": why3},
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
) -> CallSlip:
    """지역 스팟(6표면 `cells_4w` 계산값) → 영수증 1장."""
    edition = (spot.edition if spot is not None and spot.edition else LATEST_EDITION)
    next_check = next_quarter_check(today)
    clean_phone = _clean_phone(phone)
    if spot is None or not spot.brands:
        stamp = consensus_stamp(0)
        questions = build_call_questions(
            region=region, job=job, brand_name="업체", consensus=0, omitted_names=[]
        )
        links = _links(region, job, "", "", "업체")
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
    )
    links = _links(region, job, brand.slug or brand.id, spot.question_slug or "", brand.name)

    alternatives: list[dict[str, Any]] = []
    for b in spot.brands[:6]:
        c = int(b.consensus)
        st = consensus_stamp(c)
        alternatives.append(
            {
                "rank": b.rank,
                "name": b.name,
                "slug": b.slug or b.id,
                "id": b.id,
                "consensus": c,
                "meter_blocks": meter_blocks(c),
                "meter_short": f"{meter_blocks(c)} {c}/{SURFACE_TOTAL}",
                "stamp_code": st["code"],
                "stamp_short": st["short"],
                "stamp_label": st["label"],
                "selected": b.id == brand.id,
                "href": f"/?region={region['slug']}&job={job['key']}&biz={b.slug or b.id}",
                "slip_href": f"/slip/{region['slug']}/{job['key']}?biz={b.slug or b.id}",
            }
        )

    slip = CallSlip(
        region=region,
        job=job,
        slip_no=slip_number(region, edition, brand.rank),
        edition=edition,
        week_start=spot.week_start or LATEST_COMPLETED_WEEK,
        methodology=spot.methodology or LATEST_METHODOLOGY,
        question_slug=spot.question_slug or "",
        question_text=spot.question_text or "",
        brand_id=brand.id,
        brand_slug=brand.slug or brand.id,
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
    lines = [
        f"[CallSlip 전화 전 10초 확인증] {slip.slip_no}",
        f"{slip.region['name_ko']} · {slip.job['label']} — {slip.brand_name} (AI 6표면 중 {slip.consensus}곳 언급 · {slip.stamp['label']})",
        slip.meter_line,
        "전화로 꼭 물어볼 것:",
    ]
    for q in slip.questions:
        lines.append(f"{q['no']}. {q['text']}")
    lines.append(f"네이버 지도: {slip.links['naver_map']}")
    lines.append(f"GenRank 원문: {slip.links['genrank_question']}")
    lines.append(f"출처: GenRank.com · 측정 주 {slip.edition} · 방법론 v{slip.methodology}")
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
        "demo": slip.demo,
        "demoReason": slip.demo_reason,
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
    summary = f"[CallSlip] {slip.region['name_ko']}·{slip.job['label']} 재확인 — {slip.brand_name} AI 6표면 언급 점검"
    desc_lines = [
        f"다음 분기 첫 월요일 점검: {slip.edition}에는 AI 6표면 중 {slip.consensus}곳이 {slip.brand_name}{josa(slip.brand_name, '을')} 언급했고, 도장은 [{slip.stamp['label']}]였습니다.",
        "오늘 같은 지역·항목으로 영수증을 다시 찍어 달라진 점(언급한 AI 수·누락 표면·1순위)을 확인하세요.",
        f"영수증: {url}",
        f"질문: {slip.question_text}",
        "출처: GenRank.com — CallSlip 자체 계산(공식 지표 아님)",
    ]
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//CallSlip//GenRank 2027 CallSlip v7//KO",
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

    out: list[dict[str, str]] = []
    for base in SLIP_REGIONS:
        entry = dict(base)
        api = by_slug.get(base["slug"])
        if api is not None:
            entry["region_id"] = api["id"]
            entry["full_name"] = api.get("name_ko") or base["full_name"]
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
            out.append(entry)
    return out, raw_regions


def load_call_slip_spot(client, region: dict[str, str], job: dict[str, str], *, week_key: str | None = None) -> RegionSpot | None:
    """지역 1곳 × 고장 항목 1개 → `/questions` + `/results` 두 번으로 RegionSpot을 계산.

    응답 실패·미발행은 예외 없이 None (호출자가 DEMO FALLBACK으로 대체).
    """
    region_id = region.get("region_id")
    if not region_id:
        return None
    try:
        q_resp = client.questions(job["category"], region_id=region_id)
        data = q_resp.data if isinstance(q_resp.data, dict) else {}
        questions = data.get("questions", []) or []
        active = [q for q in questions if (q.get("status") or "active") == "active"]
        if not active:
            return None
        q_slug = active[0].get("slug")
        if not q_slug:
            return None
        r_resp = client.question_results(q_slug, region_id=region_id)
        results = QuestionResultsResponse.model_validate(r_resp.data)
    except Exception:
        return None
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
        return None
    if not spot.brands:
        return None
    return spot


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
    "slip_payload",
    "slip_ics",
    "load_regions_metros",
    "load_call_slip_spot",
    "edition_of_week",
    "NEXT_EDITION",
]
