"""판정 엔진 — 결정적 규칙(LLM 없음). 다섯 칸 근거와 최종 판정·문장을 숫자에서만 만든다.

판정 규칙표(DESIGN_SPEC.md §4.3):
① 순위   — 주장한 범위의 순위와 주장 일치 여부
② 꾸준함 — 4주간 질문 수·순위 폭·신규 여부
③ AI 합의 — 6개 점수 표면 중 mentions > 0 인 표면 수 (5~6 충분 / 3~4 주의 / 0~2 빈칸)
④ 근거 출처 — 업체를 언급한 답변이 인용한 제3자 도메인 수 (3+ 충분 / 1~2 주의 / 0 빈칸)
⑤ 조건 일치 — '우리 조건 질문'의 상위 3위 안이면 충분, 답변에서 불리면 주의, 안 불리면 빈칸

최종 판정:
- 업체 미발견·범위 데이터 없음 → 확인 불가
- 기본 불일치 → 뒷받침되지 않음
- 기본 일치: weak 0 · caution ≤ 1 · 핵심 칸 unknown 0 → 확인됨
  그 밖 → 조건부 (핵심 칸 unknown이면 '판정 보류', weak 3+이면 '근거가 약함')
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .bundle import AuditBundle
from .rules import (
    CORE_PANELS,
    CONFIRMED_MAX_CAUTION,
    CONSENSUS_CAUTION_MIN,
    CONSENSUS_GOOD_MIN,
    CONSISTENCY_GOOD_MAX_SPAN,
    CONSISTENCY_GOOD_MIN_QUESTIONS,
    CONSISTENCY_WEAK_MAX_QUESTIONS,
    CONSISTENCY_WEAK_MIN_SPAN,
    FIT_CATEGORY_QUESTIONS_GOOD_MIN,
    FIT_GOOD_MAX_RANK,
    PANEL_LABELS,
    PANEL_STATUS_LABELS,
    SOURCES_GOOD_MIN_THIRD_PARTY,
    VERDICT_LABELS,
    WEAK_PANELS_FOR_WEAK_EVIDENCE,
    claim_sentence,
)
from .format import fmt_delta, fmt_rank, fmt_rate, fmt_score


@dataclass
class Panel:
    key: str
    label: str
    status: str  # good | caution | weak | unknown
    value: str
    text: str

    @property
    def status_label(self) -> str:
        return PANEL_STATUS_LABELS.get(self.status, self.status)


@dataclass
class VerdictResult:
    verdict: str
    verdict_label: str
    headline: str
    reason: str
    panels: list[Panel] = field(default_factory=list)
    actions: list[str] = field(default_factory=list)
    doc_id: str = ""
    claim_sentence: str = ""
    base_match: str = "unknown"  # match | mismatch | unknown


# --- 개별 칸 -------------------------------------------------------------
def _panel(label_key: str, status: str, value: str, text: str) -> Panel:
    return Panel(key=label_key, label=PANEL_LABELS[label_key], status=status, value=value, text=text)


def _rank_panel(bundle: AuditBundle) -> Panel:
    claim = bundle.input.claim
    national = bundle.national
    regional = bundle.regional
    total = national.total
    region_name = regional.region_name or "선택한 지역"

    if bundle.entity is None:
        return _panel("rank", "unknown", "업체 미확인", "업체를 찾지 못해 순위를 확인하지 못했습니다.")

    if claim == "regional_1st":
        if not regional.requested:
            return _panel("rank", "unknown", "지역 미선택", "지역을 선택하지 않아 지역 순위를 확인하지 못했습니다.")
        if not regional.available or not regional.measured:
            return _panel("rank", "unknown", "지역 미측정", "이 업종·지역은 아직 측정되지 않았습니다.")
        if regional.rank == 1:
            value = f"{region_name} 1위 / {regional.total}곳" if regional.total is not None else f"{region_name} 1위"
            return _panel("rank", "good", value, f"{region_name} 지역 순위 1위/{regional.total}곳, 점수 {fmt_score(regional.score)}.")
        if regional.rank is None:
            value = f"{region_name} 순위 없음 ({regional.total}곳 안)" if regional.total is not None else f"{region_name} 순위 없음"
            return _panel("rank", "weak", value, f"{region_name} 지역 순위 {regional.total}곳 안에 이 업체가 없습니다.")
        value = f"{region_name} {regional.rank}위 / {regional.total}곳" if regional.total is not None else f"{region_name} {regional.rank}위"
        return _panel("rank", "weak", value, f"{region_name} 지역 {regional.rank}위/{regional.total}곳, 1위가 아닙니다.")

    if not national.found or not national.available:
        return _panel("rank", "unknown", "순위 미확인", "전국 순위 데이터를 확인하지 못했습니다.")

    if claim == "national_1st":
        if national.rank == 1:
            value = f"전국 1위 / {total}곳" if total is not None else "전국 1위"
            return _panel("rank", "good", value, f"전국 순위 1위/{total}곳, 점수 {fmt_score(national.score)}.")
        if regional.measured and regional.rank == 1:
            return _panel(
                "rank",
                "caution",
                f"전국 순위 없음 · {region_name} 1위",
                f"전국에서는 1위가 아니지만 {region_name} 지역에서 1위입니다(범위가 다릅니다).",
            )
        if national.rank is None:
            return _panel("rank", "weak", fmt_rank(None, total), f"이 업종 전국 순위 {total}곳 안에 이 업체가 없습니다.")
        return _panel("rank", "weak", fmt_rank(national.rank, total), f"전국 {national.rank}위/{total}곳, 1위가 아닙니다.")

    if claim == "top_n":
        n = bundle.input.claim_n or 0
        if national.rank is not None and national.rank <= n:
            return _panel("rank", "good", fmt_rank(national.rank, total), f"전국 {national.rank}위/{total}곳은 상위 {n}위 안입니다.")
        if national.rank is None:
            return _panel("rank", "weak", fmt_rank(None, total), f"이 업종 전국 순위 {total}곳 안에 이 업체가 없습니다.")
        return _panel("rank", "weak", fmt_rank(national.rank, total), f"전국 {national.rank}위/{total}곳은 상위 {n}위 밖입니다.")

    # ai_recommends
    consensus = bundle.surfaces.consensus_count if bundle.surfaces.available else None
    if national.rank is not None:
        return _panel("rank", "good", fmt_rank(national.rank, total), f"카테고리 전국 순위 {national.rank}위/{total}곳에 오른 업체입니다.")
    if consensus is not None and consensus >= 1:
        return _panel("rank", "caution", f"순위 밖 · AI {consensus}곳 언급", f"카테고리 순위에는 없지만 AI {consensus}곳이 답변에서 언급했습니다.")
    return _panel("rank", "weak", "순위 없음 · AI 언급 없음", "카테고리 순위에도 없고 AI 답변에서도 언급되지 않았습니다.")


def _consistency_panel(bundle: AuditBundle) -> Panel:
    depth = bundle.depth
    if not depth.available or depth.questions is None:
        return _panel("consistency", "unknown", "측정 이력 없음", "질문 수·4주 언급 정보를 확인하지 못했습니다.")

    questions = depth.questions
    span = bundle.trend.span
    points = bundle.trend.points
    is_new = len(points) <= 1 or (len(points) >= 2 and points[-1].get("rank") is not None and points[-2].get("rank") is None)
    span_text = f"순위 폭 {span}" if span is not None else "순위 폭 —"
    value = f"질문 {questions}개 · {span_text} · 4주 언급 {depth.mentions_4w if depth.mentions_4w is not None else '—'}회"

    if questions <= CONSISTENCY_WEAK_MAX_QUESTIONS or (span is not None and span > CONSISTENCY_WEAK_MIN_SPAN):
        if questions <= CONSISTENCY_WEAK_MAX_QUESTIONS:
            text = f"질문 {questions}개에서만 불려 꾸준함 근거가 빈칸입니다."
        else:
            text = f"4주 순위 폭이 {span}계단으로 커서 꾸준함 근거가 빈칸입니다."
        return _panel("consistency", "weak", value, text)

    if questions >= CONSISTENCY_GOOD_MIN_QUESTIONS and span is not None and span <= CONSISTENCY_GOOD_MAX_SPAN and not is_new:
        return _panel("consistency", "good", value, f"질문 {questions}개에서 불리고 4주 순위 폭 {span}계단으로 자리가 안정적입니다.")

    if questions == 2:
        text = "질문 2개에서만 불려 꾸준함이 약합니다."
    elif is_new:
        text = "이번 주 새로 진입해 4주 추이를 비교하기 어렵습니다."
    elif span is None:
        text = "주별 순위 이력이 부족해 순위 폭을 계산하지 못했습니다."
    else:
        text = f"4주 순위 폭이 {span}계단으로 다소 변동이 있습니다."
    return _panel("consistency", "caution", value, text)


def _consensus_panel(bundle: AuditBundle) -> Panel:
    surfaces = bundle.surfaces
    if not surfaces.available or not surfaces.items:
        return _panel("consensus", "unknown", "AI별 수치 없음", "AI 서비스별 언급 수치를 확인하지 못했습니다.")
    consensus = surfaces.consensus_count
    value = f"AI {consensus}/6곳 언급"
    parts = [f"{item.name} {item.mentions}/{item.trials}" for item in surfaces.items]
    detail = " · ".join(parts)
    if consensus >= CONSENSUS_GOOD_MIN:
        return _panel("consensus", "good", value, f"6곳 중 {consensus}곳이 언급했습니다 ({detail}).")
    if consensus >= CONSENSUS_CAUTION_MIN:
        return _panel("consensus", "caution", value, f"6곳 중 {consensus}곳만 언급했습니다 ({detail}).")
    return _panel("consensus", "weak", value, f"6곳 중 {consensus}곳만 언급했습니다 ({detail}).")


def _provenance_panel(bundle: AuditBundle) -> Panel:
    sources = bundle.sources
    if not sources.available:
        return _panel("provenance", "unknown", "출처 없음", "근거 출처를 확인하지 못했습니다.")
    third = sources.third_party_count
    value = f"제3자 도메인 {third}곳"
    if sources.fallback_category_level:
        return _panel(
            "provenance",
            "caution" if third >= 1 else "weak",
            value,
            f"업체 한정 출처가 비어 업종 전체 인기 인용 도메인 기준으로 봤습니다(제3자 {third}곳).",
        )
    self_note = f" 자사 도메인 {sources.self_domain_count}곳은 제외했습니다." if sources.self_domain_count else ""
    blog_note = " 블로그 호스팅 인용이 포함되어 있습니다." if any(i.is_blog for i in sources.items if i.answers > 0) else ""
    if third >= SOURCES_GOOD_MIN_THIRD_PARTY:
        return _panel("provenance", "good", value, f"업체를 언급한 답변이 제3자 도메인 {third}곳을 인용했습니다.{self_note}")
    if third >= 1:
        return _panel("provenance", "caution", value, f"제3자 도메인은 {third}곳뿐입니다.{self_note}{blog_note}")
    return _panel("provenance", "weak", value, f"업체를 언급한 답변에 제3자 인용 도메인이 없습니다.{self_note}")


def _fit_panel(bundle: AuditBundle) -> Panel:
    fit = bundle.fit
    if fit.need_selected:
        if not fit.question_in_category:
            return _panel("fit", "unknown", "질문 미확인", "이 업종 질문 목록에 없는 조건 질문입니다.")
        if fit.mentioned is None:
            return _panel("fit", "unknown", "질문 결과 없음", "조건 질문의 결과를 불러오지 못했습니다.")
        if fit.mentioned and fit.rank is not None and fit.rank <= FIT_GOOD_MAX_RANK:
            return _panel(
                "fit",
                "good",
                f"조건 질문 답변 내 언급 순서 {fit.rank}위",
                f"우리 조건 질문의 개별 AI 답변에서 이 업체가 {fit.rank}번째로 언급됐습니다(공개 질문 페이지의 종합순위와는 다릅니다).",
            )
        if fit.mentioned:
            rank_text = f"{fit.rank}위" if fit.rank is not None else "순서 없이"
            return _panel(
                "fit",
                "caution",
                f"조건 질문 답변에서 불림 (답변 내 언급 순서 {rank_text})",
                f"우리 조건 질문 답변에서 불렸지만 답변 내 언급 순서가 상위 3번째 밖입니다({rank_text}).",
            )
        return _panel("fit", "weak", "조건 질문 답변에 없음", "우리 조건 질문의 답변에서 이 업체가 불리지 않았습니다.")
    if fit.category_questions is None:
        return _panel("fit", "unknown", "질문 수 없음", "이 업체가 불린 질문 수를 확인하지 못했습니다.")
    n = fit.category_questions
    if n >= FIT_CATEGORY_QUESTIONS_GOOD_MIN:
        return _panel("fit", "good", f"카테고리 질문 {n}개", f"이 업체가 카테고리 질문 {n}개에서 불렸습니다.")
    if n >= 1:
        return _panel("fit", "caution", f"카테고리 질문 {n}개", f"이 업체가 불린 질문은 {n}개뿐입니다.")
    return _panel("fit", "weak", "불린 질문 0개", "이 업체가 점수를 받은 질문이 없습니다.")


# --- 기본 일치 상태 ------------------------------------------------------
def _base_state(bundle: AuditBundle) -> str:
    if bundle.entity is None:
        return "unknown"
    claim = bundle.input.claim
    national = bundle.national
    regional = bundle.regional

    if claim == "national_1st":
        if not national.found or not national.available:
            return "unknown"
        return "match" if national.rank == 1 else "mismatch"

    if claim == "regional_1st":
        if not regional.requested or not regional.available or not regional.measured:
            return "unknown"
        return "match" if regional.rank == 1 else "mismatch"

    if claim == "top_n":
        if not national.found or not national.available:
            return "unknown"
        n = bundle.input.claim_n or 0
        return "match" if (national.rank is not None and national.rank <= n) else "mismatch"

    # ai_recommends
    consensus = bundle.surfaces.consensus_count if bundle.surfaces.available else None
    questions = bundle.depth.questions if bundle.depth.available else None
    if consensus is None and questions is None:
        return "unknown"
    if (consensus is not None and consensus >= 1) or (questions is not None and questions >= 1):
        return "match"
    return "mismatch"


def _scope_phrase(bundle: AuditBundle) -> str:
    claim = bundle.input.claim
    national = bundle.national
    regional = bundle.regional
    if claim == "regional_1st":
        region = regional.region_name or "선택한 지역"
        total = f"/{regional.total}곳" if regional.total is not None else ""
        return f"{region} 지역 {regional.rank}위{total}"
    if claim == "top_n":
        total = f"/{national.total}곳" if national.total is not None else ""
        return f"전국 {national.rank}위{total} (상위 {bundle.input.claim_n}위 안)"
    if claim == "ai_recommends":
        consensus = bundle.surfaces.consensus_count if bundle.surfaces.available else 0
        return f"AI {consensus}/6곳 언급"
    total = f"/{national.total}곳" if national.total is not None else ""
    return f"전국 {national.rank}위{total}"


def _match_headline(bundle: AuditBundle) -> str:
    claim = bundle.input.claim
    national = bundle.national
    regional = bundle.regional
    if claim == "regional_1st":
        region = regional.region_name or "선택한 지역"
        total = f"{regional.total}곳 중 1위" if regional.total is not None else "1위"
        return f"{region} 지역 {total}"
    if claim == "top_n":
        total = f"/{national.total}곳" if national.total is not None else ""
        return f"전국 {national.rank}위{total} · 상위 {bundle.input.claim_n}위 안"
    if claim == "ai_recommends":
        consensus = bundle.surfaces.consensus_count if bundle.surfaces.available else 0
        return f"AI {consensus}/6곳 언급"
    total = f"{national.total}곳 중 1위" if national.total is not None else "1위"
    return f"전국 {total}"


def _mismatch_text(bundle: AuditBundle) -> tuple[str, str]:
    """(headline, reason)"""
    claim = bundle.input.claim
    national = bundle.national
    regional = bundle.regional

    if claim == "national_1st":
        if national.rank is None:
            headline = "전국 순위 없음"
            reason = f"이 업종 전국 순위 {national.total}곳 안에 이 업체가 없습니다." if national.total is not None else "이 업종 전국 순위에 이 업체가 없습니다."
        else:
            total = f"/{national.total}곳" if national.total is not None else ""
            headline = f"전국 {national.rank}위{total} · 1위 아님"
            reason = f"주장은 데이터와 다릅니다: 전국 {national.rank}위{total}, 1위가 아닙니다."
        if regional.measured and regional.rank == 1:
            reason += f" {regional.region_name or '선택한 지역'} 지역에서는 1위입니다(범위가 다름)."
        return headline, reason

    if claim == "regional_1st":
        region = regional.region_name or "선택한 지역"
        if regional.rank is None:
            headline = f"{region} 지역 순위 없음"
            reason = f"{region} 지역 순위 {regional.total}곳 안에 이 업체가 없습니다." if regional.total is not None else f"{region} 지역 순위에 이 업체가 없습니다."
        else:
            total = f"/{regional.total}곳" if regional.total is not None else ""
            headline = f"{region} 지역 {regional.rank}위{total} · 1위 아님"
            reason = f"주장은 데이터와 다릅니다: {region} 지역 {regional.rank}위{total}, 1위가 아닙니다."
        return headline, reason

    if claim == "top_n":
        n = bundle.input.claim_n
        if national.rank is None:
            headline = "전국 순위 없음"
            reason = f"이 업종 전국 순위 {national.total}곳 안에 이 업체가 없습니다." if national.total is not None else "이 업종 전국 순위에 이 업체가 없습니다."
        else:
            total = f"/{national.total}곳" if national.total is not None else ""
            headline = f"전국 {national.rank}위{total} · 상위 {n}위 밖"
            reason = f"주장은 데이터와 다릅니다: 전국 {national.rank}위{total}, 상위 {n}위 밖입니다."
        return headline, reason

    return "AI 언급 없음", "어느 AI 답변에서도 이 업체 이름이 나오지 않았습니다."


def _actions_for(verdict: str, bundle: AuditBundle) -> list[str]:
    if verdict == "confirmed":
        return [
            "주장한 범위(전국/지역)와 측정 주를 적어 계약 파일에 함께 보관하세요.",
            "다음 주 에디션이 바뀌면 대장에서 다시 대조해 달라진 점을 확인하세요.",
        ]
    if verdict == "conditional":
        return [
            "업체에 주장한 범위(전국/지역·질문)와 근거 출처를 밝혀 달라고 요청하세요.",
            "측정 주와 조건이 붙은 항목을 계약 품의서에 함께 적으세요.",
        ]
    if verdict == "not_supported":
        return [
            "업체에 주장한 순위의 범위(전국/지역)와 기준 질문을 확인해 달라고 요청하세요.",
            "근거로 제시한 화면의 측정 주와 출처를 밝혀 달라고 요청하세요.",
        ]
    return [
        "업체 이름·업종·지역을 다시 확인하거나, 업체에 주장의 범위를 물어보세요.",
    ]


def evaluate(bundle: AuditBundle) -> VerdictResult:
    panels = [
        _rank_panel(bundle),
        _consistency_panel(bundle),
        _consensus_panel(bundle),
        _provenance_panel(bundle),
        _fit_panel(bundle),
    ]
    claim_text = claim_sentence(bundle.input.claim, bundle.input.claim_n)
    base = _base_state(bundle)

    if bundle.needs_choice:
        return VerdictResult(
            verdict="unknown",
            verdict_label=VERDICT_LABELS["unknown"],
            headline="업체 선택 필요",
            reason="비슷한 이름의 업체가 여러 곳입니다. 어느 업체인지 선택해 주세요.",
            panels=panels,
            actions=_actions_for("unknown", bundle),
            doc_id=bundle.doc_id,
            claim_sentence=claim_text,
            base_match="unknown",
        )

    if base == "unknown":
        if bundle.not_found:
            reason = "GenRank.com 한국어 지수의 이 업종에서 이 업체를 찾을 수 없었습니다."
            headline = "업체를 찾지 못함"
        elif bundle.input.claim == "regional_1st" and bundle.regional.requested and not bundle.regional.measured:
            reason = "이 업종·지역은 아직 측정되지 않았습니다."
            headline = "지역 미측정"
        elif not bundle.national.found and bundle.entity is not None:
            reason = "이 업종의 전국 순위 데이터에서 이 업체를 확인하지 못했습니다."
            headline = "순위 데이터 없음"
        else:
            reason = "일부 데이터를 불러오지 못해 확인하지 못했습니다."
            headline = "확인 보류"
        return VerdictResult(
            verdict="unknown",
            verdict_label=VERDICT_LABELS["unknown"],
            headline=headline,
            reason=reason,
            panels=panels,
            actions=_actions_for("unknown", bundle),
            doc_id=bundle.doc_id,
            claim_sentence=claim_text,
            base_match="unknown",
        )

    if base == "mismatch":
        headline, reason = _mismatch_text(bundle)
        return VerdictResult(
            verdict="not_supported",
            verdict_label=VERDICT_LABELS["not_supported"],
            headline=headline,
            reason=reason,
            panels=panels,
            actions=_actions_for("not_supported", bundle),
            doc_id=bundle.doc_id,
            claim_sentence=claim_text,
            base_match="mismatch",
        )

    # base == "match"
    good = sum(1 for p in panels if p.status == "good")
    caution = sum(1 for p in panels if p.status == "caution")
    weak = sum(1 for p in panels if p.status == "weak")
    unknown = [p for p in panels if p.status == "unknown"]
    core_unknown = [p for p in unknown if p.key in CORE_PANELS]
    headline = _match_headline(bundle)
    scope = _scope_phrase(bundle)

    if not core_unknown and weak == 0 and caution <= CONFIRMED_MAX_CAUTION:
        reason = f"주장과 데이터가 일치합니다. {scope}. 근거 5칸 중 {good}칸이 충분합니다."
        if unknown:
            reason += " 확인하지 못한 칸: " + ", ".join(p.label for p in unknown) + "."
        return VerdictResult(
            verdict="confirmed",
            verdict_label=VERDICT_LABELS["confirmed"],
            headline=headline,
            reason=reason,
            panels=panels,
            actions=_actions_for("confirmed", bundle),
            doc_id=bundle.doc_id,
            claim_sentence=claim_text,
            base_match="match",
        )

    # 조건부
    issue_panels = [p for p in panels if p.status in {"caution", "weak", "unknown"}]
    issues = " ".join(p.text for p in issue_panels)
    prefix = ""
    if bundle.input.claim == "regional_1st":
        region = bundle.regional.region_name or "선택한 지역"
        if bundle.national.rank is None:
            total = f"{bundle.national.total}곳" if bundle.national.total is not None else "전국"
            prefix = f"{region} 지역 1위는 사실입니다. 다만 전국 순위 {total} 안에 이 업체가 없어 전국 기준으로는 1위가 아닙니다."
        elif bundle.national.rank > 1:
            prefix = f"{region} 지역 1위는 사실이지만 전국 순위는 {bundle.national.rank}위입니다."

    if core_unknown:
        reason = "일부 데이터를 불러오지 못해 판정을 보류했습니다. " + f"{scope}."
        if issues:
            reason += " " + issues
    elif weak >= WEAK_PANELS_FOR_WEAK_EVIDENCE:
        reason = (prefix + " " if prefix else "") + f"주장과 일치하는 항목은 있으나 근거가 약합니다. {scope}. {issues}".strip()
    else:
        reason = (prefix + " " if prefix else "") + f"주장과 일부 일치하지만 조건이 붙습니다. {scope}. {issues}".strip()

    return VerdictResult(
        verdict="conditional",
        verdict_label=VERDICT_LABELS["conditional"],
        headline=headline,
        reason=reason,
        panels=panels,
        actions=_actions_for("conditional", bundle),
        doc_id=bundle.doc_id,
        claim_sentence=claim_text,
        base_match="match",
    )
