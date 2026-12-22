"""교차 통계·이상 탐지 지표 — 실측 2026-52 응답에서만 정직하게 계산한다.

지표 정의(모두 블라인드 스팟 맵 자체 계산, GenRank.com 공식 지표 아님):

1. 합의 괴리 지수(D, Disagreement / Entropy Index)
   - 6개 점수 표면의 언급 비중 p_i = mentions_i / Σ mentions 로 정규화 엔트로피 H를 구하고
     D = 100 × (1 − H / ln 6)
   - 0에 가까우면 6곳에 고루 퍼짐(합의 균형), 100에 가까우면 한두 곳에 쏠림(합의 괴리).
   - 총 언급 0이면 계산하지 않는다(None → 화면 N/A).

2. 표면 누락 편향(Surface Omission Bias)
   - 카테고리 상위 N곳(기본 10곳) 중 각 AI 표면에서 mentions == 0 인 업체 수.
   - "최상위권인데 특정 AI 1~2곳에서만 사라지는 사각지대"를 드러낸다.

3. 카테고리 분위수(percentile) · 순위 분산(span)
   - percentile = 100 × rank / total (작을수록 상위). total·rank가 없으면 None.
   - span = 4주 순위의 (최대 − 최소). 이력이 2주 미만이면 None.

4. 주간 합의 균열 신호(Fracture signal)
   - 직전 주 대비 점수 증감률 Δscore(%)와 순위 변화 Δrank(양수 = 하락)로 등급화.
   - 합의 균열 경보(fracture): Δscore ≤ −10% 또는 순위 2계단 이상 하락
   - 주의 관찰(watch): Δscore ≤ −3% 또는 순위 1계단 하락
   - 확산 급등(rising): Δscore ≥ +10% 또는 순위 2계단 이상 상승
   - 안정(stable): 그 밖. 이력이 없으면 unknown.
   - 주별 표면별 언급 수치는 API v2에 없으므로, 주간 신호는 점수·순위 드리프트로 계산하고
     표면 쏠림(괴리 지수·누락 표면)은 4주 창 matrix로 계산한다(두 축을 함께 본다).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from ..config import LATEST_COMPLETED_WEEK, LATEST_METHODOLOGY, canonical_surface_name, edition_number
from ..genrank.errors import GenRankError
from ..genrank.types import HistoryResponse, MatrixResponse, RankingsResponse

# --- 신호 임계값 (한 곳에 모음) ---------------------------------------------
FRACTURE_SCORE_DROP_PCT = 10.0
FRACTURE_RANK_DROP = 2
WATCH_SCORE_DROP_PCT = 3.0
RISING_SCORE_GAIN_PCT = 10.0
RISING_RANK_GAIN = 2
MIN_WEEKLY_POINTS = 2

SIGNAL_LABELS = {
    "fracture": "합의 균열 경보",
    "watch": "주의 관찰",
    "rising": "확산 급등",
    "stable": "안정",
    "unknown": "이력 부족",
}
SIGNAL_ORDER = {"fracture": 0, "watch": 1, "rising": 2, "stable": 3, "unknown": 4}


# --- 순수 함수 --------------------------------------------------------------
def normalized_entropy(mentions: list[int]) -> float | None:
    """표면별 언급 수 → 정규화 엔트로피 H ∈ [0, 1]. 총 언급 0이면 None."""
    total = sum(m for m in mentions if m and m > 0)
    if total <= 0 or len(mentions) <= 1:
        return None
    h = 0.0
    for m in mentions:
        if m and m > 0:
            p = m / total
            h -= p * math.log(p)
    return h / math.log(len(mentions))


def divergence_index(mentions: list[int]) -> float | None:
    """합의 괴리 지수 D = 100 × (1 − H/ln n). 반올림 1자리. 계산 불가 시 None."""
    h = normalized_entropy(mentions)
    if h is None:
        return None
    return round(100.0 * (1.0 - h), 1)


def divergence_label(value: float | None) -> str:
    if value is None:
        return "N/A"
    if value < 10.0:
        return "고른 합의"
    if value < 20.0:
        return "약한 쏠림"
    if value < 40.0:
        return "쏠림"
    return "강한 쏠림"


def rank_percentile(rank: int | None, total: int | None) -> float | None:
    """상위 백분위(작을수록 상위). rank·total이 없으면 None."""
    if rank is None or not total or total <= 0 or rank <= 0:
        return None
    return round(100.0 * rank / total, 1)


def rank_span(ranks: list[int | None]) -> int | None:
    vals = [r for r in ranks if r is not None]
    if len(vals) < 2:
        return None
    return max(vals) - min(vals)


def signal_for(delta_score_pct: float | None, delta_rank: int | None) -> str:
    """주간 드리프트 → 신호 등급. delta_rank 양수 = 순위 하락."""
    if delta_score_pct is None and delta_rank is None:
        return "unknown"
    if (delta_score_pct is not None and delta_score_pct <= -FRACTURE_SCORE_DROP_PCT) or (
        delta_rank is not None and delta_rank >= FRACTURE_RANK_DROP
    ):
        return "fracture"
    if (delta_score_pct is not None and delta_score_pct <= -WATCH_SCORE_DROP_PCT) or (
        delta_rank is not None and delta_rank >= 1
    ):
        return "watch"
    if (delta_score_pct is not None and delta_score_pct >= RISING_SCORE_GAIN_PCT) or (
        delta_rank is not None and delta_rank <= -RISING_RANK_GAIN
    ):
        return "rising"
    return "stable"


def signal_label(signal: str) -> str:
    return SIGNAL_LABELS.get(signal, signal)


# --- 자료 구조 --------------------------------------------------------------
@dataclass
class SurfaceColumn:
    model_id: str
    name: str
    weight: float | None = None


@dataclass
class BrandRow:
    id: str
    slug: str | None
    name: str
    rank: int | None
    score: float | None
    previous_rank: int | None
    pinned: bool = False
    mentions: int = 0
    trials: int = 0
    per_surface: list[tuple[str, int, int]] = field(default_factory=list)  # (model_id, mentions, trials)
    consensus: int = 0
    omitted_ids: list[str] = field(default_factory=list)
    omitted_names: list[str] = field(default_factory=list)
    divergence: float | None = None
    weekly: list[dict[str, Any]] = field(default_factory=list)  # [{week_start, rank, score}]
    delta_score_pct: float | None = None
    delta_rank: int | None = None
    span: int | None = None
    signal: str = "unknown"
    percentile: float | None = None

    @property
    def signal_label(self) -> str:
        return signal_label(self.signal)

    @property
    def rate(self) -> float | None:
        return (self.mentions / self.trials) if self.trials > 0 else None


@dataclass
class SurfaceOmission:
    model_id: str
    name: str
    weight: float | None
    zero_count: int
    sample: int
    mentions: int
    trials: int
    rate: float | None

    @property
    def zero_ratio(self) -> float | None:
        return (self.zero_count / self.sample) if self.sample else None


@dataclass
class CategoryInsights:
    category: str
    category_name: str | None
    week_start: str
    edition: str
    methodology: str
    total_brands: int | None = None
    sample_size: int = 0
    window_from: str | None = None
    window_to: str | None = None
    weeks: int | None = None
    columns: list[SurfaceColumn] = field(default_factory=list)
    rows: list[BrandRow] = field(default_factory=list)
    omission: list[SurfaceOmission] = field(default_factory=list)
    pinned: BrandRow | None = None
    source: str = "matrix"
    fixture_mode: bool = False

    # --- 파생 요약 ---
    @property
    def ranked_rows(self) -> list[BrandRow]:
        return [r for r in self.rows if not r.pinned and r.rank is not None]

    @property
    def top_rows(self) -> list[BrandRow]:
        return sorted(self.ranked_rows, key=lambda r: r.rank or 10**9)

    @property
    def signal_rows(self) -> list[BrandRow]:
        return sorted(
            [r for r in self.ranked_rows if r.signal in {"fracture", "watch", "rising"}],
            key=lambda r: (SIGNAL_ORDER.get(r.signal, 9), r.rank or 10**9),
        )

    def count_signal(self, signal: str) -> int:
        return sum(1 for r in self.ranked_rows if r.signal == signal)

    @property
    def fracture_count(self) -> int:
        return self.count_signal("fracture")

    @property
    def fracture_index(self) -> float | None:
        known = [r for r in self.ranked_rows if r.signal != "unknown"]
        if not known:
            return None
        return round(100.0 * sum(1 for r in known if r.signal == "fracture") / len(known), 1)

    @property
    def mean_divergence(self) -> float | None:
        vals = [r.divergence for r in self.ranked_rows if r.divergence is not None]
        if not vals:
            return None
        return round(sum(vals) / len(vals), 1)

    @property
    def max_omission(self) -> SurfaceOmission | None:
        cands = [o for o in self.omission if o.sample > 0]
        if not cands:
            return None
        return max(cands, key=lambda o: (o.zero_count, -(o.rate or 0)))

    @property
    def top5_omitted(self) -> list[BrandRow]:
        return [r for r in self.top_rows if (r.rank or 99) <= 5 and r.omitted_ids]

    def row_for(self, slug: str | None, entity_id: str | None = None) -> BrandRow | None:
        for r in self.rows:
            if slug and r.slug == slug:
                return r
            if entity_id and r.id == entity_id:
                return r
        return None


# --- 응답 → 인사이트 --------------------------------------------------------
def _try(fn):
    try:
        return fn()
    except GenRankError:
        return None
    except ValueError:
        return None


def _mean_or_none(values: list[float]) -> float | None:
    return (sum(values) / len(values)) if values else None


def build_insights(
    *,
    category: str,
    rankings: RankingsResponse | None,
    matrix: MatrixResponse | None,
    history: HistoryResponse | None,
    pin: str | None = None,
    methodology: str | None = None,
    fixture_mode: bool = False,
) -> CategoryInsights | None:
    """파싱된 응답 3개로 지표를 조립한다. matrix가 없으면 None(계산 불가)."""
    if matrix is None:
        return None

    columns: list[SurfaceColumn] = []
    for s in matrix.surfaces:
        if s.role and s.role != "scored":
            continue
        columns.append(SurfaceColumn(model_id=s.model_id, name=canonical_surface_name(s.model_id, s.name), weight=s.weight))
    if not columns:
        columns = [SurfaceColumn(model_id=s.model_id, name=canonical_surface_name(s.model_id, s.name), weight=s.weight) for s in matrix.surfaces]

    total_brands: int | None = rankings.total if rankings and rankings.total else None
    week_start = (
        (rankings.week_start if rankings else None)
        or (matrix.window.to_week if matrix.window else None)
        or LATEST_COMPLETED_WEEK
    )
    category_name = (
        (matrix.category.name_ko if matrix.category else None)
        or (rankings.category.name_ko if rankings and rankings.category else None)
    )

    # 순위 응답 맵 (점수·이전 주 순위·전체 규모)
    rank_map: dict[str, Any] = {}
    if rankings is not None:
        for row in rankings.rankings:
            rank_map[row.id] = row
            if row.slug:
                rank_map[f"slug:{row.slug}"] = row

    # 주별 이력 맵
    hist_weeks: list[str] = [w.week_start for w in (history.weeks if history else [])]
    hist_points: dict[str, dict[str, tuple[int | None, float | None]]] = {}
    if history is not None:
        for p in history.points:
            if not p.entity_id or not p.week_start:
                continue
            hist_points.setdefault(p.entity_id, {})[p.week_start] = (p.rank, p.score)

    rows: list[BrandRow] = []
    pinned_row: BrandRow | None = None
    for mrow in matrix.rows:
        if mrow.rank is None and not mrow.pinned:
            continue
        cells = {c.model_id: c for c in mrow.cells}
        per_surface: list[tuple[str, int, int]] = []
        mentions_list: list[int] = []
        omitted_ids: list[str] = []
        omitted_names: list[str] = []
        for col in columns:
            cell = cells.get(col.model_id)
            m = cell.mentions if cell else 0
            t = cell.trials if cell else 0
            per_surface.append((col.model_id, m, t))
            mentions_list.append(max(m, 0))
            if t > 0 and m == 0:
                omitted_ids.append(col.model_id)
                omitted_names.append(col.name)
        total_mentions = sum(v for _, v, _ in per_surface)
        total_trials = sum(t for _, _, t in per_surface)
        consensus = sum(1 for _, v, t in per_surface if t > 0 and v > 0)

        rrow = rank_map.get(mrow.id) or (rank_map.get(f"slug:{mrow.slug}") if mrow.slug else None)
        score = (float(rrow.score) if rrow is not None and rrow.score is not None else None)
        prev_rank = rrow.previous_rank if rrow is not None else None
        rank = mrow.rank if mrow.rank is not None else (rrow.rank if rrow is not None else None)

        # 주별 시리즈: history 최상위 points(실측) 우선, 없으면 이력 엔티티 points
        series_map = hist_points.get(mrow.id) or hist_points.get(str(mrow.slug)) or {}
        if not series_map:
            for h in (history.entities if history else []):
                if h.id == mrow.id or (mrow.slug and h.slug == mrow.slug):
                    series_map = {p.week_start: (p.rank, p.score) for p in h.points}
                    break
        weeks_sorted = sorted(series_map)
        weekly = [
            {"week_start": w, "rank": series_map[w][0], "score": series_map[w][1]}
            for w in weeks_sorted
        ]

        delta_score_pct: float | None = None
        delta_rank: int | None = None
        span: int | None = None
        signal = "unknown"
        if len(weekly) >= MIN_WEEKLY_POINTS:
            cur = weekly[-1]
            prev = weekly[-2]
            if cur.get("score") is not None and prev.get("score") not in (None, 0):
                delta_score_pct = round(100.0 * (cur["score"] - prev["score"]) / prev["score"], 1)
            if cur.get("rank") is not None and prev.get("rank") is not None:
                delta_rank = int(cur["rank"]) - int(prev["rank"])
            span = rank_span([w.get("rank") for w in weekly])
            signal = signal_for(delta_score_pct, delta_rank)
            if score is None and cur.get("score") is not None:
                score = float(cur["score"])
            if rank is None and cur.get("rank") is not None:
                rank = int(cur["rank"])

        row = BrandRow(
            id=mrow.id,
            slug=mrow.slug,
            name=mrow.name or mrow.id,
            rank=rank,
            score=score,
            previous_rank=prev_rank,
            pinned=bool(mrow.pinned),
            mentions=total_mentions,
            trials=total_trials,
            per_surface=per_surface,
            consensus=consensus,
            omitted_ids=omitted_ids,
            omitted_names=omitted_names,
            divergence=divergence_index(mentions_list),
            weekly=weekly,
            delta_score_pct=delta_score_pct,
            delta_rank=delta_rank,
            span=span,
            signal=signal,
            percentile=rank_percentile(rank, total_brands),
        )
        rows.append(row)
        if row.pinned or (pin and (row.id == pin or (row.slug and row.slug == pin))):
            pinned_row = pinned_row or row

    # 핀 행이 matrix.rows에 없으면 pin 응답 자체가 pinned 행으로 내려온 경우만 잡는다
    ranked = [r for r in rows if not r.pinned and r.rank is not None]

    # 표면 누락 편향: 상위 N(기본 10)곳 기준
    omission: list[SurfaceOmission] = []
    for col in columns:
        zero = 0
        m_sum = 0
        t_sum = 0
        for r in ranked:
            cell = next((c for c in r.per_surface if c[0] == col.model_id), None)
            if cell is None:
                continue
            m_sum += cell[1]
            t_sum += cell[2]
            if cell[2] > 0 and cell[1] == 0:
                zero += 1
        omission.append(
            SurfaceOmission(
                model_id=col.model_id,
                name=col.name,
                weight=col.weight,
                zero_count=zero,
                sample=len(ranked),
                mentions=m_sum,
                trials=t_sum,
                rate=(m_sum / t_sum) if t_sum > 0 else None,
            )
        )

    window_weeks = None
    if matrix.window and matrix.window.weeks:
        window_weeks = matrix.window.weeks
    elif matrix.window and matrix.window.from_week and matrix.window.to_week:
        try:
            from datetime import date as _date

            start = _date.fromisoformat(matrix.window.from_week)
            end = _date.fromisoformat(matrix.window.to_week)
            window_weeks = (end - start).days // 7 + 1
        except ValueError:
            window_weeks = None

    return CategoryInsights(
        category=category,
        category_name=category_name,
        week_start=week_start,
        edition=edition_number(week_start),
        methodology=methodology or (rankings.methodology_version if rankings else None) or LATEST_METHODOLOGY,
        total_brands=total_brands,
        sample_size=len(ranked),
        window_from=matrix.window.from_week if matrix.window else None,
        window_to=matrix.window.to_week if matrix.window else None,
        weeks=window_weeks,
        columns=columns,
        rows=rows,
        omission=omission,
        pinned=pinned_row,
        source="matrix",
        fixture_mode=fixture_mode,
    )


def insights_payload(ins: CategoryInsights) -> dict[str, Any]:
    """`/api/insights/{category}.json` 응답 — 지표 정의와 함께 실측 계산값을 그대로 싣는다."""
    return {
        "schema": "sixeyes-insights/v1",
        "category": ins.category,
        "categoryName": ins.category_name,
        "week": ins.week_start,
        "edition": ins.edition,
        "methodology": ins.methodology,
        "totalBrands": ins.total_brands,
        "sampleSize": ins.sample_size,
        "window": {"from": ins.window_from, "to": ins.window_to, "weeks": ins.weeks},
        "surfaces": [
            {"modelId": c.model_id, "name": c.name, "weight": c.weight} for c in ins.columns
        ],
        "indices": {
            "meanDivergence": ins.mean_divergence,
            "fractureIndex": ins.fracture_index,
            "fractureCount": ins.fracture_count,
            "watchCount": ins.count_signal("watch"),
            "risingCount": ins.count_signal("rising"),
            "stableCount": ins.count_signal("stable"),
        },
        "omissionBias": [
            {
                "modelId": o.model_id,
                "name": o.name,
                "zeroCount": o.zero_count,
                "sample": o.sample,
                "mentions": o.mentions,
                "trials": o.trials,
                "rate": round(o.rate, 4) if o.rate is not None else None,
                "weight": o.weight,
            }
            for o in ins.omission
        ],
        "brands": [
            {
                "id": r.id,
                "slug": r.slug,
                "name": r.name,
                "rank": r.rank,
                "score": r.score,
                "previousRank": r.previous_rank,
                "pinned": r.pinned,
                "mentions": r.mentions,
                "trials": r.trials,
                "consensus": r.consensus,
                "omitted": r.omitted_ids,
                "divergence": r.divergence,
                "percentile": r.percentile,
                "deltaScorePct": r.delta_score_pct,
                "deltaRank": r.delta_rank,
                "span": r.span,
                "signal": r.signal,
                "weekly": r.weekly,
            }
            for r in ins.rows
        ],
        "definitions": {
            "divergence": "100 × (1 − H/ln6), 6개 점수 표면 언급 비중의 정규화 엔트로피. 0=고른 합의, 100=한 곳 쏠림.",
            "omission": "상위 N곳 중 해당 표면 mentions=0인 업체 수.",
            "percentile": "100 × rank / total.",
            "signal": "직전 주 대비 Δscore ≤ -10% 또는 순위 2계단 하락 = fracture, ≤ -3%·1계단 = watch, ≥ +10%·2계단 상승 = rising.",
        },
        "source": "출처: GenRank.com — 블라인드 스팟 맵 자체 계산(공식 지표 아님)",
    }


def load_insights(
    client,
    category: str,
    *,
    pin: str | None = None,
    week_key: str | None = None,
    now: datetime | None = None,
) -> CategoryInsights | None:
    """클라이언트에서 rankings·matrix·history를 읽어 지표를 계산한다.

    - 호출 실패는 각각 None으로 두고 나머지로 계산한다(matrix 없으면 None).
    - 추가 호출은 3회 이내(rankings, matrix, history)이며 주간 캐시 TTL을 따른다.
    """
    r_resp = _try(lambda: client.rankings(category, limit=100, week_key=week_key))
    m_resp = _try(lambda: client.matrix(category, limit=10, pin=pin, week_key=week_key))
    h_resp = _try(lambda: client.history(category, weeks=8, top=10, week_key=week_key))
    if m_resp is None:
        return None

    rankings = None
    if r_resp is not None:
        try:
            rankings = RankingsResponse.model_validate(r_resp.data)
        except Exception:
            rankings = None
    matrix = None
    try:
        matrix = MatrixResponse.model_validate(m_resp.data)
    except Exception:
        matrix = None
    history = None
    if h_resp is not None:
        try:
            history = HistoryResponse.model_validate(h_resp.data)
        except Exception:
            history = None

    return build_insights(
        category=category,
        rankings=rankings,
        matrix=matrix,
        history=history,
        pin=pin,
        fixture_mode=getattr(client, "source", "live") == "fixture",
    )
