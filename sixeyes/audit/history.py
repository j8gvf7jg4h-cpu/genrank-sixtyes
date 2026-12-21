"""주별 이력 해석 — /history의 `points[]`는 엔티티 안이 아니라 응답 최상위 배열이다(quirk #1)."""

from __future__ import annotations

from typing import Any

from ..genrank.types import HistoryPoint, HistoryResponse


def parse_history_points(raw: dict[str, Any]) -> list[HistoryPoint]:
    """실측 구조(최상위 points)를 우선 읽고, 문서 모양(entities[].points)은 대체로만 읽는다."""
    parsed = HistoryResponse.model_validate(raw)
    if parsed.points:
        return parsed.points
    # 문서 모양 fallback: 엔티티 안의 points를 펼치며 entity_id가 없으면 채운다.
    flat: list[HistoryPoint] = []
    for ent in parsed.entities:
        for point in ent.points:
            if point.entity_id is None:
                point.entity_id = ent.id
            flat.append(point)
    return flat


def points_for_entity(
    points: list[HistoryPoint],
    entity_id: str | None,
    entity_slug: str | None = None,
) -> list[HistoryPoint]:
    """요청 업체의 점만 고른다. `entity_id`가 비어 있으면(단일 업체 응답) 그대로 쓴다."""
    targets = {t for t in (entity_id, entity_slug) if t}
    tagged = [p for p in points if p.entity_id]
    if not tagged:
        return list(points)
    selected = [p for p in points if p.entity_id in targets]
    selected.sort(key=lambda p: p.week_start)
    return selected


def trend_rows(points: list[HistoryPoint]) -> list[dict[str, Any]]:
    return [
        {"week_start": p.week_start, "rank": p.rank, "score": p.score}
        for p in sorted(points, key=lambda p: p.week_start)
    ]


def rank_span(points: list[HistoryPoint]) -> int | None:
    ranks = [p.rank for p in points if p.rank is not None]
    if len(ranks) < 2:
        return None
    return max(ranks) - min(ranks)


def major_version(version: str | None) -> str | None:
    if not version:
        return None
    return version.split(".", 1)[0]


def methodology_break(weeks: list[dict[str, Any] | Any]) -> str | None:
    """연속한 주 사이에 방법론 major가 바뀐 첫 주(week_start)를 돌려준다.

    7.1 → 7.2처럼 minor 변경은 선을 잇고, 6.x → 7.x major 변경은 선을 끊는다.
    """
    previous_major: str | None = None
    for week in weeks:
        if isinstance(week, dict):
            week_start = week.get("week_start")
            version = week.get("methodology_version")
        else:
            week_start = getattr(week, "week_start", None)
            version = getattr(week, "methodology_version", None)
        current_major = major_version(version)
        if previous_major is not None and current_major is not None and current_major != previous_major:
            return week_start
        if current_major is not None:
            previous_major = current_major
    return None
