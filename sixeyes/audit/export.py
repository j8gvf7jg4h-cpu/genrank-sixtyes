"""외부 업무 흐름 결합용 내보내기 — RFP·제안서 첨부(검증서 증빙)와 다음 에디션 캘린더.

- `rfp_markdown(bundle, verdict)`: RFP(제안요청서) 답변·계약 품의서에 그대로 붙이는 Markdown 증빙 카드.
- `rfp_json(bundle, verdict)`: 같은 내용을 구조화한 JSON(봉인·판정·근거 5칸·AI 6표면).
- `build_ics(...)`: 다음 에디션(2026-53) 재확인 일정 ICS(캘린더 알림).
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any
from urllib.parse import quote

from ..config import (
    KST,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    NEXT_EDITION_CHECK_AT,
    NEXT_EDITION_START,
    PUBLIC_BASE_URL,
)
from .bundle import AuditBundle
from .format import fmt_kst, fmt_rate, fmt_score
from .passport import passport_epoch
from .verdict import VerdictResult

RFP_SCHEMA = "sixeyes-rfp/v1"
_KO_UTC = timezone.utc


def _safe_name(value: str) -> str:
    import re

    cleaned = re.sub(r"[^a-z0-9_-]+", "-", (value or "audit").lower())
    return cleaned.strip("-") or "audit"


def export_filename(bundle: AuditBundle, verdict: VerdictResult, fmt: str) -> str:
    slug = _safe_name((bundle.entity.slug if bundle.entity else bundle.input.entity) or "entity")
    ext = "json" if fmt == "json" else "md"
    return f"sixeyes-rfp-{bundle.meta.edition}-{bundle.input.category}-{slug}.{ext}"


def _passport_query(bundle: AuditBundle) -> str:
    from urllib.parse import urlencode

    params: dict[str, str] = {"claim": bundle.input.claim}
    if bundle.input.claim_n:
        params["n"] = str(bundle.input.claim_n)
    if bundle.input.region_id:
        params["region"] = bundle.input.region_id
    if bundle.input.need:
        params["need"] = bundle.input.need
    return urlencode(params)


def passport_path(bundle: AuditBundle, verdict: VerdictResult, epoch: dict[str, Any] | None = None) -> str:
    epoch = epoch or passport_epoch(bundle, verdict)
    base = f"/passport/{epoch['doc_id']}?{_passport_query(bundle)}"
    return f"{base}&h={epoch['seal_prefix']}"


def passport_api_path(bundle: AuditBundle, verdict: VerdictResult) -> str:
    doc_id = verdict.doc_id or bundle.doc_id
    return f"/api/passport/{doc_id}.json?{_passport_query(bundle)}"


def rfp_markdown(bundle: AuditBundle, verdict: VerdictResult) -> str:
    """RFP 첨부용 Markdown — 한 화면에서 판정·근거·봉인·원문 링크가 모두 보인다."""
    epoch = passport_epoch(bundle, verdict)
    entity = bundle.entity
    entity_label = entity.name if entity else bundle.input.entity
    cat = bundle.category_name or bundle.input.category
    region = bundle.regional.region_name
    scope = f"{cat} · {region}" if region else f"{cat} · 전국 기준"
    methodology = bundle.meta.methodology_version or LATEST_METHODOLOGY

    lines: list[str] = []
    lines.append(f"# RFP 제출용 검증 첨부 — 블라인드 스팟 맵(AI Blind-Spot Map) AI 추천 주장 검증서")
    lines.append("")
    lines.append(f"- **발급번호:** `{verdict.doc_id or bundle.doc_id}`")
    lines.append(f"- **측정 주:** {bundle.meta.edition} ({bundle.meta.week_start} 에디션) · 방법론 v{methodology}")
    lines.append(f"- **대상:** {entity_label} · {scope}")
    lines.append(f"- **접수한 주장:** \"{verdict.claim_sentence}\"")
    lines.append(f"- **블라인드 스팟 맵 판정:** **{verdict.verdict_label}** — {verdict.headline}")
    lines.append(f"- **사유:** {verdict.reason}")
    lines.append(f"- **위변조 탐지 봉인({epoch['algorithm']}):** `{epoch['seal']}`")
    lines.append(f"- **공개 재검증:** {PUBLIC_BASE_URL}{passport_path(bundle, verdict, epoch)}")
    lines.append(f"- **봉인 JSON:** {PUBLIC_BASE_URL}{passport_api_path(bundle, verdict)}")
    lines.append(f"- **데이터 출처:** GenRank.com 한국어 지수 API v2 · 조회 {fmt_kst(bundle.meta.fetched_at)}")
    lines.append("")
    lines.append("## 근거 5칸 (주장 vs 실측)")
    lines.append("")
    lines.append("| 근거 칸 | 상태 | 값 | 실측 설명 |")
    lines.append("|---|---|---|---|")
    for panel in verdict.panels:
        safe_value = panel.value.replace("|", "/")
        safe_text = panel.text.replace("|", "/")
        lines.append(f"| {panel.label} | {panel.status_label} | {safe_value} | {safe_text} |")
    lines.append("")
    lines.append("## AI 6표면 언급/측정")
    lines.append("")
    surfaces = bundle.surfaces
    if surfaces.available and surfaces.items:
        lines.append(
            f"합의 {surfaces.consensus_count}/6곳 · 합계 {surfaces.total_mentions}/{surfaces.total_trials}"
            + (f" · 4주 창 {surfaces.from_week} ~ {surfaces.to_week}" if surfaces.to_week else "")
        )
        lines.append("")
        lines.append("| AI 서비스 | 언급/측정 | 비율(블라인드 스팟 맵 계산) |")
        lines.append("|---|---|---|")
        for item in surfaces.items:
            rate_text = fmt_rate(item.mentions, item.trials) if item.trials > 0 else "측정 답변 없음"
            lines.append(f"| {item.name} | {item.mentions}/{item.trials} | {rate_text} |")
    else:
        lines.append("AI 서비스별 언급 수치를 불러오지 못했습니다.")
    lines.append("")
    lines.append("## 순위 요약")
    lines.append("")
    nat = bundle.national
    reg = bundle.regional
    if nat.rank is not None:
        lines.append(f"- 전국: {nat.rank}위 / {nat.total}곳 · 점수 {fmt_score(nat.score)}")
    elif nat.total is not None:
        lines.append(f"- 전국: 상위 100위 목록에 없음 · 이 업종 {nat.total}곳")
    else:
        lines.append("- 전국: 순위 데이터 없음")
    if reg.requested:
        if reg.measured and reg.rank is not None:
            lines.append(f"- {reg.region_name or '지역'}: {reg.rank}위 / {reg.total}곳 · 점수 {fmt_score(reg.score)}")
        elif reg.measured:
            lines.append(f"- {reg.region_name or '지역'}: 지역 순위 {reg.total}곳 안에 없음")
        else:
            lines.append(f"- {reg.region_name or '지역'}: 미측정")
    lines.append("")
    lines.append("## 업체에 확인할 것")
    lines.append("")
    for action in verdict.actions:
        lines.append(f"- {action}")
    lines.append("")
    lines.append("## 원문 직링크 (GenRank.com)")
    lines.append("")
    ko = "https://www.genrank.com/ko-kr"
    slug = (entity.slug if entity else bundle.input.entity) or bundle.input.entity
    lines.append(f"- 업체: {ko}/e/{quote(str(slug), safe='')}")
    lines.append(f"- 업종: {ko}/c/{quote(bundle.input.category, safe='')}")
    if bundle.regional.region_slug:
        lines.append(
            f"- 지역: {ko}/c/{quote(bundle.input.category, safe='')}/r/{quote(bundle.regional.region_slug, safe='')}"
        )
    if bundle.fit.need_selected and bundle.fit.need_slug:
        lines.append(f"- 조건 질문: {ko}/q/{quote(bundle.fit.need_slug, safe='')}")
    lines.append("")
    lines.append("## 고지")
    lines.append("")
    lines.append("- 원자료(순위·점수·횟수)는 GenRank.com API v2 응답 값 그대로이며, 비율·근거 5칸·판정·봉인은 블라인드 스팟 맵 자체 계산입니다. GenRank.com의 공식 견해가 아닙니다. 출처: GenRank.com")
    lines.append("- GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다.")
    lines.append("- 지역 지수는 전국 순위에 더하지 않는 별개 지수입니다.")
    lines.append("")
    return "\n".join(lines)


def rfp_json(bundle: AuditBundle, verdict: VerdictResult) -> dict[str, Any]:
    epoch = passport_epoch(bundle, verdict)
    return {
        "schema": RFP_SCHEMA,
        "doc_id": epoch["doc_id"],
        "seal": epoch["seal"],
        "algorithm": epoch["algorithm"],
        "passport_path": passport_path(bundle, verdict, epoch),
        "passport_api_path": passport_api_path(bundle, verdict),
        "payload": epoch["payload"],
        "markdown": rfp_markdown(bundle, verdict),
        "disclaimer": "비율·근거 5칸·판정·봉인은 블라인드 스팟 맵 자체 계산이며 GenRank.com 공식 견해가 아닙니다. 출처: GenRank.com",
    }


def _ics_escape(text: str) -> str:
    return (
        str(text)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def _ics_fold(line: str) -> str:
    """RFC 5545 75옥텟 접기(단순 바이트 기준)."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    out: list[str] = []
    cur = ""
    cur_len = 0
    for ch in line:
        ch_len = len(ch.encode("utf-8"))
        if cur_len + ch_len > 73:
            out.append(cur)
            cur = " " + ch
            cur_len = 1 + ch_len
        else:
            cur += ch
            cur_len += ch_len
    if cur:
        out.append(cur)
    return "\r\n".join(out)


def build_ics(*, entity_label: str | None = None, url_path: str = "/") -> str:
    """다음 에디션(2026-53) 재확인 일정 — 2026-12-27 00:30 KST(15:30 UTC)에 15분 전 알림."""
    start_date = datetime.strptime(NEXT_EDITION_START, "%Y-%m-%d").replace(tzinfo=KST)
    dtstart = start_date + timedelta(minutes=30)  # 00:30 KST 확인 권장 시점
    dtstamp = datetime(2026, 12, 20, 0, 0, tzinfo=_KO_UTC)
    link = f"{PUBLIC_BASE_URL}{url_path}"

    def z(dt: datetime) -> str:
        return dt.astimezone(_KO_UTC).strftime("%Y%m%dT%H%M%SZ")

    uid = f"sixeyes-recheck-{NEXT_EDITION}@genrank-sixtyes.onrender.com"
    summary = f"블라인드 스팟 맵 · GenRank {NEXT_EDITION} 에디션 재확인"
    desc_parts = [
        f"GenRank {NEXT_EDITION} 에디션(방법론 v7.3 적용 예고)이 {NEXT_EDITION_START} 00:00 KST에 시작됩니다.",
        f"{NEXT_EDITION_CHECK_AT} 이후 같은 업체·같은 조건으로 다시 대조해 순위·AI 합의·표면 누락 변화를 확인하세요.",
    ]
    if entity_label:
        desc_parts.append(f"관심 업체: {entity_label}")
    desc_parts.append(link)
    description = " ".join(desc_parts)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//BlindSpotMap//GenRank Recheck//KO",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{z(dtstamp)}",
        f"DTSTART:{z(dtstart)}",
        f"DTEND:{z(dtstart + timedelta(minutes=15))}",
        f"SUMMARY:{_ics_escape(summary)}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"URL:{link}",
        "BEGIN:VALARM",
        "ACTION:DISPLAY",
        f"DESCRIPTION:{_ics_escape(summary)}",
        "TRIGGER:-PT15M",
        "END:VALARM",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    return "\r\n".join(_ics_fold(line) for line in lines) + "\r\n"
