"""AI 표면(6곳) 집계 — matrix/overview models/cells_4w의 구조 차이를 흡수한다.

- matrix `window`에는 `weeks`가 없다 → from_week/to_week로 주 수를 계산 (quirk #2)
- matrix `surfaces[].weight`는 0~100 정수, `/models`는 0~1 실수 (quirk #2)
- 질문 결과 `cells_4w`는 은퇴 표면 2곳을 더한 8표면일 수 있다 → 점수 표면 6곳만 합의 수에 센다 (quirk #3)
- 실서버 `cells_4w.cells`는 `{entity_id, model_id, trials, mentions, ...}` 평탄 배열이다 →
  `entity_id`(또는 slug)로 대상 업체 행만 고르고, 은퇴 표면도 그 업체 행만 모은다 (v2 교차 검증)
- 지역 overview에는 최상위 `models[]`가 없고 `overview.questions[].models[]`에 표면별 수치가 온다 →
  `summarize_overview_models(..., active_ids=...)`가 6점수 표면만 합의 수에 세고 은퇴 표면은 제외한다
- 질문 결과 `models[].collection`은 serpapi 표면도 "api" (quirk #5) — 그대로 표시만 한다
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from ..config import canonical_surface_name
from ..genrank.types import (
    Cell4wEntity,
    Cell4wItem,
    Cells4w,
    EntityModel,
    MatrixResponse,
    ModelInfo,
    QuestionResultsResponse,
)


@dataclass
class SurfaceItem:
    model_id: str
    name: str
    role: str
    trials: int
    mentions: int
    rate: float | None
    weight: float | None = None


@dataclass
class SurfaceSummary:
    available: bool = False
    source: str = "none"  # matrix | overview | question | none
    from_week: str | None = None
    to_week: str | None = None
    weeks: int | None = None
    weight_scale: str | None = None  # matrix100 | models1
    items: list[SurfaceItem] = field(default_factory=list)
    consensus_count: int = 0
    total_trials: int = 0
    total_mentions: int = 0
    excluded: list[SurfaceItem] = field(default_factory=list)
    excluded_reason: str | None = None


def matrix_window_weeks(from_week: str | None, to_week: str | None, reported_weeks: int | None = None) -> int | None:
    """matrix window에 weeks가 없어도 from/to 주 시작일로 주 수를 센다."""
    if reported_weeks:
        return reported_weeks
    if not from_week or not to_week:
        return None
    start = date.fromisoformat(from_week)
    end = date.fromisoformat(to_week)
    if end < start:
        return None
    return (end - start).days // 7 + 1


def surface_weight_scale(source: str) -> str:
    return "matrix100" if source == "matrix" else "models1"


def _item(model_id: str, name: str, role: str, trials: int, mentions: int, weight: float | None = None) -> SurfaceItem:
    rate = (mentions / trials) if trials > 0 else None
    return SurfaceItem(
        model_id=model_id,
        name=canonical_surface_name(model_id, name),
        role=role,
        trials=trials,
        mentions=mentions,
        rate=rate,
        weight=weight,
    )


def summarize_matrix(matrix: MatrixResponse, entity_id: str | None, entity_slug: str | None = None) -> SurfaceSummary | None:
    """matrix 응답에서 업체 행을 찾아 점수 표면만 집계한다. 행이 없으면 None."""
    target = {t for t in (entity_id, entity_slug) if t}
    row = None
    for candidate in matrix.rows:
        if candidate.id in target or (candidate.slug and candidate.slug in target):
            row = candidate
            break
    if row is None:
        return None

    cells = {cell.model_id: cell for cell in row.cells}
    items: list[SurfaceItem] = []
    excluded: list[SurfaceItem] = []
    for surface in matrix.surfaces:
        cell = cells.get(surface.model_id)
        trials = cell.trials if cell else 0
        mentions = cell.mentions if cell else 0
        item = _item(surface.model_id, surface.name or surface.model_id, surface.role, trials, mentions, surface.weight)
        if surface.role == "scored":
            items.append(item)
        else:
            excluded.append(item)

    return SurfaceSummary(
        available=True,
        source="matrix",
        from_week=matrix.window.from_week,
        to_week=matrix.window.to_week,
        weeks=matrix_window_weeks(matrix.window.from_week, matrix.window.to_week, matrix.window.weeks),
        weight_scale=surface_weight_scale("matrix"),
        items=items,
        consensus_count=sum(1 for item in items if item.mentions > 0),
        total_trials=sum(item.trials for item in items),
        total_mentions=sum(item.mentions for item in items),
        excluded=excluded,
        excluded_reason="관측 전용 표면(집계 제외)" if excluded else None,
    )


def summarize_overview_models(
    models: list[EntityModel],
    names: dict[str, str] | None = None,
    *,
    from_week: str | None = None,
    to_week: str | None = None,
    active_ids: list[str] | None = None,
) -> SurfaceSummary:
    """overview `models[]` / 지역 overview `questions[].models[]` 대체 경로.

    `active_ids`(=`/models`의 현재 점수 표면 6곳)를 주면 그 안의 표면만 합의 수에 세고,
    나머지(은퇴 표면)는 `excluded`로 분리한다. 주지 않으면 원소를 모두 점수 표면으로 본다.
    """
    names = names or {}
    active_set = set(active_ids or [])
    items: list[SurfaceItem] = []
    excluded: list[SurfaceItem] = []
    for m in models:
        name = canonical_surface_name(m.model_id, names.get(m.model_id, m.model_id))
        trials = m.trials or 0
        mentions = m.mentions or 0
        if active_set and m.model_id not in active_set:
            excluded.append(_item(m.model_id, name, "retired", trials, mentions))
        else:
            items.append(_item(m.model_id, name, "scored", trials, mentions))
    return SurfaceSummary(
        available=bool(items),
        source="overview",
        from_week=from_week,
        to_week=to_week,
        weeks=matrix_window_weeks(from_week, to_week),
        weight_scale=surface_weight_scale("overview"),
        items=items,
        consensus_count=sum(1 for item in items if item.mentions > 0),
        total_trials=sum(item.trials for item in items),
        total_mentions=sum(item.mentions for item in items),
        excluded=excluded,
        excluded_reason="은퇴 표면(집계 제외)" if excluded else None,
    )


@dataclass
class QuestionCellsSummary:
    available: bool = False
    consensus_count: int = 0
    active_trials: int = 0
    active_mentions: int = 0
    items: list[SurfaceItem] = field(default_factory=list)
    retired_cells: list[SurfaceItem] = field(default_factory=list)


def _cell_matches_entity(cell: Cell4wItem, target: set[str]) -> bool:
    refs = {ref for ref in (cell.entity_id, getattr(cell, "entity_slug", None), getattr(cell, "slug", None)) if ref}
    return bool(refs & target)


def summarize_question_cells(
    results: QuestionResultsResponse,
    entity_id: str | None,
    entity_slug: str | None = None,
) -> QuestionCellsSummary:
    """질문 결과 `cells_4w`에서 점수 표면(현재 models[])만 합의 수에 센다.

    - 실서버 평탄 배열(`cells_4w.cells`의 각 행에 `entity_id`)은 대상 업체 행만 골라 쓴다.
      다른 업체 행이 마지막에 와도 덮어쓰지 않고, 은퇴 표면도 대상 업체 행만 센다.
    - 문서 모양(`cells_4w.entities[]`)도 대체로 받는다.
    - 은퇴 표면은 `retired_cells`에 따로 남겨 "은퇴 2표면 포함" 착시를 막는다.
    """
    cells_4w: Cells4w | None = results.cells_4w
    if cells_4w is None or not results.models:
        return QuestionCellsSummary()
    active_ids = [m.model_id for m in results.models]
    active_names = {m.model_id: canonical_surface_name(m.model_id, m.name) for m in results.models}
    target = {t for t in (entity_id, entity_slug) if t}

    entity: Cell4wEntity | None = None
    for candidate in cells_4w.entities:
        if candidate.id in target or (candidate.slug and candidate.slug in target):
            entity = candidate
            break

    overall_trials: dict[str, int] | None = None
    if entity is not None:
        cell_rows = entity.cells
    elif cells_4w.entities:
        # entities[]가 있는데 이 업체가 없으면 언급은 0이지만, 측정 답변 수(trials)는
        # 질문 전체 cells의 표면별 값을 쓴다(질문 전체 mentions를 업체 수치로 쓰면 안 된다).
        cell_rows = []
        overall_trials = {c.model_id: c.trials for c in cells_4w.cells}
    else:
        flat = cells_4w.cells
        tagged = [
            cell
            for cell in flat
            if cell.entity_id is not None or getattr(cell, "entity_slug", None) or getattr(cell, "slug", None)
        ]
        if tagged:
            cell_rows = [cell for cell in flat if _cell_matches_entity(cell, target)]
            if not cell_rows:
                overall_trials = {}
                for cell in tagged:
                    if cell.model_id not in overall_trials or cell.trials > overall_trials[cell.model_id]:
                        overall_trials[cell.model_id] = cell.trials
        else:
            # 업체 구분 필드가 없는 문서 모양의 평탄 배열은 단일 업체 값으로 본다.
            cell_rows = flat

    by_model = {cell.model_id: cell for cell in cell_rows}
    items = []
    for mid in active_ids:
        if mid in by_model:
            trials = by_model[mid].trials
            mentions = by_model[mid].mentions
        else:
            trials = overall_trials.get(mid, 0) if overall_trials is not None else 0
            mentions = 0
        items.append(_item(mid, active_names[mid], "scored", trials, mentions))
    retired: list[SurfaceItem] = []
    if by_model:
        retired = [
            _item(cell.model_id, cell.name or cell.model_id, "retired", cell.trials, cell.mentions)
            for cell in cell_rows
            if cell.model_id not in active_ids
        ]
    elif overall_trials is not None:
        seen: set[str] = set()
        for cell in cells_4w.cells:
            if cell.model_id in active_ids or cell.model_id in seen:
                continue
            seen.add(cell.model_id)
            retired.append(_item(cell.model_id, cell.name or cell.model_id, "retired", overall_trials.get(cell.model_id, cell.trials), 0))
    return QuestionCellsSummary(
        available=True,
        consensus_count=sum(1 for item in items if item.mentions > 0),
        active_trials=sum(item.trials for item in items),
        active_mentions=sum(item.mentions for item in items),
        items=items,
        retired_cells=retired,
    )


def summarize_question_results_surface(
    results: QuestionResultsResponse,
    entity_id: str | None,
    entity_slug: str | None = None,
) -> SurfaceSummary:
    """질문 결과 `cells_4w`를 검증서 2번 칸(표면별 요약)용 `SurfaceSummary`로 옮긴다.

    지역 overview에 최상위 `models[]`도 `questions[].models[]`도 없을 때의 대체 경로다.
    """
    cells = summarize_question_cells(results, entity_id, entity_slug)
    if not cells.available:
        return SurfaceSummary(available=False)
    cells_4w = results.cells_4w
    from_week = cells_4w.from_week if cells_4w is not None else None
    to_week = cells_4w.to_week if cells_4w is not None else None
    return SurfaceSummary(
        available=True,
        source="question",
        from_week=from_week,
        to_week=to_week,
        weeks=matrix_window_weeks(from_week, to_week),
        weight_scale=surface_weight_scale("question"),
        items=cells.items,
        consensus_count=cells.consensus_count,
        total_trials=cells.active_trials,
        total_mentions=cells.active_mentions,
        excluded=cells.retired_cells,
        excluded_reason="은퇴 표면(집계 제외)" if cells.retired_cells else None,
    )


def question_model_rows(results: QuestionResultsResponse) -> list[dict[str, Any]]:
    """질문 결과의 models[]를 그대로 옮긴다(weight·collection을 지역/전국 비교용으로 보존)."""
    return [
        {
            "model_id": m.model_id,
            "name": canonical_surface_name(m.model_id, m.name),
            "provider": m.provider,
            "weight": m.weight,
            "web_search": m.web_search,
            "collection": m.collection,
        }
        for m in results.models
    ]


def weights_by_model(models: list[ModelInfo]) -> dict[str, float | None]:
    return {m.model_id: m.weight for m in models}


def weights_differ(left: list[ModelInfo], right: list[ModelInfo]) -> bool:
    """질문 결과의 표면 가중치가 /models(전국)와 다른지 — 지역 질문에서 실제로 다르다."""
    left_map = weights_by_model(left)
    right_map = weights_by_model(right)
    common = set(left_map) & set(right_map)
    if not common:
        return False
    return any(
        left_map[m] is not None and right_map[m] is not None and abs(left_map[m] - right_map[m]) > 1e-9
        for m in common
    )
