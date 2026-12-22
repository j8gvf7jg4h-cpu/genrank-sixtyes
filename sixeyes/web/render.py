"""HTML 렌더러 — Jinja 없이 html.escape만으로 서버 렌더링한다.

모든 동적 값은 esc()를 거친다. dangerouslySetInnerHTML에 해당하는 원시 삽입은 없다.
"""

from __future__ import annotations

import json
from html import escape
from typing import Any
from urllib.parse import quote, urlencode

from ..audit.bundle import AuditBundle
from ..audit.format import (
    fmt_delta,
    fmt_edition,
    fmt_kst,
    fmt_rank,
    fmt_rate,
    fmt_score,
    fmt_weight,
)
from ..audit.rules import (
    CLAIM_LABELS,
    INTENT_LABELS,
    PANEL_LABELS,
    PANEL_STATUS_LABELS,
    VERDICT_LABELS,
)
from ..audit.verdict import VerdictResult
from ..config import (
    CONTEST_DEADLINE,
    DEV_TRACK_UNTIL,
    LATEST_COMPLETED_WEEK,
    LATEST_EDITION,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    NEXT_EDITION_CHECK_AT,
    NEXT_EDITION_START,
    POHANG_REGION_ID,
    PUBLIC_BASE_URL,
    REPRESENTATIVE_CATEGORIES,
)

GENRANK_URL = "https://www.genrank.com"
GENRANK_KO_URL = "https://www.genrank.com/ko-kr"


def genrank_entity_token_href(token: Any) -> str:
    return f"{GENRANK_KO_URL}/e/{quote(str(token), safe='')}"


def genrank_entity_href(entity: Any) -> str | None:
    """업체 세부 페이지 직링크(한글 slug 포함 퍼센트 인코딩)."""
    if entity is None:
        return None
    token = getattr(entity, "slug", None) or getattr(entity, "id", None)
    if not token:
        return None
    return genrank_entity_token_href(token)


def genrank_category_href(category: str) -> str:
    return f"{GENRANK_KO_URL}/c/{quote(str(category), safe='')}"


def genrank_question_href(slug: str) -> str:
    return f"{GENRANK_KO_URL}/q/{quote(str(slug), safe='')}"


def genrank_region_href(category: str, region_slug: str) -> str:
    return f"{GENRANK_KO_URL}/c/{quote(str(category), safe='')}/r/{quote(str(region_slug), safe='')}"


def genrank_link(url: str | None, label: str = "GenRank.com 원문", *, css: str = "") -> str:
    """새 탭으로 여는 GenRank.com 직링크. 주소가 없으면 빈 문자열."""
    if not url:
        return ""
    cls_attr = f' class="{esc(css)}"' if css else ""
    return f'<a href="{esc(url)}" target="_blank" rel="noopener"{cls_attr}>{esc(label)}</a>'


def table_wrap(html: str) -> str:
    """좁은 화면에서 표가 넘치지 않도록 가로 스크롤 래퍼로 감싼다."""
    return f'<div class="table-wrap">{html}</div>'


def esc(value: Any) -> str:
    if value is None:
        return ""
    return escape(str(value), quote=True)


def mode_badge(mode: str) -> str:
    if mode == "fixture":
        return ' <span class="badge fixture" title="API 키 없이 fixture로 동작 중">예시 데이터 모드</span>'
    return ""


SITE_NAME = "여섯눈 (SixEyes) — AI 추천 주장 검증서"
SITE_DESCRIPTION = (
    "협력업체가 보낸 'AI 추천 1위' 주장을 GenRank.com 한국어 지수의 여섯 개 AI 서비스"
    "(ChatGPT·네이버 AI 브리핑·네이버 AI탭·Claude·Gemini·구글 AI 개요) 답변 데이터와 대조해 "
    "확인됨·조건부·뒷받침되지 않음·확인 불가로 판정하는 검증서를 발급합니다. "
    "출처: GenRank.com · 측정 주 2026-52 · 방법론 v7.2 · 로그인 없음."
)
ABOUT_DESCRIPTION = (
    "여섯눈이 GenRank.com 한국어 지수를 어떤 원칙으로 읽고 '확인됨·조건부·뒷받침되지 않음·확인 불가'로 "
    "판정하는지, 결정적 규칙 기반 판정서의 근거 5칸·빈칸 근거·업체 확인 체크리스트·발급번호와 용어·API 한도를 설명합니다. "
    f"측정 주 {LATEST_EDITION} · 방법론 v{LATEST_METHODOLOGY} · 출처: GenRank.com."
)
DOCKET_DESCRIPTION = (
    "이 기기 브라우저에만 저장되는 검증서 대장. 협력업체 'AI 추천 1위' 주장 검증 기록과 "
    "주간 에디션이 바뀔 때 달라진 점을 다시 확인합니다. "
    f"측정 주 {LATEST_EDITION} · 출처: GenRank.com."
)


def category_display_name(category: str, name_ko: str | None = None) -> str:
    """업종 한글명. 없으면 대표 업종 표에서 찾고, 그래도 없으면 key를 그대로 쓴다."""
    if name_ko:
        return name_ko
    for cat in REPRESENTATIVE_CATEGORIES:
        if cat["key"] == category:
            return cat["name_ko"]
    return category


def _jsonld_script(data: dict[str, Any] | list[dict[str, Any]]) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{payload}</script>'


def _webapp_ref() -> dict[str, Any]:
    return {
        "@type": "WebApplication",
        "name": SITE_NAME,
        "url": f"{PUBLIC_BASE_URL}/",
        "applicationCategory": "BusinessApplication",
        "operatingSystem": "Web",
        "inLanguage": "ko",
        "isAccessibleForFree": True,
    }


def layout(
    title: str,
    body: str,
    *,
    mode: str,
    active: str = "home",
    body_attrs: str = "",
    description: str | None = None,
    path: str | None = "/",
    og_type: str = "website",
    noindex: bool = False,
    jsonld: dict[str, Any] | list[dict[str, Any]] | None = None,
) -> str:
    desc = (description or SITE_DESCRIPTION).strip()
    canonical = f"{PUBLIC_BASE_URL}{path}" if path is not None else None
    og_image = f"{PUBLIC_BASE_URL}/og.png"
    full_title = f"{esc(title)} · 여섯눈"
    if jsonld is None and not noindex:
        graph: dict[str, Any] = {"@context": "https://schema.org", **_webapp_ref()}
        if canonical:
            graph["url"] = canonical
        jsonld = graph
    jsonld_html = _jsonld_script(jsonld) if (jsonld is not None and not noindex) else ""
    robots_html = '<meta name="robots" content="noindex">\n' if noindex else ""
    canonical_html = f'<link rel="canonical" href="{esc(canonical)}">\n' if canonical else ""
    og_url_html = f'<meta property="og:url" content="{esc(canonical)}">\n' if canonical else ""
    nav = [
        ("home", "/", "접수"),
        ("docket", "/docket", "검증 대장"),
        ("about", "/about", "원칙·용어"),
    ]
    nav_parts = []
    for key, href, label in nav:
        current = ' aria-current="page"' if key == active else ""
        nav_parts.append(f'<a href="{href}"{current}>{label}</a>')
    nav_html = "".join(nav_parts)
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{full_title}</title>
<meta name="description" content="{esc(desc)}">
{robots_html}{canonical_html}<meta property="og:site_name" content="여섯눈 (SixEyes) — AI 추천 주장 검증서">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{esc(desc)}">
{og_url_html}<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
{jsonld_html}
<link rel="stylesheet" href="/static/style.css">
</head>
<body {body_attrs}>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/">여섯눈<small>SixEyes · AI 추천 주장 검증서</small></a>
    <nav class="nav" aria-label="주요 메뉴">{nav_html}</nav>
  </div>
</header>
<main>
  <div class="wrap">
    {body}
  </div>
</main>
<footer class="site-footer">
  <div class="wrap">
    <p><strong><a href="{GENRANK_URL}" target="_blank" rel="noopener">출처: GenRank.com</a></strong> · 한국어 지수 API v2 · 로그인 없음</p>
    <p>측정 주 {esc(LATEST_EDITION)} 기준 · 개발 트랙 API 한도 상향 기한 {esc(DEV_TRACK_UNTIL.isoformat())} KST · 공모전 제출 마감 2027-01-11 23:59 KST</p>
    <p>여섯눈의 판정·비율·근거 5칸은 여섯눈이 계산한 것이며 GenRank.com의 공식 견해가 아닙니다. 순위는 AI 답변에서 브랜드가 언급된 정도를 나타내며 제품·서비스 품질이나 판매 순위가 아닙니다.</p>
  </div>
</footer>
<script src="/static/app.js" defer></script>
</body>
</html>"""


# --- v4: 판정별 주장 수정 문구·후속 조치 -----------------------------------
RECHECK_ITEMS = (
    f"다음 에디션({NEXT_EDITION}) 시작(00:00 KST) 뒤 같은 입력으로 다시 대조하기",
    "전국·지역 순위와 점수 변동 확인",
    "AI 6곳 합의 수 변동 확인",
    "방법론 v7.3(2026-12-27 적용 예고) 적용 여부 확인",
    "수정 문구를 업체에 회신하고 계약 품의서에 첨부",
)


def suggested_claim_revision(bundle: AuditBundle, verdict: VerdictResult) -> str:
    """판정 결과에 맞춘 대체 문구. 업체 회신·품의서에 바로 쓸 수 있는 결정적 문장."""
    entity_label = bundle.entity.name if bundle.entity else bundle.input.entity
    edition = bundle.meta.edition
    methodology = bundle.meta.methodology_version or LATEST_METHODOLOGY
    nat = bundle.national
    reg = bundle.regional
    parts: list[str] = []
    if bundle.entity is None or bundle.not_found:
        return (
            f"GenRank.com 한국어 지수 {edition}(방법론 v{methodology})에서 '{entity_label}' 업체를 "
            "확인할 수 없습니다. 공식 상호와 업체가 제시한 근거 화면의 출처·측정 주를 다시 확인해 주세요."
        )
    head = f"{entity_label}은(는) GenRank.com 한국어 지수 {edition}(방법론 v{methodology}) 기준 "
    scope_done = False
    if bundle.input.claim == "regional_1st":
        if reg.measured and reg.rank is not None:
            parts.append(
                f"{head}{reg.region_name or '선택한 지역'} 지역 {reg.rank}위/{reg.total}곳(점수 {fmt_score(reg.score)})입니다."
            )
            scope_done = True
            if nat.rank is not None:
                parts.append(f"전국 순위는 {nat.rank}위/{nat.total}곳입니다.")
            elif nat.in_top100 is False and nat.total is not None:
                parts.append(f"다만 전국 {nat.total}곳 순위의 상위 100위 안에는 없어 전국 기준 1위는 아닙니다.")
        elif reg.rank is None and reg.measured:
            parts.append(f"{head}{reg.region_name or '선택한 지역'} 지역 순위 {reg.total}곳 안에 이 업체가 없습니다.")
            scope_done = True
    if not scope_done:
        if nat.rank is not None:
            parts.append(f"{head}전국 {nat.rank}위/{nat.total}곳(점수 {fmt_score(nat.score)})입니다.")
            if bundle.input.claim == "national_1st" and nat.rank != 1:
                parts.append("전국 1위는 아닙니다.")
            elif bundle.input.claim == "top_n" and bundle.input.claim_n:
                word = "안입니다" if nat.rank <= bundle.input.claim_n else "밖입니다"
                parts.append(f"상위 {bundle.input.claim_n}위 {word}.")
        elif nat.in_top100 is False and nat.total is not None:
            parts.append(f"{head}전국 {nat.total}곳 순위의 상위 100위 안에 없습니다.")
            if bundle.input.claim == "national_1st":
                parts.append("전국 1위 주장은 데이터로 뒷받침되지 않습니다.")
        else:
            parts.append(f"{head}{verdict.headline}.")
    if bundle.surfaces.available and bundle.surfaces.items:
        parts.append(
            f"AI 6곳 점수 표면 언급은 {bundle.surfaces.total_mentions}/{bundle.surfaces.total_trials}"
            f"·합의 {bundle.surfaces.consensus_count}/6곳입니다."
        )
    if bundle.fit.need_selected and bundle.fit.cells_summary:
        cs = bundle.fit.cells_summary
        parts.append(
            f"조건 질문 4주 셀 합계는 {cs.get('active_mentions')}/{cs.get('active_trials')}"
            f"·합의 {cs.get('consensus_count')}/6곳입니다."
        )
    if verdict.verdict == "conditional":
        parts.append("조건부 판정이므로 계약 품의서에 측정 주와 조건을 함께 적어 주세요.")
    return " ".join(parts)


def followup_block(bundle: AuditBundle, verdict: VerdictResult, *, compact: bool = False) -> str:
    """검증 결과 하단의 후속 행동 블록: 증빙 인쇄·주장 수정 문구 복사·다음 에디션 재확인."""
    revision = suggested_claim_revision(bundle, verdict)
    doc_key = verdict.doc_id or bundle.doc_id or "sample"
    items = []
    for idx, label in enumerate(RECHECK_ITEMS, start=1):
        items.append(
            f'<li><label><input type="checkbox" data-recheck-item data-recheck-key="{esc(doc_key)}:{idx}"> '
            f'<span>{esc(label)}</span></label></li>'
        )
    intro_cls = "tiny muted" if compact else "small muted"
    return f"""
<section class="followup" data-followup="{esc(doc_key)}">
  <h2>후속 조치 <span class="tiny muted">증빙 인쇄 · 주장 수정 문구 · 다음 에디션 {esc(NEXT_EDITION)} 재확인</span></h2>
  <div class="followup-grid">
    <div class="followup-step">
      <h3>1. 증빙 인쇄 / 캡처 저장</h3>
      <p class="tiny muted">브라우저 인쇄 대화상자에서 'PDF로 저장'을 고르면 이 검증서를 한 장의 증빙 파일로 남길 수 있습니다.</p>
      <button type="button" onclick="window.print()">증빙 인쇄 / 캡처 저장</button>
    </div>
    <div class="followup-step">
      <h3>2. 주장 수정 문구 복사</h3>
      <p class="small revision-text">{esc(revision)}</p>
      <button type="button" class="secondary" data-copy-text="{esc(revision)}">주장 수정 문구 복사</button>
      <p class="copy-status small" hidden aria-live="polite"></p>
    </div>
    <div class="followup-step">
      <h3>3. 다음 에디션 {esc(NEXT_EDITION)} 재확인 체크리스트</h3>
      <p class="{intro_cls}">예상 확인 시점: <strong>{esc(NEXT_EDITION_CHECK_AT)} 이후</strong> (에디션 전환 {esc(NEXT_EDITION_START)} 00:00 KST · 방법론 v7.3 2026-12-27 적용 예고)</p>
      <ul class="recheck-list">{''.join(items)}</ul>
    </div>
  </div>
</section>"""


# --- v4: 첫 화면 실측 샘플 카드 -------------------------------------------
def _sample_claim_basis(bundle: AuditBundle) -> dict[str, str]:
    """근거 5칸 각각이 비교하는 '주장 쪽 기준'. 실측 문구는 판정 엔진 값을 그대로 쓴다."""
    claim = bundle.input.claim
    reg = bundle.regional
    n = bundle.input.claim_n
    if claim == "regional_1st":
        rank_claim = f"{reg.region_name or '지역'} 지역 1위"
    elif claim == "top_n":
        rank_claim = f"전국 상위 {n}위 안" if n else "상위 N위 안"
    elif claim == "ai_recommends":
        rank_claim = "AI 추천"
    else:
        rank_claim = "전국 1위"
    return {
        "rank": rank_claim,
        "consistency": "여러 질문에서 꾸준히 불림",
        "consensus": "여러 AI가 언급·추천",
        "provenance": "제3자 근거 출처 있음",
        "fit": "우리 조건 질문에서 상위 추천" if bundle.fit.need_selected else "업종 질문에서 폭넓게 불림",
    }


def _panel_source_link(bundle: AuditBundle, panel_key: str) -> str:
    """근거 5칸 각 행 옆에 붙는 GenRank.com 원문 직링크."""
    entity_url = genrank_entity_href(bundle.entity)
    category_url = genrank_category_href(bundle.input.category)
    if panel_key == "rank":
        if bundle.input.claim == "regional_1st" and bundle.regional.region_slug:
            return genrank_link(
                genrank_region_href(bundle.input.category, bundle.regional.region_slug),
                "GenRank.com 지역 순위",
            )
        return genrank_link(entity_url, "GenRank.com 업체")
    if panel_key in {"consistency", "provenance"}:
        return genrank_link(entity_url, "GenRank.com 업체")
    if panel_key == "consensus":
        return genrank_link(category_url, "GenRank.com 업종")
    if panel_key == "fit":
        fit = bundle.fit
        slug = fit.need_slug if fit.need_selected else (fit.top_questions[0].get("slug") if fit.top_questions else None)
        if slug:
            return genrank_link(genrank_question_href(slug), "GenRank.com 질문")
        return genrank_link(category_url, "GenRank.com 업종")
    return genrank_link(category_url, "GenRank.com 업종")


def _sample_audit_href(bundle: AuditBundle) -> str:
    params = {
        "entity": bundle.entity.slug if bundle.entity else bundle.input.entity,
        "category": bundle.input.category,
        "claim": bundle.input.claim,
    }
    if bundle.input.region_id:
        params["region"] = bundle.input.region_id
    if bundle.input.claim_n:
        params["n"] = str(bundle.input.claim_n)
    if bundle.input.need:
        params["need"] = bundle.input.need
    return "/audit?" + urlencode(params)


def render_home_sample(bundle: AuditBundle, verdict: VerdictResult) -> str:
    """`/` 첫 GET 응답 HTML에 JS 없이 바로 그리는 2026-52 / v7.2 실측 샘플 검증서 카드."""
    inp = bundle.input
    entity = bundle.entity
    entity_label = entity.name if entity else inp.entity
    edition = bundle.meta.edition
    week_start = bundle.meta.week_start
    methodology = bundle.meta.methodology_version or LATEST_METHODOLOGY
    category_label = category_display_name(inp.category, bundle.category_name)
    region_name = bundle.regional.region_name
    entity_url = genrank_entity_href(entity)
    category_url = genrank_category_href(inp.category)
    region_url = (
        genrank_region_href(inp.category, bundle.regional.region_slug)
        if bundle.regional.region_slug
        else None
    )

    sample_badge = (
        f'<span class="badge sample-badge">현재 보고 계신 화면은 {esc(edition)} / v{esc(methodology)} '
        '실측 샘플입니다</span>'
    )

    basis = _sample_claim_basis(bundle)
    evidence_rows = []
    for panel in verdict.panels:
        evidence_rows.append(
            "<tr>"
            f'<td data-label="근거 칸"><strong>{esc(panel.label)}</strong></td>'
            f'<td data-label="주장">{esc(basis.get(panel.key, verdict.claim_sentence))}</td>'
            f'<td data-label="실측">{esc(panel.value)} <span class="tiny muted">{esc(panel.text)}</span></td>'
            f'<td data-label="상태"><span class="badge {esc(panel.status)}">{esc(panel.status_label)}</span></td>'
            f'<td data-label="원문">{_panel_source_link(bundle, panel.key)}</td>'
            "</tr>"
        )
    claim_vs_table = table_wrap(
        f"""<table class="data evidence-table claim-vs-table">
      <caption class="small muted" style="text-align:left;">주장 vs 실측 근거표 — {esc(entity_label)} · {esc(category_label)}{(' · ' + esc(region_name)) if region_name else ''} · 접수한 주장: "{esc(verdict.claim_sentence)}"</caption>
      <thead><tr><th>근거 칸</th><th>주장</th><th>실측 (GenRank.com 원값)</th><th>상태</th><th>원문</th></tr></thead>
      <tbody>{''.join(evidence_rows)}</tbody>
    </table>"""
    )

    surfaces = bundle.surfaces
    if surfaces.available and surfaces.items:
        surf_rows = []
        for item in surfaces.items:
            rate_text = fmt_rate(item.mentions, item.trials) if item.trials > 0 else "측정 답변 없음"
            surf_rows.append(
                "<tr>"
                f'<td data-label="AI 서비스">{esc(item.name)}</td>'
                f'<td data-label="언급/측정" class="num">{esc(item.mentions)}/{esc(item.trials)}</td>'
                f'<td data-label="비율" class="num">{esc(rate_text)}</td>'
                f'<td data-label="원문">{genrank_link(category_url, "GenRank.com 업종")}</td>'
                "</tr>"
            )
        excluded_note = ""
        if surfaces.excluded:
            excluded_note = (
                ' <span class="tiny muted">집계 제외(은퇴 표면): '
                + ", ".join(f"{esc(e.name)} {esc(e.mentions)}/{esc(e.trials)}" for e in surfaces.excluded)
                + "</span>"
            )
        window_text = f"{surfaces.from_week} ~ {surfaces.to_week}" if surfaces.to_week else "4주 창"
        surfaces_html = f"""
    <h3>AI 6곳 합의 구조 <span class="tiny muted">점수 표면 6곳 중 합의 {esc(surfaces.consensus_count)}/6곳 · 합계 {esc(surfaces.total_mentions)}/{esc(surfaces.total_trials)} · 4주 창 {esc(window_text)}</span></h3>
    {table_wrap(f'''<table class="data sample-surfaces">
      <thead><tr><th>AI 서비스</th><th class="num">언급/측정</th><th class="num">비율(여섯눈 계산)</th><th>원문</th></tr></thead>
      <tbody>{''.join(surf_rows)}</tbody>
    </table>''')}
    <p class="tiny muted">GenRank.com은 횟수만 공개합니다 — 비율은 여섯눈 자체 계산입니다.{excluded_note}</p>"""
    else:
        surfaces_html = '<p class="small muted">AI 서비스별 언급 수치를 불러오지 못했습니다.</p>'

    links_line = " · ".join(
        line
        for line in [
            genrank_link(entity_url, f"GenRank.com에서 {entity_label} 보기"),
            genrank_link(category_url, "GenRank.com 업종 순위"),
            genrank_link(region_url, f"GenRank.com {region_name or '지역'} 지수") if region_url else "",
        ]
        if line
    )
    audit_href = _sample_audit_href(bundle)
    return f"""
<section class="card sample-card" id="sample-report" aria-labelledby="sample-title">
  <div class="sample-top">
    <h2 id="sample-title">{esc(edition)} / v{esc(methodology)} 실측 샘플 검증서 <span class="badge {esc(verdict.verdict)}">{esc(verdict.verdict_label)}</span></h2>
    {sample_badge}
  </div>
  <p class="small" style="margin:4px 0 8px;"><strong>{esc(entity_label)}</strong> · {esc(category_label)}{(' · ' + esc(region_name)) if region_name else ''} · 발급번호 <span class="doc-id">{esc(verdict.doc_id)}</span> · 측정 주 {esc(edition)} ({esc(week_start)}) · 방법론 v{esc(methodology)}</p>
  <div class="claim-box sample-claim">
    <div class="claim-title small">접수한 주장</div>
    <p class="claim-line"><strong>{esc(verdict.claim_sentence)}</strong> — {esc(verdict.headline)}</p>
    <p class="verdict-reason small">{esc(verdict.reason)}</p>
  </div>
  {claim_vs_table}
  {surfaces_html}
  <p class="tiny muted">원문: {links_line} · 조회 {esc(fmt_kst(bundle.meta.fetched_at))}</p>
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(audit_href)}">이 샘플 검증서 전체 열기</a>
  </div>
  {followup_block(bundle, verdict, compact=True)}
  <p class="small muted">판정·비율·근거 5칸은 여섯눈이 계산한 것이며 GenRank.com 공식 견해가 아닙니다. 출처: GenRank.com</p>
</section>"""


# --- 접수 화면 ----------------------------------------------------------
def render_home(
    *,
    mode: str,
    categories: list[dict[str, Any]],
    regions: list[dict[str, Any]],
    questions: list[Any],
    selected_category: str,
    keyword: str = "",
    notice: str | None = None,
    notice_kind: str = "info",
    sample: tuple[AuditBundle, VerdictResult] | None = None,
) -> str:
    category_chips = []
    for cat in categories:
        checked = " checked" if cat["key"] == selected_category else ""
        new_badge = ' <span class="tiny muted">신규</span>' if cat.get("is_new") else ""
        category_chips.append(
            f'<label class="chip"><input type="radio" name="category" value="{esc(cat["key"])}"{checked}>'
            f'{esc(cat["name_ko"])}{new_badge}</label>'
        )

    region_options = ['<option value="">선택 안 함 (전국 기준)</option>']
    for region in regions:
        leaves = ",".join(leaf["key"] for leaf in region.get("leaves", []))
        region_options.append(
            f'<option value="{esc(region["id"])}" data-leaves="{esc(leaves)}">{esc(region["name_ko"] or region["slug"])}</option>'
        )

    question_options = ['<option value="">선택 안 함</option>']
    for q in questions:
        intent = INTENT_LABELS.get(q.intent or "", q.intent or "")
        question_options.append(
            f'<option value="{esc(q.slug)}">{esc(q.text)}' + (f" ({esc(intent)})" if intent else "") + "</option>"
        )

    claim_chips = [
        ("national_1st", "전국 1위라고 합니다", True),
        ("regional_1st", "지역 1위라고 합니다", False),
        ("top_n", "상위 N위 안이라고 합니다", False),
        ("ai_recommends", "AI가 추천한다고 합니다", False),
    ]
    claim_html = "".join(
        f'<label class="chip"><input type="radio" name="claim" value="{k}"{" checked" if checked else ""}>{label}</label>'
        for k, label, checked in claim_chips
    )

    notice_html = ""
    if notice:
        cls = "error-box" if notice_kind == "error" else "card"
        notice_html = f'<div class="{cls}" role="alert">{esc(notice)}</div>'

    ex1 = "/audit?" + urlencode(
        {
            "entity": "한라전기",
            "category": "services-home-electrical",
            "region": POHANG_REGION_ID,
            "claim": "regional_1st",
        }
    )
    ex2 = "/audit?" + urlencode(
        {"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"}
    )
    ex3 = "/audit?" + urlencode(
        {"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"}
    )

    if sample is not None:
        sample_html = render_home_sample(sample[0], sample[1])
    else:
        sample_html = f"""
<section class="card sample-card" id="sample-report" aria-labelledby="sample-title">
  <div class="sample-top">
    <h2 id="sample-title">{esc(LATEST_EDITION)} / v{esc(LATEST_METHODOLOGY)} 실측 샘플 검증서</h2>
    <span class="badge sample-badge">현재 보고 계신 화면은 {esc(LATEST_EDITION)} / v{esc(LATEST_METHODOLOGY)} 실측 샘플입니다</span>
  </div>
  <p class="small muted">샘플을 지금 불러오지 못했습니다. 아래 예시 1 버튼으로 같은 검증서를 바로 열 수 있습니다.</p>
  <p class="actions-row no-print"><a class="button secondary" href="{esc(ex1)}">예시 1 · 포항 한라전기 · 지역 1위 열기</a></p>
</section>"""

    body = f"""
<section class="card hero hero-compact">
  <div>{mode_badge(mode)} <span class="badge">측정 주 {esc(LATEST_EDITION)} · 방법론 v{esc(LATEST_METHODOLOGY)}</span> <span class="tiny muted">출처: GenRank.com · 로그인 없음</span></div>
  <h1>협력업체가 보낸 "AI 추천 1위", 사실일까요?</h1>
  <p>업체 이름과 업종을 넣으면, 여섯 개 AI 서비스가 실제로 각각 무엇을 말했는지 대조해 한 장의 검증서로 만들어 드립니다.</p>
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(ex1)}">예시 1 · 포항 한라전기 · 지역 1위</a>
    <a class="button secondary" href="{esc(ex2)}">예시 2 · 우일이엔씨 · 전국 1위</a>
    <a class="button secondary" href="{esc(ex3)}">예시 3 · 업체 이름이 없을 때</a>
  </div>
</section>
{notice_html}
<div class="top-grid">
<form class="card intake" method="get" action="/audit" autocomplete="off">
  <div class="field">
    <label class="field-title" for="entity">업체 이름</label>
    <input type="text" id="entity" name="entity" minlength="2" maxlength="100" required placeholder="예: 한라전기" aria-describedby="entity-help">
    <div id="entity-help" class="tiny muted">2자 이상. 비슷한 이름이 여러 곳이면 다음 화면에서 고를 수 있습니다.</div>
  </div>

  <fieldset class="field" style="border:0;padding:0;margin:0 0 14px;">
    <legend class="field-title" style="font-weight:700;margin-bottom:6px;">업종</legend>
    <div class="chips">{''.join(category_chips)}</div>
  </fieldset>

  <div class="field">
    <label class="field-title" for="region-select">지역 (선택)</label>
    <select id="region-select" name="region">
      {''.join(region_options)}
    </select>
    <div class="tiny muted">그 업종에 지역 지수가 있는 지역만 고를 수 있습니다. 지역 결과는 전국 순위에 더하지 않습니다.</div>
  </div>

  <div class="field">
    <label class="field-title" for="need-select">우리 조건 질문 (선택)</label>
    <select id="need-select" name="need">
      {''.join(question_options)}
    </select>
    <div class="tiny muted">선택한 업종의 질문 목록입니다. 키워드로 찾으려면 <a href="/?category={esc(selected_category)}">접수 화면</a>에서 업종을 다시 고르세요.</div>
  </div>

  <fieldset class="field" style="border:0;padding:0;margin:0 0 14px;">
    <legend class="field-title" style="font-weight:700;margin-bottom:6px;">업체가 주장한 것</legend>
    <div class="chips">{claim_html}</div>
    <div id="topn-field" class="field" style="margin-top:10px;" hidden>
      <label class="field-title" for="n">상위 몇 위 안인가요?</label>
      <input type="number" id="n" name="n" min="1" max="1000" value="10" inputmode="numeric">
    </div>
  </fieldset>

  <div class="field">
    <label class="field-title" for="note">업체가 보낸 문구 (선택, 60자 이내)</label>
    <input type="text" id="note" name="note" maxlength="60" placeholder="예: AI 추천 1위 업체입니다">
    <div class="tiny muted">검증서의 주장 상자에 인용만 하고 판정에는 쓰지 않습니다.</div>
  </div>

  <button type="submit">대조해서 검증서 만들기</button>
  <p class="small muted" style="margin-top:10px;">지수는 매주 일요일 00:00(KST)에 바뀝니다 · 계정·쿠키·분석 도구 없음</p>
</form>
{sample_html}
</div>
<details class="card diff-card">
  <summary>이미 많이 나온 리포트·대시보드·합의 비교 화면과 무엇이 다른가 — 결정적 규칙 기반 판정서 · 빈칸 근거 · 업체 확인 체크리스트 · 발급번호</summary>
  <div class="diff-box">
    <p class="diff-title">이미 많이 나온 리포트·대시보드·합의 비교 화면이 아닙니다.</p>
    <ul class="diff-list">
      <li><strong>결정적 규칙 기반 판정서</strong> — LLM 추측 없이 숫자에서만 확인됨·조건부·뒷받침되지 않음·확인 불가를 계산합니다.</li>
      <li><strong>빈칸 근거</strong> — 근거 5칸에서 없는 근거를 숨기지 않고 빈칸으로 드러냅니다.</li>
      <li><strong>업체 확인 체크리스트</strong> — 계약 품의 전에 업체에 물어볼 질문을 검증서에 담습니다.</li>
      <li><strong>발급번호</strong> — 측정 주·방법론·발급번호를 남겨 같은 입력이면 같은 문서로 다시 열립니다.</li>
    </ul>
  </div>
</details>
<p class="small muted">출처: GenRank.com · 측정 주 {esc(LATEST_EDITION)} 기준 · 로그인 없음 · 계정·쿠키·분석 도구 없음</p>
"""
    return layout("AI 추천 주장 검증서", body, mode=mode, active="home")


# --- 후보 선택 ----------------------------------------------------------
def render_candidates(bundle: AuditBundle, *, mode: str) -> str:
    inp = bundle.input
    cards = []
    for idx, c in enumerate(bundle.candidates):
        params = {
            "entity": c.get("slug") or c.get("id"),
            "category": inp.category,
            "claim": inp.claim,
        }
        if inp.region_id:
            params["region"] = inp.region_id
        if inp.claim_n:
            params["n"] = str(inp.claim_n)
        if inp.need:
            params["need"] = inp.need
        if inp.week:
            params["week"] = inp.week
        href = "/audit?" + urlencode(params)
        cats = ", ".join(c.get("categories") or [])
        site = f' · {esc(c.get("website"))}' if c.get("website") else ""
        cards.append(
            f'<li><div class="name">{esc(c.get("name"))}</div>'
            f'<div class="small muted">유형 {esc(c.get("type") or "—")} · {esc(cats or "업종 정보 없음")}{site}</div>'
            f'<div class="small muted">검색 일치: {esc(c.get("match_kind") or "—")} · id {esc(c.get("id"))}</div>'
            f'<div class="actions-row"><a class="button" href="{esc(href)}">이 업체로 대조하기</a></div></li>'
        )
    body = f"""
<section class="card">
  <h1>어느 업체인가요?</h1>
  <p class="muted">"<strong>{esc(inp.entity)}</strong>" 이름으로 <strong>{esc(category_display_name(inp.category, bundle.category_name))}</strong> 업종에서 {len(bundle.candidates)}곳이 검색되었습니다. 맞는 곳을 골라 주세요.</p>
  <ul class="candidate-list">{''.join(cards)}</ul>
  <p class="small muted"><a href="/">처음으로 돌아가기</a></p>
</section>"""
    return layout("업체 선택", body, mode=mode, active="home", path="/audit")


# --- 검증서 -------------------------------------------------------------
def region_link(bundle: AuditBundle) -> str:
    key = bundle.input.category
    if bundle.regional.region_slug:
        return f"{GENRANK_KO_URL}/c/{key}/r/{bundle.regional.region_slug}"
    return f"{GENRANK_KO_URL}/c/{key}"


def render_report(bundle: AuditBundle, verdict: VerdictResult, *, mode: str) -> str:
    inp = bundle.input
    entity = bundle.entity
    region_name = bundle.regional.region_name
    edition = bundle.meta.edition
    week_start = bundle.meta.week_start
    methodology = bundle.meta.methodology_version or LATEST_METHODOLOGY

    entity_label = entity.name if entity else inp.entity
    claim_text = verdict.claim_sentence if hasattr(verdict, "claim_sentence") else bundle.claim_sentence

    # --- 헤더/배지 -------------------------------------------------------
    top_badges = []
    if bundle.meta.fixture_mode:
        top_badges.append('<span class="badge fixture">예시 데이터(fixture) — 실제 API 응답이 아닙니다</span>')
    top_badges.append(f'<span class="badge">측정 주 {esc(edition)} ({esc(week_start)} 에디션)</span>')
    top_badges.append(f'<span class="badge">방법론 v{esc(methodology)}</span>')
    if bundle.meta.previous_week:
        top_badges.append(f'<span class="badge">이전 주 {esc(fmt_edition(bundle.meta.previous_week))}</span>')
    if bundle.meta.run_in_progress_week:
        top_badges.append(f'<span class="badge caution">이번 주 {esc(fmt_edition(bundle.meta.run_in_progress_week))} 측정 중</span>')
    if bundle.meta.stale_at:
        top_badges.append(f'<span class="badge caution">지연 대체 응답 {esc(bundle.meta.stale_at)}</span>')

    entity_source_html = ""
    entity_url = genrank_entity_href(entity)
    region_url = (
        genrank_region_href(inp.category, bundle.regional.region_slug) if bundle.regional.region_slug else None
    )
    if entity is not None and entity_url:
        entity_source_html = (
            f' · <a href="{esc(entity_url)}" target="_blank" rel="noopener">'
            f'GenRank.com에서 {esc(entity_label)} 보기</a>'
        )
    header = f"""
<header class="report-header">
  <div>
    <h1>여섯눈 · AI 추천 주장 검증서</h1>
    <div class="doc-id">발급번호 {esc(verdict.doc_id)}</div>
  </div>
  <div class="small" style="text-align:right;">
    {' '.join(top_badges)}<br>
    <span class="muted">원문: <a href="{esc(region_link(bundle))}" target="_blank" rel="noopener">GenRank.com {esc(inp.category)}</a>{entity_source_html} · 조회 {esc(fmt_kst(bundle.meta.fetched_at))}</span>
  </div>
</header>
"""

    # --- 주장 상자 -------------------------------------------------------
    category_label = category_display_name(inp.category, bundle.category_name)
    category_key_html = f' <span class="tiny muted">({esc(inp.category)})</span>' if category_label != inp.category else ""
    note_html = ""
    if inp.note:
        note_html = f'<div class="claim-quote">업체가 보낸 문구(사용자 입력): "{esc(inp.note)}"</div>'
    category_url = genrank_category_href(inp.category)
    claim_box = f"""
<section class="card">
  <div class="claim-box">
    <div class="claim-title small">접수한 주장</div>
    <dl>
      <dt>업체</dt><dd>{esc(entity_label)}</dd>
      <dt>업종</dt><dd>{esc(category_label)}{category_key_html}</dd>
      <dt>지역</dt><dd>{esc(region_name) if region_name else '— (전국 기준)'}</dd>
      <dt>주장</dt><dd>{esc(claim_text)}</dd>
    </dl>
    {note_html}
    <p class="tiny muted" style="margin:8px 0 0;">원문 직링크: {genrank_link(entity_url, 'GenRank.com 업체 페이지')} · {genrank_link(region_url, 'GenRank.com 지역 지수') if region_url else genrank_link(category_url, 'GenRank.com 업종 순위')}</p>
  </div>
</section>"""

    # --- 판정 도장 -------------------------------------------------------
    stamp = f"""
<section class="card" aria-live="polite">
  <div class="stamp {esc(verdict.verdict)}">
    <div class="small" style="font-weight:700;">여섯눈 판정</div>
    <div class="verdict-label">{esc(verdict.verdict_label)}</div>
    <div class="verdict-headline">{esc(verdict.headline)}</div>
    <p class="verdict-reason">{esc(verdict.reason)}</p>
  </div>
  <p class="small muted">리포트가 아니라 결정적 규칙 기반 판정서입니다 — 빈칸 근거는 숨기지 않고 표시하며, 업체 확인 체크리스트와 발급번호를 남깁니다. 판정은 결정적 규칙으로 계산한 여섯눈의 자체 판정이며 GenRank.com 공식 견해가 아닙니다.</p>
</section>"""

    # --- 근거 5칸: 숫자 상자 격자 대신 표 -------------------------------------------------
    panel_items = []
    for panel in verdict.panels:
        panel_items.append(
            "<tr>"
            f'<td data-label="근거 칸"><strong>{esc(panel.label)}</strong></td>'
            f'<td data-label="상태"><span class="badge {esc(panel.status)}">{esc(panel.status_label)}</span></td>'
            f'<td data-label="값">{esc(panel.value)}</td>'
            f'<td data-label="설명">{esc(panel.text)}</td>'
            f'<td data-label="원문">{_panel_source_link(bundle, panel.key)}</td>'
            "</tr>"
        )
    evidence = f"""
<section class="card">
  <h2>근거 5칸 <span class="tiny muted">상태는 숫자에서만 계산</span></h2>
  {table_wrap(f'<table class="data evidence-table">\n    <thead><tr><th>근거 칸</th><th>상태</th><th>값</th><th>설명</th><th>원문</th></tr></thead>\n    <tbody>{''.join(panel_items)}</tbody>\n  </table>')}
</section>"""

    # --- 1. 순위 ---------------------------------------------------------
    national = bundle.national
    regional = bundle.regional
    nat_rank = fmt_rank(national.rank, national.total)
    nat_score = fmt_score(national.score)
    nat_delta = fmt_delta(national.previous_rank, national.rank) if national.in_top100 else "—"
    if national.rank is None and national.in_top100 is False:
        nat_detail = f"상위 100위 목록에 없음 · 이 업종 {national.total}곳" if national.total is not None else "순위 데이터 없음"
    else:
        nat_detail = f"점수 {esc(nat_score)} · 이전 주 대비 {esc(nat_delta)}" + (" · 업체 개요에서 보완" if national.from_overview else "")

    if regional.requested:
        if regional.measured:
            reg_rank = fmt_rank(regional.rank, regional.total)
            reg_detail = f"점수 {fmt_score(regional.score)} · 측정 주 {fmt_edition(regional.week_start)}"
            if regional.consensus_entities is not None:
                reg_detail += f" · AI 2곳 이상 합의 업체 {regional.consensus_entities}곳"
        else:
            reg_rank = "미측정"
            reg_detail = "이 업종·지역은 아직 측정되지 않았습니다."
    else:
        reg_rank = "—"
        reg_detail = "지역을 선택하지 않아 지역 순위는 확인하지 않았습니다."

    trend_rows_html = []
    for idx, point in enumerate(bundle.trend.points):
        if bundle.trend.broken_at and point.get("week_start") == bundle.trend.broken_at:
            trend_rows_html.append(
                '<tr class="break-row"><td colspan="3">방법론 대버전이 바뀌어 이전 주와 바로 비교하지 않습니다.</td></tr>'
            )
        trend_rows_html.append(
            "<tr>"
            f'<td data-label="측정 주">{esc(fmt_edition(point.get("week_start")))} ({esc(point.get("week_start"))})</td>'
            f'<td data-label="순위" class="num">{esc(fmt_rank(point.get("rank"), None) if point.get("rank") is not None else "순위 없음")}</td>'
            f'<td data-label="점수" class="num">{esc(fmt_score(point.get("score")))}</td>'
            "</tr>"
        )
    if trend_rows_html:
        trend_html = f"""
    {table_wrap(f'''<table class="data">
      <caption class="small muted" style="text-align:left;">주별 추이 (최근 {len(bundle.trend.points)}주 · {('이력 출처: /history' if bundle.trend.source == 'history' else '업체 개요 trend')}) · 원문: {genrank_link(entity_url, 'GenRank.com 업체 페이지')}</caption>
      <thead><tr><th>측정 주</th><th class="num">순위</th><th class="num">점수</th></tr></thead>
      <tbody>{''.join(trend_rows_html)}</tbody>
    </table>''')}"""
    else:
        trend_html = '<p class="small muted">측정 이력이 아직 없습니다(1주 이하).</p>'

    rank_block = f"""
<section class="card">
  <h2>1. 순위 <span class="tiny muted">원값 그대로 · 같은 카테고리·같은 주 안에서만 비교</span></h2>
  <div class="rank-rows">
    <div class="rank-box">
      <h3>전국</h3>
      <div class="big">{esc(nat_rank)}</div>
      <div class="sub">{esc(nat_detail)}</div>
      <div class="tiny">{genrank_link(category_url, 'GenRank.com 업종 순위')}</div>
    </div>
    <div class="rank-box">
      <h3>지역{(' · ' + esc(region_name)) if region_name else ''}</h3>
      <div class="big">{esc(reg_rank)}</div>
      <div class="sub">{esc(reg_detail)}</div>
      <div class="tiny">{genrank_link(region_url, 'GenRank.com 지역 지수') if region_url else genrank_link(category_url, 'GenRank.com 업종 순위')}</div>
    </div>
  </div>
  <p class="tiny muted" style="margin-top:8px;">지역 결과는 전국 랭킹에 더하지 않습니다. 전국과 지역은 별개 지수입니다.</p>
  {trend_html}
</section>"""

    # --- 2. AI 서비스별 차이 --------------------------------------------
    surfaces = bundle.surfaces
    surface_names = {str(s.get("model_id")): str(s.get("name")) for s in bundle.all_surfaces}
    if surfaces.available and surfaces.items:
        surface_rows = []
        for item in surfaces.items:
            rate_text = fmt_rate(item.mentions, item.trials) if item.trials > 0 else "측정 답변 없음"
            rate_note = " (자체 계산)" if item.trials > 0 else ""
            surface_rows.append(
                "<tr>"
                f'<td data-label="AI 서비스">{esc(item.name)}</td>'
                f'<td data-label="언급/측정" class="num">{item.mentions}/{item.trials}</td>'
                f'<td data-label="비율" class="num">{esc(rate_text)}{esc(rate_note)}</td>'
                f'<td data-label="원문">{genrank_link(category_url, "GenRank.com 업종")}</td>'
                "</tr>"
            )
        excluded_note = ""
        if surfaces.excluded:
            excluded_note = (
                '<p class="small muted">집계 제외(관측 전용 또는 은퇴 표면): '
                + ", ".join(f"{esc(e.name)} {e.mentions}/{e.trials}" for e in surfaces.excluded)
                + "</p>"
            )
        weight_scale_note = ""
        if surfaces.weight_scale:
            weight_map = {s.get("model_id"): s.get("weight") for s in bundle.all_surfaces}
            parts = []
            for item in surfaces.items:
                if item.weight is not None:
                    parts.append(f"{esc(item.name)} {esc(fmt_weight(item.weight, surfaces.weight_scale))}")
            scale_label = "0~100 정수 스케일(/matrix)" if surfaces.weight_scale == "matrix100" else "0~1 스케일(/models·overview)"
            if parts:
                weight_scale_note = (
                    f'<p class="small muted">표면 가중치({scale_label}): ' + " · ".join(parts) + "</p>"
                )
            if weight_map and surfaces.weight_scale != "models1":
                ref_parts = [f"{esc(surface_names.get(str(k), str(k)))} {esc(fmt_weight(v, 'models1'))}" for k, v in weight_map.items() if v is not None]
                if ref_parts:
                    weight_scale_note += f'<p class="tiny muted">참고 /models 가중치: ' + " · ".join(ref_parts) + "</p>"

        window_note = ""
        if surfaces.to_week:
            weeks_label = f"{surfaces.weeks}주" if surfaces.weeks else "기간 미표시"
            window_note = f"<p class=\"small muted\">4주 창: {esc(surfaces.from_week or '—')} ~ {esc(surfaces.to_week)} ({esc(weeks_label)}) · 합의 {surfaces.consensus_count}/6곳 · 합계 {surfaces.total_mentions}/{surfaces.total_trials}</p>"
        surfaces_block = f"""
<section class="card">
  <h2>2. AI 서비스별 차이 <span class="tiny muted">6개 점수 표면</span></h2>
  {window_note}
  {table_wrap(f'<table class="data">\n    <thead><tr><th>AI 서비스</th><th class="num">언급/측정</th><th class="num">비율</th><th>원문</th></tr></thead>\n    <tbody>{"".join(surface_rows)}</tbody>\n  </table>')}
  {excluded_note}
  {weight_scale_note}
  <p class="tiny muted">GenRank.com은 횟수(counts)만 공개합니다 — 비율은 여섯눈 자체 계산입니다. AI 서비스 이름과 가중치는 응답의 표면 값을 그대로 표시합니다.</p>
</section>"""
    else:
        surfaces_block = """
<section class="card">
  <h2>2. AI 서비스별 차이</h2>
  <p class="small muted">AI 서비스별 언급 수치를 불러오지 못했습니다. 나머지 근거로 판정했습니다.</p>
</section>"""

    # --- 3. 우리 조건 질문 ----------------------------------------------
    fit = bundle.fit
    if fit.need_selected:
        if not fit.question_in_category or fit.need_slug is None:
            fit_body = '<p class="small muted">선택한 조건 질문이 이 업종 질문 목록에 없어 선택을 해제하고 확인했습니다.</p>'
        else:
            statuses = fit.response_statuses
            top3 = ", ".join(f"{esc(t.get('name'))} ({t.get('rank')}위)" for t in fit.top3) or "—"
            mentioned_label = "답변에서 불림" if fit.mentioned else ("답변에 없음" if fit.mentioned is False else "확인 못 함")
            rank_label = f"{fit.rank}위" if fit.rank is not None else "없음"
            cells_line = ""
            if fit.cells_summary:
                cs = fit.cells_summary
                retired = cs.get("retired_cells") or []
                retired_trials = sum(int(c.get("trials") or 0) for c in retired)
                retired_mentions = sum(int(c.get("mentions") or 0) for c in retired)
                cells_line = (
                    f'<p class="small muted">4주 셀(cells_4w) 종합순위 기준: 점수 표면 6곳 합계 '
                    f'{esc(cs.get("active_mentions"))}/{esc(cs.get("active_trials"))} · 합의 {esc(cs.get("consensus_count"))}/6곳.'
                    + (
                        f' 은퇴 표면 {len(retired)}곳({retired_mentions}/{retired_trials})은 합의 수에서 제외했습니다.'
                        if retired
                        else ""
                    )
                    + "</p>"
                )
                weights_line = ""
                if cs.get("weights_differ_from_national"):
                    weights = [
                        f"{esc(m['name'])} {esc(m.get('weight'))}"
                        for m in fit.question_models
                        if m.get("weight") is not None
                    ]
                    weights_line = (
                        '<p class="small muted">지역 질문의 표면 가중치가 전국 설정과 다릅니다: '
                        + " · ".join(weights)
                        + "</p>"
                    )
                else:
                    weights_line = ""
                collection_api = all(m.get("collection") == "api" for m in fit.question_models) and bool(fit.question_models)
                collection_note = (
                    '<p class="tiny muted">질문 결과의 models[].collection은 검색 표면도 "api"로 반환됩니다(원값 그대로 표시).</p>'
                    if collection_api
                    else ""
                )
            else:
                weights_line = ""
                collection_note = ""
            followed_note = (
                f'<p class="small muted">은퇴한 질문({esc(fit.followed_from)})을 후속 질문으로 바꿔 확인했습니다.</p>'
                if fit.followed_from
                else ""
            )
            fit_body = f"""
    {followed_note}
    <p class="small"><strong>질문:</strong> <a href="/q/{esc(fit.need_slug)}">{esc(fit.need_text or fit.need_slug)}</a> <span class="tiny muted">({esc(fit.need_slug)})</span> · <a href="{esc(genrank_question_href(fit.need_slug))}" target="_blank" rel="noopener">GenRank.com 질문 결과 보기</a></p>
    <p class="small"><strong>이 업체:</strong> {esc(mentioned_label)} · 답변 내 언급 순서 {esc(rank_label)}</p>
    <p class="small"><strong>답변 내 언급 순서 상위 3곳:</strong> {esc(top3)}</p>
    <p class="small muted">응답 상태: 응답한 AI {esc(statuses.get('ok', 0))}곳 · 빈 응답 {esc(statuses.get('empty', 0))}곳 · 실패 {esc(statuses.get('failed', 0))}곳</p>
    {cells_line}
    <p class="tiny muted">"답변 내 언급 순서"는 개별 AI 답변의 업체 언급 목록에서 이 업체가 몇 번째로 나왔는지(응답별 순위 최소값)입니다. 공개 질문 페이지의 종합순위(4주 셀 합계 기준)와는 다르므로, 종합순위 기준 수치는 아래 4주 셀 합계로 확인합니다.</p>
    {weights_line}
    {collection_note}
    <p class="tiny muted">카테고리 순위에 어느 질문이 합산되는지에 대한 단정은 하지 않습니다(방법론 v7.3(2026-12-27 적용 예고) 기준 질문별 결과만 봅니다).</p>"""
    else:
        if fit.top_questions:
            tq_rows = []
            for q in fit.top_questions:
                q_slug = q.get("slug")
                if q_slug:
                    q_cell = (
                        f'<a href="{esc(genrank_question_href(q_slug))}" target="_blank" rel="noopener">{esc(q.get("text"))}</a>'
                        f'<div class="tiny muted"><a href="/q/{esc(q_slug)}">{esc(q_slug)}</a> · GenRank.com 질문</div>'
                    )
                else:
                    q_cell = esc(q.get("text"))
                tq_rows.append(
                    "<tr>"
                    f'<td data-label="질문">{q_cell}</td>'
                    f'<td data-label="4주 포함률" class="num">{esc(f"{q["inclusion_rate_4w"] * 100:.1f}%" if q.get("inclusion_rate_4w") is not None else "—")}</td>'
                    f'<td data-label="평균 순위" class="num">{esc(round(q["mean_rank"], 1) if q.get("mean_rank") is not None else "—")}</td>'
                    "</tr>"
                )
            tq_html = f"""
    {table_wrap(f'''<table class="data">
      <caption class="small muted" style="text-align:left;">이 업체가 주로 불린 질문 (4주 포함률 상위, 업체 개요 questions[])</caption>
      <thead><tr><th>질문</th><th class="num">4주 포함률</th><th class="num">평균 순위</th></tr></thead>
      <tbody>{''.join(tq_rows)}</tbody>
    </table>''')}"""
        else:
            tq_html = '<p class="small muted">업체 개요의 질문 목록이 비어 있습니다.</p>'
        scored_question_count = fit.category_questions if fit.category_questions is not None else 0
        fit_body = tq_html + (
            f'<p class="small muted">이 업체가 점수를 받은 질문 수: {esc(scored_question_count)}개'
            + (f' · 이 업종 전체 질문 {esc(bundle.category_questions_total)}개(하위 카테고리 포함)' if bundle.category_questions_total else "")
            + "</p>"
            + '<p class="tiny muted">카테고리 순위에 어느 질문이 합산되는지에 대한 단정은 하지 않습니다(방법론 v7.3(2026-12-27 적용 예고) 기준 질문별 결과만 봅니다).</p>'
        )

    fit_block = f"""
<section class="card">
  <h2>3. 우리 조건 질문</h2>
  {fit_body}
</section>"""

    # --- 4. 근거 출처 ----------------------------------------------------
    sources = bundle.sources
    if sources.available and sources.items:
        src_rows = []
        for item in sources.items:
            badges = []
            if item.self_domain:
                badges.append('<span class="badge self">자사 도메인</span>')
            if item.is_blog:
                badges.append('<span class="badge">블로그</span>')
            src_rows.append(
                "<tr>"
                f'<td data-label="도메인">{esc(item.domain)} {" ".join(badges)}</td>'
                f'<td data-label="유형">{esc(item.type_label)} <span class="tiny muted">({esc(item.type)})</span></td>'
                f'<td data-label="답변 수" class="num">{esc(item.answers)}</td>'
                f'<td data-label="질문 수" class="num">{esc(item.questions if item.questions is not None else "—")}</td>'
                f'<td data-label="표면 수" class="num">{esc(item.surfaces if item.surfaces is not None else "—")}</td>'
                f'<td data-label="원문">{genrank_link(entity_url, "GenRank.com 업체")}</td>'
                "</tr>"
            )
        fallback_note = (
            '<p class="small muted">업체를 언급한 답변의 인용 출처가 비어 있어, 업종 전체 인기 인용 도메인으로 보완했습니다(업체 한정 아님).</p>'
            if sources.fallback_category_level
            else ""
        )
        sources_block = f"""
<section class="card">
  <h2>4. 근거 출처 <span class="tiny muted">제3자 도메인 {esc(sources.third_party_count)}곳 · 자사 {esc(sources.self_domain_count)}곳</span></h2>
  {fallback_note}
  {table_wrap(f'<table class="data">\n    <thead><tr><th>도메인</th><th>유형</th><th class="num">답변 수</th><th class="num">질문 수</th><th class="num">표면 수</th><th>원문</th></tr></thead>\n    <tbody>{"".join(src_rows)}</tbody>\n  </table>')}
  <p class="tiny muted">유형은 API가 준 값을 그대로 표시합니다(예: blog.naver.com은 portal). 자사 도메인은 entity.website·entity.site.host 기준으로 판별했습니다.</p>
</section>"""
    else:
        sources_block = """
<section class="card">
  <h2>4. 근거 출처</h2>
  <p class="small muted">업체를 언급한 답변에서 확인된 인용 출처가 없습니다.</p>
</section>"""

    # --- 5. 함께 언급된 업체 --------------------------------------------
    co_html = ""
    if bundle.co_mentions:
        co_parts = []
        for c in bundle.co_mentions:
            co_slug = c.get("slug") or c.get("id")
            name_html = esc(c.get("name"))
            if co_slug:
                name_html = f'<a href="{esc(genrank_entity_token_href(co_slug))}" target="_blank" rel="noopener">{esc(c.get("name"))}</a>'
                if c.get("slug"):
                    name_html += f' · <a href="/b/{esc(inp.category)}/{esc(quote(str(c.get("slug")), safe=""))}">업체 페이지</a>'
            co_parts.append(
                f'<li><span>{name_html}</span><span class="muted">{esc(c.get("answers"))}개 답변에서 함께 언급</span></li>'
            )
        co_items = "".join(co_parts)
        co_html = f"""
<section class="card">
  <h2>5. 함께 언급된 업체 <span class="tiny muted">다른 견적 후보</span></h2>
  <ul class="surface-list">{co_items}</ul>
</section>"""

    # --- 6. 한계·확인하지 못한 것 ---------------------------------------
    limit_items = []
    for lim in bundle.limits:
        limit_items.append(f'<li><strong>{esc(lim["kind"])}</strong> — {esc(lim["message"])}</li>')
    if entity is not None and entity.site is None and not entity.website:
        limit_items.append('<li><strong>사이트 정보 없음</strong> — entity.site가 null이고 website도 없어 자사 도메인 판별 없이 모든 인용 도메인을 제3자로 셌습니다.</li>')
    elif entity is not None and entity.site is None:
        limit_items.append('<li><strong>사이트 정보 없음</strong> — v2.12.0 entity.site가 null이어서 자사 도메인 판별은 entity.website만으로 했습니다.</li>')
    if bundle.depth.score_summary:
        ss = bundle.depth.score_summary
        if ss.get("mentions_4w") is not None and ss.get("trials_4w") is not None:
            surface_total = (bundle.surfaces.total_mentions, bundle.surfaces.total_trials) if bundle.surfaces.available else None
            if surface_total and (ss.get("mentions_4w"), ss.get("trials_4w")) != surface_total:
                limit_items.append(
                    f'<li><strong>score_summary</strong> — 업체 개요의 score_summary({ss.get("mentions_4w")}/{ss.get("trials_4w")})는 은퇴 표면을 포함할 수 있어, AI 합의는 점수 표면 6곳 합계({surface_total[0]}/{surface_total[1]})로 셌습니다.</li>'
                )
    limits_html = "".join(limit_items) if limit_items else '<li class="muted">별도로 확인하지 못한 항목이 없습니다.</li>'

    limits_block = f"""
<section class="card">
  <h2>6. 확인하지 못한 것 · 한계</h2>
  <ul class="limits">{limits_html}</ul>
  <ul class="notes">
    <li>지역 지수는 전국 순위에 더하지 않는 별개 지수입니다.</li>
    <li>GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도를 나타내며 제품·서비스 품질이나 판매 순위가 아닙니다.</li>
    <li>점수(score)는 같은 카테고리·같은 주 안에서만 비교할 수 있습니다.</li>
    <li>이 검증서의 판정과 "자체 계산" 표시는 여섯눈이 만든 것이며 GenRank.com의 공식 견해가 아닙니다.</li>
    <li>방법론 v7.3(2026-12-27 적용 예고)의 질문 합산 방식은 API 응답에 단정할 필드가 없어, 조건 질문 판정은 질문별 결과만 사용합니다.</li>
  </ul>
</section>"""

    # --- 조치 안내 -------------------------------------------------------
    actions_html = "".join(f"<li>{esc(a)}</li>" for a in verdict.actions)
    actions_block = f"""
<section class="card">
  <h2>업체에 확인할 것</h2>
  <ul class="notes">{actions_html}</ul>
</section>"""

    # --- 푸터(발급 정보) -------------------------------------------------
    raw_echo = (
        f"발급번호: {verdict.doc_id}\n"
        f"측정 주: {week_start} (에디션 {edition})\n"
        f"방법론: {methodology}\n"
        f"조회 시각(KST): {fmt_kst(bundle.meta.fetched_at)}\n"
        f"이전 주: {bundle.meta.previous_week or '—'}\n"
        f"모드: {'fixture(예시 데이터)' if bundle.meta.fixture_mode else 'live'}\n"
        f"세부 제한: {', '.join(l['kind'] for l in bundle.limits) or '없음'}"
    )

    share_params = {
        "entity": entity.slug if entity else inp.entity,
        "category": inp.category,
        "claim": inp.claim,
        "week": week_start,
    }
    if inp.region_id:
        share_params["region"] = inp.region_id
    if inp.claim_n:
        share_params["n"] = str(inp.claim_n)
    if inp.need:
        share_params["need"] = inp.need
    share_url = "/audit?" + urlencode(share_params)

    docket_attrs = (
        f'data-docket-save data-doc-id="{esc(verdict.doc_id)}" data-entity="{esc(entity_label)}" '
        f'data-claim="{esc(CLAIM_LABELS.get(inp.claim, inp.claim))}" data-verdict="{esc(verdict.verdict_label)}" '
        f'data-headline="{esc(verdict.headline)}" data-week-start="{esc(week_start)}" data-edition="{esc(edition)}"'
    )

    footer = f"""
<section class="card">
  <div class="actions-row no-print">
    <button type="button" onclick="window.print()">인쇄 / PDF</button>
    <button type="button" class="secondary" data-copy-link data-share-url="{esc(share_url)}">링크 복사</button>
    <button type="button" class="secondary" {docket_attrs}>이 기기 대장에 저장</button>
    <a class="button secondary" href="/">새 주장 접수</a>
  </div>
  <p id="action-status" class="small" hidden aria-live="polite"></p>
  <div class="report-header" style="margin-top:14px;border-bottom-width:1px;padding-bottom:6px;">
    <div class="small">
      <strong><a href="{GENRANK_URL}" target="_blank" rel="noopener">출처: GenRank.com</a></strong><br>
      조회 {esc(fmt_kst(bundle.meta.fetched_at))} · 측정 주 {esc(edition)} ({esc(week_start)}) · 방법론 v{esc(methodology)}
    </div>
    <div class="small muted" style="text-align:right;">
      오늘 남은 API 한도·캐시 적중은 <a href="/api/health">/api/health</a>에서 볼 수 있습니다.
    </div>
  </div>
  <p class="tiny muted">GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도를 나타내며 제품·서비스 품질이나 판매 순위가 아닙니다. 이 검증서는 여섯눈이 발급한 것이며 GenRank.com의 공식 견해가 아닙니다.</p>
  <details>
    <summary>이 검증서의 근거 경로·발급 정보</summary>
    <pre>{esc(raw_echo)}

호출 경로:
GET /runs?language=ko&amp;scope=national&amp;weeks=4
GET /entities/search?q=…&amp;language=ko
GET /categories/{esc(inp.category)}/rankings?language=ko&amp;limit=100
GET /categories/{esc(inp.category)}/history?language=ko&amp;weeks=8&amp;top=10&amp;entity=…
GET /categories/{esc(inp.category)}/matrix?language=ko&amp;limit=15&amp;pin=…
GET /categories/{esc(inp.category)}/questions?language=ko
GET /entities/…/overview?language=ko{('&amp;region_id=' + esc(inp.region_id)) if inp.region_id else ''}
{('GET /questions/…/results?language=ko&amp;region_id=…') if inp.need else '(조건 질문 미선택)'}

원자료(순위·점수·횟수)는 GenRank.com API v2 응답 값 그대로이며, 비율·근거 5칸·판정만 여섯눈 자체 계산입니다.
공유 링크: {esc(share_url)}</pre>
  </details>
</section>"""

    body = f"""
<article class="report" id="report">
{header}
{claim_box}
{stamp}
{evidence}
{rank_block}
{surfaces_block}
{fit_block}
{sources_block}
{co_html}
{limits_block}
{actions_block}
{followup_block(bundle, verdict)}
{footer}
</article>
"""
    body_attrs = f'data-current-week="{esc(week_start)}" data-current-edition="{esc(edition)}"'
    report_desc = (
        f"{entity_label} · {category_label}"
        + (f" · {region_name}" if region_name else "")
        + f" · 주장: {claim_text} → 여섯눈 판정 {verdict.verdict_label}. {verdict.headline}"
        f" GenRank.com 한국어 지수 측정 주 {edition}({week_start}) · 방법론 v{methodology} · 출처: GenRank.com"
    )[:300]
    report_jsonld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"여섯눈 검증서 · {entity_label} · {claim_text}",
        "description": report_desc,
        "dateModified": week_start,
        "inLanguage": "ko",
        "mainEntityOfPage": f"{PUBLIC_BASE_URL}{share_url}",
        "isPartOf": _webapp_ref(),
        "about": {"@type": "Thing", "name": entity_label},
    }
    return layout(
        f"검증서 · {entity_label}",
        body,
        mode=mode,
        active="home",
        body_attrs=body_attrs,
        description=report_desc,
        path=share_url,
        jsonld=report_jsonld,
    )


# --- 대장 ---------------------------------------------------------------
def render_docket(*, mode: str) -> str:
    body = f"""
<section class="card">
  <h1>검증 대장</h1>
  <p class="muted small">이 기기의 브라우저(localStorage)에만 저장됩니다. 계정·서버 저장은 없습니다. 지수는 매주 일요일 00:00(KST)에 바뀌므로, 지난주에 저장한 검증서에는 달라졌을 수 있다는 안내가 붙습니다.</p>
  <p id="docket-empty" class="small muted">아직 저장한 검증서가 없습니다. 검증서 화면의 "이 기기 대장에 저장"을 누르면 여기에 쌓입니다.</p>
  <ul id="docket-list" class="candidate-list" data-current-week="{esc(LATEST_COMPLETED_WEEK)}" data-current-edition="{esc(LATEST_EDITION)}"></ul>
  <p class="small"><a href="/">새 주장 접수</a></p>
</section>"""
    return layout(
        "검증 대장",
        body,
        mode=mode,
        active="docket",
        path="/docket",
        description=DOCKET_DESCRIPTION,
        jsonld={
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "검증 대장 — 여섯눈",
            "description": DOCKET_DESCRIPTION,
            "url": f"{PUBLIC_BASE_URL}/docket",
            "inLanguage": "ko",
            "isPartOf": _webapp_ref(),
        },
    )


# --- 원칙·용어 -----------------------------------------------------------
def render_about(*, mode: str) -> str:
    body = """
<section class="card">
  <h1>원칙 · 용어</h1>
  <h2>무엇이 새로운가 — 이미 많이 나온 형식과 다른 점</h2>
  <p class="small">순위·언급률을 다시 보여 주는 리포트나 대시보드, AI 서비스별 합의를 견주는 화면이 아닙니다. 업체가 보낸 "AI 추천 1위"라는 <strong>주장을 입력으로 받아</strong> 이렇게 만듭니다.</p>
  <ul class="notes">
    <li><strong>결정적 규칙 기반 판정서</strong> — 확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가를 LLM 추측 없이 숫자에서만 계산합니다.</li>
    <li><strong>빈칸 근거</strong> — 근거 5칸(순위·꾸준함·AI 합의·근거 출처·조건 일치)에서 없는 근거는 숨기지 않고 빈칸으로 표시합니다.</li>
    <li><strong>업체 확인 체크리스트</strong> — 계약 품의 전에 업체에 물어볼 질문과 확인 항목을 검증서에 남깁니다.</li>
    <li><strong>발급번호</strong> — 측정 주·방법론·발급번호로 같은 입력이면 같은 문서를 다시 열 수 있습니다.</li>
  </ul>
  <h2>데이터 원칙</h2>
  <ul class="notes">
    <li>원자료(순위·점수·횟수)는 GenRank.com API v2 응답 값을 변형 없이 표시합니다.</li>
    <li>비율·근거 5칸·최종 판정만 여섯눈이 계산하며 "자체 계산"으로 표시합니다.</li>
    <li>지역 지수는 전국 지수와 별개이며 더하지 않습니다.</li>
    <li>순위는 AI 답변에서 브랜드가 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다.</li>
    <li>API 키는 서버 환경변수에만 두고, 화면·저장소·브라우저에 내보내지 않습니다. 로그인·쿠키·분석 도구를 쓰지 않습니다.</li>
    <li>검증 대장은 이 기기의 브라우저에만 저장됩니다.</li>
  </ul>
  <h2>용어</h2>
  <table class="data">
    <thead><tr><th>용어</th><th>뜻</th></tr></thead>
    <tbody>
      <tr><td data-label="용어">측정 주 / 에디션</td><td data-label="뜻">일요일 00:00(KST)에 시작하는 GenRank.com의 주간 판 (예: 2026-52 = 2026-12-20 에디션)</td></tr>
      <tr><td data-label="용어">표면(AI 서비스)</td><td data-label="뜻">ChatGPT·네이버 AI 브리핑·네이버 AI탭·Claude·Gemini·구글 AI 개요 6곳. 응답의 surfaces/models 값을 그대로 표시</td></tr>
      <tr><td data-label="용어">mentions / trials</td><td data-label="뜻">해당 AI 서비스가 받은 답변 중 브랜드를 언급한 답변 수 / 측정한 답변 수</td></tr>
      <tr><td data-label="용어">근거 5칸</td><td data-label="뜻">순위 · 꾸준함 · AI 합의 · 근거 출처 · 조건 일치</td></tr>
      <tr><td data-label="용어">판정</td><td data-label="뜻">확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가 — 결정적 규칙으로 계산</td></tr>
    </tbody>
  </table>
  <h2>한도</h2>
  <p class="small muted">개발 트랙 한도: 평일 분 30 · 일 1,000 · 월 10,000 (일요일 KST는 분 10 · 일 100, 월 10,000 유지). 상향 기한은 2027-01-19 KST까지이며 이후에는 기본 키 한도(분 10 · 일 100 · 월 1,000)로 동작합니다.</p>
  <p class="small muted">여섯눈 내부 안전 상한: 평일 분 28회 · 일요일 분 8회. 대표 예시 3건은 기동 시 미리 계산해 둔 저장본으로 열여 한도와 무관하게 볼 수 있습니다. 내부 상한에 걸리면 "잠시 요청이 몰렸습니다" 안내와 함께 1분 뒤 다시 시도하게 합니다.</p>
</section>"""
    return layout(
        "원칙·용어",
        body,
        mode=mode,
        active="about",
        path="/about",
        description=ABOUT_DESCRIPTION,
        jsonld={
            "@context": "https://schema.org",
            "@type": "AboutPage",
            "name": "원칙·용어 — 여섯눈",
            "description": ABOUT_DESCRIPTION,
            "url": f"{PUBLIC_BASE_URL}/about",
            "inLanguage": "ko",
            "isPartOf": _webapp_ref(),
        },
    )


# --- 업종별 페이지 -------------------------------------------------------
def render_category_page(category: str, name_ko: str, questions: list[Any], *, mode: str) -> str:
    items = []
    for q in questions:
        intent = INTENT_LABELS.get(q.intent or "", q.intent or "")
        intent_html = f' <span class="tiny muted">{esc(intent)}</span>' if intent else ""
        items.append(
            f'<li><a href="/q/{esc(q.slug)}">{esc(q.text)}</a>{intent_html}'
            f' <span class="tiny muted">· <a href="{esc(genrank_question_href(q.slug))}" target="_blank" rel="noopener">GenRank.com 질문</a></span></li>'
        )
    if items:
        q_html = "".join(items)
    else:
        q_html = (
            '<li class="muted">질문 목록을 불러오지 못했습니다. '
            f'<a href="/?category={esc(category)}">접수 화면</a>에서 다시 시도해 주세요.</li>'
        )
    body = f"""
<section class="card">
  <h1>{esc(name_ko)} <span class="tiny muted">({esc(category)})</span></h1>
  <p class="muted">GenRank.com 한국어 지수의 <strong>{esc(name_ko)}</strong> 업종입니다. 측정 주 {esc(LATEST_EDITION)} · 방법론 v{esc(LATEST_METHODOLOGY)} · <a href="{esc(genrank_category_href(category))}" target="_blank" rel="noopener">GenRank.com에서 이 업종 순위 보기</a></p>
  <p><a class="button" href="/?category={esc(category)}">이 업종으로 검증서 만들기</a></p>
  <h2>이 업종의 측정 질문</h2>
  <ul class="notes">{q_html}</ul>
</section>"""
    return layout(
        f"{name_ko} — AI 추천 주장 검증서",
        body,
        mode=mode,
        active="home",
        description=f"{name_ko} 업종의 AI 추천 주장을 GenRank.com 한국어 지수(측정 주 {LATEST_EDITION}, 방법론 v{LATEST_METHODOLOGY})로 대조해 검증서로 판정합니다. 출처: GenRank.com.",
        path=f"/c/{category}",
        jsonld={
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": f"{name_ko} — AI 추천 주장 검증서",
            "url": f"{PUBLIC_BASE_URL}/c/{category}",
            "inLanguage": "ko",
            "isPartOf": _webapp_ref(),
        },
    )


# --- 질문별 페이지 -------------------------------------------------------
def render_question_page(category: str, category_name: str, question: Any, *, mode: str) -> str:
    body = f"""
<section class="card">
  <h1>{esc(question.text)}</h1>
  <p class="muted">업종: <a href="/c/{esc(category)}">{esc(category_name)}</a> · 측정 주 {esc(LATEST_EDITION)} · 방법론 v{esc(LATEST_METHODOLOGY)}</p>
  <p class="muted">GenRank.com 한국어 지수가 여섯 개 AI 서비스에 이 질문을 묻고, 답변에 업체가 몇 번 언급됐는지 잰 질문입니다. <a href="{esc(genrank_question_href(question.slug))}" target="_blank" rel="noopener">GenRank.com에서 이 질문의 결과 보기</a></p>
  <p><a class="button" href="/?category={esc(category)}">이 업종으로 검증서 만들기</a></p>
  <p class="tiny muted">검증서에서 “우리 조건 질문”으로 고르면 답변에 불렸는지와 4주 셀 합계를 볼 수 있습니다. 질문 slug: <code>{esc(question.slug)}</code></p>
</section>"""
    return layout(
        f"{question.text} — AI 추천 주장 검증서",
        body,
        mode=mode,
        active="home",
        description=f"'{question.text}' 질문에 대한 GenRank.com 한국어 지수 AI 6곳의 답변에서 업체 언급을 대조해 검증서로 판정합니다. 측정 주 {LATEST_EDITION} · 출처: GenRank.com.",
        path=f"/q/{question.slug}",
        jsonld={
            "@context": "https://schema.org",
            "@type": "QAPage",
            "name": question.text,
            "url": f"{PUBLIC_BASE_URL}/q/{question.slug}",
            "inLanguage": "ko",
            "mainEntity": {"@type": "Question", "name": question.text},
            "isPartOf": _webapp_ref(),
        },
    )


# --- 업체별 페이지(v3) ---------------------------------------------------
def render_brand_page(
    bundle: AuditBundle,
    verdict: VerdictResult,
    *,
    category: str,
    mode: str,
    audit_extra: dict[str, str] | None = None,
) -> str:
    """브랜드 전용 200 SSR 페이지. 예전 302 /audit 리다이렉트를 대체한다."""
    entity = bundle.entity
    entity_label = entity.name if entity else bundle.input.entity
    entity_slug = (entity.slug or entity.id) if entity else bundle.input.entity
    category_name = category_display_name(category, bundle.category_name)
    edition = bundle.meta.edition
    week_start = bundle.meta.week_start
    methodology = bundle.meta.methodology_version or LATEST_METHODOLOGY
    canonical_path = f"/b/{category}/{quote(str(entity_slug), safe='')}"
    genrank_entity_url = genrank_entity_token_href(entity_slug)
    genrank_category_url = genrank_category_href(category)

    audit_params: dict[str, str] = {"entity": str(entity_slug), "category": category, "claim": "national_1st"}
    if audit_extra:
        for extra_key in ("region", "need", "n"):
            if audit_extra.get(extra_key):
                audit_params[extra_key] = str(audit_extra[extra_key])
    audit_href = "/audit?" + urlencode(audit_params)

    top_badges = []
    if bundle.meta.fixture_mode:
        top_badges.append('<span class="badge fixture">예시 데이터(fixture) — 실제 API 응답이 아닙니다</span>')
    top_badges.append(f'<span class="badge">측정 주 {esc(edition)} ({esc(week_start)} 에디션)</span>')
    top_badges.append(f'<span class="badge">방법론 v{esc(methodology)}</span>')

    # 전국 순위·점수
    national = bundle.national
    nat_rank = fmt_rank(national.rank, national.total)
    if national.rank is not None:
        nat_detail = f"점수 {fmt_score(national.score)}"
        if national.total is not None:
            nat_detail += f" · 이 업종 {national.total}곳"
        if national.previous_rank is not None:
            nat_detail += f" · 이전 주 대비 {fmt_delta(national.previous_rank, national.rank)}"
    elif national.total is not None:
        nat_detail = f"상위 100위 목록에 없음 · 이 업종 {national.total}곳"
    else:
        nat_detail = "순위 데이터 없음"

    # 4주 추이
    trend_rows = []
    for point in bundle.trend.points:
        if bundle.trend.broken_at and point.get("week_start") == bundle.trend.broken_at:
            trend_rows.append('<tr class="break-row"><td colspan="3">방법론 대버전이 바뀌어 이전 주와 바로 비교하지 않습니다.</td></tr>')
        trend_rows.append(
            "<tr>"
            f'<td data-label="측정 주">{esc(fmt_edition(point.get("week_start")))} ({esc(point.get("week_start"))})</td>'
            f'<td data-label="순위" class="num">{esc(fmt_rank(point.get("rank"), None) if point.get("rank") is not None else "순위 없음")}</td>'
            f'<td data-label="점수" class="num">{esc(fmt_score(point.get("score")))}</td>'
            "</tr>"
        )
    if trend_rows:
        trend_html = f"""
    {table_wrap(f'''<table class="data">
      <caption class="small muted" style="text-align:left;">주별 추이 (최근 {len(bundle.trend.points)}주 · {('이력 출처: /history' if bundle.trend.source == 'history' else '업체 개요 trend')}) · 원문: {genrank_link(genrank_entity_url, 'GenRank.com 업체')}</caption>
      <thead><tr><th>측정 주</th><th class="num">순위</th><th class="num">점수</th></tr></thead>
      <tbody>{''.join(trend_rows)}</tbody>
    </table>''')}"""
    else:
        trend_html = '<p class="small muted">측정 이력이 아직 없습니다(1주 이하).</p>'

    # AI 6표면 언급/측정
    surfaces = bundle.surfaces
    if surfaces.available and surfaces.items:
        surface_rows = []
        for item in surfaces.items:
            rate_text = fmt_rate(item.mentions, item.trials) if item.trials > 0 else "측정 답변 없음"
            surface_rows.append(
                "<tr>"
                f'<td data-label="AI 서비스">{esc(item.name)}</td>'
                f'<td data-label="언급/측정" class="num">{item.mentions}/{item.trials}</td>'
                f'<td data-label="비율" class="num">{esc(rate_text)}</td>'
                f'<td data-label="원문">{genrank_link(genrank_category_url, "GenRank.com 업종")}</td>'
                "</tr>"
            )
        surface_html = f"""
    <p class="small muted">합의 {esc(surfaces.consensus_count)}/6곳 · 합계 {esc(surfaces.total_mentions)}/{esc(surfaces.total_trials)} · 비율은 여섯눈 자체 계산</p>
    {table_wrap(f'''<table class="data">
      <thead><tr><th>AI 서비스</th><th class="num">언급/측정</th><th class="num">비율</th><th>원문</th></tr></thead>
      <tbody>{''.join(surface_rows)}</tbody>
    </table>''')}"""
    else:
        surface_html = '<p class="small muted">AI 서비스별 언급 수치를 불러오지 못했습니다.</p>'

    # 상위 질문
    if bundle.fit.top_questions:
        tq_rows = []
        for q in bundle.fit.top_questions:
            q_slug = q.get("slug")
            if q_slug:
                q_cell = (
                    f'<a href="/q/{esc(q_slug)}">{esc(q.get("text"))}</a>'
                    f' <span class="tiny muted">· <a href="{esc(genrank_question_href(q_slug))}" target="_blank" rel="noopener">GenRank.com</a></span>'
                )
            else:
                q_cell = esc(q.get("text"))
            tq_rows.append(
                "<tr>"
                f'<td data-label="질문">{q_cell}</td>'
                f'<td data-label="4주 포함률" class="num">{esc(f"{q["inclusion_rate_4w"] * 100:.1f}%" if q.get("inclusion_rate_4w") is not None else "—")}</td>'
                f'<td data-label="평균 순위" class="num">{esc(round(q["mean_rank"], 1) if q.get("mean_rank") is not None else "—")}</td>'
                "</tr>"
            )
        tq_html = f"""
    {table_wrap(f'''<table class="data">
      <caption class="small muted" style="text-align:left;">이 업체가 주로 불린 질문 (4주 포함률 상위)</caption>
      <thead><tr><th>질문</th><th class="num">4주 포함률</th><th class="num">평균 순위</th></tr></thead>
      <tbody>{''.join(tq_rows)}</tbody>
    </table>''')}"""
    else:
        tq_html = '<p class="small muted">업체 개요의 질문 목록이 비어 있습니다.</p>'

    # 함께 언급된 업체
    co_html = ""
    if bundle.co_mentions:
        co_parts = []
        for c in bundle.co_mentions:
            co_slug = c.get("slug") or c.get("id")
            name_html = esc(c.get("name"))
            if co_slug:
                name_html = f'<a href="{esc(genrank_entity_token_href(co_slug))}" target="_blank" rel="noopener">{esc(c.get("name"))}</a>'
                if c.get("slug"):
                    name_html += f' · <a href="/b/{esc(category)}/{esc(quote(str(c.get("slug")), safe=""))}">업체 페이지</a>'
            co_parts.append(
                f'<li><span>{name_html}</span><span class="muted">{esc(c.get("answers"))}개 답변에서 함께 언급</span></li>'
            )
        co_html = f"""
<section class="card">
  <h2>함께 언급된 업체 <span class="tiny muted">다른 견적 후보</span></h2>
  <ul class="surface-list">{''.join(co_parts)}</ul>
</section>"""

    body = f"""
<section class="card">
  <div>{' '.join(top_badges)}</div>
  <h1>{esc(entity_label)} <span class="tiny muted">{esc(category_name)}</span></h1>
  <p class="muted">{esc(entity_label)}의 GenRank.com 한국어 지수 지표입니다. AI 답변에서 이름이 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다. <a href="{esc(genrank_entity_url)}" target="_blank" rel="noopener">GenRank.com에서 원문 보기</a> · <a href="/c/{esc(category)}">이 업종 안내</a></p>
  <p class="small"><strong>전국 1위 주장 검증:</strong> <span class="badge {esc(verdict.verdict)}">{esc(verdict.verdict_label)}</span> {esc(verdict.headline)}</p>
  <div class="actions-row no-print">
    <a class="button" href="{esc(audit_href)}">이 업체로 검증서 만들기</a>
    <a class="button secondary" href="/">다른 업체 검증</a>
  </div>
</section>
<section class="card">
  <h2>현재 주 순위·점수 <span class="tiny muted">전국 기준 · 측정 주 {esc(edition)}</span></h2>
  <div class="rank-box">
    <h3>전국</h3>
    <div class="big">{esc(nat_rank)}</div>
    <div class="sub">{esc(nat_detail)}</div>
    <div class="tiny">{genrank_link(genrank_entity_url, 'GenRank.com 업체 원문')}</div>
  </div>
  <p class="tiny muted" style="margin-top:8px;">지역 지수는 전국 순위에 더하지 않는 별개 지수입니다. 지역을 골라 검증서를 만들면 지역 순위까지 함께 봅니다.</p>
  <h3>4주 추이</h3>
  {trend_html}
</section>
<section class="card">
  <h2>AI 서비스 6곳 언급/측정</h2>
  {surface_html}
  <p class="tiny muted">GenRank.com은 횟수(counts)만 공개합니다 — 비율은 여섯눈 자체 계산입니다.</p>
</section>
<section class="card">
  <h2>상위 질문</h2>
  {tq_html}
  <p class="small"><a href="/?category={esc(category)}">이 업종에서 업체 검증서 만들기</a> · <a href="{esc(genrank_category_url)}" target="_blank" rel="noopener">GenRank.com 업종 순위 보기</a></p>
</section>
{co_html}
<section class="card">
  <p class="small"><strong><a href="{GENRANK_URL}" target="_blank" rel="noopener">출처: GenRank.com</a></strong> · 측정 주 {esc(edition)} ({esc(week_start)}) · 방법론 v{esc(methodology)} · 조회 {esc(fmt_kst(bundle.meta.fetched_at))}</p>
  <p class="tiny muted">이 페이지는 여섯눈이 GenRank.com API v2 응답을 정리한 것이며 GenRank.com의 공식 견해가 아닙니다.</p>
</section>"""
    brand_desc = (
        f"{entity_label}({category_name})의 GenRank.com 한국어 지수 측정 주 {edition} 전국 순위·점수, 4주 추이, "
        f"AI 6개 서비스 언급/측정, 상위 질문. 이 업체로 'AI 추천 1위' 주장 검증서를 바로 만듭니다. 출처: GenRank.com."
    )[:300]
    brand_jsonld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"{entity_label} — {category_name} AI 추천 주장 지표",
        "description": brand_desc,
        "dateModified": week_start,
        "inLanguage": "ko",
        "mainEntityOfPage": f"{PUBLIC_BASE_URL}{canonical_path}",
        "about": {"@type": "Thing", "name": entity_label, "url": genrank_entity_url},
        "isPartOf": _webapp_ref(),
    }
    return layout(
        f"{entity_label} · {category_name} — AI 추천 순위·검증서",
        body,
        mode=mode,
        active="home",
        description=brand_desc,
        path=canonical_path,
        jsonld=brand_jsonld,
    )


# --- 오류 ---------------------------------------------------------------
def render_error(title: str, message: str, *, mode: str, status: int = 400) -> str:
    body = f"""
<section class="card">
  <h1>{esc(title)}</h1>
  <div class="error-box" role="alert">{esc(message)}</div>
  <p class="actions-row"><a class="button" href="/">처음으로 돌아가기</a></p>
  <p class="tiny muted">오류 코드: HTTP {esc(status)}</p>
</section>"""
    return layout(title, body, mode=mode, active="home", noindex=True, path=None)


# --- 예시 목록(접수 화면에서 사용) ---------------------------------------
def category_cards() -> list[dict[str, Any]]:
    return [dict(c) for c in REPRESENTATIVE_CATEGORIES if not c.get("reference")]
