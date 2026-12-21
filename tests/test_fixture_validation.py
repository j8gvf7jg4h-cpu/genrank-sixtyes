"""2026-52 실측 수치 fixture 검증 — 모든 fixture가 타입에 맞고 실측 기준값을 담고 있는지."""

from __future__ import annotations

import json

import pytest

from sixeyes.config import (
    LATEST_COMPLETED_WEEK,
    LATEST_EDITION,
    LATEST_METHODOLOGY,
    POHANG_REGION_ID,
    REPRESENTATIVE_CATEGORIES,
    edition_number,
)
from sixeyes.genrank.types import (
    CategoriesResponse,
    CitationsResponse,
    EntitySearchResponse,
    HistoryResponse,
    MatrixResponse,
    MethodologyResponse,
    ModelsResponse,
    OverviewResponse,
    QuestionResultsResponse,
    QuestionsResponse,
    RankingsResponse,
    RegionsResponse,
    RunsResponse,
)
from tests.conftest import PROJECT_ROOT

FIXTURES = PROJECT_ROOT / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_fixture_파일이_모두_유효한_JSON이다():
    files = sorted(FIXTURES.glob("*.json"))
    assert len(files) >= 30
    for path in files:
        json.loads(path.read_text(encoding="utf-8"))


def test_모든_fixture가_해당_타입으로_파싱된다():
    parsers = {
        "runs.json": RunsResponse,
        "categories.json": CategoriesResponse,
        "regions.json": RegionsResponse,
        "models.json": ModelsResponse,
        "methodology.json": MethodologyResponse,
        "search.json": EntitySearchResponse,
    }
    for name, model in parsers.items():
        model.model_validate(_load(name))
    for path in sorted(FIXTURES.glob("rankings_*.json")):
        RankingsResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FIXTURES.glob("history_*.json")):
        HistoryResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FIXTURES.glob("matrix_*.json")):
        MatrixResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FIXTURES.glob("questions_*.json")):
        QuestionsResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FIXTURES.glob("question_results_*.json")):
        QuestionResultsResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FIXTURES.glob("overview_*.json")):
        OverviewResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FIXTURES.glob("citations_*.json")):
        CitationsResponse.model_validate(json.loads(path.read_text(encoding="utf-8")))


def test_최신_완료_주는_2026_12_20_에디션_2026_52_방법론_7_2이고_측정중_주가_없다():
    runs = RunsResponse.model_validate(_load("runs.json"))
    national = [r for r in runs.runs if r.scope == "national"]
    completed = [r.week_start for r in national if r.status == "completed"]
    running = [r.week_start for r in runs.runs if r.status == "running"]
    assert max(completed) == "2026-12-20" == LATEST_COMPLETED_WEEK
    assert running == []
    assert edition_number(max(completed)) == "2026-52" == LATEST_EDITION
    rankings = RankingsResponse.model_validate(_load("rankings_services-home-electrical.json"))
    assert rankings.methodology_version == "7.2" == LATEST_METHODOLOGY
    assert rankings.previous_week == "2026-12-13"


def test_전기_공사업체_2026_52_실측_수치():
    rankings = RankingsResponse.model_validate(_load("rankings_services-home-electrical.json"))
    assert rankings.total == 188
    top = rankings.rankings[:5]
    assert [(r.rank, r.name, round(r.score, 4)) for r in top] == [
        (1, "숨고", 200.9959),
        (2, "미소", 97.8349),
        (3, "우일이엔씨", 68.6598),
        (4, "바른전기", 68.4052),
        (5, "당근", 45.3892),
    ]
    assert all(r.id != "fx-ent-hanra" for r in rankings.rankings)


def test_전기_질문은_active8_retired5_총13이다():
    resp = QuestionsResponse.model_validate(_load("questions_services-home-electrical.json"))
    active = [q for q in resp.questions if q.status == "active"]
    retired = [q for q in resp.questions if q.status == "retired"]
    assert len(active) == 8
    assert len(retired) == 5
    assert resp.total == 13
    factory = next(q for q in active if q.slug == "home-electrical-best-commercial-electrical-2")
    assert "공장이나 창고" in factory.text
    assert factory.score == 14
    cheap = next(q for q in active if q.slug == "electrical-callout-repair-cheap")
    assert "출장 수리비" in cheap.text
    assert cheap.score == 56


def test_포항_지역_실측_수치():
    regions = RegionsResponse.model_validate(_load("regions.json"))
    pohang = next(r for r in regions.regions if r.id == POHANG_REGION_ID)
    assert pohang.id == "44972680-30c1-4b92-9561-a584159d8a69"
    assert pohang.slug == "pohang"
    assert pohang.name_ko == "포항시"
    assert "포항" in pohang.aliases  # 검색 매칭용 별칭은 그대로 유지
    assert any(leaf.key == "services-home-electrical" for leaf in pohang.leaves)
    assert pohang.leaves[0].published is True

    overview = OverviewResponse.model_validate(_load("overview_hanra-electric_pohang.json"))
    assert overview.entity.region is not None and overview.entity.region.name_ko == "포항시"
    cat = next(c for c in overview.categories if c.key == "services-home-electrical")
    assert cat.rank == 1
    assert cat.total == 53
    assert cat.score == pytest.approx(62.8999)
    # 실서버 지역 overview에는 최상위 models[]가 없다 → questions[0].models[]에 6표면 + 은퇴 2표면
    assert overview.models == []
    assert overview.questions[0].slug == "services-home-electrical--pohang"
    qmodels = overview.questions[0].models
    assert len(qmodels) == 8
    active_ids = {"chatgpt", "naver_ai_briefing", "naver_ai_tab", "claude", "gemini", "google_ai_overview"}
    active = [m for m in qmodels if m.model_id in active_ids]
    assert len(active) == 6 and all((m.mentions, m.trials) == (3, 4) for m in active)
    assert sum(m.mentions for m in active) == 18
    assert sum(m.trials for m in active) == 24
    retired = [m for m in qmodels if m.model_id not in active_ids]
    assert len(retired) == 2 and all((m.mentions, m.trials) == (1, 1) for m in retired)
    assert overview.entity.score_summary.mentions_4w == 20
    assert overview.entity.score_summary.trials_4w == 26
    assert overview.entity.site is None
    region_entry = overview.regions[0]
    assert region_entry.region_id == POHANG_REGION_ID
    assert region_entry.region_slug == "pohang"
    assert region_entry.rank == 1
    assert region_entry.score == pytest.approx(62.8999)
    assert region_entry.week_start == "2026-12-20"
    # total·consensus_entities는 실서버 regions[]에 없을 수 있어 fixture에서 제거하고, 지역 질문 gate로 보완한다
    assert region_entry.total is None
    assert region_entry.consensus_entities is None
    pohang_questions = QuestionsResponse.model_validate(_load("questions_services-home-electrical--pohang.json"))
    gate = pohang_questions.questions[0].gate
    assert gate == {"published": True, "entities": 53, "models_agreeing": 8, "weeks": 12}


def test_대표_6개_업종_key와_브랜드수_질문수():
    cats = CategoriesResponse.model_validate(_load("categories.json"))
    by_key = {c.key: c for c in cats.categories}
    expected = {
        "services-home-electrical": (188, 8),
        "services-home-plumbing": (190, 8),
        "services-home-roofing": (182, 8),
        "services-home-hvac": (208, 8),
        "products-home-tools": (438, 8),
        "software-industry": (859, 23),
    }
    for key, (brands, questions) in expected.items():
        assert key in by_key
        assert by_key[key].brands == brands
        assert by_key[key].questions == questions
    assert by_key["services-home-hvac"].model_dump().get("is_new") is True
    assert "services-home-pest-control" in by_key
    assert by_key["services-home-pest-control"].brands == 132
    # 상수 표의 대표 6개도 같은 key·브랜드 수
    const_map = {c["key"]: c for c in REPRESENTATIVE_CATEGORIES}
    for key, (brands, _) in expected.items():
        assert const_map[key]["brands"] == brands


def test_산업별_전문_소프트웨어_이카운트_ERP_10위():
    rankings = RankingsResponse.model_validate(_load("rankings_software-industry.json"))
    assert rankings.total == 859
    ecount = next(r for r in rankings.rankings if r.name == "이카운트 ERP")
    assert ecount.rank == 10
    assert ecount.score == pytest.approx(98.5691)
    overview = OverviewResponse.model_validate(_load("overview_ecount-erp.json"))
    cat = overview.categories[0]
    assert cat.key == "software-industry"
    assert cat.rank == 10
    assert cat.total == 859
    assert cat.score == pytest.approx(98.5691)
    questions = QuestionsResponse.model_validate(_load("questions_software-industry.json"))
    assert questions.total == 23 == len(questions.questions)
    q = next(x for x in questions.questions if x.slug == "software-production-management-recommend")
    assert "생산 관리 프로그램" in q.text
    results = QuestionResultsResponse.model_validate(_load("question_results_software-production-management-recommend.json"))
    assert results.models[0].collection == "api"
    assert results.responses[0].entities[0].name == "이카운트 ERP"
    assert results.responses[0].entities[0].rank == 1


def test_공구_및_DIY_장비_실측_수치():
    rankings = RankingsResponse.model_validate(_load("rankings_products-home-tools.json"))
    assert rankings.total == 438
    assert rankings.rankings[0].name == "Leatherman Wave+"
    assert rankings.rankings[0].score == pytest.approx(87.0)
    assert rankings.rankings[1].name == "보쉬 GO 3"
    assert rankings.rankings[1].score == pytest.approx(61.3)
    assert rankings.rankings[2].name == "전동 드릴(보쉬 GSR 120-LI)"
    assert rankings.rankings[2].score == pytest.approx(53.5)


def test_models_패널은_6개_점수표면과_2개_은퇴표면이다():
    models = ModelsResponse.model_validate(_load("models.json"))
    assert len(models.models) == 6
    assert len(models.retired) == 2
    assert [m.model_id for m in models.models] == [
        "chatgpt",
        "naver_ai_briefing",
        "naver_ai_tab",
        "claude",
        "gemini",
        "google_ai_overview",
    ]
    assert all(m.collection in {"api", "serp"} for m in models.models)


def test_전국_질문_결과_fixture_검증():
    for name in [
        "question_results_home-electrical-best-commercial-electrical-2.json",
        "question_results_electrical-callout-repair-cheap.json",
        "question_results_services-home-electrical--pohang.json",
    ]:
        results = QuestionResultsResponse.model_validate(_load(name))
        assert results.week_start == "2026-12-20"
        assert results.methodology_version == "7.2"
        assert len(results.models) == 6
        assert len(results.responses) == 6
        assert all(m.collection == "api" for m in results.models)
        assert results.cells_4w is not None
        # 실서버 평탄 배열: entities[] 없음, 각 행에 entity_id, 업체 수 × 8표면
        assert results.cells_4w.entities == []
        assert len(results.cells_4w.cells) % 8 == 0
        assert all(c.entity_id for c in results.cells_4w.cells)
        assert len({c.entity_id for c in results.cells_4w.cells}) == len(results.cells_4w.cells) // 8

    factory = QuestionResultsResponse.model_validate(_load("question_results_home-electrical-best-commercial-electrical-2.json"))
    top3 = [e.name for e in factory.responses[0].entities[:3]]
    assert top3 == ["우일이엔씨", "하은전기공사", "기린전기"]
    assert [e.rank for e in factory.responses[0].entities[:3]] == [2, 3, 4]
    cheap = QuestionResultsResponse.model_validate(_load("question_results_electrical-callout-repair-cheap.json"))
    assert [e.name for e in cheap.responses[0].entities[:3]] == ["숨고", "당근", "전기삼촌"]


def test_matrix_fixture의_표면_weight는_정수이고_합계_100이다():
    matrix = MatrixResponse.model_validate(_load("matrix_services-home-electrical.json"))
    assert [s.weight for s in matrix.surfaces] == [25, 20, 15, 15, 15, 10]
    assert all(s.role == "scored" for s in matrix.surfaces)
    assert len(matrix.rows) == 10
    pinned = matrix.rows and _load("matrix_services-home-electrical.json")["pinned_rows"][0]
    assert pinned["rank"] is None and pinned["pinned"] is True


def test_검색_fixture는_정확일치와_동명후보를_모두_지원한다(fixture_client):
    exact = fixture_client.entity_search("한라전기").data["entities"]
    assert exact[0]["name"] == "한라전기"
    assert exact[0]["match"]["kind"] == "exact"
    assert len(exact) == 2 and exact[1]["match"]["kind"] == "name"
    none = fixture_client.entity_search("없는업체xyz").data["entities"]
    assert none == []
    ecount = fixture_client.entity_search("이카운트 ERP").data["entities"]
    assert len(ecount) == 1 and ecount[0]["match"]["kind"] == "exact"
