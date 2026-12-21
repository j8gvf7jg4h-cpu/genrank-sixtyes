"""감사 번들 통합 테스트 — fixture 클라이언트로 전 흐름·부분 실패·주 대체."""

from __future__ import annotations

from sixeyes.audit.bundle import load_audit
from sixeyes.audit.input import parse_audit_input
from sixeyes.audit.verdict import evaluate
from sixeyes.genrank.errors import GenRankError
from tests.conftest import POHANG_REGION_ID, kst


class FailingClient:
    """지정한 메서드만 GenRankError를 내는 래퍼(부분 실패 시험용)."""

    def __init__(self, base, failures: dict[str, str]):
        self.base = base
        self.failures = failures
        self.source = getattr(base, "source", "fixture")

    def __getattr__(self, name):
        if name in self.failures:
            code = self.failures[name]

            def boom(*args, **kwargs):
                raise GenRankError(code, status=503)

            return boom
        return getattr(self.base, name)


def _limits(bundle) -> list[str]:
    return [item["kind"] for item in bundle.limits]


def test_한라전기_포항_지역1위_번들(make_bundle):
    bundle = make_bundle(entity="한라전기", claim="regional_1st", region=POHANG_REGION_ID)
    assert bundle.entity is not None
    assert bundle.entity.id == "fx-ent-hanra"
    assert bundle.entity.slug == "hanra-electric"
    assert bundle.entity.site is None
    assert bundle.meta.week_start == "2026-12-20"
    assert bundle.meta.edition == "2026-52"
    assert bundle.meta.methodology_version == "7.2"
    assert bundle.meta.fixture_mode is True
    assert bundle.meta.previous_week == "2026-12-13"
    # 전국: 100위 밖, 총 188곳
    assert bundle.national.found is True
    assert bundle.national.available is True
    assert bundle.national.rank is None
    assert bundle.national.total == 188
    assert bundle.national.in_top100 is False
    # 지역: 1위/53곳/62.8999
    assert bundle.regional.measured is True
    assert bundle.regional.rank == 1
    assert bundle.regional.total == 53
    assert bundle.regional.score == 62.8999
    assert bundle.regional.score == 62.8999
    assert bundle.regional.consensus_entities == 8
    assert bundle.regional.region_name == "포항시"
    # 추이: history에 국가 순위가 없어 overview.trend로 대체(4주 1위)
    assert bundle.trend.source == "overview"
    assert len(bundle.trend.points) == 4
    assert all(p["rank"] == 1 for p in bundle.trend.points)
    # 표면: 지역 overview에는 최상위 models[]가 없고 questions[0].models[] 6점수 표면(3/4 each = 18/24)
    assert bundle.surfaces.source == "overview"
    assert bundle.surfaces.consensus_count == 6
    assert (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) == (18, 24)
    assert bundle.surfaces.weeks == 4
    assert len(bundle.surfaces.excluded) == 2
    assert all((e.mentions, e.trials) == (1, 1) for e in bundle.surfaces.excluded)
    # 깊이: 질문 1개, score_summary 20/26
    assert bundle.depth.available and bundle.depth.questions == 1
    assert bundle.depth.score_summary["mentions_4w"] == 20
    assert bundle.depth.score_summary["trials_4w"] == 26
    # 출처: blog.naver.com portal 포함 제3자 2곳
    assert bundle.sources.available
    assert bundle.sources.third_party_count == 2
    assert bundle.sources.self_domain_count == 0
    # 함께 언급 4곳
    assert [c["name"] for c in bundle.co_mentions][:2] == ["동남계전 전기공사", "성우계전"]
    assert bundle.doc_id == "YS-2026-12-20-services-home-electrical-hanra-electric"
    assert bundle.limits == []
    verdict = evaluate(bundle)
    assert verdict.verdict == "conditional"


def test_우일이엔씨_전국_번들(make_bundle):
    bundle = make_bundle(entity="우일이엔씨", claim="national_1st")
    assert bundle.national.rank == 3
    assert bundle.national.total == 188
    assert bundle.national.score == 68.6598
    assert bundle.national.previous_rank == 3
    assert bundle.national.in_top100 is True
    assert bundle.national.from_overview is False
    assert bundle.trend.source == "history"
    assert [p["rank"] for p in bundle.trend.points] == [3, 3, 3, 3]
    assert bundle.trend.span == 0
    assert bundle.trend.broken_at is None
    assert bundle.surfaces.source == "matrix"
    assert bundle.surfaces.weight_scale == "matrix100"
    assert bundle.surfaces.consensus_count == 5
    assert (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) == (22, 192)
    assert bundle.depth.questions == 3
    assert bundle.sources.self_domain_count == 1
    assert bundle.sources.third_party_count == 3
    assert len(bundle.co_mentions) == 5
    assert bundle.fit.need_selected is False
    assert bundle.fit.category_questions == 3
    assert len(bundle.fit.top_questions) == 3
    assert bundle.limits == []
    verdict = evaluate(bundle)
    assert verdict.verdict == "not_supported"
    assert _limits(bundle) == []


def test_우일이엔씨_조건질문_일치(make_bundle):
    bundle = make_bundle(entity="우일이엔씨", claim="national_1st", need="home-electrical-best-commercial-electrical-2")
    fit = bundle.fit
    assert fit.need_selected is True
    assert fit.question_in_category is True
    assert fit.need_text.startswith("공장이나 창고")
    assert fit.mentioned is True
    assert fit.rank == 2  # responses[].entities[].rank 최소값 = 답변 내 언급 순서
    assert [t["name"] for t in fit.top3] == ["우일이엔씨", "하은전기공사", "기린전기"]
    assert [t["rank"] for t in fit.top3] == [2, 3, 4]
    assert fit.response_statuses == {"ok": 6, "empty": 0, "failed": 0}
    assert fit.cells_summary is not None
    assert fit.cells_summary["consensus_count"] == 4
    assert (fit.cells_summary["active_mentions"], fit.cells_summary["active_trials"]) == (7, 24)
    retired = fit.cells_summary["retired_cells"]
    assert len(retired) == 2
    assert sum(c["mentions"] for c in retired) == 0
    assert sum(c["trials"] for c in retired) == 2
    assert fit.cells_summary["weights_differ_from_national"] is False
    verdict = evaluate(bundle)
    fit_panel = next(p for p in verdict.panels if p.key == "fit")
    assert fit_panel.status == "good"
    assert "언급 순서 2위" in fit_panel.value


def test_지역_질문을_조건질문으로_고르면_지역_가중치_차이를_기록한다(make_bundle):
    bundle = make_bundle(
        entity="한라전기",
        claim="regional_1st",
        region=POHANG_REGION_ID,
        need="services-home-electrical--pohang",
    )
    assert bundle.fit.need_selected is True
    assert bundle.fit.question_in_category is True
    assert bundle.fit.mentioned is True
    assert bundle.fit.rank == 1
    cs = bundle.fit.cells_summary
    assert cs["weights_differ_from_national"] is True
    assert cs["consensus_count"] == 6
    assert (cs["active_mentions"], cs["active_trials"]) == (18, 24)
    models = {m["model_id"]: m for m in bundle.fit.question_models}
    assert models["naver_ai_briefing"]["weight"] == 0.33
    assert all(m["collection"] == "api" for m in bundle.fit.question_models)
    assert bundle.fit.response_statuses == {"ok": 5, "empty": 1, "failed": 0}


def test_숨고_전국1위_번들(make_bundle):
    bundle = make_bundle(entity="숨고", claim="national_1st")
    assert bundle.national.rank == 1
    assert bundle.national.score == 200.9959
    assert bundle.depth.questions == 5
    assert bundle.surfaces.consensus_count == 6
    assert (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) == (38, 192)
    assert bundle.sources.third_party_count == 4
    assert bundle.sources.self_domain_count == 1
    verdict = evaluate(bundle)
    assert verdict.verdict == "confirmed"


def test_이카운트ERP_상위10위_번들(make_bundle):
    bundle = make_bundle(entity="이카운트 ERP", category="software-industry", claim="top_n", n=10)
    assert bundle.category_name == "산업별 전문 소프트웨어"
    assert bundle.category_questions_total == 23
    assert bundle.national.rank == 10
    assert bundle.national.total == 859
    assert bundle.national.score == 98.5691
    assert bundle.depth.questions == 5
    assert bundle.trend.source == "history"
    verdict = evaluate(bundle)
    assert verdict.verdict == "confirmed"


def test_후보가_여러개면_선택_번들(make_bundle):
    bundle = make_bundle(entity="한라", claim="national_1st")
    assert bundle.entity is None
    assert bundle.needs_choice is True
    assert bundle.not_found is False
    assert [c["name"] for c in bundle.candidates] == ["한라전기", "한라전기공사"]
    assert bundle.candidates[0]["slug"] == "hanra-electric"
    assert _limits(bundle) == ["NEEDS_CHOICE"]
    verdict = evaluate(bundle)
    assert verdict.verdict == "unknown"
    assert verdict.headline == "업체 선택 필요"


def test_없는_업체_번들(make_bundle):
    bundle = make_bundle(entity="없는업체xyz", claim="national_1st")
    assert bundle.entity is None
    assert bundle.not_found is True
    assert bundle.needs_choice is False
    assert _limits(bundle) == ["ENTITY_NOT_FOUND"]
    verdict = evaluate(bundle)
    assert verdict.verdict == "unknown"


def test_토큰_형태_업체는_slug로_바로_조회한다(make_bundle):
    bundle = make_bundle(entity="hanra-electric", claim="regional_1st", region=POHANG_REGION_ID)
    assert bundle.entity is not None
    assert bundle.entity.name == "한라전기"
    assert bundle.regional.rank == 1


def test_은퇴_질문은_후속_질문으로_바꿔_확인한다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨", claim="national_1st", need="old-factory-electrical")
    assert bundle.fit.need_slug == "home-electrical-best-commercial-electrical-2"
    assert bundle.fit.followed_from == "old-factory-electrical"
    assert bundle.fit.need_text.startswith("공장이나 창고")
    assert bundle.fit.mentioned is True
    assert "RETIRED_QUESTION_FOLLOWED" in _limits(bundle)


def test_업종_질문목록에_없는_질문은_해제하고_안내한다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨", claim="national_1st", need="totally-unknown-question")
    assert bundle.fit.need_selected is True
    assert bundle.fit.question_in_category is False
    assert bundle.fit.mentioned is None
    assert "QUESTION_NOT_IN_CATEGORY" in _limits(bundle)
    verdict = evaluate(bundle)
    fit_panel = next(p for p in verdict.panels if p.key == "fit")
    assert fit_panel.status == "unknown"


def test_지역_미측정_업종은_지역_질문_없음_제한을_남긴다(make_bundle):
    bundle = make_bundle(entity="한라전기", category="services-home-plumbing", claim="regional_1st", region=POHANG_REGION_ID)
    assert bundle.regional.measured is False
    assert "NO_REGIONAL_INDEX" in _limits(bundle)
    verdict = evaluate(bundle)
    assert verdict.verdict == "unknown"
    assert "측정되지 않았습니다" in verdict.reason


def test_측정되지_않은_주를_지정하면_최근_완료_주로_대체한다(make_bundle):
    bundle = make_bundle(entity="숨고", claim="national_1st", week="2026-12-13")
    assert "PINNED_WEEK" in _limits(bundle)
    assert "WEEK_NOT_MEASURED" in _limits(bundle)
    assert bundle.meta.week_start == "2026-12-20"
    assert bundle.meta.edition == "2026-52"
    assert bundle.national.rank == 1
    assert bundle.doc_id == "YS-2026-12-20-services-home-electrical-soomgo"
    verdict = evaluate(bundle)
    assert verdict.verdict == "confirmed"


def test_히스토리_실패시_개요_trend로_대체한다(make_bundle, fixture_client):
    client = FailingClient(fixture_client, {"history": "UNAVAILABLE"})
    bundle = load_audit(client, parse_audit_input({"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"}), now=kst(2026, 12, 21, 20, 53))
    assert "HISTORY_UNAVAILABLE" in _limits(bundle)
    assert bundle.trend.source == "overview"
    assert len(bundle.trend.points) == 4
    assert bundle.trend.span == 0
    verdict = evaluate(bundle)
    assert verdict.verdict == "not_supported"


def test_매트릭스_실패시_개요_models로_대체한다(make_bundle, fixture_client):
    client = FailingClient(fixture_client, {"matrix": "UNAVAILABLE"})
    bundle = load_audit(client, parse_audit_input({"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"}), now=kst(2026, 12, 21, 20, 53))
    assert "MATRIX_UNAVAILABLE" in _limits(bundle)
    assert bundle.surfaces.source == "overview"
    assert bundle.surfaces.consensus_count == 5
    assert bundle.surfaces.weight_scale == "models1"
    verdict = evaluate(bundle)
    assert verdict.verdict == "not_supported"


def test_개요_실패시에도_나머지로_검증서를_만든다(fixture_client):
    client = FailingClient(fixture_client, {"entity_overview": "UNAVAILABLE"})
    bundle = load_audit(client, parse_audit_input({"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"}), now=kst(2026, 12, 21, 20, 53))
    assert "OVERVIEW_UNAVAILABLE" in _limits(bundle)
    assert bundle.national.rank == 1  # rankings는 살아 있다
    assert bundle.surfaces.source == "matrix"
    assert bundle.depth.available is False
    verdict = evaluate(bundle)
    assert verdict.verdict in {"confirmed", "conditional"}
    assert verdict.verdict != "not_supported"


def test_질문결과_실패시_조건칸은_unknown이다(fixture_client):
    client = FailingClient(fixture_client, {"question_results": "UNAVAILABLE"})
    bundle = load_audit(
        client,
        parse_audit_input({"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st", "need": "home-electrical-best-commercial-electrical-2"}),
        now=kst(2026, 12, 21, 20, 53),
    )
    assert "QUESTION_RESULTS_UNAVAILABLE" in _limits(bundle)
    assert bundle.fit.mentioned is None
    verdict = evaluate(bundle)
    fit_panel = next(p for p in verdict.panels if p.key == "fit")
    assert fit_panel.status == "unknown"


def test_검색_실패시_확인불가_번들(fixture_client):
    client = FailingClient(fixture_client, {"entity_search": "UNAVAILABLE"})
    bundle = load_audit(client, parse_audit_input({"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"}), now=kst(2026, 12, 21, 20, 53))
    assert bundle.not_found is True
    assert "SEARCH_FAILED" in _limits(bundle)
    verdict = evaluate(bundle)
    assert verdict.verdict == "unknown"


def test_똑같은_입력은_같은_발급번호를_만든다(make_bundle):
    b1 = make_bundle(entity="숨고", claim="national_1st")
    b2 = make_bundle(entity="숨고", claim="national_1st")
    assert b1.doc_id == b2.doc_id == "YS-2026-12-20-services-home-electrical-soomgo"
    # 같은 입력·같은 주 → 같은 판정
    assert evaluate(b1).verdict == evaluate(b2).verdict
