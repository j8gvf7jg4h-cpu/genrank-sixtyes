"""CallSlip v8 — 외부·교차 도메인 데이터(공개 출처·기준) 계층.

「AI 6곳 중 몇 곳 언급」 카운트를 넘어, **GenRank 지역 질문 결과 × 외부 공개 기준**을
교차해 "여기서만 알 수 있는 사실"을 만들기 위한 데이터다. 모든 수치·기준은 아래의
공개 출처(기상청 기후평년값 1991~2020, 공정거래위원회 소비자분쟁해결기준, 한국소비자원
피해주의보, 약관법·건설산업기본법·전기공사업법·부가가치세법)로만 채우며, 출처 URL과
기준일은 `data/external_sources.json`에 함께 보관한다. 확인되지 않은 통계는 지어내지 않는다.

- 기후평년값: 기상청 기상자료개방포털「우리나라 기후평년값」12월·1월·7·8월 평균/최고/최저
  및 연 평균·연 강수량(1991~2020, 2021-03-25 발표 보도자료 붙임 1).
- 분쟁 기준: 공정거래위원회고시 제2025-14호(시행 2025-12-18) 소비자분쟁해결기준,
  한국소비자원 소비자 피해주의보(게시 2026-07-21), 약관의 규제에 관한 법률 제3조,
  건설산업기본법 제9조·제28조·시행령 별표 4, 전기공사업법 제4조·제15조의2·시행령 별표 3의2,
  부가가치세법 제32조.
- 중개 플랫폼 분류(숨고·미소·크몽·당근·오늘의집·집닥)는 CallSlip 자체 분류이며
  공개 출처 통계가 아니다(화면에도 "CallSlip 자체 분류"라고 표시한다).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SOURCES_PATH = DATA_DIR / "external_sources.json"

# --- 4대 광역시 기상청 기후평년값 (1991~2020, °C · mm) --------------------------
# 출처: 기상청 기상자료개방포털 우리나라 기후평년값(1991~2020) 12월 표
#       기상청 보도자료(2021-03-25) 붙임 1 주요도시 월별 평균기온·연 평균/강수량
KMA_NORMALS: dict[str, dict[str, Any]] = {
    "busan": {
        "city_ko": "부산",
        "station": "부산(159)",
        "zone": "해안",
        "dec_mean": 5.8,
        "dec_max": 10.4,
        "dec_min": 2.0,
        "jan_mean": 3.6,
        "jul_mean": 24.4,
        "aug_mean": 26.1,
        "annual_mean": 15.0,
        "annual_precip": 1576.7,
    },
    "daegu": {
        "city_ko": "대구",
        "station": "대구(143)",
        "zone": "내륙 분지",
        "dec_mean": 3.0,
        "dec_max": 7.9,
        "dec_min": -1.2,
        "jan_mean": 1.1,
        "jul_mean": 26.3,
        "aug_mean": 26.7,
        "annual_mean": 14.5,
        "annual_precip": 1080.8,
    },
    "daejeon": {
        "city_ko": "대전",
        "station": "대전(133)",
        "zone": "내륙",
        "dec_mean": 1.0,
        "dec_max": 6.2,
        "dec_min": -3.4,
        "jan_mean": -1.0,
        "jul_mean": 25.5,
        "aug_mean": 26.0,
        "annual_mean": 13.1,
        "annual_precip": 1351.2,
    },
    "gwangju": {
        "city_ko": "광주",
        "station": "광주(156)",
        "zone": "서남 내륙",
        "dec_mean": 3.2,
        "dec_max": 8.0,
        "dec_min": -0.8,
        "jan_mean": 1.0,
        "jul_mean": 25.9,
        "aug_mean": 26.5,
        "annual_mean": 14.1,
        "annual_precip": 1380.6,
    },
}

SEASON_BY_MONTH: dict[int, str] = {
    12: "winter", 1: "winter", 2: "winter",
    3: "spring", 4: "spring", 5: "spring",
    6: "summer", 7: "summer", 8: "summer",
    9: "autumn", 10: "autumn", 11: "autumn",
}
SEASON_KO: dict[str, str] = {
    "winter": "동절기(12~2월)",
    "spring": "해빙기(3~5월)",
    "summer": "하절기(6~8월)",
    "autumn": "동절기 전(9~11월)",
}
MONTH_KO = {m: f"{m}월" for m in range(1, 13)}

# --- 업종별 분쟁 체크 3종 -------------------------------------------------------
# 공통 1·2 + 업종별 3(등록·하자보증·세금계산서). basis_id는 data/external_sources.json의 id다.
_BASIS_VISIT = ["terms_act_art3", "ftc_dispute_standards", "kca_warning"]
_BASIS_EXTRA = ["kca_warning", "ftc_dispute_standards", "kca_repair_guide"]

JOB_WARRANTY: dict[str, dict[str, str]] = {
    "electrical": {
        "law": "전기공사업법 제4조(공사업 등록)·제15조의2(하자담보책임), 시행령 별표 3의2",
        "period": "건축물·산업시설물 전기설비공사 1년, 배전설비공사 2년, 지중 송전 5년, 변전설비 3년",
        "register": "전기공사업 등록증·등록번호(시·도 등록)",
        "source_ids": ["electrical_act_art4", "electrical_act_art15_2", "electrical_decree_haja", "vat_act_art32"],
    },
    "hvac": {
        "law": "건설산업기본법 제9조(건설업 등록)·제28조(하자담보책임), 시행령 별표 4 ⑫",
        "period": "냉난방·환기·공기조화 설비공사 2년, 보일러 설치공사 1년",
        "register": "건설업 등록번호(냉난방·공기조화 설비 전문공사)",
        "source_ids": ["construction_act9", "construction_act28", "construction_decree_haja", "vat_act_art32"],
    },
    "plumbing": {
        "law": "건설산업기본법 제9조(건설업 등록)·제28조(하자담보책임), 시행령 별표 4 ⑫·⑭",
        "period": "급배수·냉난방·공기조화 설비공사 2년, 보일러 설치공사 1년",
        "register": "건설업 등록번호(급배수·보일러 설치 전문공사)",
        "source_ids": ["construction_act9", "construction_act28", "construction_decree_haja", "vat_act_art32"],
    },
    "facility": {
        "law": "건설산업기본법 제9조(건설업 등록)·제28조(하자담보책임), 시행령 별표 4 ④·⑧",
        "period": "방수공사 3년, 지붕공사 3년(전문공사)",
        "register": "건설업 등록번호(지붕·방수 전문공사)",
        "source_ids": ["construction_act9", "construction_act28", "construction_decree_haja", "vat_act_art32"],
    },
}

# 한국소비자원 피해주의보(게시 2026-07-21) 실측 수치 — 기관이 공개한 분류·비율만 그대로 인용
KCA_WARNING_STATS: dict[str, Any] = {
    "period": "최근 3년(2023년~2026년 1분기)",
    "total": 1204,
    "extra_cost_all_pct": 24.3,
    "sewer_extra_cost_pct": 34.5,
    "clean_extra_cost_pct": 20.5,
    "source_id": "kca_warning",
}

# --- 중개·매칭 플랫폼 분류 (CallSlip 자체 분류) --------------------------------
@dataclass(frozen=True)
class PlatformRule:
    name: str
    aliases: tuple[str, ...]
    kind: str
    note: str


PLATFORM_RULES: tuple[PlatformRule, ...] = (
    PlatformRule("숨고", ("숨고", "soomgo"), "중개·매칭 플랫폼", "지역 서비스 기사 매칭 앱"),
    PlatformRule("미소", ("미소", "miso"), "중개·매칭 플랫폼", "지역 수리·전기 기사 매칭 서비스"),
    PlatformRule("크몽", ("크몽", "kmong"), "중개·매칭 플랫폼", "재능·서비스 중개 마켓"),
    PlatformRule("당근", ("당근", "당근마켓", "karrot"), "중개·매칭 플랫폼", "지역 동네 서비스·중고 중개"),
    PlatformRule("오늘의집", ("오늘의집", "ohou"), "중개·매칭 플랫폼", "인테리어·시공 중개"),
    PlatformRule("집닥", ("집닥",), "중개·매칭 플랫폼", "집수리·인테리어 상담 중개"),
)
PLATFORM_ALIASES: dict[str, PlatformRule] = {
    alias.casefold(): rule for rule in PLATFORM_RULES for alias in (rule.name, *rule.aliases)
}


def platform_of(name: str | None) -> dict[str, str] | None:
    """업체명이 중개·매칭 플랫폼인지 '이름 정확 일치'로만 판정한다(부분 문자열 금지)."""
    key = " ".join(str(name or "").split()).casefold()
    if not key:
        return None
    rule = PLATFORM_ALIASES.get(key)
    if rule is None:
        return None
    return {"name": rule.name, "kind": rule.kind, "note": rule.note, "basis": "CallSlip 자체 분류"}


# --- 외부 출처 레지스트리 -------------------------------------------------------
@lru_cache(maxsize=1)
def load_sources() -> dict[str, Any]:
    """`data/external_sources.json`을 읽는다(없으면 빈 레지스트리)."""
    try:
        raw = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {"schema": "callslip.external_sources/v1", "verified_at": "", "sources": []}
    return raw


@lru_cache(maxsize=1)
def _source_index() -> dict[str, dict[str, Any]]:
    return {str(s.get("id")): s for s in load_sources().get("sources", []) if s.get("id")}


def all_sources() -> list[dict[str, Any]]:
    return list(load_sources().get("sources", []))


def source(source_id: str) -> dict[str, Any]:
    return dict(_source_index().get(source_id, {}))


def source_ref(source_id: str) -> dict[str, str]:
    """표시용 출처 참조(짧은 라벨·URL·기준일)."""
    s = _source_index().get(source_id)
    if not s:
        return {"id": source_id, "label": source_id, "org": "", "title": source_id, "url": "", "as_of": ""}
    return {
        "id": source_id,
        "org": str(s.get("org") or ""),
        "title": str(s.get("title") or ""),
        "short": str(s.get("short") or s.get("title") or ""),
        "url": str(s.get("url") or ""),
        "as_of": str(s.get("as_of") or ""),
        "note": str(s.get("note") or ""),
    }


def source_refs(source_ids: list[str] | tuple[str, ...]) -> list[dict[str, str]]:
    return [source_ref(sid) for sid in source_ids if sid]


# --- 계절·도시 기후 리스크 ------------------------------------------------------
@dataclass(frozen=True)
class ClimateRisk:
    city: str
    city_ko: str
    month: int
    season: str
    season_ko: str
    job: str
    level: str
    title: str
    judgment: str
    numbers: tuple[str, ...]
    actions: tuple[str, ...]
    source_ids: tuple[str, ...]

    @property
    def level_badge(self) -> str:
        return f"[이번 달 긴급도: {self.level}]"

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": "climate",
            "city": self.city,
            "cityKo": self.city_ko,
            "month": self.month,
            "season": self.season,
            "seasonKo": self.season_ko,
            "job": self.job,
            "level": self.level,
            "levelBadge": self.level_badge,
            "title": self.title,
            "judgment": self.judgment,
            "numbers": list(self.numbers),
            "actions": list(self.actions),
            "sourceIds": list(self.source_ids),
            "sources": source_refs(self.source_ids),
        }


def _fmt(value: float) -> str:
    return f"{value:+.1f}".replace("+", "+")


def climate_risk(region_slug: str, job_key: str, month: int | None = None) -> dict[str, Any]:
    """도시·업종·이번 달(KST) → 계절 긴급도 판정(기상청 1991~2020 평년값 기반)."""
    now_month = int(month) if month is not None else 12
    now_month = 1 if now_month < 1 or now_month > 12 else now_month
    season = SEASON_BY_MONTH[now_month]
    city = region_slug if region_slug in KMA_NORMALS else "busan"
    n = KMA_NORMALS[city]
    busan = KMA_NORMALS["busan"]
    city_ko = n["city_ko"]
    job = job_key if job_key in JOB_WARRANTY else "electrical"
    job_label = {
        "electrical": "전기공사/수리",
        "hvac": "에어컨·냉난방",
        "plumbing": "보일러·배관",
        "facility": "설비/기타",
    }[job]

    dec_min = float(n["dec_min"])
    dec_mean = float(n["dec_mean"])
    aug_mean = float(n["aug_mean"])
    delta_min = round(dec_min - float(busan["dec_min"]), 1)
    delta_aug = round(float(n["aug_mean"]) - 26.0, 1)

    # 계절·업종별 긴급도 규칙(평년값 임계치 — CallSlip 자체 규칙, 화면에도 명시)
    if season == "winter":
        if job == "plumbing":
            level = "높음" if dec_min <= 0.0 else "보통"
        elif job == "electrical":
            level = "높음" if dec_mean <= 3.5 else "보통"
        elif job == "hvac":
            level = "높음" if dec_mean <= 4.0 else "보통"
        else:  # facility
            level = "높음" if dec_min <= 0.0 else "보통"
    elif season == "summer":
        if job == "hvac":
            level = "높음" if aug_mean >= 25.5 else "보통"
        elif job == "electrical":
            level = "높음" if aug_mean >= 26.0 else "보통"
        elif job == "facility":
            level = "높음" if float(n["annual_precip"]) >= 1300.0 else "보통"
        else:  # plumbing
            level = "보통"
    else:
        level = "보통"

    cold_contrast = (
        f"부산(12월 최저 {busan['dec_min']:+.1f}℃)보다 {abs(delta_min):.1f}℃ 낮은 {n['zone']} 기후"
        if delta_min <= -1.0
        else f"해안({n['zone']})이라 12월 최저가 영상 {dec_min:+.1f}℃로 영하가 드물지만 습도·해풍으로 결로가 먼저"
    )
    month_ko = MONTH_KO[now_month]

    if season == "winter":
        month_line = f"{month_ko} 평년 평균 {dec_mean:.1f}℃ · 최저 {dec_min:+.1f}℃"
        if now_month == 1:
            month_line += f" · 1월 평년 평균 {n['jan_mean']:+.1f}℃"
        if job == "plumbing":
            title = f"{city_ko} · {month_ko} 보일러·배관 — {'동파·결빙 위험' if level == '높음' else '해안 결로·보일러 압력 저하'}"
            judgment = (
                f"{city_ko} {month_ko} 평년 최저 {dec_min:+.1f}℃·평균 {dec_mean:.1f}℃({n['zone']}). {cold_contrast}. "
                f"이번 달 보일러·배관 고장은 {'동파·결빙을 먼저 의심하세요' if level == '높음' else '결로·압력 저하를 먼저 확인하세요'} — "
                "전화 첫 질문: 오늘 당일 동파 출장과 녹은 뒤 누수 점검까지 가능한지."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 출장 가능한지, 동파·결빙 해동 후 누수 점검까지 오늘 가능한지'"
        elif job == "electrical":
            title = f"{city_ko} · {month_ko} 전기공사/수리 — {'동절기 전열 과부하·결빙 위험' if level == '높음' else '해안 습기·결로 점검'}"
            judgment = (
                f"{city_ko} {month_ko} 평년 평균 {dec_mean:.1f}℃·최저 {dec_min:+.1f}℃({n['zone']}). {cold_contrast}. "
                "겨울철 히터·전열기 과부하와 결빙으로 인한 차단기 트립·누전이 먼저 — "
                "전화 첫 질문: 당일 출장과 차단기·누전 점검 가능 시간."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 출장·차단기(누전) 점검 가능 시간과 야간 할증 유무'"
        elif job == "hvac":
            title = f"{city_ko} · {month_ko} 에어컨·냉난방 — {'난방 전환·실외기 결빙 위험' if level == '높음' else '해안 실외기 결로 점검'}"
            judgment = (
                f"{city_ko} {month_ko} 평년 평균 {dec_mean:.1f}℃·최저 {dec_min:+.1f}℃({n['zone']}). {cold_contrast}. "
                "겨울철 난방 전환·실외기 결빙 고장이 먼저 — 전화 첫 질문: 당일 실외기 제상·난방 점검 출장 가능 시간."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 실외기 제상·난방 점검 출장 가능한지'"
        else:
            title = f"{city_ko} · {month_ko} 설비/기타 — {'동결·융해 방수층 균열 위험' if level == '높음' else '해안 강풍·방수 점검'}"
            judgment = (
                f"{city_ko} {month_ko} 평년 최저 {dec_min:+.1f}℃·평균 {dec_mean:.1f}℃({n['zone']}). {cold_contrast}. "
                "동결·융해로 지붕·방수층 균열과 누수가 먼저 — 전화 첫 질문: 당일 누수 탐지·응급 방수 가능 여부."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 누수 탐지·응급 방수 출장 가능한지, 우천 시 작업 여부'"
        numbers = (
            f"{month_ko} 평년 평균 {dec_mean:.1f}℃",
            f"{month_ko} 평년 최저 {dec_min:+.1f}℃",
            f"부산 대비 최저 {delta_min:+.1f}℃",
            f"8월 평년 평균 {aug_mean:.1f}℃",
        )
    elif season == "summer":
        month_line = f"{month_ko} 평년 평균 {aug_mean:.1f}℃ · 연 강수량 {n['annual_precip']:.1f}mm"
        if job == "hvac":
            title = f"{city_ko} · {month_ko} 에어컨·냉난방 — 냉방 부하·실외기 과열 {'높음' if level == '높음' else ''}".strip()
            judgment = (
                f"{city_ko} 8월 평년 평균 {aug_mean:.1f}℃(대전 26.0℃ 대비 {delta_aug:+.1f}℃), 연 강수량 {n['annual_precip']:.1f}mm. "
                "하절기 냉방 부하·실외기 과열이 먼저 — 전화 첫 질문: 당일 실외기 점검·냉매 충전 출장 가능 시간."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 실외기 점검·냉매 충전 출장 가능한지, 성수기 할증 유무'"
        elif job == "electrical":
            title = f"{city_ko} · {month_ko} 전기공사/수리 — 냉방 피크 차단기·배선 {'높음' if level == '높음' else ''}".strip()
            judgment = (
                f"{city_ko} 8월 평년 평균 {aug_mean:.1f}℃ — 냉방 피크로 차단기 트립·배선 과열이 먼저. "
                "전화 첫 질문: 당일 출장과 누전·배선 점검 가능 시간."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 출장·차단기(누전) 점검 가능 시간과 야간 할증 유무'"
        elif job == "plumbing":
            title = f"{city_ko} · {month_ko} 보일러·배관 — 배관 막힘·누수"
            judgment = (
                f"{city_ko} 8월 평년 평균 {aug_mean:.1f}℃ · 연 강수량 {n['annual_precip']:.1f}mm. "
                "하절기 배관 막힘·누수 점검이 먼저 — 전화 첫 질문: 당일 배관 점검·누수 탐지 출장 가능 시간."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 배관 점검·누수 탐지 출장 가능한지'"
        else:
            title = f"{city_ko} · {month_ko} 설비/기타 — 장마·태풍 방수 {'높음' if level == '높음' else '보통'}".strip()
            judgment = (
                f"{city_ko} 연 강수량 {n['annual_precip']:.1f}mm(대구 1,080.8mm 대비 {n['annual_precip'] - 1080.8:+.1f}mm). "
                "장마·태풍 시즌 지붕·방수 누수가 먼저 — 전화 첫 질문: 당일 누수 탐지·응급 방수 가능 여부."
            )
            action = f"전화 첫 문장: '{city_ko} 당일 누수 탐지·응급 방수 출장 가능한지, 우천 시 작업 여부'"
        numbers = (
            f"8월 평년 평균 {aug_mean:.1f}℃",
            f"7월 평년 평균 {n['jul_mean']:.1f}℃",
            f"연 강수량 {n['annual_precip']:.1f}mm",
            f"부산 대비 8월 {round(aug_mean - float(busan['aug_mean']), 1):+.1f}℃",
        )
    elif season == "spring":
        title = f"{city_ko} · {month_ko} {job_label} — 해빙기 점검"
        judgment = (
            f"{city_ko} 해빙기(3~5월) — 얼었던 배관·배수 이음부 누수와 겨울 동안 쌓인 설비 부담을 먼저 점검할 달입니다. "
            "전화 첫 질문: 해빙기 누수 점검과 당일 출장 가능 시간."
        )
        action = f"전화 첫 문장: '{city_ko} 해빙기 누수 점검 당일 출장 가능한지'"
        numbers = (f"12월 평년 평균 {dec_mean:.1f}℃", f"8월 평년 평균 {aug_mean:.1f}℃")
        month_line = f"{month_ko} 해빙기 · 12월 평년 최저 {dec_min:+.1f}℃"
    else:  # autumn
        title = f"{city_ko} · {month_ko} {job_label} — 동절기 전 점검"
        judgment = (
            f"{city_ko} 동절기 전(9~11월) — 12월 평년 최저 {dec_min:+.1f}℃({n['zone']})를 앞두고 보일러·난방·실외기 결빙 대비 점검에 맞는 달입니다. "
            "전화 첫 질문: 동절기 대비 점검과 당일 출장 가능 시간."
        )
        action = f"전화 첫 문장: '{city_ko} 동절기 대비 점검 당일 출장 가능한지'"
        numbers = (f"12월 평년 평균 {dec_mean:.1f}℃", f"12월 평년 최저 {dec_min:+.1f}℃")
        month_line = f"{month_ko} · 12월 평년 최저 {dec_min:+.1f}℃"

    risk = ClimateRisk(
        city=city,
        city_ko=city_ko,
        month=now_month,
        season=season,
        season_ko=SEASON_KO[season],
        job=job,
        level=level,
        title=title,
        judgment=judgment,
        numbers=numbers,
        actions=(action,),
        source_ids=("kma_normals_2020", "kma_normals_press"),
    )
    out = risk.to_dict()
    out.update(
        {
            "jobLabel": job_label,
            "monthLine": month_line,
            "zone": n["zone"],
            "station": n["station"],
            "normals": {
                "decMean": dec_mean,
                "decMin": dec_min,
                "decMax": float(n["dec_max"]),
                "janMean": float(n["jan_mean"]),
                "julMean": float(n["jul_mean"]),
                "augMean": aug_mean,
                "annualMean": float(n["annual_mean"]),
                "annualPrecip": float(n["annual_precip"]),
            },
            "rule": f"평년값 임계치 규칙(CallSlip 자체): {SEASON_KO[season]} · {job_label}",
            "sourceLine": "출처: 기상청 기후평년값(1991~2020) · 기상청 보도자료(2021-03-25) 붙임 1",
            "genrankPath": f"/ko-kr/c/{_job_category(job)}/r/{city}",
        }
    )
    return out


def _job_category(job_key: str) -> str:
    return {
        "electrical": "services-home-electrical",
        "hvac": "services-home-hvac",
        "plumbing": "services-home-plumbing",
        "facility": "services-home-roofing",
    }.get(job_key, "services-home-electrical")


# --- 공공 분쟁 체크 3종 --------------------------------------------------------
def dispute_points(job_key: str) -> list[dict[str, Any]]:
    """업종별 분쟁 포인트 3개 — 법령/기준명·근거 사실·발주 전 행동·출처."""
    job = job_key if job_key in JOB_WARRANTY else "electrical"
    w = JOB_WARRANTY[job]
    return [
        {
            "no": 1,
            "key": "visit_fee",
            "title": "출장비·점검료 사전 고지 의무",
            "basis": "약관의 규제에 관한 법률 제3조(명시·설명 의무) · 공정위 소비자분쟁해결기준(고시 제2025-14호) · 한국소비자원 피해주의보",
            "basisShort": "약관법 제3조 · 소비자분쟁해결기준 · KCA 피해주의보",
            "fact": (
                "추가 비용 약관은 계약 전에 일반적으로 예상되는 방법으로 밝히고 중요한 내용은 설명해야 하며, "
                "설명을 빠뜨리면 사업자는 그 약관을 계약 내용으로 주장할 수 없습니다(약관법 제3조 제2~4항)."
            ),
            "action": "전화 첫 문장으로 '출장비·기본 점검료가 별도인지, 방문만 해도 청구되는지'를 묻고 답을 문자로 받으세요.",
            "sourceIds": list(_BASIS_VISIT),
            "sources": source_refs(_BASIS_VISIT),
        },
        {
            "no": 2,
            "key": "extra_charge",
            "title": "구두 추가금·선결제 위험",
            "basis": "한국소비자원 피해주의보(청소·하수도위생 서비스, 게시 2026-07-21) · 공정위 소비자분쟁해결기준",
            "basisShort": "KCA 피해주의보 · 소비자분쟁해결기준",
            "fact": (
                "한국소비자원이 최근 3년(2023~2026년 1분기) 피해구제 1,204건을 분석한 결과 '추가 비용 요구'가 "
                "전체의 24.3%, 하수도위생 서비스는 34.5%를 차지했습니다. 하수도 개방 뒤 현장에서 추가금을 요구하는 유형이 다발합니다."
            ),
            "action": "작업 전 추가 작업비 항목·금액을 문자로 받고, 현장 개방·선결제 전에 견적서(총액 상한)를 남기세요.",
            "sourceIds": list(_BASIS_EXTRA),
            "sources": source_refs(_BASIS_EXTRA),
        },
        {
            "no": 3,
            "key": "license_warranty",
            "title": "등록 업체·하자보증 기간·세금계산서",
            "basis": w["law"] + " · 부가가치세법 제32조(세금계산서 발급 의무)",
            "basisShort": w["law"].split(",")[0] + " · 부가가치세법 제32조",
            "fact": (
                f"등록 기준: {w['register']}. 하자담보책임기간은 {w['period']}. "
                "사업자가 재화·용역을 공급하면 세금계산서를 발급할 의무가 있습니다(부가가치세법 제32조 제1항)."
            ),
            "action": "시공 전 등록번호와 하자보증 기간을 확인하고, 세금계산서 발급 여부를 문자로 남기세요.",
            "sourceIds": list(w["source_ids"]),
            "sources": source_refs(w["source_ids"]),
        },
    ]


def dispute_fact(job_key: str, region_name: str = "") -> dict[str, Any]:
    """분쟁 체크 팩트 카드 데이터(질문 카드·발견 카드 공용)."""
    job = job_key if job_key in JOB_WARRANTY else "electrical"
    pts = dispute_points(job)
    refs: list[dict[str, str]] = []
    seen: set[str] = set()
    for p in pts:
        for sid in p["sourceIds"]:
            if sid not in seen:
                seen.add(sid)
                refs.append(source_ref(sid))
    for p in pts:
        p["sources"] = source_refs(p["sourceIds"])
    return {
        "kind": "dispute",
        "job": job,
        "points": pts,
        "sources": refs,
        "stat": dict(KCA_WARNING_STATS),
        "statLine": (
            f"한국소비자원 피해주의보(2026-07-21): 최근 3년 피해구제 1,204건 중 추가 비용 요구 24.3%"
            f" · 하수도위생 34.5%"
        ),
        "sourceLine": "출처: 국가법령정보센터(약관법·건설산업기본법·전기공사업법·부가가치세법) · 공정거래위원회 · 한국소비자원",
        "regionName": region_name,
    }


def platform_rules_payload() -> list[dict[str, str]]:
    return [
        {"name": r.name, "kind": r.kind, "note": r.note, "basis": "CallSlip 자체 분류"}
        for r in PLATFORM_RULES
    ]


__all__ = [
    "DATA_DIR",
    "SOURCES_PATH",
    "KMA_NORMALS",
    "SEASON_BY_MONTH",
    "SEASON_KO",
    "JOB_WARRANTY",
    "KCA_WARNING_STATS",
    "PLATFORM_RULES",
    "platform_of",
    "load_sources",
    "all_sources",
    "source",
    "source_ref",
    "source_refs",
    "climate_risk",
    "dispute_points",
    "dispute_fact",
    "platform_rules_payload",
]
