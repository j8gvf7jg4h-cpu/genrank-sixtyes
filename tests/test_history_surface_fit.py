"""이력·표면·조건 질문 순수 함수 테스트."""

from __future__ import annotations

import json

import pytest

from sixeyes.audit.fit import (
    fit_from_question_results,
    order_questions_by_keyword,
    resolve_question_choice,
    top_questions_from_overview,
)
from sixeyes.audit.history import (
    major_version,
    methodology_break,
    points_for_entity,
    rank_span,
    trend_rows,
)
from sixeyes.audit.surface import (
    QuestionCellsSummary,
    matrix_window_weeks,
    summarize_matrix,
    summarize_overview_models,
    summarize_question_cells,
    surface_weight_scale,
    weights_by_model,
    weights_differ,
)
from sixeyes.genrank.types import (
    Cell4wItem,
    Cells4w,
    EntityModel,
    EntityQuestion,
    HistoryPoint,
    MatrixCell,
    MatrixResponse,
    MatrixRow,
    MatrixSurface,
    MatrixWindow,
    ModelInfo,
    Question,
    QuestionResultsResponse,
)
from tests.conftest import PROJECT_ROOT

FIXTURES = PROJECT_ROOT / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# --- history -------------------------------------------------------------
def test_major_version과_방법론_끊김():
    assert major_version("7.2") == "7"
    assert major_version(None) is None
    weeks_minor = [
        {"week_start": "2026-12-13", "methodology_version": "7.1"},
        {"week_start": "2026-12-20", "methodology_version": "7.2"},
    ]
    assert methodology_break(weeks_minor) is None
    weeks_major = [
        {"week_start": "2026-11-29", "methodology_version": "6.9"},
        {"week_start": "2026-12-06", "methodology_version": "7.0"},
        {"week_start": "2026-12-13", "methodology_version": "7.1"},
    ]
    assert methodology_break(weeks_major) == "2026-12-06"


def test_rank_span과_정렬():
    points = [
        HistoryPoint(week_start="2026-12-20", entity_id="e1", rank=5),
        HistoryPoint(week_start="2026-12-06", entity_id="e1", rank=1),
        HistoryPoint(week_start="2026-12-13", entity_id="e1", rank=3),
    ]
    assert rank_span(points) == 4
    rows = trend_rows(points)
    assert [r["week_start"] for r in rows] == ["2026-12-06", "2026-12-13", "2026-12-20"]
    assert rank_span([HistoryPoint(week_start="2026-12-20", rank=1)]) is None
    assert rank_span([]) is None


def test_points_for_entity는_태그가_없으면_전체를_쓴다():
    bare = [HistoryPoint(week_start="2026-12-20", rank=1)]
    assert points_for_entity(bare, "e1") == bare
    tagged = [HistoryPoint(week_start="2026-12-20", entity_id="e2", rank=1)]
    assert points_for_entity(tagged, "e1") == []


# --- surface -------------------------------------------------------------
def test_matrix_window_weeks():
    assert matrix_window_weeks("2026-11-29", "2026-12-20", None) == 4
    assert matrix_window_weeks("2026-12-13", "2026-12-20", None) == 2
    assert matrix_window_weeks("2026-12-20", "2026-12-20", None) == 1
    assert matrix_window_weeks(None, "2026-12-20", None) is None
    assert matrix_window_weeks("2026-12-20", "2026-12-13", None) is None
    assert matrix_window_weeks("2026-11-29", "2026-12-20", 5) == 5


def test_surface_weight_scale():
    assert surface_weight_scale("matrix") == "matrix100"
    assert surface_weight_scale("overview") == "models1"
    assert surface_weight_scale("question") == "models1"


def test_summarize_matrix_관측표면은_제외하고_점수표면만_센다():
    matrix = MatrixResponse(
        window=MatrixWindow(from_week="2026-11-29", to_week="2026-12-20"),
        surfaces=[
            MatrixSurface(model_id="a", name="A", role="scored", weight=50),
            MatrixSurface(model_id="b", name="B", role="scored", weight=30),
            MatrixSurface(model_id="c", name="C", role="observed", weight=20),
        ],
        rows=[
            MatrixRow(
                id="e1",
                slug="e1",
                name="업체",
                rank=2,
                cells=[
                    MatrixCell(model_id="a", trials=10, mentions=4),
                    MatrixCell(model_id="b", trials=0, mentions=0),
                    MatrixCell(model_id="c", trials=10, mentions=10),
                ],
            )
        ],
    )
    summary = summarize_matrix(matrix, "e1")
    assert summary is not None
    assert [i.model_id for i in summary.items] == ["a", "b"]
    assert [i.model_id for i in summary.excluded] == ["c"]
    assert summary.consensus_count == 1
    assert summary.items[1].rate is None  # trials 0 → 비율 계산 금지
    assert summary.excluded_reason == "관측 전용 표면(집계 제외)"
    assert summary.weeks == 4


def test_summarize_matrix_행이_없으면_None():
    matrix = MatrixResponse(
        window=MatrixWindow(from_week="2026-11-29", to_week="2026-12-20"),
        surfaces=[MatrixSurface(model_id="a", name="A", role="scored", weight=100)],
        rows=[],
    )
    assert summarize_matrix(matrix, "missing") is None


def test_summarize_overview_models_대체경로():
    models = [EntityModel(model_id="a", trials=4, mentions=2), EntityModel(model_id="b", trials=4, mentions=0)]
    summary = summarize_overview_models(models, {"a": "GPT-6 Luna", "b": "Claude Haiku 5.5"}, from_week="2026-11-29", to_week="2026-12-20")
    assert summary.available
    assert summary.source == "overview"
    assert [i.name for i in summary.items] == ["GPT-6 Luna", "Claude Haiku 5.5"]
    assert summary.consensus_count == 1
    assert (summary.total_mentions, summary.total_trials) == (2, 8)
    assert summary.items[0].rate == pytest.approx(0.5)


def test_summarize_question_cells_업체가_없으면_0으로_본다():
    results = QuestionResultsResponse.model_validate(_load("question_results_home-electrical-best-commercial-electrical-2.json"))
    summary = summarize_question_cells(results, "fx-ent-hanra", "hanra-electric")
    assert summary.available
    assert summary.consensus_count == 0
    assert (summary.active_mentions, summary.active_trials) == (0, 24)
    assert len(summary.retired_cells) == 2


def test_summarize_question_cells_은퇴표면_분리():
    results = QuestionResultsResponse.model_validate(_load("question_results_services-home-electrical--pohang.json"))
    summary = summarize_question_cells(results, "fx-ent-hanra")
    assert summary.consensus_count == 6
    assert (summary.active_mentions, summary.active_trials) == (18, 24)
    assert sum(c.mentions for c in summary.retired_cells) == 2
    assert sum(c.trials for c in summary.retired_cells) == 2


def test_weights_by_model과_weights_differ():
    left = [ModelInfo(model_id="a", weight=0.33), ModelInfo(model_id="b", weight=0.67)]
    right = [ModelInfo(model_id="a", weight=0.2), ModelInfo(model_id="b", weight=0.8)]
    assert weights_by_model(left) == {"a": 0.33, "b": 0.67}
    assert weights_differ(left, right) is True
    assert weights_differ(left, left) is False
    assert weights_differ([ModelInfo(model_id="x", weight=0.5)], left) is False


# --- fit -----------------------------------------------------------------
def test_resolve_question_choice_활성_질문은_그대로():
    questions = [Question(slug="q1", text="질문1", status="active")]
    assert resolve_question_choice(questions, "q1") == ("q1", None, True)
    assert resolve_question_choice(questions, None) == (None, None, False)
    assert resolve_question_choice(questions, "nope") == ("nope", None, False)


def test_resolve_question_choice_은퇴_질문은_후속으로_1회_이동():
    questions = [
        Question(slug="old", text="옛 질문", status="retired", replaced_by="new"),
        Question(slug="new", text="새 질문", status="active"),
        Question(slug="gone", text="후속 없음", status="retired", replaced_by=None),
    ]
    assert resolve_question_choice(questions, "old") == ("new", "old", True)
    assert resolve_question_choice(questions, "gone") == ("gone", None, True)


def test_order_questions_by_keyword는_활성만_키워드_일치를_위로():
    questions = [
        Question(slug="a", text="배관 막힘 뚫는 업체", status="active"),
        Question(slug="b", text="공장 배관 공사 업체", status="active"),
        Question(slug="c", text="공장 배관 옛 질문", status="retired"),
    ]
    ordered = order_questions_by_keyword(questions, "공장")
    assert [q.slug for q in ordered] == ["b", "a"]
    assert [q.slug for q in order_questions_by_keyword(questions, None)] == ["a", "b"]


def test_top_questions_from_overview는_활성만_포함률_내림차순():
    questions = [
        EntityQuestion(slug="a", text="A", status="active", inclusion_rate_4w=0.2),
        EntityQuestion(slug="b", text="B", status="active", inclusion_rate_4w=0.5),
        EntityQuestion(slug="c", text="C", status="retired", inclusion_rate_4w=0.9),
        EntityQuestion(slug="d", text="D", status="active", inclusion_rate_4w=None),
    ]
    top = top_questions_from_overview(questions)
    assert [x["slug"] for x in top] == ["b", "a", "d"]
    assert top[0]["inclusion_rate_4w"] == 0.5


def test_fit_from_question_results_언급업체_순위와_상위3():
    results = QuestionResultsResponse.model_validate(_load("question_results_home-electrical-best-commercial-electrical-2.json"))
    fit = fit_from_question_results(results, "fx-ent-wool", "wool-enc")
    assert fit.mentioned is True
    assert fit.rank == 2  # 답변 내 언급 순서 최소값(2위)
    assert [t["name"] for t in fit.top3] == ["우일이엔씨", "하은전기공사", "기린전기"]
    assert fit.statuses.as_dict() == {"ok": 6, "empty": 0, "failed": 0}
    assert fit.cells.consensus_count == 4  # 3,2,1,1,0,0
    assert (fit.cells.active_mentions, fit.cells.active_trials) == (7, 24)
    assert len(fit.cells.retired_cells) == 2
    assert all((c.mentions, c.trials) == (0, 1) for c in fit.cells.retired_cells)


def test_fit_from_question_results_빈응답도_집계한다():
    results = QuestionResultsResponse.model_validate(_load("question_results_services-home-electrical--pohang.json"))
    fit = fit_from_question_results(results, "fx-ent-hanra", "hanra-electric")
    assert fit.statuses.ok == 5
    assert fit.statuses.empty == 1
