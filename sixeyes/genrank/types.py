"""GenRank API v2 응답 타입 (docs.md v2.12.0 + 2026-12-21 실측 구조 반영).

문서와 실제 응답이 다른 8가지를 타입 수준에서 받아들인다.
- history: `points`는 응답 최상위 배열 (엔티티 안에도 있을 수 있어 둘 다 둔다)
- matrix: `window`에 weeks가 없다. `surfaces[].weight`는 0~100 정수 스케일
- question results: `cells_4w`는 은퇴 표면을 포함해 8표면일 수 있다
- question results 실측(v2 교차 검증): `cells_4w.cells`는 `{entity_id, model_id, trials, mentions, ...}`
  **평탄 배열**이며 `entities[]`가 없다 → `Cell4wItem.entity_id`로 대상 업체 행만 고른다
- 지역 overview 실측: 최상위 `models[]`가 없고 표면별 수치는 `questions[].models[]`에 있다
  → `EntityQuestion.models`를 함께 받는다
- overview.entity.site 는 v2.12.0에서 NULL일 수 있다
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Loose(BaseModel):
    model_config = ConfigDict(extra="allow")


class ScoreSummary(_Loose):
    inclusion_rate_4w: float | None = None
    trials_4w: int | None = None
    mentions_4w: int | None = None
    questions: int | None = None


class EntitySite(_Loose):
    """v2.12.0 `entity.site`. 웹사이트가 저장돼 있지 않으면 통째로 null이다."""

    host: str | None = None
    cited_answers: int | None = None
    reading: dict[str, Any] | None = None
    links: dict[str, Any] | None = None
    cited_pages: dict[str, Any] | None = None


class RegionRef(_Loose):
    id: str | None = None
    slug: str | None = None
    level: str | None = None
    parent_id: str | None = None
    name_ko: str | None = None
    name_en: str | None = None


class EntityRef(_Loose):
    id: str | None = None
    slug: str | None = None
    name: str | None = None


class CategorySummary(_Loose):
    key: str
    name_ko: str | None = None
    name_en: str | None = None
    level: int | None = None
    geo_mode: str | None = None
    parent_key: str | None = None
    questions: int | None = None
    regional_questions: int | None = None
    brands: int | None = None
    leaders: list[dict[str, Any]] = Field(default_factory=list)


class Entity(_Loose):
    id: str | None = None
    slug: str | None = None
    name: str | None = None
    type: str | None = None
    aliases: list[str] = Field(default_factory=list)
    website: str | None = None
    region_id: str | None = None
    parent_entity_id: str | None = None
    categories: list[CategorySummary] = Field(default_factory=list)
    score_summary: ScoreSummary | None = None
    description: str | None = None
    region: RegionRef | None = None
    parent: EntityRef | None = None
    # v2.12.0 — null 안전 처리 대상
    site: EntitySite | None = None


class RegionLeaf(_Loose):
    key: str
    published: bool | None = None
    weeks_measured: int | None = None


class Region(_Loose):
    id: str
    slug: str
    level: str | None = None
    parent_id: str | None = None
    name_ko: str | None = None
    name_en: str | None = None
    aliases: list[str] = Field(default_factory=list)
    leaves: list[RegionLeaf] = Field(default_factory=list)


class RegionsResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    regions: list[Region] = Field(default_factory=list)


class Run(_Loose):
    id: str | None = None
    week_start: str
    scope: str | None = None
    language: str | None = None
    trigger_type: str | None = None
    status: Literal["running", "completed", "failed"] | str = "completed"
    questions_total: int | None = None
    questions_completed: int | None = None
    started_at: str | None = None
    completed_at: str | None = None


class RunsResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    runs: list[Run] = Field(default_factory=list)


class ModelInfo(_Loose):
    model_id: str
    name: str | None = None
    provider: str | None = None
    weight: float | None = None
    web_search: bool | None = None
    collection: str | None = None  # /models: api|serp, question results: 실측상 serp 표면도 api
    effective_from: str | None = None
    retired_at: str | None = None


class ModelsResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    models: list[ModelInfo] = Field(default_factory=list)
    retired: list[ModelInfo] = Field(default_factory=list)


class MethodologyResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    current: dict[str, Any] | None = None
    next: dict[str, Any] | None = None
    changelog: list[dict[str, Any]] = Field(default_factory=list)


class RankingRow(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    rank: int
    score: float | None = None
    previous_rank: int | None = None


class RankingsResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    category: CategorySummary | None = None
    week_start: str | None = None
    previous_week: str | None = None
    methodology_version: str | None = None
    total: int = 0
    offset: int = 0
    rankings: list[RankingRow] = Field(default_factory=list)


class HistoryWeek(_Loose):
    week_start: str
    methodology_version: str | None = None


class HistoryPoint(_Loose):
    week_start: str
    entity_id: str | None = None
    rank: int | None = None
    score: float | None = None


class HistoryEntity(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    current_rank: int | None = None
    points: list[HistoryPoint] = Field(default_factory=list)


class HistoryResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    category: CategorySummary | None = None
    weeks: list[HistoryWeek] = Field(default_factory=list)
    entities: list[HistoryEntity] = Field(default_factory=list)
    # 실측 구조(quirk #1): points[]는 응답 최상위 배열이다. 문서 모양(entities[].points)도 함께 둔다.
    points: list[HistoryPoint] = Field(default_factory=list)


class MatrixWindow(_Loose):
    # 실측: weeks 필드 없음. from_week/to_week만 온다 (quirk #2).
    from_week: str | None = None
    to_week: str | None = None
    weeks: int | None = None


class MatrixSurface(_Loose):
    model_id: str
    name: str | None = None
    role: str = "scored"  # scored | observed
    weight: float | None = None  # matrix는 0~100 정수 스케일, /models는 0~1


class MatrixCell(_Loose):
    model_id: str
    trials: int = 0
    mentions: int = 0


class MatrixRow(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    rank: int | None = None
    pinned: bool = False
    cells: list[MatrixCell] = Field(default_factory=list)
    total: dict[str, int] | None = None


class MatrixResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    category: CategorySummary | None = None
    window: MatrixWindow = Field(default_factory=MatrixWindow)
    surfaces: list[MatrixSurface] = Field(default_factory=list)
    rows: list[MatrixRow] = Field(default_factory=list)


class QuestionGate(_Loose):
    published: bool | None = None
    entities: int | None = None
    models_agreeing: int | None = None
    weeks: int | None = None


class Question(_Loose):
    id: str | None = None
    slug: str | None = None
    text: str = ""
    intent: str | None = None
    topic: str | None = None
    region_id: str | None = None
    status: str = "active"  # active | retired
    retired_at: str | None = None
    replaced_by: str | None = None
    gate: dict[str, Any] | None = None  # 국내 질문은 전부 null (quirk #8)
    score: float | None = None
    rank: dict[str, Any] | None = None
    categories: list[str] = Field(default_factory=list)


class QuestionsResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    category: CategorySummary | None = None
    questions: list[Question] = Field(default_factory=list)
    total: int = 0


class ResponseEntity(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    rank: int | None = None
    role: str | None = None


class Citation(_Loose):
    url: str | None = None
    domain: str | None = None
    title: str | None = None
    type: str | None = None  # 실측: blog.naver.com이 portal (quirk #6)


class QuestionResponseItem(_Loose):
    model_id: str
    measured_at: str | None = None
    week_start: str | None = None
    route: str | None = None
    search_location: str | None = None
    response_text: str = ""
    entities: list[ResponseEntity] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    status: str = "ok"  # ok | empty | failed


class Cell4wItem(_Loose):
    # 실서버 평탄 배열 cells_4w.cells의 각 행에는 대상 업체 id가 붙는다.
    entity_id: str | None = None
    model_id: str
    trials: int = 0
    mentions: int = 0
    mean_rank: float | None = None
    cited: int | None = None
    name: str | None = None


class Cell4wEntity(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    cells: list[Cell4wItem] = Field(default_factory=list)


class Cells4w(_Loose):
    from_week: str | None = None
    to_week: str | None = None
    cells: list[Cell4wItem] = Field(default_factory=list)
    entities: list[Cell4wEntity] = Field(default_factory=list)


class QuestionResultsResponse(_Loose):
    question: Question
    week_start: str | None = None
    methodology_version: str | None = None
    models: list[ModelInfo] = Field(default_factory=list)
    responses: list[QuestionResponseItem] = Field(default_factory=list)
    cells_4w: Cells4w | None = None
    # v7.2: 응답 최상위 entities[](id·slug·name). responses[].entities에 없는 업체의 표시 이름을 보완한다.
    entities: list[ResponseEntity] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class CategoryRankInfo(_Loose):
    key: str
    name_ko: str | None = None
    name_en: str | None = None
    rank: int | None = None
    total: int | None = None
    score: float | None = None
    mentions_4w: int | None = None
    questions: int | None = None


class EntityModel(_Loose):
    model_id: str
    trials: int = 0
    mentions: int = 0
    mean_rank: float | None = None
    cited: int | None = None


class EntityQuestion(_Loose):
    slug: str
    text: str = ""
    status: str = "active"
    from_week: str | None = None
    to_week: str | None = None
    inclusion_rate_4w: float | None = None
    mean_rank: float | None = None
    # 지역 overview 실측: 최상위 models[] 대신 질문 안에 표면별 수치(6표면 + 은퇴 2표면)가 온다.
    models: list[EntityModel] = Field(default_factory=list)


class CoMention(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    answers: int = 0
    questions: int | None = None
    surfaces: int | None = None


class SourceRow(_Loose):
    domain: str
    type: str | None = None
    answers: int = 0
    questions: int | None = None
    surfaces: int | None = None


class RegionalRank(_Loose):
    region_id: str | None = None
    region_slug: str | None = None
    category_key: str | None = None
    question_id: str | None = None
    rank: int | None = None
    score: float | None = None
    week_start: str | None = None
    # 실서버 응답에 없을 수 있는 보조 필드. 없으면 지역 질문 gate(models_agreeing/entities)로 보완한다.
    total: int | None = None
    consensus_entities: int | None = None


class TrendPoint(_Loose):
    week_start: str
    methodology_version: str | None = None
    rank: int | None = None
    total: int | None = None


class TrendCategory(_Loose):
    category: CategorySummary | None = None
    points: list[TrendPoint] = Field(default_factory=list)


class OverviewResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    entity: Entity
    categories: list[CategoryRankInfo] = Field(default_factory=list)
    questions: list[EntityQuestion] = Field(default_factory=list)
    models: list[EntityModel] = Field(default_factory=list)
    co_mentions: list[CoMention] = Field(default_factory=list)
    sources: list[SourceRow] = Field(default_factory=list)
    regions: list[RegionalRank] = Field(default_factory=list)
    trend: list[TrendCategory] = Field(default_factory=list)
    runs: list[Run] = Field(default_factory=list)
    partial: list[str] = Field(default_factory=list)


class EntitySearchItem(_Loose):
    id: str
    slug: str | None = None
    name: str | None = None
    type: str | None = None
    aliases: list[str] = Field(default_factory=list)
    website: str | None = None
    region_id: str | None = None
    parent_entity_id: str | None = None
    categories: list[CategorySummary] = Field(default_factory=list)
    score_summary: ScoreSummary | None = None
    match: dict[str, Any] = Field(default_factory=dict)


class EntitySearchResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    entities: list[EntitySearchItem] = Field(default_factory=list)


class CategoriesResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    total: int = 0
    categories: list[CategorySummary] = Field(default_factory=list)


class CitationsResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    week_start: str | None = None
    weeks: list[str] = Field(default_factory=list)
    answers: list[dict[str, Any]] = Field(default_factory=list)
    types: list[dict[str, Any]] = Field(default_factory=list)
    domains: list[dict[str, Any]] = Field(default_factory=list)


class CategoryDetailResponse(_Loose):
    meta: dict[str, Any] = Field(default_factory=dict)
    category: CategorySummary | None = None
    ancestors: list[CategorySummary] = Field(default_factory=list)
    children: list[CategorySummary] = Field(default_factory=list)
    rollup: dict[str, Any] | None = None
    methodology_version: str | None = None
