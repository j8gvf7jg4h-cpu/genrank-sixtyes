"""실서버 live 교차 검증(2026-12-21, 42회 호출)에서 드러난 구조·수치 차이 v2 회귀 테스트.

고정하는 것:
1. 지역 overview에는 최상위 `models[]`가 없다 → `overview.questions[].models[]`(6표면 18/24 + 은퇴 2표면 1/1)
   또는 지역 질문 결과 `cells_4w.cells`로 대체 집계한다(전국 /matrix 행 0/32로 내려가지 않는다).
2. 실서버 `cells_4w.cells`는 `entity_id`가 붙은 평탄 배열이다 → 대상 업체 행만 고른다.
   우일이엔씨 7/24 · 합의 4/6곳 · 은퇴 2곳(0/2), 한라전기 포항 18/24 · 합의 6/6곳 · 은퇴 2곳(2/2).
3. 조건 질문 예시 slug는 `home-electrical-best-commercial-electrical-2`(실서버 active 8개 중 하나).
4. 조건 질문의 "답변 내 언급 순서"(2위)와 공개 질문 페이지 종합순위(4주 셀 합계 기준)를 구분 표기.
5. 부수 참고: 지역명 `포항시`(별칭 `포항` 유지), `gate.models_agreeing: 8` 활용, 지역 엔티티 `/history` 빈 points.
"""

from __future__ import annotations

import copy
import json

from fastapi.testclient import TestClient

from sixeyes.audit.bundle import load_audit
from sixeyes.audit.input import parse_audit_input
from sixeyes.audit.surface import (
    summarize_question_cells,
    summarize_question_results_surface,
)
from sixeyes.audit.verdict import evaluate
from sixeyes.config import POHANG_REGION_ID, Settings
from sixeyes.genrank.client import ApiResponse
from sixeyes.genrank.types import (
    OverviewResponse,
    QuestionResultsResponse,
    QuestionsResponse,
    RegionsResponse,
)
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, kst

FIXTURES = PROJECT_ROOT / "fixtures"
POHANG = POHANG_REGION_ID
NEW_SLUG = "home-electrical-best-commercial-electrical-2"
OLD_SLUG = "factory-warehouse-electrical-construction"
ACTIVE_IDS = {"chatgpt", "naver_ai_briefing", "naver_ai_tab", "claude", "gemini", "google_ai_overview"}
RETIRED_IDS = {"perplexity", "copilot"}


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: kst(2026, 12, 21, 20, 53)))


class StripQuestionModelsClient:
    """지역 overview의 questions[].models[]를 지워 질문 결과 cells_4w 대체 경로를 강제하는 래퍼."""

    def __init__(self, base):
        self.base = base
        self.source = getattr(base, "source", "fixture")

    def __getattr__(self, name):
        return getattr(self.base, name)

    def entity_overview(self, entity_id, region_id=None, *, week_key=None):
        resp = self.base.entity_overview(entity_id, region_id, week_key=week_key)
        if region_id and getattr(resp, "data", None):
            data = copy.deepcopy(resp.data)
            for q in data.get("questions", []):
                q.pop("models", None)
            return ApiResponse(
                data=data,
                status=resp.status,
                from_cache=resp.from_cache,
                stale_at=resp.stale_at,
                etag=resp.etag,
                redirected_from=resp.redirected_from,
                fetched_at=resp.fetched_at,
                requested_path=resp.requested_path,
                source=resp.source,
            )
        return resp


# --- 1. 지역 overview 최상위 models[] 없음 ---------------------------------
def test_지역_overview_fixture에는_최상위_models가_없고_질문_안에_6표면과_은퇴2표면이_있다():
    raw = _load("overview_hanra-electric_pohang.json")
    assert "models" not in raw
    overview = OverviewResponse.model_validate(raw)
    assert overview.models == []
    q = overview.questions[0]
    assert q.slug == "services-home-electrical--pohang"
    assert len(q.models) == 8
    active = [m for m in q.models if m.model_id in ACTIVE_IDS]
    retired = [m for m in q.models if m.model_id in RETIRED_IDS]
    assert len(active) == 6 and all((m.mentions, m.trials) == (3, 4) for m in active)
    assert (sum(m.mentions for m in active), sum(m.trials for m in active)) == (18, 24)
    assert len(retired) == 2 and all((m.mentions, m.trials) == (1, 1) for m in retired)
    # 은퇴 표면 포함 20/26 = score_summary
    assert sum(m.mentions for m in q.models) == 20
    assert sum(m.trials for m in q.models) == 26
    assert (overview.entity.score_summary.mentions_4w, overview.entity.score_summary.trials_4w) == (20, 26)


def test_한라전기_포항_검증서는_AI합의_6표면_18_24로_표시되고_0_32로_내려가지_않는다(make_bundle):
    bundle = make_bundle(entity="한라전기", claim="regional_1st", region=POHANG)
    assert bundle.surfaces.available is True
    assert bundle.surfaces.source == "overview"
    assert bundle.surfaces.consensus_count == 6
    assert (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) == (18, 24)
    assert [(e.mentions, e.trials) for e in bundle.surfaces.excluded] == [(1, 1), (1, 1)]
    verdict = evaluate(bundle)
    consensus = next(p for p in verdict.panels if p.key == "consensus")
    assert consensus.status == "good"
    assert consensus.value == "AI 6/6곳 언급"
    assert "6곳 중 6곳이 언급했습니다" in consensus.text
    assert all(f"{name} 3/4" in consensus.text for name in ["GPT-6 Luna", "Naver AI Briefing", "Claude Haiku 5.5", "Gemini 3.5 Flash-Lite", "Google AI Overviews", "Naver AI Tab"])

    html = _web().get(
        "/audit",
        params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"},
    ).text
    assert "합의 6/6곳" in html
    assert "합계 18/24" in html
    assert "AI 6/6곳 언급" in html
    assert "0/32" not in html
    assert "AI 0/6곳 언급" not in html


def test_지역_overview_질문에_models가_없으면_지역_질문결과_cells_4w로_대체한다(fixture_client):
    client = StripQuestionModelsClient(fixture_client)
    audit_input = parse_audit_input(
        {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}
    )
    bundle = load_audit(client, audit_input, now=kst(2026, 12, 21, 20, 53))
    assert bundle.surfaces.available is True
    assert bundle.surfaces.source == "question"
    assert bundle.surfaces.consensus_count == 6
    assert (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) == (18, 24)
    assert bundle.surfaces.weeks == 4
    assert len(bundle.surfaces.excluded) == 2
    assert evaluate(bundle).verdict == "conditional"


# --- 2. 평탄 cells_4w · entity_id 필터 -------------------------------------
def test_평탄_cells_4w에서_우일이엔씨_행만_골라_7_24_합의4_은퇴0_2():
    raw = _load(f"question_results_{NEW_SLUG}.json")
    cells = raw["cells_4w"]["cells"]
    assert "entities" not in raw["cells_4w"]
    assert all("entity_id" in c for c in cells)
    # 다른 업체(하은전기공사·기린전기) 행이 마지막에 섞여 있다 — 덮어쓰기 버그 회귀 방지
    assert cells[-1]["entity_id"] == "fx-ent-kirin"
    assert {c["entity_id"] for c in cells} == {"fx-ent-wool", "fx-ent-haneun", "fx-ent-kirin"}

    results = QuestionResultsResponse.model_validate(raw)
    summary = summarize_question_cells(results, "fx-ent-wool", "wool-enc")
    assert summary.available
    assert summary.consensus_count == 4
    assert (summary.active_mentions, summary.active_trials) == (7, 24)
    assert len(summary.items) == 6
    assert len(summary.retired_cells) == 2
    assert sum(c.mentions for c in summary.retired_cells) == 0
    assert sum(c.trials for c in summary.retired_cells) == 2  # 은퇴 2곳(0/2)


def test_평탄_cells_4w에서_한라전기_포항_행만_골라_18_24_합의6_은퇴2():
    results = QuestionResultsResponse.model_validate(_load("question_results_services-home-electrical--pohang.json"))
    summary = summarize_question_cells(results, "fx-ent-hanra", "hanra-electric")
    assert summary.consensus_count == 6
    assert (summary.active_mentions, summary.active_trials) == (18, 24)
    assert len(summary.retired_cells) == 2
    assert all((c.mentions, c.trials) == (1, 1) for c in summary.retired_cells)
    surface = summarize_question_results_surface(results, "fx-ent-hanra", "hanra-electric")
    assert surface.source == "question"
    assert (surface.total_mentions, surface.total_trials) == (18, 24)
    assert surface.weeks == 4


def test_우일이엔씨_조건질문_화면은_7_24_합의4_은퇴2곳_0_2를_보여준다():
    html = _web().get(
        "/audit",
        params={
            "entity": "우일이엔씨",
            "category": "services-home-electrical",
            "claim": "national_1st",
            "need": NEW_SLUG,
        },
    ).text
    assert "점수 표면 6곳 합계 7/24" in html
    assert "합의 4/6곳" in html
    assert "은퇴 표면 2곳(0/2)은 합의 수에서 제외했습니다" in html
    # 예전 버그(마지막 업체 행 덮어쓰기)의 값이 나타나지 않는다
    assert "합계 1/24" not in html
    assert "은퇴 표면 72곳" not in html


# --- 3. 조건 질문 slug 정정 ------------------------------------------------
def test_조건질문_slug는_실서버_활성_8개에_있는_새_slug이고_옛_slug는_없다(fixture_client):
    questions = QuestionsResponse.model_validate(fixture_client.questions("services-home-electrical").data)
    active_slugs = [q.slug for q in questions.questions if q.status == "active"]
    assert NEW_SLUG in active_slugs
    assert OLD_SLUG not in active_slugs
    target = next(q for q in questions.questions if q.slug == NEW_SLUG)
    assert "공장이나 창고" in target.text
    retired = [q for q in questions.questions if q.slug == "old-factory-electrical"][0]
    assert retired.replaced_by == NEW_SLUG
    for name in [
        "overview_wool-enc.json",
        "overview_soomgo.json",
        "overview_hanra-electric.json",
    ]:
        assert OLD_SLUG not in (FIXTURES / name).read_text(encoding="utf-8")


def test_새_slug로_조건질문을_고르면_원문과_결과가_연결된다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨", claim="national_1st", need=NEW_SLUG)
    assert bundle.fit.question_in_category is True
    assert bundle.fit.need_slug == NEW_SLUG
    assert bundle.fit.need_text.startswith("공장이나 창고")
    assert bundle.fit.mentioned is True
    assert "QUESTION_NOT_IN_CATEGORY" not in [lim["kind"] for lim in bundle.limits]


# --- 4. 답변 내 언급 순서 vs 종합순위 --------------------------------------
def test_우일이엔씨_조건질문_순위는_답변_내_언급_순서로_표기하고_종합순위와_구분한다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨", claim="national_1st", need=NEW_SLUG)
    assert bundle.fit.rank == 2  # responses[].entities[].rank 최소값
    verdict = evaluate(bundle)
    fit_panel = next(p for p in verdict.panels if p.key == "fit")
    assert fit_panel.status == "good"
    assert "언급 순서 2위" in fit_panel.value

    html = _web().get(
        "/audit",
        params={
            "entity": "우일이엔씨",
            "category": "services-home-electrical",
            "claim": "national_1st",
            "need": NEW_SLUG,
        },
    ).text
    assert "답변 내 언급 순서 2위" in html
    assert "우일이엔씨 (2위)" in html
    assert "종합순위 기준" in html
    assert "4주 셀(cells_4w) 종합순위 기준: 점수 표면 6곳 합계 7/24" in html
    assert "조건 질문 내 순위" not in html


# --- 5. 부수 참고 ----------------------------------------------------------
def test_지역명은_포항시이고_검색_별칭_포항도_유지된다(fixture_client, make_bundle):
    regions = RegionsResponse.model_validate(fixture_client.regions().data)
    pohang = next(r for r in regions.regions if r.id == POHANG)
    assert pohang.name_ko == "포항시"
    assert "포항" in pohang.aliases
    bundle = make_bundle(entity="한라전기", claim="regional_1st", region=POHANG)
    assert bundle.regional.region_name == "포항시"
    verdict = evaluate(bundle)
    assert "포항시 지역 1위는 사실입니다" in verdict.reason
    assert verdict.headline == "포항시 지역 53곳 중 1위"
    html = _web().get(
        "/audit",
        params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"},
    ).text
    assert "포항시 지역 1위는 사실입니다" in html
    assert "지역 · 포항시" in html


def test_지역_합의_업체_수는_overview에_없어도_gate_models_agreeing으로_보완한다(make_bundle):
    raw = _load("overview_hanra-electric_pohang.json")
    assert "consensus_entities" not in raw["regions"][0]
    assert "total" not in raw["regions"][0]
    bundle = make_bundle(entity="한라전기", claim="regional_1st", region=POHANG)
    assert bundle.regional.consensus_entities == 8  # gate.models_agreeing
    assert bundle.regional.total == 53  # gate.entities
    html = _web().get(
        "/audit",
        params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"},
    ).text
    assert "AI 2곳 이상 합의 업체 8곳" in html


def test_지역_엔티티는_history_points가_비어도_개요_trend로_안전하게_대체한다(fixture_client, make_bundle):
    resp = fixture_client.history("services-home-electrical", weeks=8, top=10, entity="fx-ent-hanra")
    assert resp.data["points"] == []
    assert any(e["id"] == "fx-ent-hanra" for e in resp.data["entities"])
    # 전국 history fixture에도 지역 엔티티 점이 없다
    raw_history = _load("history_services-home-electrical.json")
    assert all(p["entity_id"] != "fx-ent-hanra" for p in raw_history["points"])

    bundle = make_bundle(entity="한라전기", claim="regional_1st", region=POHANG)
    assert "HISTORY_UNAVAILABLE" not in [lim["kind"] for lim in bundle.limits]
    assert bundle.trend.source == "overview"
    assert [p["week_start"] for p in bundle.trend.points] == ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"]
    assert all(p["rank"] == 1 for p in bundle.trend.points)
    assert "주별 추이" in _web().get(
        "/audit",
        params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"},
    ).text
