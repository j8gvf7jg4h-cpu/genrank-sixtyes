"""판정 엔진 테스트 — 주장 4유형 × 근거 5칸 상태 조합 24건 이상."""

from __future__ import annotations

import copy
from dataclasses import replace

import pytest

from sixeyes.audit.rules import CLAIM_LABELS, PANEL_LABELS, PANEL_STATUS_LABELS, VERDICT_LABELS
from sixeyes.audit.surface import SurfaceItem
from sixeyes.audit.verdict import Panel, evaluate


def _with_claim(bundle, claim: str, n: int | None = None):
    cloned = copy.deepcopy(bundle)
    cloned.input = replace(cloned.input, claim=claim, claim_n=n)
    return cloned


def _panel(verdict, key: str) -> Panel:
    return next(p for p in verdict.panels if p.key == key)


# --- 기본 일치·불일치 ----------------------------------------------------
def test_전국1위_주장이_실제_1위면_확인됨이다(make_audit):
    bundle, verdict = make_audit(entity="숨고", claim="national_1st")
    assert bundle.national.rank == 1
    assert verdict.verdict == "confirmed"
    assert verdict.verdict_label == "확인됨"
    assert "전국 188곳 중 1위" in verdict.headline
    assert "근거 5칸 중 5칸이 충분" in verdict.reason
    assert all(p.status == "good" for p in verdict.panels)


def test_전국1위_주장인데_3위면_뒷받침되지_않음이다(make_audit):
    _, verdict = make_audit(entity="우일이엔씨", claim="national_1st")
    assert verdict.verdict == "not_supported"
    assert "전국 3위/188곳" in verdict.reason
    assert "1위가 아닙니다" in verdict.reason
    assert "전국 3위/188곳 · 1위 아님" == verdict.headline


def test_전국1위_주장인데_순위가_없으면_뒷받침되지_않음이다(make_audit):
    bundle, verdict = make_audit(
        entity="한라전기",
        category="services-home-electrical",
        claim="national_1st",
    )
    assert bundle.national.rank is None
    assert verdict.verdict == "not_supported"
    assert "188곳 안에 이 업체가 없습니다" in verdict.reason
    assert verdict.headline == "전국 순위 없음"


def test_지역1위_주장이_사실이면_전국과_분리해_조건부로_판정한다(make_audit):
    bundle, verdict = make_audit(
        entity="한라전기", claim="regional_1st", region="44972680-30c1-4b92-9561-a584159d8a69"
    )
    assert verdict.verdict == "conditional"
    assert "포항시 지역 1위는 사실입니다" in verdict.reason
    assert "전국 기준으로는 1위가 아닙니다" in verdict.reason
    assert bundle.regional.rank == 1
    assert _panel(verdict, "rank").status == "good"
    assert "62.8999" in _panel(verdict, "rank").text


def test_지역1위_주장인데_지역순위가_없으면_뒷받침되지_않음이다(make_audit):
    # 포항 지역은 측정되지만 우일이엔씨는 지역 순위 fixture에 없다
    bundle, verdict = make_audit(
        entity="우일이엔씨", claim="regional_1st", region="44972680-30c1-4b92-9561-a584159d8a69"
    )
    assert bundle.regional.measured is True
    assert bundle.regional.rank is None
    assert verdict.verdict == "not_supported"
    assert "포항시 지역 순위 53곳 안에 이 업체가 없습니다" in verdict.reason


def test_지역_미측정_업종은_확인_불가다(make_audit):
    bundle, verdict = make_audit(
        entity="한라전기", category="services-home-plumbing", claim="regional_1st", region="44972680-30c1-4b92-9561-a584159d8a69"
    )
    assert bundle.regional.measured is False
    assert verdict.verdict == "unknown"
    assert "측정되지 않았습니다" in verdict.reason


def test_상위10위_주장이_10위면_확인됨이다(make_audit):
    _, verdict = make_audit(entity="이카운트 ERP", category="software-industry", claim="top_n", n=10)
    assert verdict.verdict == "confirmed"
    assert "10위/859곳" in verdict.headline
    assert "상위 10위 안" in verdict.reason


def test_상위5위_주장인데_10위면_뒷받침되지_않음이다(make_audit):
    _, verdict = make_audit(entity="이카운트 ERP", category="software-industry", claim="top_n", n=5)
    assert verdict.verdict == "not_supported"
    assert "상위 5위 밖" in verdict.reason
    assert "10위/859곳" in verdict.headline


def test_AI추천_주장은_한곳이라도_언급하면_일치한다_(make_bundle):
    bundle = make_bundle(entity="한라전기", claim="ai_recommends")
    verdict = evaluate(_with_claim(bundle, "ai_recommends"))
    assert verdict.base_match == "match"
    assert verdict.verdict in {"confirmed", "conditional"}


def test_AI추천_주장인데_어느_AI도_언급하지_않으면_뒷받침되지_않는다(make_bundle):
    bundle = _with_claim(make_bundle(entity="숨고"), "ai_recommends")
    bundle.surfaces.available = True
    bundle.surfaces.items = [SurfaceItem("m", "AI", "scored", 32, 0, 0.0) for _ in range(6)]
    bundle.surfaces.consensus_count = 0
    bundle.depth.available = True
    bundle.depth.questions = 0
    bundle.national.rank = None
    bundle.national.in_top100 = False
    verdict = evaluate(bundle)
    assert verdict.verdict == "not_supported"
    assert "어느 AI 답변에서도" in verdict.reason
    assert _panel(verdict, "rank").status == "weak"


def test_업체_미발견은_확인_불가다(make_audit):
    bundle, verdict = make_audit(entity="없는업체xyz", claim="national_1st")
    assert bundle.not_found is True
    assert verdict.verdict == "unknown"
    assert "찾을 수 없었습니다" in verdict.reason
    assert all(p.status == "unknown" for p in verdict.panels)


def test_후보가_여러곳이면_업체_선택_필요로_확인_불가다(make_audit):
    bundle, verdict = make_audit(entity="한라", claim="national_1st")
    assert bundle.needs_choice is True
    assert len(bundle.candidates) == 2
    assert verdict.verdict == "unknown"
    assert verdict.headline == "업체 선택 필요"


# --- ① 순위 칸 -----------------------------------------------------------
def test_순위칸_전국1위주장인데_전국은_아니고_지역만_1위면_주의다(make_bundle):
    bundle = make_bundle(entity="한라전기", claim="national_1st")
    bundle.national.available = True
    bundle.national.rank = 50
    bundle.regional.requested = True
    bundle.regional.available = True
    bundle.regional.measured = True
    bundle.regional.rank = 1
    bundle.regional.region_name = "포항시"
    verdict = evaluate(bundle)
    panel = _panel(verdict, "rank")
    assert panel.status == "caution"
    assert "범위가 다릅니다" in panel.text
    assert verdict.verdict == "not_supported"


def test_순위칸_지역을_선택하지_않으면_unknown이다(make_bundle):
    bundle = make_bundle(entity="한라전기")
    bundle.input = replace(bundle.input, claim="regional_1st", region_id=None)
    bundle.regional.requested = False
    verdict = evaluate(bundle)
    assert _panel(verdict, "rank").status == "unknown"


# --- ② 꾸준함 칸 ---------------------------------------------------------
@pytest.mark.parametrize(
    "questions,span,points,expected",
    [
        (1, 0, [1, 1, 1, 1], "weak"),
        (2, 0, [1, 1, 1, 1], "caution"),
        (3, 0, [1, 1, 1, 1], "good"),
        (5, 3, [1, 2, 1, 4], "good"),
        (5, 11, [1, 5, 10, 12], "weak"),
        (5, 5, [1, 3, 5, 6], "caution"),
        (4, 0, [None, 5], "caution"),  # 신규 진입
        (3, None, [5], "caution"),     # 순위 폭 계산 불가(측정 1주)
    ],
)
def test_꾸준함칸_임계값(make_bundle, questions, span, points, expected):
    bundle = make_bundle(entity="숨고")
    bundle.depth.available = True
    bundle.depth.questions = questions
    bundle.depth.mentions_4w = 10
    bundle.trend.span = span
    weeks = ["2026-11-29", "2026-12-06", "2026-12-13", "2026-12-20"][-len(points):]
    bundle.trend.points = [
        {"week_start": w, "rank": r, "score": 1.0} for w, r in zip(weeks, points)
    ]
    bundle.trend.source = "history"
    verdict = evaluate(bundle)
    assert _panel(verdict, "consistency").status == expected


def test_꾸준함칸_측정정보가_없으면_unknown이다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.depth.available = False
    bundle.depth.questions = None
    verdict = evaluate(bundle)
    assert _panel(verdict, "consistency").status == "unknown"


# --- ③ AI 합의 칸 --------------------------------------------------------
@pytest.mark.parametrize(
    "consensus,expected",
    [(6, "good"), (5, "good"), (4, "caution"), (3, "caution"), (2, "weak"), (1, "weak"), (0, "weak")],
)
def test_AI합의칸_임계값(make_bundle, consensus, expected):
    bundle = make_bundle(entity="숨고")
    bundle.surfaces.available = True
    bundle.surfaces.consensus_count = consensus
    bundle.surfaces.items = [
        SurfaceItem(f"m{i}", f"AI{i}", "scored", 32, 5 if i < consensus else 0, 0.1)
        for i in range(6)
    ]
    verdict = evaluate(bundle)
    assert _panel(verdict, "consensus").status == expected


def test_AI합의칸_표면_데이터가_없으면_unknown이다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.surfaces.available = False
    bundle.surfaces.items = []
    verdict = evaluate(bundle)
    assert _panel(verdict, "consensus").status == "unknown"


# --- ④ 근거 출처 칸 ------------------------------------------------------
@pytest.mark.parametrize("third,expected", [(4, "good"), (3, "good"), (2, "caution"), (1, "caution"), (0, "weak")])
def test_근거출처칸_임계값(make_bundle, third, expected):
    bundle = make_bundle(entity="숨고")
    bundle.sources.available = True
    bundle.sources.third_party_count = third
    bundle.sources.self_domain_count = 1
    verdict = evaluate(bundle)
    assert _panel(verdict, "provenance").status == expected


def test_근거출처칸_출처데이터가_없으면_unknown이다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.sources.available = False
    verdict = evaluate(bundle)
    assert _panel(verdict, "provenance").status == "unknown"


# --- ⑤ 조건 일치 칸 ------------------------------------------------------
def test_조건일치칸_조건질문_답변내_2번째_언급이면_충분이다(make_audit):
    _, verdict = make_audit(entity="우일이엔씨", claim="national_1st", need="home-electrical-best-commercial-electrical-2")
    panel = _panel(verdict, "fit")
    assert panel.status == "good"
    assert "언급 순서 2위" in panel.value


def test_조건일치칸_조건질문에서_4위면_주의다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨")
    bundle.fit.need_selected = True
    bundle.fit.question_in_category = True
    bundle.fit.mentioned = True
    bundle.fit.rank = 4
    bundle.fit.need_text = "질문"
    verdict = evaluate(bundle)
    assert _panel(verdict, "fit").status == "caution"


def test_조건일치칸_조건질문_답변에서_불리면_주의다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨")
    bundle.fit.need_selected = True
    bundle.fit.question_in_category = True
    bundle.fit.mentioned = True
    bundle.fit.rank = None
    verdict = evaluate(bundle)
    assert _panel(verdict, "fit").status == "caution"


def test_조건일치칸_조건질문에서_안_불리면_빈칸이다(make_audit):
    _, verdict = make_audit(entity="한라전기", claim="regional_1st", region="44972680-30c1-4b92-9561-a584159d8a69", need="home-electrical-best-commercial-electrical-2")
    panel = _panel(verdict, "fit")
    assert panel.status == "weak"
    assert "불리지 않았습니다" in panel.text


def test_조건일치칸_업종_질문목록에_없는_질문이면_unknown이다(make_audit):
    bundle, verdict = make_audit(entity="우일이엔씨", claim="national_1st", need="not-a-real-question")
    assert bundle.fit.question_in_category is False
    assert _panel(verdict, "fit").status == "unknown"


@pytest.mark.parametrize("count,expected", [(3, "good"), (5, "good"), (2, "caution"), (1, "caution"), (0, "weak")])
def test_조건질문_미선택시_카테고리_질문수_임계값(make_bundle, count, expected):
    bundle = make_bundle(entity="숨고")
    bundle.fit.need_selected = False
    bundle.fit.category_questions = count
    verdict = evaluate(bundle)
    assert _panel(verdict, "fit").status == expected


def test_조건질문_미선택시_질문수가_없으면_unknown이다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.fit.need_selected = False
    bundle.fit.category_questions = None
    verdict = evaluate(bundle)
    assert _panel(verdict, "fit").status == "unknown"


# --- 최종 판정 합성 ------------------------------------------------------
def test_일치하고_weak0_caution1이면_확인됨이다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.fit.need_selected = False
    bundle.fit.category_questions = 2  # caution 1개
    verdict = evaluate(bundle)
    assert verdict.verdict == "confirmed"


def test_일치하지만_caution이_2개면_조건부다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.fit.need_selected = False
    bundle.fit.category_questions = 0  # weak? use caution instead:
    bundle.fit.category_questions = 2  # caution 1
    bundle.sources.third_party_count = 2  # caution 2
    verdict = evaluate(bundle)
    assert verdict.verdict == "conditional"
    assert "조건이 붙습니다" in verdict.reason


def test_일치하고_weak이_1개면_조건부다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.depth.questions = 1
    verdict = evaluate(bundle)
    assert verdict.verdict == "conditional"


def test_일치하고_weak이_3개면_조건부이며_근거가_약함을_밝힌다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.depth.questions = 1          # weak
    bundle.sources.third_party_count = 0  # weak
    bundle.fit.need_selected = False
    bundle.fit.category_questions = 0     # weak
    verdict = evaluate(bundle)
    assert verdict.verdict == "conditional"
    assert "근거가 약합니다" in verdict.reason


def test_핵심칸이_unknown이면_조건부로_판정을_보류한다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.surfaces.available = False  # consensus unknown (핵심 칸)
    verdict = evaluate(bundle)
    assert verdict.verdict == "conditional"
    assert "판정을 보류했습니다" in verdict.reason


def test_비핵심칸_unknown은_확인됨을_유지하고_미확인_칸을_적는다(make_bundle):
    bundle = make_bundle(entity="숨고")
    bundle.sources.available = False  # provenance unknown (비핵심)
    verdict = evaluate(bundle)
    assert verdict.verdict == "confirmed"
    assert "확인하지 못한 칸" in verdict.reason
    assert "근거 출처" in verdict.reason


def test_불일치는_일부_데이터가_없어도_뒷받침되지_않음을_유지한다(make_bundle):
    bundle = make_bundle(entity="우일이엔씨")
    bundle.surfaces.available = False
    bundle.sources.available = False
    verdict = evaluate(bundle)
    assert verdict.verdict == "not_supported"


def test_판정_문구에_금지된_품질_표현이_없다(make_audit):
    for params in [
        {"entity": "숨고", "claim": "national_1st"},
        {"entity": "우일이엔씨", "claim": "national_1st"},
        {"entity": "한라전기", "claim": "regional_1st", "region": "44972680-30c1-4b92-9561-a584159d8a69"},
    ]:
        _, verdict = make_audit(**params)
        text = verdict.reason + " " + " ".join(p.text for p in verdict.panels)
        for banned in ["최고", "믿을 만한", "품질 1위", "GenRank.com이 인정"]:
            assert banned not in text


def test_판정_결과의_라벨과_발급번호가_일관된다(make_bundle):
    bundle = make_bundle(entity="숨고")
    verdict = evaluate(bundle)
    assert verdict.doc_id == "YS-2026-12-20-services-home-electrical-soomgo"
    assert verdict.verdict_label == VERDICT_LABELS[verdict.verdict]
    assert [p.label for p in verdict.panels] == [PANEL_LABELS[k] for k in ["rank", "consistency", "consensus", "provenance", "fit"]]
    assert all(p.status_label == PANEL_STATUS_LABELS[p.status] for p in verdict.panels)
    assert verdict.claim_sentence == "전국 1위라고 합니다"
    assert CLAIM_LABELS["ai_recommends"] == "AI가 추천한다"
