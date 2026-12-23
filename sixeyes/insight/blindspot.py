"""AI 블라인드 스팟 맵 — 지역별 'AI 6표면 추천 집중도 vs 사각지대' 지표.

모든 수치는 GenRank.com API v2 응답(지역 질문 `questions/{slug}/results`의 `cells_4w`·
`responses`, 전국 `categories/{key}/matrix`·`rankings`)에서만 계산한다.
하드코딩된 실적 수치는 없다(좌표·지역명만 공개 행정구역 데이터 상수).

정의(블라인드 스팟 맵 자체 계산 — GenRank.com 공식 지표 아님):
- 사각지대 지수(Blind-Spot Index): 지역 상위 후보(질문 결과 `cells_4w`에 등장한 업체) 중
  각 AI 표면(6곳)에서 `mentions = 0`인 업체 비율의 6표면 평균 × 100.
  0 = AI 6곳이 모두 기억하는 지역, 100 = AI들이 거의 비워 둔 지역.
- AI 추천 집중도(Concentration): 전체 언급 수 중 상위 3개 업체의 몫 × 100.
  높을수록 AI들이 소수 업체에 몰아준다.
- 표면 합의(Top-1 agreement): 6개 표면 중 같은 업체를 1순위로 꼽은 표면 수.
- 숨은 강자(Hidden gem): 전체 언급 순위가 높은데 특정 표면에서 `mentions = 0`인 업체.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Any

from ..config import (
    LATEST_COMPLETED_WEEK,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    SURFACE_DISPLAY_NAMES,
    SURFACE_ORDER,
    canonical_surface_name,
    edition_number,
)
from ..genrank.errors import GenRankError
from ..genrank.types import QuestionResultsResponse, RegionsResponse
from .metrics import CategoryInsights, divergence_index

# --- 공개 행정구역 중심좌표(행정안전부 공개 행정구역 좌표 기반, 소수 4자리) ---
PROVINCE_COORDS: dict[str, tuple[float, float]] = {
    "seoul": (37.5665, 126.9780),
    "busan": (35.1796, 129.0756),
    "daegu": (35.8714, 128.6014),
    "incheon": (37.4563, 126.7052),
    "gwangju": (35.1595, 126.8526),
    "daejeon": (36.3504, 127.3845),
    "ulsan": (35.5384, 129.3114),
    "sejong": (36.4800, 127.2890),
    "gyeonggi-do": (37.4138, 127.5183),
    "gangwon-do": (37.8228, 128.1555),
    "chungcheongbuk-do": (36.6357, 127.4917),
    "chungcheongnam-do": (36.5184, 126.8000),
    "jeollabuk-do": (35.8203, 127.1088),
    "jeollanam-do": (34.8679, 126.9910),
    "gyeongsangbuk-do": (36.4919, 128.8889),
    "gyeongsangnam-do": (35.4606, 128.2132),
    "jeju-do": (33.4996, 126.5312),
}
SIGUNGU_COORDS: dict[str, tuple[float, float]] = {
    "pohang": (36.0190, 129.3435),
    "suwon": (37.2636, 127.0286),
    "changwon": (35.2280, 128.6811),
    "cheongju": (36.6424, 127.4890),
    "jeonju": (35.8242, 127.1480),
    "cheonan": (36.8151, 127.1139),
    "goyang": (37.6584, 126.8320),
    "yongin": (37.2411, 127.1776),
    "seongnam": (37.4200, 127.1265),
    "bucheon": (37.5035, 126.7660),
    "ansan": (37.3219, 126.8309),
    "anyang": (37.3943, 126.9568),
    "gimhae": (35.2285, 128.8894),
    "gumi": (36.1195, 128.3446),
    "wonju": (37.3422, 127.9202),
    "chuncheon": (37.8813, 127.7298),
    "mokpo": (34.8118, 126.3922),
    "yeosu": (34.7604, 127.6622),
    "suncheon": (34.9506, 127.4872),
    "jeju-si": (33.4996, 126.5312),
    "seogwipo": (33.2541, 126.5600),
    "asan": (36.7898, 127.0018),
    "iksan": (35.9483, 126.9577),
    "gunsan": (35.9676, 126.7369),
    "gyeongju": (35.8562, 129.2247),
    "andong": (36.5684, 128.7294),
    "jinju": (35.1800, 128.1076),
    "tongyeong": (34.8544, 128.4332),
}
ALL_COORDS: dict[str, tuple[float, float]] = {**PROVINCE_COORDS, **SIGUNGU_COORDS}

PROVINCE_NAME_ALIASES: dict[str, str] = {
    "서울특별시": "seoul",
    "서울": "seoul",
    "부산광역시": "busan",
    "부산": "busan",
    "대구광역시": "daegu",
    "대구": "daegu",
    "인천광역시": "incheon",
    "인천": "incheon",
    "광주광역시": "gwangju",
    "광주": "gwangju",
    "대전광역시": "daejeon",
    "대전": "daejeon",
    "울산광역시": "ulsan",
    "울산": "ulsan",
    "세종특별자치시": "sejong",
    "세종": "sejong",
    "경기도": "gyeonggi-do",
    "경기": "gyeonggi-do",
    "강원도": "gangwon-do",
    "강원특별자치도": "gangwon-do",
    "강원": "gangwon-do",
    "충청북도": "chungcheongbuk-do",
    "충북": "chungcheongbuk-do",
    "충청남도": "chungcheongnam-do",
    "충남": "chungcheongnam-do",
    "전라북도": "jeollabuk-do",
    "전북특별자치도": "jeollabuk-do",
    "전북": "jeollabuk-do",
    "전라남도": "jeollanam-do",
    "전남": "jeollanam-do",
    "경상북도": "gyeongsangbuk-do",
    "경북": "gyeongsangbuk-do",
    "경상남도": "gyeongsangnam-do",
    "경남": "gyeongsangnam-do",
    "제주특별자치도": "jeju-do",
    "제주도": "jeju-do",
    "제주": "jeju-do",
}
PROVINCE_SHORT: dict[str, str] = {
    "seoul": "서울",
    "busan": "부산",
    "daegu": "대구",
    "incheon": "인천",
    "gwangju": "광주",
    "daejeon": "대전",
    "ulsan": "울산",
    "sejong": "세종",
    "gyeonggi-do": "경기",
    "gangwon-do": "강원",
    "chungcheongbuk-do": "충북",
    "chungcheongnam-do": "충남",
    "jeollabuk-do": "전북",
    "jeollanam-do": "전남",
    "gyeongsangbuk-do": "경북",
    "gyeongsangnam-do": "경남",
    "jeju-do": "제주",
}
# 시·도 슬러그 → 그 아래 시·군·구 슬러그(좌표표 기준, 화면 표시용)
SIGUNGU_IN_PROVINCE: dict[str, tuple[str, ...]] = {
    "gyeongsangbuk-do": ("pohang", "gumi", "gyeongju", "andong"),
    "gyeonggi-do": ("suwon", "goyang", "yongin", "seongnam", "bucheon", "ansan", "anyang"),
    "gyeongsangnam-do": ("changwon", "gimhae", "jinju", "tongyeong"),
    "chungcheongbuk-do": ("cheongju",),
    "jeollabuk-do": ("jeonju", "iksan", "gunsan"),
    "chungcheongnam-do": ("cheonan", "asan"),
    "gangwon-do": ("wonju", "chuncheon"),
    "jeollanam-do": ("mokpo", "yeosu", "suncheon"),
    "jeju-do": ("jeju-si", "seogwipo"),
}


def province_slug_for(slug: str | None, name_ko: str | None = None) -> str | None:
    """지역 슬러그·한글명 → 시·도 슬러그(지도 채움용). 시·군·구면 None."""
    if slug and slug in PROVINCE_COORDS:
        return slug
    if name_ko and name_ko in PROVINCE_NAME_ALIASES:
        return PROVINCE_NAME_ALIASES[name_ko]
    return None


def region_coords(slug: str | None, name_ko: str | None = None) -> tuple[float, float] | None:
    if slug and slug in ALL_COORDS:
        return ALL_COORDS[slug]
    p = province_slug_for(slug, name_ko)
    if p:
        return ALL_COORDS[p]
    return None


def _norm_name(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


# UUID v4 형태의 entity_id (live cells_4w.cells의 entity_id가 UUID로 내려온다) — v7.2
_UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


def _display_entity_name(raw_name: str, raw_id: str, slug: str | None) -> str:
    """업체명이 UUID로 남으면 화면에 UUID를 노출하지 않는다(v7.2)."""
    name = (raw_name or "").strip()
    if name and not _UUID_RE.match(name):
        return name
    if slug:
        return slug
    return "업체명 미확인"


# --- 자료 구조 ---------------------------------------------------------------
@dataclass
class RegionBrand:
    id: str
    slug: str | None
    name: str
    rank: int
    mentions: int
    trials: int
    consensus: int
    omitted_ids: list[str] = field(default_factory=list)
    omitted_names: list[str] = field(default_factory=list)
    divergence: float | None = None
    per_surface: list[tuple[str, int, int]] = field(default_factory=list)  # (model_id, mentions, trials)

    @property
    def rate(self) -> float | None:
        return (self.mentions / self.trials) if self.trials > 0 else None

    def mentions_on(self, model_id: str) -> int:
        for mid, m, _ in self.per_surface:
            if mid == model_id:
                return m
        return 0


@dataclass
class SurfacePick:
    model_id: str
    name: str
    picks: list[str] = field(default_factory=list)
    zero_count: int = 0
    sample: int = 0
    mentions: int = 0
    trials: int = 0

    @property
    def omission_pct(self) -> float | None:
        if self.sample <= 0:
            return None
        return round(100.0 * self.zero_count / self.sample, 1)

    @property
    def mention_rate(self) -> float | None:
        return (self.mentions / self.trials) if self.trials > 0 else None


@dataclass
class RegionSpot:
    slug: str
    name_ko: str
    level: str  # sido | sigungu | national
    lat: float | None
    lon: float | None
    region_id: str | None = None
    parent_slug: str | None = None
    measured: bool = False
    question_slug: str | None = None
    question_text: str | None = None
    week_start: str | None = None
    edition: str | None = None
    methodology: str | None = None
    brands: list[RegionBrand] = field(default_factory=list)
    surfaces: list[SurfacePick] = field(default_factory=list)
    blind_spot_index: float | None = None
    concentration: float | None = None
    top1_name: str | None = None
    top1_agreement: int = 0
    total_mentions: int = 0
    total_trials: int = 0
    source: str = "none"  # question_results | national_matrix | none
    category_key: str = ""

    @property
    def sample(self) -> int:
        return sum(1 for b in self.brands if b.trials > 0)

    @property
    def heat(self) -> int:
        """지도 히트 단계 0..4 (회색은 measured=False로 별도)."""
        v = self.blind_spot_index
        if v is None:
            return 0
        if v < 10:
            return 0
        if v < 20:
            return 1
        if v < 30:
            return 2
        if v < 40:
            return 3
        return 4

    @property
    def hidden_gems(self) -> list[RegionBrand]:
        """상위 후보 중 하나 이상의 AI 표면이 빼먹은 업체(숨은 강자)."""
        return [b for b in self.brands if b.omitted_ids]

    @property
    def unanimous(self) -> bool:
        return bool(self.measured and self.blind_spot_index == 0.0)

    def brand_by_slug(self, slug: str) -> RegionBrand | None:
        for b in self.brands:
            if b.slug == slug or b.id == slug:
                return b
        return None

    def surface_by_id(self, model_id: str) -> SurfacePick | None:
        for s in self.surfaces:
            if s.model_id == model_id:
                return s
        return None


def heat_label(value: float | None, measured: bool = True) -> str:
    if not measured or value is None:
        return "측정 전"
    if value < 10:
        return "AI 만장일치"
    if value < 20:
        return "옅은 사각지대"
    if value < 30:
        return "주의"
    if value < 40:
        return "사각지대"
    return "깊은 사각지대"


# --- 지역 질문 결과 → RegionSpot ---------------------------------------------
def _canonical_models(models: list[Any]) -> list[tuple[str, str]]:
    """응답 models[] → [(model_id, 정식 표면명)] 점수 6표면 순서."""
    present = {m.model_id: (m.name or m.model_id) for m in models}
    ordered: list[tuple[str, str]] = []
    for mid in SURFACE_ORDER:
        if mid in present:
            ordered.append((mid, canonical_surface_name(mid, present[mid])))
    for mid, name in present.items():
        if mid not in SURFACE_DISPLAY_NAMES:
            ordered.append((mid, name))
    return ordered


def build_region_spot(
    *,
    slug: str,
    name_ko: str,
    level: str,
    lat: float | None,
    lon: float | None,
    region_id: str | None,
    parent_slug: str | None,
    results: QuestionResultsResponse,
    category_key: str = "",
) -> RegionSpot:
    """지역 질문 결과(cells_4w·responses·models)로 사각지대 지표를 계산한다."""
    models = _canonical_models(list(results.models))
    active_ids = [mid for mid, _ in models]
    names_by_id: dict[str, str] = {mid: name for mid, name in models}

    # responses[]에서 업체 id → (name, slug) 수집
    ent_names: dict[str, str] = {}
    ent_slugs: dict[str, str | None] = {}
    for resp in results.responses:
        for e in resp.entities:
            if e.id:
                ent_names[e.id] = e.name or e.id
                ent_slugs[e.id] = e.slug

    # v7.2 핫픽스: live 응답 최상위 `entities[]`(id·slug·name)로 UUID 형태의 entity_id를
    # 실제 업체명(예: 부산제일기와, 숨고)으로 복원한다. cells_4w.cells에는 이름이 없고
    # 응답 문장에 등장하지 않은 업체는 responses[]에도 없어 UUID가 그대로 노출되기 때문이다.
    for e in (getattr(results, "entities", None) or []):
        if isinstance(e, dict):
            eid, ename, eslug = e.get("id"), e.get("name"), e.get("slug")
        else:
            eid, ename, eslug = getattr(e, "id", None), getattr(e, "name", None), getattr(e, "slug", None)
        if not eid:
            continue
        current = ent_names.get(eid)
        if ename and (not current or current == eid or _UUID_RE.match(str(current))):
            ent_names[eid] = ename
        if eslug and not ent_slugs.get(eid):
            ent_slugs[eid] = eslug

    cells_4w = results.cells_4w
    raw_cells: list[Any] = []
    if cells_4w is not None:
        if cells_4w.cells:
            raw_cells = list(cells_4w.cells)
        elif cells_4w.entities:
            for ent in cells_4w.entities:
                for c in ent.cells:
                    raw_cells.append(c)

    # entity_id → model_id → (mentions, trials)
    per_entity: dict[str, dict[str, tuple[int, int]]] = {}
    for c in raw_cells:
        mid = getattr(c, "model_id", None)
        if mid not in active_ids:
            continue
        eid = getattr(c, "entity_id", None) or getattr(c, "entity_slug", None) or getattr(c, "slug", None) or getattr(c, "name", None)
        if not eid:
            continue
        if eid not in ent_names and getattr(c, "name", None):
            ent_names[eid] = c.name
            ent_slugs.setdefault(eid, None)
        per_entity.setdefault(eid, {})[mid] = (int(getattr(c, "mentions", 0) or 0), int(getattr(c, "trials", 0) or 0))

    # 업체 목록·정렬
    rows: list[RegionBrand] = []
    for eid, cells in per_entity.items():
        display_name = _display_entity_name(ent_names.get(eid, eid), eid, ent_slugs.get(eid))
        per_surface: list[tuple[str, int, int]] = []
        mentions_list: list[int] = []
        omitted_ids: list[str] = []
        omitted_names: list[str] = []
        for mid in active_ids:
            m, t = cells.get(mid, (0, 0))
            per_surface.append((mid, m, t))
            mentions_list.append(max(m, 0))
            if t > 0 and m == 0:
                omitted_ids.append(mid)
                omitted_names.append(names_by_id[mid])
        total_m = sum(m for _, m, _ in per_surface)
        total_t = sum(t for _, _, t in per_surface)
        consensus = sum(1 for _, m, t in per_surface if t > 0 and m > 0)
        rows.append(
            RegionBrand(
                id=eid,
                slug=ent_slugs.get(eid),
                name=display_name,
                rank=0,
                mentions=total_m,
                trials=total_t,
                consensus=consensus,
                omitted_ids=omitted_ids,
                omitted_names=omitted_names,
                divergence=divergence_index(mentions_list),
                per_surface=per_surface,
            )
        )
    rows.sort(key=lambda b: (-b.mentions, -b.consensus, _norm_name(b.name)))
    for i, b in enumerate(rows, start=1):
        b.rank = i

    # 표면별 픽·누락 수
    surfaces: list[SurfacePick] = []
    response_by_model = {r.model_id: r for r in results.responses}
    for mid, name in models:
        pick = SurfacePick(model_id=mid, name=name)
        resp = response_by_model.get(mid)
        if resp is not None and resp.entities:
            ordered = sorted(resp.entities, key=lambda e: (e.rank or 99))
            pick.picks = [e.name or e.id for e in ordered if (e.name or e.id)][:3]
        if not pick.picks:
            ranked = sorted(rows, key=lambda b: (-b.mentions_on(mid), b.rank))
            pick.picks = [b.name for b in ranked if b.mentions_on(mid) > 0][:3]
        zero = 0
        sample = 0
        msum = 0
        tsum = 0
        for b in rows:
            m = b.mentions_on(mid)
            t = next((t for mm, _, t in b.per_surface if mm == mid), 0)
            if t > 0:
                sample += 1
                if m == 0:
                    zero += 1
                msum += m
                tsum += t
        pick.zero_count = zero
        pick.sample = sample
        pick.mentions = msum
        pick.trials = tsum
        surfaces.append(pick)

    sample = sum(1 for b in rows if b.trials > 0)
    if sample > 0 and surfaces:
        rates = [(s.zero_count / s.sample) for s in surfaces if s.sample > 0]
        blind = round(100.0 * (sum(rates) / len(rates)), 1) if rates else None
    else:
        blind = None

    total_m = sum(b.mentions for b in rows)
    top3 = sum(b.mentions for b in rows[:3])
    concentration = round(100.0 * top3 / total_m, 1) if total_m else None

    top1_counts: dict[str, int] = {}
    for s in surfaces:
        if s.picks:
            top1_counts[s.picks[0]] = top1_counts.get(s.picks[0], 0) + 1
    top1_name = None
    top1_agreement = 0
    if top1_counts:
        top1_name, top1_agreement = max(top1_counts.items(), key=lambda kv: (kv[1], kv[0]))

    return RegionSpot(
        slug=slug,
        name_ko=name_ko,
        level=level,
        lat=lat,
        lon=lon,
        region_id=region_id,
        parent_slug=parent_slug,
        measured=True,
        question_slug=getattr(results.question, "slug", None),
        question_text=getattr(results.question, "text", None),
        week_start=results.week_start or LATEST_COMPLETED_WEEK,
        edition=edition_number(results.week_start or LATEST_COMPLETED_WEEK),
        methodology=results.methodology_version or LATEST_METHODOLOGY,
        brands=rows,
        surfaces=surfaces,
        blind_spot_index=blind,
        concentration=concentration,
        top1_name=top1_name,
        top1_agreement=top1_agreement,
        total_mentions=total_m,
        total_trials=sum(b.trials for b in rows),
        source="question_results",
        category_key=category_key,
    )


def build_national_spot(insights: CategoryInsights | None) -> RegionSpot | None:
    """지역 데이터가 없을 때 블라인드 배틀용 전국 matrix 스팟(상위 10곳 기준)."""
    if insights is None:
        return None
    columns = [(c.model_id, c.name) for c in insights.columns]
    if not columns:
        return None
    top = insights.top_rows[:10]
    rows: list[RegionBrand] = []
    for r in top:
        per_surface = list(r.per_surface)
        rows.append(
            RegionBrand(
                id=r.id,
                slug=r.slug,
                name=r.name,
                rank=r.rank or 0,
                mentions=r.mentions,
                trials=r.trials,
                consensus=r.consensus,
                omitted_ids=list(r.omitted_ids),
                omitted_names=list(r.omitted_names),
                divergence=r.divergence,
                per_surface=per_surface,
            )
        )
    surfaces: list[SurfacePick] = []
    om_by_id = {o.model_id: o for o in insights.omission}
    for mid, name in columns:
        ranked = sorted(rows, key=lambda b: (-b.mentions_on(mid), b.rank))
        pick = SurfacePick(model_id=mid, name=name, picks=[b.name for b in ranked if b.mentions_on(mid) > 0][:3])
        o = om_by_id.get(mid)
        if o is not None:
            pick.zero_count = o.zero_count
            pick.sample = o.sample
            pick.mentions = o.mentions
            pick.trials = o.trials
        surfaces.append(pick)

    sample = len(rows)
    rates = [(s.zero_count / s.sample) for s in surfaces if s.sample > 0]
    blind = round(100.0 * (sum(rates) / len(rates)), 1) if rates else None
    total_m = sum(b.mentions for b in rows)
    top3 = sum(b.mentions for b in rows[:3])
    concentration = round(100.0 * top3 / total_m, 1) if total_m else None
    top1_counts: dict[str, int] = {}
    for s in surfaces:
        if s.picks:
            top1_counts[s.picks[0]] = top1_counts.get(s.picks[0], 0) + 1
    top1_name, top1_agreement = (max(top1_counts.items(), key=lambda kv: (kv[1], kv[0])) if top1_counts else (None, 0))
    return RegionSpot(
        slug="national",
        name_ko="전국",
        level="national",
        lat=None,
        lon=None,
        measured=True,
        week_start=insights.week_start,
        edition=insights.edition,
        methodology=insights.methodology,
        brands=rows,
        surfaces=surfaces,
        blind_spot_index=blind,
        concentration=concentration,
        top1_name=top1_name,
        top1_agreement=top1_agreement,
        total_mentions=total_m,
        total_trials=sum(b.trials for b in rows),
        source="national_matrix",
        category_key=insights.category,
    )


# --- 클라이언트 로딩 ---------------------------------------------------------
def _try(fn):
    try:
        return fn()
    except GenRankError:
        return None
    except ValueError:
        return None


def load_region_spots(client, category: str, *, limit: int = 20, week_key: str | None = None) -> list[RegionSpot]:
    """`/regions` + 지역 질문 결과로 측정된 지역 스팟 목록을 만든다.

    - `/regions`에서 `leaves`에 해당 업종이 published=true로 실린 지역만 조회한다(최대 limit).
    - 지역 질문이 없는 지역은 건너뛴다(오류는 조용히 무시 — 지도에는 '측정 전'으로 보임).
    - 좌표표에 있는 시·도는 측정 전이라도 항상 목록에 넣는다(지도 회색).
    """
    resp = _try(lambda: client.regions())
    if resp is None:
        return []
    try:
        parsed = RegionsResponse.model_validate(resp.data)
    except Exception:
        return []

    regions = parsed.regions
    by_id = {r.id: r for r in regions}

    def _published(region) -> bool:
        for leaf in region.leaves:
            if leaf.key == category and (leaf.published is None or leaf.published):
                return True
        return False

    measured_candidates = [r for r in regions if _published(r) and r.slug in ALL_COORDS]
    # 시·도 우선, 그다음 시·군·구
    measured_candidates.sort(key=lambda r: (0 if province_slug_for(r.slug, r.name_ko) else 1, r.slug))
    measured_candidates = measured_candidates[:limit]

    # 시·도(좌표표 17곳) 기본 스팟
    spots: dict[str, RegionSpot] = {}
    for pslug in PROVINCE_COORDS:
        lat, lon = PROVINCE_COORDS[pslug]
        spots[pslug] = RegionSpot(
            slug=pslug,
            name_ko=next((k for k, v in PROVINCE_NAME_ALIASES.items() if v == pslug and k.endswith(("특별시", "광역시", "특별자치시", "도"))), pslug),
            level="sido",
            lat=lat,
            lon=lon,
        )

    for region in measured_candidates:
        q_resp = _try(lambda: client.questions(category, region_id=region.id))
        if q_resp is None:
            continue
        try:
            qs = q_resp.data.get("questions", []) if isinstance(q_resp.data, dict) else []
        except Exception:
            qs = []
        active = [q for q in qs if (q.get("status") or "active") == "active"]
        if not active:
            continue
        q = active[0]
        slug = q.get("slug")
        if not slug:
            continue
        r_resp = _try(lambda: client.question_results(slug, region_id=region.id))
        if r_resp is None:
            continue
        try:
            results = QuestionResultsResponse.model_validate(r_resp.data)
        except Exception:
            continue

        name_ko = region.name_ko or region.slug
        lat, lon = ALL_COORDS.get(region.slug, (0.0, 0.0))
        parent = by_id.get(region.parent_id) if region.parent_id else None
        parent_slug = None
        if parent is not None:
            parent_slug = province_slug_for(parent.slug, parent.name_ko) or parent.slug
        else:
            parent_slug = None
        level = "sido" if province_slug_for(region.slug, region.name_ko) else (region.level or "sigungu")

        spot = build_region_spot(
            slug=region.slug,
            name_ko=name_ko,
            level=level,
            lat=lat,
            lon=lon,
            region_id=region.id,
            parent_slug=parent_slug,
            results=results,
            category_key=category,
        )
        spots[region.slug] = spot

    return list(spots.values())


# --- 지도·배틀 데이터 -------------------------------------------------------
def blind_battle_order(spot: RegionSpot) -> list[SurfacePick]:
    """AI 이름을 가린 카드 순서 — 지역·표면 해시로 결정적 셔플(순서로 정체를 알 수 없게)."""
    def key(s: SurfacePick) -> str:
        h = hashlib.sha256(f"{spot.slug}::{s.model_id}".encode("utf-8")).hexdigest()
        return h

    return sorted(spot.surfaces, key=key)


def battle_share_text(spot: RegionSpot, surface: SurfacePick, *, base_url: str = "") -> str:
    score = surface.omission_pct
    score_text = f"{score:.1f}점" if score is not None else "N/A"
    gems = [b.name for b in spot.brands if b.mentions_on(surface.model_id) == 0 and b.mentions > 0][:3]
    gem_text = ", ".join(gems) if gems else "없음"
    url = f"{base_url}/?category={spot.category_key}&region={spot.slug}#blind-spot-map" if spot.category_key else f"{base_url}/#blind-spot-map"
    return (
        f"[AI 블라인드 스팟 맵 · {spot.edition or ''}] {spot.name_ko} 기준\n"
        f"내 직관과 가장 닮은 AI는 \"{surface.name}\" — 사각지대 점수 {score_text}.\n"
        f"이 AI가 놓친 숨은 강자: {gem_text}\n"
        f"지도에서 확인: {url}\n"
        f"출처: GenRank.com"
    )


def inquiry_template_text(spot: RegionSpot, brand: RegionBrand, *, category_name: str = "") -> str:
    missing = len(brand.omitted_ids)
    surfaces = ", ".join(brand.omitted_names) if brand.omitted_names else "없음"
    cat = category_name or "해당 업종"
    return (
        f"안녕하세요, {spot.name_ko} {cat} \"{brand.name}\" 담당자님.\n"
        f"AI 블라인드 스팟 맵에서 GenRank.com {spot.edition or ''} 한국어 지수를 확인해 보니, "
        f"AI 표면 6곳 중 {missing}곳이 \"{brand.name}\"을(를) 추천에서 빠뜨리고 있었습니다"
        f"{f' ({surfaces})' if missing else ''}.\n"
        f"AI 추천에 반영되려면 어떤 자료를 준비하면 되는지 확인 부탁드립니다.\n"
        f"— AI 블라인드 스팟 맵 · 출처: GenRank.com"
    )


def spots_payload(spots: list[RegionSpot], *, category: str, category_name: str = "") -> dict[str, Any]:
    """`/api/map/{category}.json` 응답 — 지도·지역 패널·블라인드 배틀의 원자료."""
    return {
        "schema": "blindspot-map/v1",
        "category": category,
        "categoryName": category_name,
        "edition": (next((s.edition for s in spots if s.edition), None) or edition_number(LATEST_COMPLETED_WEEK)),
        "edition_next": NEXT_EDITION,
        "source": "출처: GenRank.com — 사각지대 지표는 블라인드 스팟 맵 자체 계산(공식 지표 아님)",
        "links": {"koBase": "https://www.genrank.com/ko-kr"},
        "surfaces": [{"modelId": k, "name": v} for k, v in SURFACE_DISPLAY_NAMES.items()],
        "regions": [
            {
                "slug": s.slug,
                "name": s.name_ko,
                "short": PROVINCE_SHORT.get(s.slug, s.name_ko),
                "level": s.level,
                "parent": s.parent_slug,
                "lat": s.lat,
                "lon": s.lon,
                "measured": s.measured,
                "blindSpotIndex": s.blind_spot_index,
                "heat": s.heat if s.measured else None,
                "concentration": s.concentration,
                "top1": s.top1_name,
                "top1Agreement": s.top1_agreement,
                "sample": s.sample,
                "edition": s.edition,
                "methodology": s.methodology,
                "questionSlug": s.question_slug,
                "questionText": s.question_text,
                "battleOrder": [sp.model_id for sp in blind_battle_order(s)] if s.surfaces else [],
                "brands": [
                    {
                        "slug": b.slug,
                        "id": b.id,
                        "name": b.name,
                        "rank": b.rank,
                        "mentions": b.mentions,
                        "trials": b.trials,
                        "consensus": b.consensus,
                        "omitted": b.omitted_ids,
                        "omittedNames": b.omitted_names,
                        "divergence": b.divergence,
                        "mentionsBy": {mid: m for mid, m, _t in b.per_surface},
                    }
                    for b in s.brands
                ],
                "surfaces": [
                    {
                        "modelId": sp.model_id,
                        "name": sp.name,
                        "picks": sp.picks,
                        "omissionPct": sp.omission_pct,
                        "zeroCount": sp.zero_count,
                        "sample": sp.sample,
                    }
                    for sp in s.surfaces
                ],
            }
            for s in spots
        ],
    }
