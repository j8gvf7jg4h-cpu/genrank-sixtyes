"""감사 번들 조립 — GenRank 호출을 병렬로 모아 하나의 AuditBundle로 묶는다.

- 각 호출은 캐시·타임아웃·오류 분리. 하나가 실패해도 나머지로 검증서를 만든다(부분 실패는 limits에 남김).
- 원자료(순위·점수·횟수)는 변형하지 않는다.
- 구조 quirks 8가지를 파서 단계에서 흡수한다.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from ..config import LANGUAGE, LATEST_COMPLETED_WEEK, LATEST_METHODOLOGY, edition_number, now_kst
from ..genrank.errors import GenRankError
from ..genrank.types import (
    CitationsResponse,
    EntitySearchItem,
    EntitySearchResponse,
    HistoryResponse,
    MatrixResponse,
    ModelsResponse,
    OverviewResponse,
    QuestionResultsResponse,
    QuestionsResponse,
    RankingsResponse,
    RegionsResponse,
    RunsResponse,
)
from .docid import make_doc_id
from .fit import (
    QuestionFitResult,
    fit_from_question_results,
    question_in_category,
    resolve_question_choice,
    top_questions_from_overview,
)
from .history import (
    methodology_break,
    parse_history_points,
    points_for_entity,
    rank_span,
    trend_rows,
)
from .input import AuditInput, looks_like_entity_token
from .rules import CLAIM_SENTENCES
from .sources import SourcesSummary, build_sources
from .surface import (
    SurfaceSummary,
    matrix_window_weeks,
    question_model_rows,
    summarize_matrix,
    summarize_overview_models,
    summarize_question_results_surface,
    weights_differ,
)

MAX_CANDIDATES = 5
# 전체 화면을 멈추고 설정·한도 안내를 보여야 하는 코드
FATAL_FOR_PAGE = {
    "MISSING_KEY",
    "UNAUTHORIZED",
    "FORBIDDEN",
    "QUOTA_EXCEEDED",
    "QUOTA_EXCEEDED_DAY",
    "QUOTA_EXCEEDED_MONTH",
    "DAY_RESERVE",
    "MONTH_RESERVE",
    "DAY_CAP",
    "MINUTE_CAP",
    "SUNDAY_NEW_CALL_CAP",
    "RUNS_REFRESH_THROTTLED",
}


def _is_fatal(error: Exception | None) -> bool:
    return isinstance(error, GenRankError) and error.code in FATAL_FOR_PAGE


# --- 번들 자료 구조 ------------------------------------------------------
@dataclass
class AuditMeta:
    week_start: str
    edition: str
    previous_week: str | None = None
    methodology_version: str | None = None
    run_in_progress_week: str | None = None
    fetched_at: datetime | None = None
    stale_at: str | None = None
    fixture_mode: bool = False


@dataclass
class EntityInfo:
    id: str
    slug: str
    name: str
    website: str | None = None
    site: dict[str, Any] | None = None
    type: str | None = None
    region_id: str | None = None


@dataclass
class NationalRank:
    available: bool = False
    found: bool = False
    rank: int | None = None
    total: int | None = None
    score: float | None = None
    previous_rank: int | None = None
    in_top100: bool = False
    from_overview: bool = False
    week_start: str | None = None
    link_pinned_week: bool = False


@dataclass
class RegionalRank:
    requested: bool = False
    available: bool = False
    measured: bool = False
    region_id: str | None = None
    region_slug: str | None = None
    region_name: str | None = None
    rank: int | None = None
    total: int | None = None
    score: float | None = None
    week_start: str | None = None
    consensus_entities: int | None = None
    question_slug: str | None = None


@dataclass
class TrendBlock:
    weeks: list[dict[str, Any]] = field(default_factory=list)
    points: list[dict[str, Any]] = field(default_factory=list)
    broken_at: str | None = None
    source: str = "none"  # history | overview | none
    span: int | None = None


@dataclass
class DepthBlock:
    available: bool = False
    questions: int | None = None
    mentions_4w: int | None = None
    inclusion_rate_4w: float | None = None
    trials_4w: int | None = None
    score_summary: dict[str, Any] | None = None


@dataclass
class FitBlock:
    need_selected: bool = False
    need_slug: str | None = None
    need_text: str | None = None
    followed_from: str | None = None
    question_in_category: bool = False
    mentioned: bool | None = None
    rank: int | None = None
    top3: list[dict[str, Any]] = field(default_factory=list)
    response_statuses: dict[str, int] = field(default_factory=lambda: {"ok": 0, "empty": 0, "failed": 0})
    question_models: list[dict[str, Any]] = field(default_factory=list)
    cells_summary: dict[str, Any] | None = None
    top_questions: list[dict[str, Any]] = field(default_factory=list)
    category_questions: int | None = None


@dataclass
class AuditBundle:
    input: AuditInput
    meta: AuditMeta
    entity: EntityInfo | None = None
    category_name: str | None = None
    category_questions_total: int | None = None
    national: NationalRank = field(default_factory=NationalRank)
    regional: RegionalRank = field(default_factory=RegionalRank)
    trend: TrendBlock = field(default_factory=TrendBlock)
    surfaces: SurfaceSummary = field(default_factory=SurfaceSummary)
    depth: DepthBlock = field(default_factory=DepthBlock)
    fit: FitBlock = field(default_factory=FitBlock)
    sources: SourcesSummary = field(default_factory=SourcesSummary)
    co_mentions: list[dict[str, Any]] = field(default_factory=list)
    limits: list[dict[str, str]] = field(default_factory=list)
    candidates: list[dict[str, Any]] = field(default_factory=list)
    needs_choice: bool = False
    not_found: bool = False
    not_measured: bool = False
    doc_id: str = ""
    generator: str = "live"  # live | fixture
    all_surfaces: list[dict[str, Any]] = field(default_factory=list)  # models.json 0~1 스케일 원값

    @property
    def claim_sentence(self) -> str:
        template = CLAIM_SENTENCES.get(self.input.claim, self.input.claim)
        if "{n}" in template:
            return template.format(n=self.input.claim_n if self.input.claim_n is not None else "N")
        return template

    def add_limit(self, kind: str, message: str) -> None:
        if not any(item["kind"] == kind and item["message"] == message for item in self.limits):
            self.limits.append({"kind": kind, "message": message})


# --- 호출 도우미 ---------------------------------------------------------
def _settle(fn: Callable[[], Any]) -> tuple[Any, Exception | None]:
    try:
        return fn(), None
    except GenRankError as exc:
        return None, exc
    except ValueError as exc:
        return None, exc


def _stale_of(response: Any) -> str | None:
    return getattr(response, "stale_at", None) if response is not None else None


def _week_from_latest_runs(client, bundle: AuditBundle, now: datetime) -> str:
    response, error = _settle(lambda: client.runs(scope="national", weeks=4))
    if error is not None and _is_fatal(error):
        raise error
    if error is not None or response is None:
        bundle.add_limit("RUNS_UNAVAILABLE", "측정 상태(/runs)를 불러오지 못해 최근 완료 주 기준으로 보여 드립니다.")
        return LATEST_COMPLETED_WEEK
    stale = _stale_of(response)
    if stale:
        bundle.meta.stale_at = bundle.meta.stale_at or stale
    runs = RunsResponse.model_validate(response.data).runs
    completed = [r.week_start for r in runs if r.scope in (None, "national") and r.status == "completed"]
    if not completed:
        return LATEST_COMPLETED_WEEK
    latest = max(completed)
    running = sorted(
        r.week_start for r in runs if r.scope in (None, "national") and r.status == "running" and r.week_start > latest
    )
    if running:
        bundle.meta.run_in_progress_week = running[-1]
    return latest


def _resolve_entity(
    client,
    audit_input: AuditInput,
    bundle: AuditBundle,
    *,
    assume_token: bool = False,
) -> tuple[EntityInfo | None, bool]:
    """업체 해석. 반환: (EntityInfo, needs_choice/not_found 여부는 bundle에 기록)."""
    region_id = audit_input.region_id
    token_like = assume_token or looks_like_entity_token(audit_input.entity)

    if token_like:
        response, error = _settle(lambda: client.entity_overview(audit_input.entity, region_id))
        if error is not None and _is_fatal(error):
            raise error
        if error is None and response is not None:
            overview = OverviewResponse.model_validate(response.data)
            ent = overview.entity
            return EntityInfo(
                id=ent.id or audit_input.entity,
                slug=ent.slug or audit_input.entity,
                name=ent.name or audit_input.entity,
                website=ent.website,
                site=ent.site.model_dump() if ent.site is not None else None,
                type=ent.type,
                region_id=ent.region_id,
            ), True
        if isinstance(error, GenRankError) and error.code == "GONE":
            bundle.not_found = True
            bundle.add_limit("ENTITY_GONE", "이 업체는 지수에서 제거되었습니다.")
            return None, False
        # 토큰이지만 없으면 이름 검색을 한 번 더 시도한다.

    response, error = _settle(lambda: client.entity_search(audit_input.entity, region_id))
    if error is not None and _is_fatal(error):
        raise error
    if error is not None or response is None:
        bundle.not_found = True
        bundle.add_limit("SEARCH_FAILED", "업체 검색에 실패했습니다. 잠시 후 다시 시도해 주세요.")
        return None, False
    search = EntitySearchResponse.model_validate(response.data)
    entities = search.entities
    if not entities:
        bundle.not_found = True
        return None, False

    exacts = [e for e in entities if (e.match or {}).get("kind") in {"exact", "alias"}]
    chosen: EntitySearchItem | None = None
    if len(exacts) == 1:
        chosen = exacts[0]
    elif token_like and not assume_token and len(entities) == 1:
        # 브랜드 경로(assume_token)에서는 overview 조회 실패 뒤 유일 후보가 sound(발음 유사)
        # 일 때 다른 업체를 보여 주지 않는다. 이름이 정확히 맞는 exact/alias만 선택한다.
        chosen = entities[0]

    if chosen is None:
        bundle.needs_choice = True
        bundle.candidates = [
            {
                "id": e.id,
                "slug": e.slug,
                "name": e.name,
                "type": e.type,
                "website": e.website,
                "categories": [c.name_ko for c in e.categories[:2] if c.name_ko],
                "match_kind": (e.match or {}).get("kind"),
            }
            for e in entities[:MAX_CANDIDATES]
        ]
        return None, False

    return EntityInfo(
        id=chosen.id,
        slug=chosen.slug or chosen.id,
        name=chosen.name or audit_input.entity,
        website=chosen.website,
        site=None,
        type=chosen.type,
        region_id=chosen.region_id,
    ), True


def _find_region(client, region_id: str | None, bundle: AuditBundle) -> tuple[str | None, str | None]:
    if not region_id:
        return None, None
    response, error = _settle(lambda: client.regions())
    if error is not None or response is None:
        bundle.add_limit("REGIONS_UNAVAILABLE", "지역 목록을 불러오지 못했습니다.")
        return None, None
    regions = RegionsResponse.model_validate(response.data).regions
    for region in regions:
        if region.id == region_id:
            return region.slug, region.name_ko
    return None, None


def _national_block(
    rankings_raw: Any,
    rankings_error: Exception | None,
    overview: OverviewResponse | None,
    overview_had_region: bool,
    entity: EntityInfo,
    bundle: AuditBundle,
) -> tuple[NationalRank, str | None, str | None]:
    national = NationalRank(found=True)
    previous_week: str | None = None
    methodology: str | None = None

    if rankings_raw is not None and rankings_error is None:
        rankings = RankingsResponse.model_validate(rankings_raw)
        national.available = True
        national.total = rankings.total
        national.week_start = rankings.week_start
        national.link_pinned_week = bool(bundle.input.week)
        previous_week = rankings.previous_week
        methodology = rankings.methodology_version
        for row in rankings.rankings:
            if row.id == entity.id or (row.slug and row.slug == entity.slug):
                national.rank = row.rank
                national.score = row.score
                national.previous_rank = row.previous_rank
                national.in_top100 = True
                break
    else:
        bundle.add_limit("RANKINGS_UNAVAILABLE", "전국 순위를 불러오지 못했습니다.")

    # 순위 100위 밖이면 overview categories[]에서 실제 순위를 보완한다(지역 전용 overview는 제외).
    if not national.in_top100 and overview is not None and not overview_had_region:
        for cat in overview.categories:
            if cat.key == bundle.input.category:
                national.available = True
                if cat.total is not None:
                    national.total = cat.total if national.total is None else national.total
                if cat.rank is not None:
                    national.rank = cat.rank
                    national.score = cat.score
                    national.from_overview = True
                break

    if not national.available and overview is not None and not overview_had_region:
        for cat in overview.categories:
            if cat.key == bundle.input.category and cat.total is not None:
                national.available = True
                national.total = cat.total
                break

    return national, previous_week, methodology


def _regional_block(
    overview: OverviewResponse | None,
    region_slug: str | None,
    region_name: str | None,
    regional_questions: QuestionsResponse | None,
    entity: EntityInfo,
    audit_input: AuditInput,
    bundle: AuditBundle,
    overview_is_regional: bool = True,
) -> RegionalRank:
    regional = RegionalRank(
        requested=bool(audit_input.region_id),
        region_id=audit_input.region_id,
        region_slug=region_slug,
        region_name=region_name,
    )
    if not regional.requested:
        return regional

    if regional_questions is not None:
        active = [q for q in regional_questions.questions if q.status == "active"]
        if active:
            regional.question_slug = active[0].slug
            regional.measured = True
            regional.available = True
    elif overview is not None:
        # regional questions 조회가 실패했더라도 overview.regions[]가 있으면 측정된 것이다.
        pass

    if overview is not None:
        entry = None
        for row in overview.regions:
            if row.category_key == audit_input.category and (
                row.region_id is None or row.region_id == audit_input.region_id
            ):
                entry = row
                break
        if entry is not None:
            regional.measured = True
            regional.available = True
            regional.rank = entry.rank
            regional.score = entry.score
            regional.week_start = entry.week_start
            regional.total = entry.total
            regional.consensus_entities = entry.consensus_entities
            if regional.question_slug is None and entry.question_id:
                regional.question_slug = None
        elif regional.available and overview_is_regional:
            # 지역 질문은 있는데 이 업체가 지역 순위에 없는 경우 (지역 overview의 categories[]만 신뢰)
            for cat in overview.categories:
                if cat.key == audit_input.category and cat.rank is not None and regional.measured:
                    regional.rank = cat.rank
                    regional.total = cat.total
                    regional.score = cat.score
                    break

    if regional.measured and regional.total is None:
        # 지역 질문의 gate.entities 등에서 총계를 보완
        if regional_questions is not None:
            for q in regional_questions.questions:
                if q.gate and q.gate.get("entities") is not None:
                    regional.total = int(q.gate["entities"])
                    break
    if regional.measured and regional.consensus_entities is None:
        # 실서버 overview.regions[]에는 consensus_entities가 없고 지역 질문 gate.models_agreeing에 있다(포항 8).
        if regional_questions is not None:
            for q in regional_questions.questions:
                if q.gate and q.gate.get("models_agreeing") is not None:
                    regional.consensus_entities = int(q.gate["models_agreeing"])
                    break
    return regional


def _depth_block(overview: OverviewResponse | None, audit_input: AuditInput) -> DepthBlock:
    depth = DepthBlock()
    if overview is None:
        return depth
    for cat in overview.categories:
        if cat.key == audit_input.category:
            depth.available = True
            depth.questions = cat.questions
            depth.mentions_4w = cat.mentions_4w
            break
    summary = overview.entity.score_summary
    if summary is not None:
        depth.score_summary = summary.model_dump()
        if depth.mentions_4w is None:
            depth.mentions_4w = summary.mentions_4w
        depth.inclusion_rate_4w = summary.inclusion_rate_4w
        depth.trials_4w = summary.trials_4w
        if depth.questions is None:
            depth.questions = summary.questions
        if depth.questions is not None:
            depth.available = True
    return depth


# --- 메인 ----------------------------------------------------------------
def load_audit(
    client,
    audit_input: AuditInput,
    *,
    now: datetime | None = None,
    assume_token: bool = False,
) -> AuditBundle:
    current = (now or now_kst()).astimezone(now_kst().tzinfo)
    bundle = AuditBundle(
        input=audit_input,
        meta=AuditMeta(
            week_start=audit_input.week or LATEST_COMPLETED_WEEK,
            edition=edition_number(audit_input.week or LATEST_COMPLETED_WEEK),
            fetched_at=current,
            fixture_mode=getattr(client, "source", "live") == "fixture",
        ),
        generator=getattr(client, "source", "live"),
    )

    latest_completed = _week_from_latest_runs(client, bundle, current)
    target_week = audit_input.week or latest_completed
    bundle.meta.week_start = target_week
    bundle.meta.edition = edition_number(target_week)
    if audit_input.week and audit_input.week != latest_completed:
        bundle.add_limit(
            "PINNED_WEEK",
            f"이 검증서는 {edition_number(target_week)} ({target_week} 에디션) 기준으로 발급되었습니다. 현재 주는 {edition_number(latest_completed)}입니다.",
        )
    if bundle.meta.run_in_progress_week:
        bundle.add_limit(
            "IN_PROGRESS_WEEK",
            f"이번 주({edition_number(bundle.meta.run_in_progress_week)}) 측정 중입니다. {edition_number(latest_completed)} 기준으로 보여 드립니다.",
        )

    region_slug, region_name = _find_region(client, audit_input.region_id, bundle)

    entity, resolved = _resolve_entity(client, audit_input, bundle, assume_token=assume_token)
    if not resolved or entity is None:
        bundle.doc_id = make_doc_id(target_week, audit_input.category, "candidate")
        if bundle.needs_choice:
            bundle.add_limit("NEEDS_CHOICE", "어느 업체인지 골라 주세요.")
        elif bundle.not_found:
            bundle.add_limit("ENTITY_NOT_FOUND", "GenRank.com 한국어 지수에서 이 이름을 찾지 못했습니다.")
        return bundle

    bundle.entity = entity
    bundle.doc_id = make_doc_id(target_week, audit_input.category, entity.slug)

    week_key = target_week
    overview_region = audit_input.region_id

    def call_with_pin() -> Any:
        return client.rankings(audit_input.category, week=audit_input.week, limit=100, week_key=week_key)

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {
            "rankings": pool.submit(_settle, call_with_pin),
            "history": pool.submit(
                _settle,
                lambda: client.history(audit_input.category, weeks=8, top=10, entity=entity.id, week_key=week_key),
            ),
            "matrix": pool.submit(
                _settle,
                lambda: client.matrix(audit_input.category, limit=15, pin=entity.id, week_key=week_key),
            ),
            "questions": pool.submit(
                _settle, lambda: client.questions(audit_input.category, week_key=week_key)
            ),
            "overview": pool.submit(
                _settle, lambda: client.entity_overview(entity.id, overview_region, week_key=week_key)
            ),
            "models": pool.submit(_settle, lambda: client.models()),
            "categories": pool.submit(_settle, lambda: client.categories_search(q=audit_input.category, limit=10)),
        }
        if audit_input.region_id:
            futures["regional_questions"] = pool.submit(
                _settle,
                lambda: client.questions(audit_input.category, region_id=audit_input.region_id, week_key=week_key),
            )
        settled = {name: future.result() for name, future in futures.items()}

    responses_for_stale = [v[0] for v in settled.values() if v[1] is None and v[0] is not None]
    stale_values = [s for s in (_stale_of(r) for r in responses_for_stale) if s]
    if stale_values and not bundle.meta.stale_at:
        bundle.meta.stale_at = stale_values[0]
    if stale_values:
        bundle.add_limit(
            "STALE_RESPONSE",
            f"지수 응답이 지연되어 {stale_values[0]}에 계산된 응답을 사용했습니다.",
        )

    # 카테고리 이름·총 질문 수
    if settled["categories"][0] is not None and settled["categories"][1] is None:
        try:
            cat_data = settled["categories"][0].data
            for cat in (cat_data or {}).get("categories", []):
                if cat.get("key") == audit_input.category:
                    bundle.category_name = cat.get("name_ko")
                    bundle.category_questions_total = cat.get("questions")
                    break
        except Exception:
            pass

    # overview (지역 호출 실패 시 국가 overview로 대체)
    overview: OverviewResponse | None = None
    overview_had_region = bool(overview_region)
    overview_resp, overview_err = settled["overview"]
    if overview_resp is not None and overview_err is None:
        overview = OverviewResponse.model_validate(overview_resp.data)
        if getattr(overview_resp, "redirected_from", None):
            bundle.add_limit("MERGED_ENTITY", "통합된 업체입니다. 새 업체 정보로 조회했습니다.")
        if overview.partial:
            bundle.add_limit("OVERVIEW_PARTIAL", "업체 개요의 일부 항목을 불러오지 못했습니다: " + ", ".join(overview.partial))
    elif overview_region:
        bundle.add_limit("REGIONAL_OVERVIEW_UNAVAILABLE", "지역 지수에서 이 업체 정보를 불러오지 못해 전국 정보로 대신했습니다.")
        overview_had_region = False
        fallback_resp, fallback_err = _settle(lambda: client.entity_overview(entity.id, None, week_key=week_key))
        if fallback_resp is not None and fallback_err is None:
            overview = OverviewResponse.model_validate(fallback_resp.data)
    if overview is not None:
        ent = overview.entity
        entity.website = ent.website or entity.website
        entity.site = ent.site.model_dump() if ent.site is not None else None
        entity.type = ent.type or entity.type
        entity.region_id = ent.region_id or entity.region_id
    else:
        bundle.add_limit("OVERVIEW_UNAVAILABLE", "업체 개요를 불러오지 못해 일부 근거가 비어 있습니다.")

    # 전국 순위 (지정한 주가 측정되지 않았으면 최근 완료 주로 대체 — 404 WEEK_NOT_MEASURED 규칙)
    rankings_resp, rankings_err = settled["rankings"]
    if (
        audit_input.week
        and isinstance(rankings_err, GenRankError)
        and rankings_err.code == "WEEK_NOT_MEASURED"
    ):
        retry_resp, retry_err = _settle(
            lambda: client.rankings(audit_input.category, week=None, limit=100, week_key=latest_completed)
        )
        if retry_resp is not None and retry_err is None:
            rankings_resp, rankings_err = retry_resp, retry_err
            bundle.add_limit(
                "WEEK_NOT_MEASURED",
                f"요청한 주({edition_number(audit_input.week)} {audit_input.week})는 측정되지 않아 "
                f"최근 완료 주({edition_number(latest_completed)} {latest_completed})로 대체했습니다.",
            )
            bundle.meta.week_start = latest_completed
            bundle.meta.edition = edition_number(latest_completed)
            bundle.doc_id = make_doc_id(latest_completed, audit_input.category, entity.slug)

    national, prev_week, methodology = _national_block(
        rankings_resp.data if (rankings_resp is not None and rankings_err is None) else None,
        rankings_err,
        overview,
        overview_had_region,
        entity,
        bundle,
    )
    bundle.national = national
    bundle.meta.previous_week = prev_week

    # 방법론 버전
    bundle.meta.methodology_version = methodology
    if not bundle.meta.methodology_version and overview is not None:
        bundle.meta.methodology_version = None
    if not bundle.meta.methodology_version:
        method_resp, method_err = _settle(lambda: client.methodology())
        if method_resp is not None and method_err is None and isinstance(method_resp.data, dict):
            current = (method_resp.data.get("current") or {})
            bundle.meta.methodology_version = current.get("version")
    bundle.meta.methodology_version = bundle.meta.methodology_version or LATEST_METHODOLOGY

    # 지역 질문 + 지역 블록
    regional_questions: QuestionsResponse | None = None
    rq_resp, rq_err = settled.get("regional_questions", (None, None))
    if rq_resp is not None and rq_err is None:
        regional_questions = QuestionsResponse.model_validate(rq_resp.data)
    elif audit_input.region_id and rq_err is not None:
        bundle.add_limit("NO_REGIONAL_INDEX", "이 업종은 이 지역의 지수를 측정하지 않거나 지역 질문이 없습니다.")
    bundle.regional = _regional_block(
        overview, region_slug, region_name, regional_questions, entity, audit_input, bundle, overview_is_regional=overview_had_region
    )
    if audit_input.region_id and not bundle.regional.measured and not rq_err:
        bundle.add_limit("REGION_NOT_MEASURED", "이 업종·지역은 아직 측정되지 않았습니다.")

    # 이력 추이
    history_resp, history_err = settled["history"]
    trend = TrendBlock()
    if history_resp is not None and history_err is None:
        raw_history = history_resp.data
        parsed_points = parse_history_points(raw_history)
        entity_points = points_for_entity(parsed_points, entity.id, entity.slug)
        history_model = HistoryResponse.model_validate(raw_history)
        trend.weeks = [w.model_dump() for w in history_model.weeks]
        trend.points = trend_rows(entity_points)
        trend.broken_at = methodology_break(history_model.weeks)
        trend.span = rank_span(entity_points)
        if trend.points:
            trend.source = "history"
        if history_model.category is None:
            pass
    else:
        bundle.add_limit("HISTORY_UNAVAILABLE", "주별 순위 이력을 불러오지 못했습니다.")

    if trend.source == "none" and overview is not None and overview.trend:
        for cat_trend in overview.trend:
            key = cat_trend.category.key if cat_trend.category else None
            if key == audit_input.category or key is None:
                pts = [
                    {"week_start": p.week_start, "rank": p.rank, "score": None}
                    for p in cat_trend.points
                ]
                if pts:
                    trend.points = pts
                    trend.source = "overview"
                    trend.broken_at = methodology_break(cat_trend.points)
                    ranks = [p["rank"] for p in trend.points if p["rank"] is not None]
                    trend.span = (max(ranks) - min(ranks)) if len(ranks) >= 2 else None
                    break
    bundle.trend = trend

    # AI 표면
    models_list: list[Any] = []
    retired_models: list[Any] = []
    models_resp, models_err = settled["models"]
    if models_resp is not None and models_err is None:
        models_parsed = ModelsResponse.model_validate(models_resp.data)
        models_list = models_parsed.models
        retired_models = models_parsed.retired
        bundle.all_surfaces = [m.model_dump() for m in models_parsed.models]
    names = {m.model_id: (m.name or m.model_id) for m in [*models_list, *retired_models]}
    active_ids = [m.model_id for m in models_list]
    trend_from = trend.points[0]["week_start"] if trend.points else None
    trend_to = trend.points[-1]["week_start"] if trend.points else None

    surface: SurfaceSummary | None = None
    if overview_had_region:
        # 실서버 지역 overview에는 최상위 models[]가 없다(2026-12-21 실서버 교차 검증).
        # ① overview.questions[].models[] (점수 6표면 + 은퇴 2표면) ② 지역 질문 결과 cells_4w.cells 순으로 대체 집계한다.
        # 지역 엔티티는 전국 /matrix 행(0/32)으로 내려가지 않는다.
        if overview is not None and overview.models:
            surface = summarize_overview_models(overview.models, names, from_week=trend_from, to_week=trend_to)
        elif overview is not None:
            question_with_models = next((q for q in overview.questions if q.models), None)
            if question_with_models is not None:
                surface = summarize_overview_models(
                    question_with_models.models,
                    names,
                    from_week=question_with_models.from_week or trend_from,
                    to_week=question_with_models.to_week or trend_to,
                    active_ids=active_ids or None,
                )
            elif bundle.regional.question_slug:
                regional_slug = bundle.regional.question_slug
                is_regional_slug = bool(region_slug and regional_slug.endswith("--" + region_slug))
                rq_resp, rq_err = _settle(
                    lambda: client.question_results(
                        regional_slug,
                        region_id=audit_input.region_id if is_regional_slug else None,
                        week_key=week_key,
                    )
                )
                if rq_resp is not None and rq_err is None:
                    regional_results = QuestionResultsResponse.model_validate(rq_resp.data)
                    surface = summarize_question_results_surface(regional_results, entity.id, entity.slug)
        if surface is None or not surface.available:
            surface = SurfaceSummary(available=False)
            bundle.add_limit("SURFACES_UNAVAILABLE", "지역 AI 서비스별 언급 수치를 불러오지 못했습니다.")
    else:
        matrix_resp, matrix_err = settled["matrix"]
        if matrix_resp is not None and matrix_err is None:
            matrix_model = MatrixResponse.model_validate(matrix_resp.data)
            surface = summarize_matrix(matrix_model, entity.id, entity.slug)
            if surface is None:
                bundle.add_limit("MATRIX_ROW_MISSING", "AI별 언급 표(matrix)에 이 업체 행이 없어 업체 개요의 AI별 수치로 대체했습니다.")
        else:
            bundle.add_limit("MATRIX_UNAVAILABLE", "AI별 언급 표(matrix)를 불러오지 못했습니다.")
        if surface is None or not surface.available:
            if overview is not None and overview.models:
                surface = summarize_overview_models(overview.models, names)
            else:
                surface = SurfaceSummary(available=False)
                bundle.add_limit("SURFACES_UNAVAILABLE", "AI 서비스별 언급 수치를 불러오지 못했습니다.")
    bundle.surfaces = surface

    # 깊이
    bundle.depth = _depth_block(overview, audit_input)
    if bundle.depth.available and bundle.depth.score_summary:
        # 참고: score_summary는 은퇴 표면을 포함할 수 있다(6표면 합의 수와 다른 숫자).
        pass

    # 조건 질문
    fit = FitBlock()
    questions_resp, questions_err = settled["questions"]
    national_questions: list[Any] = []
    if questions_resp is not None and questions_err is None:
        national_questions = QuestionsResponse.model_validate(questions_resp.data).questions
    elif questions_err is not None:
        bundle.add_limit("QUESTIONS_UNAVAILABLE", "질문 목록을 불러오지 못했습니다.")
    regional_q_list = regional_questions.questions if regional_questions is not None else []
    all_questions = national_questions + [q for q in regional_q_list if q.slug not in {nq.slug for nq in national_questions}]

    fit.category_questions = bundle.depth.questions
    if overview is not None:
        fit.top_questions = top_questions_from_overview(overview.questions)

    if audit_input.need:
        fit.need_selected = True
        use_slug, followed_from, in_cat = resolve_question_choice(all_questions, audit_input.need)
        fit.need_slug = use_slug
        fit.followed_from = followed_from
        fit.question_in_category = in_cat
        if followed_from:
            bundle.add_limit(
                "RETIRED_QUESTION_FOLLOWED",
                f"은퇴한 질문({followed_from})을 후속 질문({use_slug})으로 바꿔 확인했습니다.",
            )
        chosen_question = next((q for q in all_questions if q.slug == use_slug), None)
        if chosen_question is not None:
            fit.need_text = chosen_question.text
        if not in_cat:
            bundle.add_limit("QUESTION_NOT_IN_CATEGORY", "이 업종 질문 목록에 없는 조건 질문입니다. 선택을 해제하고 확인했습니다.")
        elif use_slug:
            is_regional_slug = bool(region_slug and use_slug.endswith("--" + region_slug))
            qr_resp, qr_err = _settle(
                lambda: client.question_results(
                    use_slug,
                    region_id=audit_input.region_id if is_regional_slug else None,
                    week_key=week_key,
                )
            )
            if qr_resp is not None and qr_err is None:
                results = QuestionResultsResponse.model_validate(qr_resp.data)
                if not fit.need_text:
                    fit.need_text = results.question.text
                fit_result: QuestionFitResult = fit_from_question_results(results, entity.id, entity.slug)
                fit.mentioned = fit_result.mentioned
                fit.rank = fit_result.rank
                fit.top3 = fit_result.top3
                fit.response_statuses = fit_result.statuses.as_dict()
                fit.question_models = question_model_rows(results)
                fit.cells_summary = {
                    "consensus_count": fit_result.cells.consensus_count,
                    "active_trials": fit_result.cells.active_trials,
                    "active_mentions": fit_result.cells.active_mentions,
                    "retired_cells": [c.__dict__ for c in fit_result.cells.retired_cells],
                    "items": [c.__dict__ for c in fit_result.cells.items],
                    "weights_differ_from_national": weights_differ(results.models, models_list),
                    "week_start": results.week_start,
                    "methodology_version": results.methodology_version,
                }
            else:
                fit.mentioned = None
                bundle.add_limit("QUESTION_RESULTS_UNAVAILABLE", "조건 질문의 결과를 불러오지 못했습니다.")
    bundle.fit = fit

    # 근거 출처
    citations_obj: CitationsResponse | None = None
    if overview is None or not overview.sources:
        c_resp, c_err = _settle(lambda: client.citations(audit_input.category, week=None, limit=20, urls=3, week_key=week_key))
        if c_resp is not None and c_err is None:
            citations_obj = CitationsResponse.model_validate(c_resp.data)
    bundle.sources = build_sources(overview, citations_obj)
    if bundle.sources.fallback_category_level:
        bundle.add_limit("SOURCES_CATEGORY_LEVEL", "업체를 언급한 답변의 인용 출처가 비어 있어, 업종 전체 인기 인용 도메인(업체 한정 아님)으로 보완했습니다.")
    if not bundle.sources.available:
        bundle.add_limit("SOURCES_UNAVAILABLE", "근거 출처를 불러오지 못했습니다.")

    # 함께 언급
    if overview is not None:
        bundle.co_mentions = [
            {"id": c.id, "slug": c.slug, "name": c.name or c.slug or c.id, "answers": c.answers}
            for c in overview.co_mentions[:5]
        ]

    # 응답 측정 주 확인
    if rankings_resp is not None and rankings_err is None:
        rankings_week = RankingsResponse.model_validate(rankings_resp.data).week_start
        if rankings_week and rankings_week != bundle.meta.week_start and not audit_input.week:
            bundle.add_limit("WEEK_MISMATCH", f"응답 측정 주({rankings_week})가 기준 주({bundle.meta.week_start})와 다릅니다.")

    return bundle
