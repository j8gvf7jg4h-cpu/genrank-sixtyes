"""API 실측 응답 구조 quirks 8가지 테스트 (2026-12-21 v2.12.0 기준)."""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from sixeyes.audit.fit import fit_from_question_results
from sixeyes.audit.format import fmt_weight
from sixeyes.audit.history import parse_history_points, points_for_entity
from sixeyes.audit.rules import SOURCE_TYPE_LABELS
from sixeyes.audit.sources import build_sources, type_label
from sixeyes.audit.surface import (
    matrix_window_weeks,
    question_model_rows,
    summarize_matrix,
    summarize_question_cells,
    weights_differ,
)
from sixeyes.config import Settings, POHANG_REGION_ID
from sixeyes.genrank.types import (
    MethodologyResponse,
    MatrixResponse,
    ModelsResponse,
    OverviewResponse,
    QuestionResultsResponse,
    QuestionsResponse,
)
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, kst

FIXTURES = PROJECT_ROOT / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


# 1. /history의 points[]는 최상위 배열 -------------------------------------
def test_quirk1_history_points는_응답_최상위_배열이다():
    raw = _load("history_services-home-electrical.json")
    assert isinstance(raw["points"], list) and len(raw["points"]) == 40
    # 엔티티 안에는 points 키가 없다(문서와 다른 실측 구조)
    assert all("points" not in ent for ent in raw["entities"])
    points = parse_history_points(raw)
    assert len(points) == 40
    wool = points_for_entity(points, "fx-ent-wool", "wool-enc")
    assert [p.rank for p in wool] == [3, 3, 3, 3]
    assert [p.week_start for p in wool] == ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
    assert all(p.entity_id == "fx-ent-wool" for p in wool)


def test_quirk1_문서모양_entities_points도_대체로_읽는다():
    doc_shape = {
        "weeks": [{"week_start": "2026-12-20", "methodology_version": "7.2"}],
        "entities": [
            {
                "id": "e1",
                "slug": "e1",
                "name": "업체",
                "current_rank": 2,
                "points": [{"week_start": "2026-12-20", "rank": 2, "score": 50.0}],
            }
        ],
    }
    points = parse_history_points(doc_shape)
    assert len(points) == 1
    assert points[0].entity_id == "e1"
    assert points[0].rank == 2


def test_quirk1_fixture_client는_entity로_최상위_points를_필터링한다(fixture_client):
    resp = fixture_client.history("services-home-electrical", weeks=8, top=10, entity="fx-ent-wool")
    assert all(p["entity_id"] == "fx-ent-wool" for p in resp.data["points"])
    assert len(resp.data["points"]) == 4
    # 순위 밖 업체(한라전기)는 points가 비고 entities에 stub이 붙는다
    hanra = fixture_client.history("services-home-electrical", weeks=8, top=10, entity="fx-ent-hanra")
    assert hanra.data["points"] == []
    assert any(e["id"] == "fx-ent-hanra" for e in hanra.data["entities"])


# 2. matrix window에 weeks 없음 · surfaces[].weight 0~100 정수 ------------
def test_quirk2_matrix_window에는_weeks가_없고_주수를_계산한다():
    raw = _load("matrix_services-home-electrical.json")
    assert "weeks" not in raw["window"]
    assert raw["window"] == {"from_week": "2026-11-29", "to_week": "2026-12-20"}
    matrix = MatrixResponse.model_validate(raw)
    assert matrix.window.weeks is None
    assert matrix_window_weeks(matrix.window.from_week, matrix.window.to_week, matrix.window.weeks) == 4
    summary = summarize_matrix(matrix, "fx-ent-wool", "wool-enc")
    assert summary is not None
    assert summary.weeks == 4


def test_quirk2_matrix_weight는_0에서_100_정수_스케일이다():
    raw = _load("matrix_services-home-electrical.json")
    weights = [s["weight"] for s in raw["surfaces"]]
    assert weights == [25, 20, 15, 15, 15, 10]
    assert all(isinstance(w, int) for w in weights)
    assert sum(weights) == 100
    models = ModelsResponse.model_validate(_load("models.json"))
    model_weights = [m.weight for m in models.models]
    assert all(isinstance(w, float) and 0 < w <= 1 for w in model_weights)
    assert abs(sum(model_weights) - 1.0) < 1e-9
    # 표시 함수가 두 스케일을 구분한다
    assert "0~100" in fmt_weight(25, "matrix100")
    assert "0~1" in fmt_weight(0.25, "models1")


def test_quirk2_surface_weight_scale을_기록한다(fixture_client):
    matrix = MatrixResponse.model_validate(_load("matrix_services-home-electrical.json"))
    summary = summarize_matrix(matrix, "fx-ent-wool", "wool-enc")
    assert summary.weight_scale == "matrix100"
    # pin된 순위 밖 업체 행(rank null)도 찾는다 — FixtureClient가 pin 요청에 pinned 행을 붙인다
    pinned_raw = fixture_client.matrix("services-home-electrical", limit=15, pin="fx-ent-hanra").data
    pinned_row = next(r for r in pinned_raw["rows"] if r["id"] == "fx-ent-hanra")
    assert pinned_row["rank"] is None and pinned_row["pinned"] is True
    hanra = summarize_matrix(MatrixResponse.model_validate(pinned_raw), "fx-ent-hanra", "hanra-electric")
    assert hanra is not None and hanra.available
    assert hanra.consensus_count == 2


# 3. 질문 결과 cells_4w 8표면 · 지역 가중치 차이 ---------------------------
def test_quirk3_cells_4w는_8표면이고_합의는_점수_표면_6곳만_센다():
    raw = _load("question_results_services-home-electrical--pohang.json")
    cells = raw["cells_4w"]["cells"]
    assert "entities" not in raw["cells_4w"]  # 실서버는 평탄 배열
    assert len(cells) == 32  # 4개 업체 × 8표면
    assert all(c["entity_id"] for c in cells)
    hanra_rows = [c for c in cells if c["entity_id"] == "fx-ent-hanra"]
    assert len(hanra_rows) == 8
    assert cells[-1]["entity_id"] != "fx-ent-hanra"  # 다른 업체 행이 마지막에 와도 덮어쓰지 않는다
    results = QuestionResultsResponse.model_validate(raw)
    summary = summarize_question_cells(results, "fx-ent-hanra", "hanra-electric")
    assert len(summary.items) == 6
    assert summary.consensus_count == 6
    assert (summary.active_mentions, summary.active_trials) == (18, 24)
    assert len(summary.retired_cells) == 2
    assert all((c.trials, c.mentions) == (1, 1) for c in summary.retired_cells)
    # 은퇴 표면을 포함한 score_summary는 20/26이다
    overview = OverviewResponse.model_validate(_load("overview_hanra-electric_pohang.json"))
    assert overview.models == []  # 실서버 지역 overview에는 최상위 models[]가 없다
    assert overview.entity.score_summary.mentions_4w == 20
    assert overview.entity.score_summary.trials_4w == 26
    active_ids = {"chatgpt", "naver_ai_briefing", "naver_ai_tab", "claude", "gemini", "google_ai_overview"}
    qmodels = overview.questions[0].models
    assert len(qmodels) == 8
    assert sum(m.mentions for m in qmodels if m.model_id in active_ids) == 18
    assert sum(m.trials for m in qmodels if m.model_id in active_ids) == 24
    retired_models = [m for m in qmodels if m.model_id not in active_ids]
    assert len(retired_models) == 2
    assert all((m.trials, m.mentions) == (1, 1) for m in retired_models)


def test_quirk3_지역_질문_models_weight가_전국과_다르다():
    regional = QuestionResultsResponse.model_validate(_load("question_results_services-home-electrical--pohang.json"))
    national = QuestionResultsResponse.model_validate(_load("question_results_home-electrical-best-commercial-electrical-2.json"))
    models = ModelsResponse.model_validate(_load("models.json"))
    reg_weights = {m.model_id: m.weight for m in regional.models}
    nat_weights = {m.model_id: m.weight for m in national.models}
    assert reg_weights["naver_ai_briefing"] == pytest.approx(0.33)
    assert nat_weights["naver_ai_briefing"] == pytest.approx(0.20)
    assert sum(reg_weights.values()) == pytest.approx(1.0)
    assert weights_differ(regional.models, models.models) is True
    assert weights_differ(national.models, models.models) is False


# 4. questions?region_id= 의 meta.scope가 national / region_id null ------
def test_quirk4_지역질문_목록도_meta_scope는_national_region_id는_null이다(fixture_client):
    resp = fixture_client.questions("services-home-electrical", region_id=POHANG_REGION_ID)
    assert resp.data["meta"]["scope"] == "national"
    assert resp.data["meta"]["region_id"] is None
    assert resp.data["questions"][0]["region_id"] is None
    assert resp.data["questions"][0]["slug"] == "services-home-electrical--pohang"
    parsed = QuestionsResponse.model_validate(resp.data)
    assert parsed.questions[0].gate["published"] is True


def test_quirk4_scope는_meta가_아니라_쿼리_파라미터로_구분한다(make_bundle):
    bundle = make_bundle(entity="한라전기", claim="regional_1st", region=POHANG_REGION_ID)
    assert bundle.regional.requested is True
    assert bundle.regional.measured is True
    assert bundle.regional.region_name == "포항시"
    assert bundle.regional.region_slug == "pohang"
    assert bundle.regional.rank == 1
    assert bundle.regional.total == 53
    # 질문 목록의 meta.scope가 national이어도 지역 블록이 만들어진다
    assert bundle.regional.question_slug == "services-home-electrical--pohang"


# 5. 질문 결과 models[].collection은 serpapi 표면도 "api" ---------------
def test_quirk5_질문결과_models_collection은_검색표면도_api다():
    for name in [
        "question_results_home-electrical-best-commercial-electrical-2.json",
        "question_results_electrical-callout-repair-cheap.json",
        "question_results_services-home-electrical--pohang.json",
        "question_results_software-production-management-recommend.json",
    ]:
        raw = _load(name)
        assert len(raw["models"]) == 6
        assert all(m["collection"] == "api" for m in raw["models"])
        # 검색 표면(web_search=True)도 collection은 api로 온다
        search_surfaces = [m for m in raw["models"] if m["web_search"]]
        assert len(search_surfaces) == 3
        assert all(m["collection"] == "api" for m in search_surfaces)


def test_quirk5_models_원본은_serp이고_파서는_그대로_보존한다():
    models = ModelsResponse.model_validate(_load("models.json"))
    by_id = {m.model_id: m for m in models.models}
    assert by_id["naver_ai_briefing"].collection == "serp"
    assert by_id["chatgpt"].collection == "api"
    results = QuestionResultsResponse.model_validate(_load("question_results_services-home-electrical--pohang.json"))
    rows = question_model_rows(results)
    by_row = {r["model_id"]: r for r in rows}
    assert by_row["naver_ai_briefing"]["collection"] == "api"
    assert by_row["naver_ai_briefing"]["web_search"] is True


# 6. citations[].type의 blog.naver.com은 "portal" -------------------------
def test_quirk6_blog_naver_com_인용_유형은_portal이다():
    raw = _load("question_results_services-home-electrical--pohang.json")
    citations = [c for resp in raw["responses"] for c in resp["citations"]]
    blog = [c for c in citations if c["domain"] == "blog.naver.com"]
    assert blog and all(c["type"] == "portal" for c in blog)
    assert type_label("portal") == "포털"
    assert SOURCE_TYPE_LABELS["portal"] == "포털"


def test_quirk6_overview_sources도_blog_naver_com_portal을_그대로_둔다():
    overview = OverviewResponse.model_validate(_load("overview_hanra-electric_pohang.json"))
    summary = build_sources(overview)
    blog = next(item for item in summary.items if item.domain == "blog.naver.com")
    assert blog.type == "portal"
    assert blog.type_label == "포털"
    assert blog.is_blog is True


# 7. /methodology의 question_rank_formula·publish_gate null --------------
def test_quirk7_methodology_null_필드를_받아들인다(fixture_client):
    resp = fixture_client.methodology()
    raw = resp.data
    assert raw["changelog"]
    assert all(entry["question_rank_formula"] is None for entry in raw["changelog"])
    assert all(entry["publish_gate"] is None for entry in raw["changelog"])
    parsed = MethodologyResponse.model_validate(raw)
    assert parsed.current["version"] == "7.2"
    assert parsed.next["version"] == "7.3"
    assert parsed.next["effective_from"] == "2026-12-27"


# 8. 국내 질문 gate는 전부 null · v7.3 합산 목록 단정 금지 ---------------
def test_quirk8_국내_질문_gate는_전부_null이다(fixture_client):
    resp = fixture_client.questions("services-home-electrical")
    questions = resp.data["questions"]
    active = [q for q in questions if q["status"] == "active"]
    retired = [q for q in questions if q["status"] == "retired"]
    assert len(active) == 8
    assert len(retired) == 5
    assert resp.data["total"] == 13
    assert all(q["gate"] is None for q in questions)


def test_quirk8_지역_질문에만_gate가_있다(fixture_client):
    resp = fixture_client.questions("services-home-electrical", region_id=POHANG_REGION_ID)
    gate = resp.data["questions"][0]["gate"]
    assert gate == {"published": True, "entities": 53, "models_agreeing": 8, "weeks": 12}


def test_quirk8_화면은_v7_3_질문_합산을_단정하지_않는다():
    # v12.0 — 이 테스트는 문구 계약만 본다. 실제 키가 있는 환경에서도 결정적으로 돌도록 fixture 모드로 고정한다.
    client = TestClient(create_app(Settings(api_key=None, mode="fixture")))
    html = client.get(
        "/audit",
        params={
            "entity": "한라전기",
            "category": "services-home-electrical",
            "region": POHANG_REGION_ID,
            "claim": "regional_1st",
        },
    ).text
    assert "카테고리 순위에 반영되는 질문" not in html
    assert "질문 8개 모두 합산" not in html
    assert "8개 질문을 모두 합산" not in html
    assert "단정은 하지 않습니다" in html
    assert "v7.3" in html


def test_quirk8_질문_목록의_은퇴_질문은_replaced_by를_가진다(fixture_client):
    questions = fixture_client.questions("services-home-electrical").data["questions"]
    active_slugs = {q["slug"] for q in questions if q["status"] == "active"}
    retired = [q for q in questions if q["status"] == "retired"]
    replaced = [q for q in retired if q.get("replaced_by")]
    assert len(replaced) == 4
    assert all(q["replaced_by"] in active_slugs for q in replaced)
    assert len(retired) - len(replaced) == 1


def test_quirk3_지역_질문_fit_계산은_점수표면만_쓴다():
    raw = _load("question_results_services-home-electrical--pohang.json")
    results = QuestionResultsResponse.model_validate(raw)
    fit = fit_from_question_results(results, "fx-ent-hanra", "hanra-electric")
    assert fit.mentioned is True
    assert fit.rank == 1
    assert fit.statuses.ok == 5
    assert fit.statuses.empty == 1
    assert fit.statuses.failed == 0
    assert fit.cells.consensus_count == 6
    assert (fit.cells.active_mentions, fit.cells.active_trials) == (18, 24)
    assert [t["name"] for t in fit.top3] == ["한라전기", "동남계전 전기공사", "성우계전"]
