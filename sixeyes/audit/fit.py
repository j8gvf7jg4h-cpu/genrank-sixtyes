"""조건 질문 일치 계산 — 질문 목록·질문별 결과·overview 질문을 다룬다."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..genrank.types import (
    EntityQuestion,
    Question,
    QuestionResultsResponse,
    ResponseEntity,
)
from .surface import QuestionCellsSummary, summarize_question_cells


@dataclass
class ResponseStatusCounts:
    ok: int = 0
    empty: int = 0
    failed: int = 0

    def as_dict(self) -> dict[str, int]:
        return {"ok": self.ok, "empty": self.empty, "failed": self.failed}


@dataclass
class QuestionFitResult:
    mentioned: bool = False
    rank: int | None = None
    top3: list[dict[str, Any]] = field(default_factory=list)
    statuses: ResponseStatusCounts = field(default_factory=ResponseStatusCounts)
    cells: QuestionCellsSummary = field(default_factory=QuestionCellsSummary)


def _entity_rank(entities: list[ResponseEntity], entity_id: str | None, entity_slug: str | None) -> int | None:
    targets = {t for t in (entity_id, entity_slug) if t}
    ranks = [
        e.rank
        for e in entities
        if (e.id in targets or (e.slug and e.slug in targets)) and e.rank is not None
    ]
    return min(ranks) if ranks else None


def fit_from_question_results(
    results: QuestionResultsResponse,
    entity_id: str | None,
    entity_slug: str | None = None,
) -> QuestionFitResult:
    """질문별 결과에서 업체 언급·최고 순위·상위 3곳·응답 상태를 뽑는다."""
    counts = ResponseStatusCounts()
    best_entity_rank: int | None = None
    mentioned_in_response = False
    best_by_entity: dict[str, dict[str, Any]] = {}

    for resp in results.responses:
        if resp.status == "ok":
            counts.ok += 1
        elif resp.status == "empty":
            counts.empty += 1
        else:
            counts.failed += 1
        rank = _entity_rank(resp.entities, entity_id, entity_slug)
        if rank is not None:
            mentioned_in_response = True
            best_entity_rank = rank if best_entity_rank is None else min(best_entity_rank, rank)
        for ent in resp.entities:
            if ent.rank is None:
                continue
            current = best_by_entity.get(ent.id)
            if current is None or ent.rank < current["rank"]:
                best_by_entity[ent.id] = {"id": ent.id, "slug": ent.slug, "name": ent.name or ent.slug or ent.id, "rank": ent.rank}

    cells = summarize_question_cells(results, entity_id, entity_slug)
    mentioned = mentioned_in_response or any(
        item.mentions > 0 for item in cells.items
    )
    top3 = sorted(best_by_entity.values(), key=lambda x: x["rank"])[:3]
    return QuestionFitResult(
        mentioned=mentioned,
        rank=best_entity_rank,
        top3=top3,
        statuses=counts,
        cells=cells,
    )


def resolve_question_choice(
    questions: list[Question],
    slug: str | None,
) -> tuple[str | None, str | None, bool]:
    """질문 slug를 정리한다. 은퇴 질문이면 `replaced_by`를 1회 따라간다.

    반환: (실제 사용할 slug, 따라간 원래 slug, 이 업종 질문 목록에 있는지)
    """
    if not slug:
        return None, None, False
    by_slug = {q.slug: q for q in questions if q.slug}
    question = by_slug.get(slug)
    if question is None:
        return slug, None, False
    if question.status == "retired" and question.replaced_by:
        followed = question.replaced_by
        return followed, slug, followed in by_slug
    return slug, None, True


def top_questions_from_overview(questions: list[EntityQuestion], limit: int = 10) -> list[dict[str, Any]]:
    active = [q for q in questions if q.status == "active"]
    active.sort(key=lambda q: (q.inclusion_rate_4w is None, -(q.inclusion_rate_4w or 0)))
    return [
        {
            "slug": q.slug,
            "text": q.text,
            "inclusion_rate_4w": q.inclusion_rate_4w,
            "mean_rank": q.mean_rank,
        }
        for q in active[:limit]
    ]


def order_questions_by_keyword(questions: list[Question], keyword: str | None = None) -> list[Question]:
    """입력 키워드와 부분 일치하는 질문을 위로 정렬한다(입력 화면용)."""
    active = [q for q in questions if q.status == "active"]
    needle = (keyword or "").strip().casefold()
    if not needle:
        return active

    def score(q: Question) -> tuple[int, str]:
        return (0 if needle in q.text.casefold() else 1, q.text)

    return sorted(active, key=score)


def question_in_category(questions: list[Question], slug: str | None) -> bool:
    return any(q.slug == slug for q in questions)
