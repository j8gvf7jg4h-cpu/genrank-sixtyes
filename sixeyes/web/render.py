"""HTML 렌더러 — Jinja 없이 html.escape만으로 서버 렌더링한다.

모든 동적 값은 esc()를 거친다. dangerouslySetInnerHTML에 해당하는 원시 삽입은 없다.
"""

from __future__ import annotations

import json
from html import escape
from typing import Any
from urllib.parse import quote, urlencode

from ..audit.bundle import AuditBundle
from ..audit.export import passport_api_path, passport_path
from ..audit.passport import passport_epoch, seal_short
from ..insight.metrics import (
    CategoryInsights,
    divergence_index,
    divergence_label,
    rank_percentile,
    signal_label,
)
from . import charts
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


SITE_NAME = "CallSlip — 전화 전 10초 확인증"
SITE_DESCRIPTION = (
    "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증 — GenRank.com 한국어 지수의 "
    "여섯 개 AI 표면(GPT-6 Luna·Naver AI Briefing·Claude Haiku 5.5·Gemini 3.5 Flash-Lite·Google AI Overviews·Naver AI Tab)으로 "
    "6개 AI 표면 합의 영수증·전화로 꼭 물어볼 3가지·네이버/카카오 지도 직링크를 제공합니다. "
    "출처: GenRank.com · 측정 주 2026-52 · 로그인 없음."
)
ABOUT_DESCRIPTION = (
    "CallSlip이 GenRank.com 한국어 지수를 어떤 원칙으로 읽고 '확인됨·조건부·명부 내 정확 일치 미확인·대조 불가'로 "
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
    og_image_path: str | None = None,
) -> str:
    desc = (description or SITE_DESCRIPTION).strip()
    canonical = f"{PUBLIC_BASE_URL}{path}" if path is not None else None
    og_image = f"{PUBLIC_BASE_URL}{og_image_path}" if og_image_path else f"{PUBLIC_BASE_URL}/og.png"
    full_title = f"{esc(title)} · CallSlip"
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
        ("home", "/", "확인증"),
        ("slips", "/slips", "통화 이력 패드"),
        ("compare", "/compare", "1초 비교"),
        ("board", "/board", "보드"),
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
{robots_html}{canonical_html}<meta property="og:site_name" content="CallSlip — 전화 전 10초 확인증">
<meta property="og:type" content="{esc(og_type)}">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{esc(desc)}">
{og_url_html}<meta property="og:image" content="{esc(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{full_title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{full_title}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(og_image)}">
<link rel="alternate" type="application/rss+xml" title="CallSlip 변화 알림 RSS" href="/api/changes.xml">
{jsonld_html}
<link rel="stylesheet" href="/static/style.css">
<link rel="stylesheet" href="/static/receipt_skin.css">
</head>
<body {body_attrs}>
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="/">CallSlip<small>전화 전 10초 확인증 · GenRank.com</small></a>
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
    <p>CallSlip의 판정·비율·근거 5칸은 CallSlip이 계산한 것이며 GenRank.com의 공식 견해가 아닙니다. 순위는 AI 답변에서 브랜드가 언급된 정도를 나타내며 제품·서비스 품질이나 판매 순위가 아닙니다.</p>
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
      <p class="tiny"><a class="no-print" href="/api/calendar/{esc(NEXT_EDITION)}.ics">캘린더 알림(.ics) 받기</a></p>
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


# --- v5: 공통 표기 도우미 ---------------------------------------------------
def _pct(value: float | None) -> str:
    return f"{value:.1f}%" if value is not None else "N/A"


def _rate_pct(mentions: int, trials: int) -> str:
    if not trials or trials <= 0:
        return "N/A"
    return f"{100.0 * mentions / trials:.1f}%"


def _find_row(insights: CategoryInsights | None, *, slug: str | None = None, name: str | None = None):
    if insights is None:
        return None
    if slug:
        row = insights.row_for(slug)
        if row is not None:
            return row
    if name:
        for r in insights.rows:
            if r.name == name:
                return r
    return None


def _rates_by_column(row, columns) -> list[float]:
    out: list[float] = []
    for col in columns:
        cell = next((c for c in row.per_surface if c[0] == col.model_id), None)
        out.append((cell[1] / cell[2]) if (cell is not None and cell[2] > 0) else 0.0)
    return out


def _display_by_column(row, columns) -> list[str]:
    out: list[str] = []
    for col in columns:
        cell = next((c for c in row.per_surface if c[0] == col.model_id), None)
        out.append(f"{cell[1]}/{cell[2]}" if cell is not None else "—")
    return out


def _sample_rates_by_column(bundle: AuditBundle, columns) -> list[float]:
    by_id = {i.model_id: i for i in bundle.surfaces.items}
    out: list[float] = []
    for col in columns:
        item = by_id.get(col.model_id)
        out.append((item.mentions / item.trials) if (item is not None and item.trials > 0) else 0.0)
    return out


def _sample_display_by_column(bundle: AuditBundle, columns) -> list[str]:
    by_id = {i.model_id: i for i in bundle.surfaces.items}
    out: list[str] = []
    for col in columns:
        item = by_id.get(col.model_id)
        out.append(f"{item.mentions}/{item.trials}" if item is not None else "—")
    return out


def _wave_text(row) -> str:
    ranks = [w.get("rank") for w in (row.weekly or []) if w.get("rank") is not None]
    if not ranks:
        return "—"
    return "→".join(str(r) for r in ranks)


def _delta_score_text(row) -> str:
    if row.delta_score_pct is None:
        return "—"
    return f"{row.delta_score_pct:+.1f}%"


def _delta_rank_text(row) -> str:
    if row.delta_rank is None:
        return "—"
    if row.delta_rank == 0:
        return "0"
    return f"{row.delta_rank:+d}계단"


def render_seal_badge(bundle: AuditBundle, verdict: VerdictResult, epoch: dict, *, compact: bool = False) -> str:
    """SHA-256 봉인 배지 — 배지 자체는 JS 없이 값이 보이고, 클릭하면 /passport로 간다."""
    cls = "seal-badge compact" if compact else "seal-badge"
    return (
        f'<span class="{cls}" title="SHA-256 {esc(epoch["seal"])}">'
        f'<span class="seal-dot" aria-hidden="true"></span>위변조 탐지 봉인 · SHA-256 <code class="seal-code">{esc(epoch["seal_short"])}</code></span>'
    )


def render_passport_links(bundle: AuditBundle, verdict: VerdictResult, epoch: dict) -> str:
    p_path = passport_path(bundle, verdict, epoch)
    a_path = passport_api_path(bundle, verdict)
    return (
        f'<a href="{esc(p_path)}">공개 재검증 패스포트</a> · '
        f'<a href="{esc(a_path)}">봉인 JSON</a>'
    )


def _radar_legend(series: list[dict]) -> str:
    items = "".join(
        f'<li><span class="swatch {esc(s.get("css", "radar-a"))}" aria-hidden="true"></span>{esc(s.get("label", ""))}</li>'
        for s in series
    )
    return f'<ul class="radar-legend">{items}</ul>'


def _sample_radar_series(bundle: AuditBundle, verdict: VerdictResult, insights: CategoryInsights | None) -> tuple[list[str], list[dict]]:
    """첫 화면 샘플 카드용 레이더: 한라전기(포항) · 한라전기(전국) · 우일이엔씨(전국)."""
    items = bundle.surfaces.items
    if not items:
        return [], []
    if insights is not None and insights.columns:
        columns = insights.columns
        labels = [charts.surface_short(c.model_id, c.name) for c in columns]
    else:
        columns = None
        labels = [i.name for i in items]
    series: list[dict] = [
        {
            "label": "한라전기 · 포항시(지역)",
            "css": "radar-a",
            "values": _sample_rates_by_column(bundle, columns) if columns else [float(i.rate or 0.0) for i in items],
            "display": _sample_display_by_column(bundle, columns) if columns else [f"{i.mentions}/{i.trials}" for i in items],
        }
    ]
    if insights is not None and columns:
        pinned = insights.pinned or _find_row(insights, slug="hanra-electric", name="한라전기")
        wool = _find_row(insights, slug="wool-enc", name="우일이엔씨")
        if pinned is not None:
            series.append(
                {
                    "label": "한라전기 · 전국",
                    "css": "radar-b",
                    "values": _rates_by_column(pinned, columns),
                    "display": _display_by_column(pinned, columns),
                }
            )
        if wool is not None:
            series.append(
                {
                    "label": "우일이엔씨 · 전국",
                    "css": "radar-c",
                    "values": _rates_by_column(wool, columns),
                    "display": _display_by_column(wool, columns),
                }
            )
    return labels, series


def render_sample_radar(bundle: AuditBundle, verdict: VerdictResult, insights: CategoryInsights | None) -> str:
    labels, series = _sample_radar_series(bundle, verdict, insights)
    if not series:
        return ""
    svg = charts.radar_svg(
        labels,
        series,
        aria="AI 6개 표면 합의 레이더 — 한라전기 포항 지역 대 전국, 우일이엔씨 전국",
    )
    legend = _radar_legend(series)
    reg_surf = bundle.surfaces
    nat_row = (insights.pinned if insights is not None else None) or _find_row(insights, slug="hanra-electric", name="한라전기")
    reg_txt = f"{reg_surf.consensus_count}/6표면·{reg_surf.total_mentions}/{reg_surf.total_trials}" if reg_surf.available else "N/A"
    nat_txt = f"{nat_row.consensus}/6표면·{nat_row.mentions}/{nat_row.trials}" if nat_row is not None else "N/A"
    entity_label = bundle.entity.name if bundle.entity else bundle.input.entity
    return f"""<div class="radar-block">
      <h3>AI 6표면 합의 레이더 <span class="tiny muted">표면별 언급률(%) · 실측 {esc(bundle.meta.edition)}</span></h3>
      {svg}
      {legend}
      <p class="tiny muted">같은 업체라도 지역과 전국은 별개 지수입니다 — {esc(entity_label)}는 지역 {esc(reg_txt)}, 전국 {esc(nat_txt)}입니다.</p>
    </div>"""


def render_diff_board(insights: CategoryInsights | None, sample: tuple[AuditBundle, VerdictResult] | None, *, compact: bool = True) -> str:
    """② 경쟁사 주장 맞대결 Diff 보드 — 한라전기(포항 1위) vs 우일이엔씨(전국 3위) vs 숨고(전국 1위 기준선)."""
    cols = insights.columns if insights is not None and insights.columns else []
    labels = [charts.surface_short(c.model_id, c.name) for c in cols] if cols else []
    wool = _find_row(insights, slug="wool-enc", name="우일이엔씨")
    soomgo = _find_row(insights, slug="soomgo", name="숨고")
    hanra_nat = (insights.pinned if insights is not None else None) or _find_row(insights, slug="hanra-electric", name="한라전기")
    bundle, verdict = sample if sample else (None, None)
    reg_total = bundle.regional.total if bundle is not None else None
    reg_rank = bundle.regional.rank if bundle is not None else None
    reg_pct = rank_percentile(reg_rank, reg_total)
    reg_surf = bundle.surfaces if bundle is not None else None
    reg_d = divergence_index([i.mentions for i in reg_surf.items]) if (reg_surf is not None and reg_surf.available) else None

    # 레이더 시리즈
    series: list[dict] = []
    if cols and bundle is not None and bundle.surfaces.items:
        series.append(
            {
                "label": "한라전기 · 포항시(지역)",
                "css": "radar-a",
                "values": _sample_rates_by_column(bundle, cols),
                "display": _sample_display_by_column(bundle, cols),
            }
        )
    if cols and hanra_nat is not None:
        series.append(
            {"label": "한라전기 · 전국", "css": "radar-b", "values": _rates_by_column(hanra_nat, cols), "display": _display_by_column(hanra_nat, cols)}
        )
    if cols and wool is not None:
        series.append(
            {"label": "우일이엔씨 · 전국", "css": "radar-c", "values": _rates_by_column(wool, cols), "display": _display_by_column(wool, cols)}
        )
    if cols and soomgo is not None:
        series.append(
            {"label": "숨고 · 전국 1위 기준선", "css": "radar-d", "values": _rates_by_column(soomgo, cols), "display": _display_by_column(soomgo, cols)}
        )
    radar = charts.radar_svg(labels, series, aria="한라전기·우일이엔씨·숨고 AI 6표면 합의 레이더") if labels and series else ""
    legend = _radar_legend(series)

    def _reg_cell() -> str:
        if bundle is None or reg_surf is None or not reg_surf.available:
            return "—"
        return f"{reg_surf.consensus_count}/6곳 · {reg_surf.total_mentions}/{reg_surf.total_trials} ({_rate_pct(reg_surf.total_mentions, reg_surf.total_trials)})"

    def _nat_cell(row) -> str:
        if row is None:
            return "—"
        return f"{row.consensus}/6곳 · {row.mentions}/{row.trials} ({_rate_pct(row.mentions, row.trials)})"

    def _rank_cell_nat(row, total) -> str:
        if row is None or row.rank is None:
            if total:
                return f"상위 100위 밖 / {total}곳 · 분위수 N/A"
            return "—"
        pct = rank_percentile(row.rank, total if total else (row.rank if False else None))
        return f"전국 {row.rank}위 / {total}곳 · 상위 {_pct(pct)}" if total else f"전국 {row.rank}위"

    nat_total = insights.total_brands if insights is not None else None

    rows_html: list[tuple[str, str, str, str]] = []
    # 범위 순위
    hanra_rank = (
        f"포항시 지역 {reg_rank}위 / {reg_total}곳 · 상위 {_pct(reg_pct)} · 전국 상위 100위 밖 / {nat_total}곳(N/A)"
        if reg_rank is not None
        else "—"
    )
    rows_html.append(("범위 순위", hanra_rank, _rank_cell_nat(wool, nat_total), _rank_cell_nat(soomgo, nat_total)))
    # 주장 판정
    rows_html.append(
        (
            "접수한 주장 → 판정",
            f"{verdict.claim_sentence if verdict else '—'} → {verdict.verdict_label if verdict else '—'}",
            "전국 1위라고 합니다 → 뒷받침되지 않음" if wool is not None else "—",
            "(기준선) 전국 1위 → 확인됨",
        )
    )
    # AI 6표면 합의
    rows_html.append(
        (
            "AI 6표면 합의",
            f"지역 {_reg_cell()} / 전국 {_nat_cell(hanra_nat)}",
            _nat_cell(wool),
            _nat_cell(soomgo),
        )
    )
    # 합의 괴리 지수
    rows_html.append(
        (
            "합의 괴리 지수 D (0=고른 합의·100=쏠림)",
            f"지역 {reg_d:.1f} ({divergence_label(reg_d)}) / 전국 {hanra_nat.divergence:.1f} ({divergence_label(hanra_nat.divergence)})"
            if (reg_d is not None and hanra_nat is not None and hanra_nat.divergence is not None)
            else (f"지역 {reg_d:.1f}" if reg_d is not None else "N/A"),
            f"{wool.divergence:.1f} ({divergence_label(wool.divergence)})" if (wool is not None and wool.divergence is not None) else "N/A",
            f"{soomgo.divergence:.1f} ({divergence_label(soomgo.divergence)})" if (soomgo is not None and soomgo.divergence is not None) else "N/A",
        )
    )
    # 누락 표면
    rows_html.append(
        (
            "누락 표면 (언급 0인 AI)",
            (
                f"전국 {len(hanra_nat.omitted_names)}곳 ({', '.join(hanra_nat.omitted_names)})"
                if (hanra_nat is not None and hanra_nat.omitted_names)
                else ("없음" if hanra_nat is not None else "—")
            ),
            (
                f"{len(wool.omitted_names)}곳 ({', '.join(wool.omitted_names)})"
                if (wool is not None and wool.omitted_names)
                else ("없음" if wool is not None else "—")
            ),
            (
                f"{len(soomgo.omitted_names)}곳 ({', '.join(soomgo.omitted_names)})"
                if (soomgo is not None and soomgo.omitted_names)
                else ("없음" if soomgo is not None else "—")
            ),
        )
    )
    # 4주 추이 + 주간 신호
    reg_wave = "→".join(
        str(p.get("rank")) for p in (bundle.trend.points if bundle is not None else []) if p.get("rank") is not None
    )
    rows_html.append(
        (
            "4주 추이 · 주간 신호",
            (f"포항 {reg_wave} (지역)" if reg_wave else "—"),
            (f"전국 {_wave_text(wool)} · {wool.signal_label} ({_delta_score_text(wool)})" if wool is not None else "—"),
            (f"전국 {_wave_text(soomgo)} · {soomgo.signal_label} ({_delta_score_text(soomgo)})" if soomgo is not None else "—"),
        )
    )
    tr = "".join(
        "<tr>"
        f'<th scope="row" data-label="비교 항목">{esc(label)}</th>'
        f'<td data-label="한라전기 (포항 지역 1위)">{esc(a)}</td>'
        f'<td data-label="우일이엔씨 (전국 3위)">{esc(b)}</td>'
        f'<td data-label="숨고 (전국 1위 기준선)">{esc(c)}</td>'
        "</tr>"
        for label, a, b, c in rows_html
    )
    table = table_wrap(
        f"""<table class="data diff-table">
      <caption class="small muted" style="text-align:left;">Head-to-Head Claim Diff — 2026-52 / v7.2 실측 (출처: GenRank.com)</caption>
      <thead><tr><th>비교 항목</th><th>한라전기 · 포항시 지역 1위</th><th>우일이엔씨 · 전국 1위 주장</th><th>숨고 · 전국 1위 기준선</th></tr></thead>
      <tbody>{tr}</tbody>
    </table>"""
    )
    no_data_note = ""
    if insights is None:
        no_data_note = '<p class="small muted">카테고리 교차 통계를 불러오지 못해 샘플 검증서 수치만 표시합니다.</p>'

    parts_summary: list[str] = []
    if bundle is not None and reg_surf is not None and reg_surf.available:
        parts_summary.append(
            f"한라전기는 포항 지역에서 {_reg_cell()}이지만 전국에서는 {_nat_cell(hanra_nat)}"
        )
    if wool is not None:
        wool_txt = f"우일이엔씨는 전국 {_nat_cell(wool)}"
        if wool.omitted_names:
            omitted_bits = []
            for nm in wool.omitted_names:
                mid = next((c.model_id for c in cols if c.name == nm), None)
                cell = next((t for mm, t in [(mm, (m, t)) for mm, m, t in wool.per_surface] if mm == mid), None)
                omitted_bits.append(f"{nm} {cell[0] if cell else 0}/{cell[1] if cell else 0}")
            wool_txt += f"이고 {', '.join(omitted_bits)}로 비어 있습니다"
        else:
            wool_txt += "입니다"
        parts_summary.append(wool_txt)
    diff_summary = (
        "같은 업종에서 \"1위\"를 주장하는 두 업체를 같은 6개 AI 표면·같은 지표로 맞대결시켰습니다. "
        + (" ".join(parts_summary) if parts_summary else "표의 수치는 GenRank.com 응답에서 런타임에 계산했습니다.")
    )
    return f"""
<section class="card product-card" id="diff-board" data-diff-board="hanra-vs-wool">
  <h2>② 경쟁사 주장 맞대결 Diff 보드 <span class="badge v5">Head-to-Head Claim Diff</span> <span class="tiny muted">2026-52 실측 · 한라전기 vs 우일이엔씨 · 기준선 숨고</span></h2>
  <p class="small muted">{esc(diff_summary)}</p>
  {no_data_note}
  <div class="board-grid">
    <div class="board-chart">
      {radar}
      {legend}
      <p class="tiny muted">각 축 = 6개 AI 표면의 언급률(%). 바깥이 100%. 축 라벨 옆 수치는 한라전기(포항 지역)의 언급/측정입니다.</p>
    </div>
    <div class="board-table">{table}</div>
  </div>
</section>"""


def render_drift_radar(insights: CategoryInsights | None, *, compact: bool = True) -> str:
    """③ 주간 AI 합의 붕괴 경보 — 합의 균열 지수 게이지 + 신호별 스파크라인."""
    if insights is None:
        return """
<section class="card product-card" id="consensus-radar">
  <h2>③ 주간 AI 합의 붕괴 경보 <span class="badge v5">Consensus Drift Radar</span></h2>
  <p class="small muted">주간 교차 통계를 불러오지 못했습니다. 대표 예시는 저장본으로 계속 열립니다.</p>
</section>"""
    fi = insights.fracture_index
    gauge = charts.gauge_svg(fi, aria=f"카테고리 합의 균열 지수 {fi if fi is not None else 'N/A'}")
    sig_rows = insights.signal_rows
    sig_html: list[str] = []
    for r in sig_rows:
        scores = [w.get("score") for w in r.weekly] or []
        spark_css = "spark-fracture" if r.signal == "fracture" else ("spark-watch" if r.signal == "watch" else "spark-rising")
        spark = charts.sparkline_svg(scores, css=spark_css, aria=f"{r.name} 4주 점수 추이")
        omitted = f" · 누락 {', '.join(r.omitted_names)}" if r.omitted_names else " · 누락 표면 0곳"
        sig_html.append(
            f'<li class="signal-row" data-signal="{esc(r.signal)}">'
            f'<span class="signal-name"><strong>{esc(r.name)}</strong> <span class="tiny muted">전국 {esc(r.rank)}위</span></span>'
            f'<span class="badge {esc(r.signal)}">{esc(r.signal_label)}</span>'
            f'<span class="signal-spark">{spark}</span>'
            f'<span class="signal-delta">점수 {esc(_delta_score_text(r))} · 순위 {esc(_delta_rank_text(r))}</span>'
            f'<span class="tiny muted">{esc(omitted)}</span>'
            f"</li>"
        )
    if not sig_rows:
        sig_html.append('<li class="small muted">이번 주 합의 균열 신호가 없습니다.</li>')
    # 상위 10곳 요약 표 (신호 포함)
    top_rows_html = []
    for r in insights.top_rows:
        spark = charts.sparkline_svg([w.get("score") for w in r.weekly] or [], css="spark-neutral", aria=f"{r.name} 4주 점수")
        top_rows_html.append(
            "<tr>"
            f'<td data-label="순위" class="num">{esc(r.rank)}</td>'
            f'<td data-label="업체">{esc(r.name)}</td>'
            f'<td data-label="점수" class="num">{esc(fmt_score(r.score))}</td>'
            f'<td data-label="Δ점수" class="num">{esc(_delta_score_text(r))}</td>'
            f'<td data-label="Δ순위" class="num">{esc(_delta_rank_text(r))}</td>'
            f'<td data-label="합의" class="num">{esc(r.consensus)}/6</td>'
            f'<td data-label="괴리 D" class="num">{esc(f"{r.divergence:.1f}" if r.divergence is not None else "N/A")}</td>'
            f'<td data-label="4주 추이">{spark}</td>'
            f'<td data-label="신호"><span class="badge {esc(r.signal)}">{esc(r.signal_label)}</span></td>'
            "</tr>"
        )
    top_table = table_wrap(
        f"""<table class="data drift-table">
      <caption class="small muted" style="text-align:left;">주간 합의 균열 스캔 — 이 업종 상위 {insights.sample_size}곳 · 직전 주(2026-12-13) → 현재 주(2026-12-20) · 점수는 실측, Δ·신호는 CallSlip 자체 계산</caption>
      <thead><tr><th class="num">순위</th><th>업체</th><th class="num">점수</th><th class="num">Δ점수</th><th class="num">Δ순위</th><th class="num">합의</th><th class="num">괴리 D</th><th>4주 추이</th><th>신호</th></tr></thead>
      <tbody>{''.join(top_rows_html)}</tbody>
    </table>"""
    )
    full_note = (
        '\n  <details class="drift-details"><summary>상위 %d곳 전체 스캔 표 보기</summary>%s</details>'
        % (insights.sample_size, top_table)
        if compact
        else top_table
    )
    return f"""
<section class="card product-card" id="consensus-radar" data-drift-radar="consensus-fracture">
  <h2>③ 주간 AI 합의 붕괴 경보 <span class="badge v5">Consensus Drift Radar / Alert</span> <span class="tiny muted">{esc(insights.edition)} · 상위 {esc(insights.sample_size)}곳 스캔</span></h2>
  <div class="radar-top">
    <div class="gauge-box">
      {gauge}
      <div class="tiny muted">카테고리 합의 균열 지수 <strong>{esc(f"{fi:.1f}" if fi is not None else "N/A")}</strong> / 100</div>
    </div>
    <div class="radar-summary">
      <p class="small"><span class="badge fracture">합의 균열 경보 {esc(insights.fracture_count)}</span> <span class="badge watch">주의 관찰 {esc(insights.count_signal('watch'))}</span> <span class="badge rising">확산 급등 {esc(insights.count_signal('rising'))}</span> <span class="badge stable">안정 {esc(insights.count_signal('stable'))}</span></p>
      <p class="small muted">직전 주 대비 점수 −10% 이하 또는 순위 2계단 하락 = <strong>합의 균열 경보</strong>, −3% 이하·1계단 하락 = 주의. 주별 표면별 수치는 API v2에 없어 <strong>점수·순위 드리프트</strong>로 판정하고, 4주 창 matrix의 <strong>표면 쏠림(괴리 지수)·누락 표면</strong>을 함께 봅니다.</p>
      <p class="tiny muted">4주 창: {esc(insights.window_from or '—')} ~ {esc(insights.window_to or '—')} ({esc(insights.weeks or '—')}주) · 원문 링크: {genrank_link(genrank_category_href(insights.category), 'GenRank.com 업종 순위')}</p>
    </div>
  </div>
  <ul class="signal-list">{''.join(sig_html)}</ul>
  {full_note}
</section>"""


def render_indices_card(insights: CategoryInsights | None, sample: tuple[AuditBundle, VerdictResult] | None, *, compact: bool = True) -> str:
    """데이터의 새 쓰임 — 합의 괴리 지수·표면 누락 편향·분위수 스택 바·누락 표."""
    if insights is None:
        return """
<section class="card product-card" id="data-indices">
  <h2>데이터의 새 쓰임 — 교차 통계 <span class="badge v5">Disagreement · Omission · Percentile</span></h2>
  <p class="small muted">교차 통계를 불러오지 못했습니다.</p>
</section>"""
    max_om = insights.max_omission
    bundle = sample[0] if sample else None
    reg_pct = rank_percentile(bundle.regional.rank, bundle.regional.total) if bundle is not None else None
    nat_pct = rank_percentile(bundle.national.rank, bundle.national.total) if (bundle is not None and bundle.national.rank is not None) else None
    nat_label = _pct(nat_pct) if nat_pct is not None else (
        f"N/A (전국 상위 100위 밖 · {bundle.national.total}곳)" if (bundle is not None and bundle.national.total) else "N/A"
    )

    # 1) 스택 바: 상위 5곳 + 한라전기(전국 핀)
    stack_rows = list(insights.top_rows[:5])
    if insights.pinned is not None:
        stack_rows.append(insights.pinned)
    bar_items: list[str] = []
    for r in stack_rows:
        segments = []
        for mid, m, t in r.per_surface:
            tip = f"{charts.surface_short(mid)} {m}/{t}"
            segments.append((charts.surface_css(mid), float(m) if t > 0 else 0.0, tip))
        bar = charts.stack_svg(segments, aria=f"{r.name} 표면별 언급 비중", width=300, height=16)
        rank_text = f"{r.rank}위" if r.rank is not None else "전국 핀"
        d_text = f"{r.divergence:.1f}" if r.divergence is not None else "N/A"
        bar_items.append(
            f'<li class="bar-row"><span class="bar-name"><strong>{esc(r.name)}</strong> <span class="tiny muted">{esc(rank_text)}</span></span>'
            f'<span class="bar-svg">{bar}</span>'
            f'<span class="bar-meta">합의 <strong>{esc(r.consensus)}/6</strong> · 괴리 D <strong>{esc(d_text)}</strong> ({esc(divergence_label(r.divergence))})</span></li>'
        )
    surface_legend = "".join(
        f'<li><span class="swatch {charts.surface_css(c.model_id)}" aria-hidden="true"></span>{esc(charts.surface_short(c.model_id, c.name))}</li>'
        for c in insights.columns
    )

    # 2) 누락 편향 표
    om_rows = []
    for o in insights.omission:
        om_rows.append(
            "<tr>"
            f'<td data-label="AI 표면">{esc(o.name)}</td>'
            f'<td data-label="누락(0언급)" class="num"><strong>{esc(o.zero_count)}/{esc(o.sample)}</strong></td>'
            f'<td data-label="합계" class="num">{esc(o.mentions)}/{esc(o.trials)}</td>'
            f'<td data-label="비율" class="num">{esc(_rate_pct(o.mentions, o.trials))}</td>'
            f'<td data-label="가중치" class="num">{esc(fmt_weight(o.weight, "matrix100")) if o.weight is not None else "—"}</td>'
            "</tr>"
        )
    om_table = table_wrap(
        f"""<table class="data omission-table">
      <caption class="small muted" style="text-align:left;">표면별 누락 편향 — 이 업종 상위 {insights.sample_size}곳 중 mentions=0인 업체 수 (4주 창 {esc(insights.window_from or '—')} ~ {esc(insights.window_to or '—')})</caption>
      <thead><tr><th>AI 표면</th><th class="num">누락(0언급)</th><th class="num">합계 언급/측정</th><th class="num">비율(자체 계산)</th><th class="num">가중치</th></tr></thead>
      <tbody>{''.join(om_rows)}</tbody>
    </table>"""
    )

    # 3) 상위 5곳 누락 사각지대
    blind = insights.top5_omitted
    blind_text = (
        "; ".join(f"{r.name}({r.rank}위) — {', '.join(r.omitted_names)}" for r in blind) if blind else "상위 5곳 중 누락 표면 없음"
    )
    tiles = f"""
  <ul class="receipt-lines">
    <li><span class="rl-k">평균 합의 괴리 지수 D</span><span class="rl-v mono">{esc(f"{insights.mean_divergence:.1f}" if insights.mean_divergence is not None else "N/A")}</span><span class="rl-note">상위 {esc(insights.sample_size)}곳 평균 · 0에 가까울수록 6표면에 고르게 퍼짐</span></li>
    <li><span class="rl-k">가장 많이 누락되는 표면</span><span class="rl-v mono">{esc(max_om.name if max_om else "N/A")}</span><span class="rl-note">{esc(f"상위 {max_om.sample}곳 중 {max_om.zero_count}곳 0언급 · 합계 {max_om.mentions}/{max_om.trials} ({_rate_pct(max_om.mentions, max_om.trials)})" if max_om else "데이터 없음")}</span></li>
    <li><span class="rl-k">전국 분위수 (접수 업체)</span><span class="rl-v mono">{esc(nat_label)}</span><span class="rl-note">카테고리 분위수 = 100 × 순위 / 전체 규모</span></li>
  </ul>"""

    return f"""
<section class="card product-card" id="data-indices" data-indices="disagreement-omission-percentile">
  <h2>데이터의 새 쓰임 — 교차 통계 3종 <span class="badge v5">Disagreement Index · Surface Omission Bias · Percentile</span></h2>
  <p class="small muted">GenRank.com 원본 JSON에는 없는 <strong>합의 괴리 지수(Disagreement / Entropy Index)</strong>, <strong>표면 누락 편향(Surface Omission Bias)</strong>, <strong>카테고리 분위수</strong>를 실측 응답에서만 계산합니다. 데이터가 없는 칸은 숨기지 않고 <code>N/A</code>로 둡니다(허위 수치 0건).</p>
  {tiles}
  <h3>업체별 합의 vs 괴리 — 표면별 언급 비중 스택 바 <span class="tiny muted">상위 5곳 + 한라전기 전국 핀</span></h3>
  <ul class="bar-list">{''.join(bar_items)}</ul>
  <ul class="radar-legend">{surface_legend}</ul>
  <h3>표면 누락 편향 — 최상위권인데 특정 AI에서만 사라지는 사각지대</h3>
  {om_table}
  <p class="small muted"><strong>상위 5곳 누락 사각지대:</strong> {esc(blind_text)}</p>
  <p class="tiny muted">괴리 지수 D = 100 × (1 − H/ln 6), H는 6개 점수 표면의 언급 비중으로 계산한 정규화 엔트로피. 분위수 = 100 × 순위 / 전체 규모. 모두 CallSlip 자체 계산이며 GenRank.com 공식 지표가 아닙니다.</p>
</section>"""


def render_passport_card(bundle: AuditBundle, verdict: VerdictResult, epoch: dict, *, compact: bool = False) -> str:
    """위변조 탐지 공개 검증 패스포트 블록."""
    p_path = passport_path(bundle, verdict, epoch)
    a_path = passport_api_path(bundle, verdict)
    entity_label = bundle.entity.name if bundle.entity else bundle.input.entity
    return f"""
<section class="card product-card passport-card" id="passport" data-passport="{esc(epoch['doc_id'])}">
  <h2>① 위변조 탐지 공개 검증 패스포트 <span class="badge v5">Tamper-Evident AI Claim Passport</span></h2>
  <p class="small muted">이 검증서의 판정·근거 5칸·AI 6표면 수치를 하나의 <strong>SHA-256 봉인 지문</strong>으로 묶었습니다. 같은 주·같은 입력이면 언제 다시 계산해도 같은 해시가 나오고, 데이터나 링크가 한 글자라도 바뀌면 해시가 달라집니다.</p>
  <dl class="passport-grid">
    <dt>발급번호</dt><dd><span class="doc-id">{esc(epoch['doc_id'])}</span></dd>
    <dt>에디션 · 방법론</dt><dd>{esc(bundle.meta.edition)} ({esc(bundle.meta.week_start)}) · v{esc(bundle.meta.methodology_version or LATEST_METHODOLOGY)}</dd>
    <dt>대상</dt><dd>{esc(entity_label)} · {esc(category_display_name(bundle.input.category, bundle.category_name))}{(' · ' + esc(bundle.regional.region_name)) if bundle.regional.region_name else ''}</dd>
    <dt>판정</dt><dd><span class="badge {esc(verdict.verdict)}">{esc(verdict.verdict_label)}</span> {esc(verdict.headline)}</dd>
    <dt>봉인 알고리즘</dt><dd>{esc(epoch['algorithm'])} · payload 정규 JSON(정렬 키·공백 없음) UTF-8</dd>
    <dt>봉인 지문</dt><dd>{render_seal_badge(bundle, verdict, epoch)} <code class="passport-hash" data-seal-full="true">{esc(epoch['seal'])}</code></dd>
    <dt>검증 시점</dt><dd>{esc(fmt_kst(bundle.meta.fetched_at))} <span class="tiny muted">(검증 시각은 봉인 대상에서 제외 — 같은 주면 해시 고정)</span></dd>
  </dl>
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(p_path)}">공개 재검증 패스포트 열기</a>
    <a class="button secondary" href="{esc(a_path)}">봉인 JSON 보기</a>
  </div>
  <p class="tiny muted">봉인 대상: 에디션·방법론·입력(업체·업종·주장·지역·조건 질문)·판정·근거 5칸 상태/값·AI 6표면 언급/측정·순위. 제외: 조회 시각. 재계산: <code>sha256(payload 정규 JSON)</code> → 같은 64자 해시.</p>
</section>"""


def _watch_button(entity: str, slug: str, category: str, url: str, *, label: str | None = None) -> str:
    text = label or f"{entity} 관심 저장"
    return (
        f'<button type="button" class="secondary watch-btn" data-watch-toggle '
        f'data-watch-entity="{esc(entity)}" data-watch-slug="{esc(slug)}" data-watch-category="{esc(category)}" data-watch-url="{esc(url)}" data-watch-label="{esc(text)}">'
        f'☆ {esc(text)}</button>'
    )


def render_watchlist_card(sample: tuple[AuditBundle, VerdictResult] | None, insights: CategoryInsights | None) -> str:
    """관심 업체 워치리스트(localStorage) + 다음 에디션 2026-53 .ics + RFP export."""
    items: list[tuple[str, str, str, str]] = []
    if sample is not None and sample[0].entity is not None:
        b = sample[0]
        items.append(
            (
                b.entity.name,
                b.entity.slug,
                b.input.category,
                _sample_audit_href(b),
            )
        )
    if insights is not None:
        for row in (
            _find_row(insights, slug="wool-enc", name="우일이엔씨"),
            _find_row(insights, slug="soomgo", name="숨고"),
            *insights.top_rows[:2],
        ):
            if row is None or any(name == row.name for name, _, _, _ in items):
                continue
            items.append((row.name, row.slug or row.id, insights.category, f"/b/{insights.category}/{quote(str(row.slug or row.id), safe='')}"))
    buttons = "".join(_watch_button(name, slug, cat, url) for name, slug, cat, url in items[:4])
    rfp_md = rfp_json = ""
    if sample is not None:
        b, v = sample
        base = f"entity={quote(str(b.entity.slug if b.entity else b.input.entity), safe='')}&category={quote(b.input.category, safe='')}&claim={quote(b.input.claim, safe='')}"
        if b.input.region_id:
            base += f"&region={quote(b.input.region_id, safe='')}"
        if b.input.claim_n:
            base += f"&n={b.input.claim_n}"
        if b.input.need:
            base += f"&need={quote(b.input.need, safe='')}"
        rfp_md = f"/api/export/rfp?{base}&format=md"
        rfp_json = f"/api/export/rfp?{base}&format=json"
    export_row = ""
    if rfp_md:
        export_row = f"""
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(rfp_md)}">RFP 첨부용 Markdown</a>
    <a class="button secondary" href="{esc(rfp_json)}">RFP 증빙 JSON</a>
  </div>"""
    return f"""
<section class="card" id="watchlist" data-watchlist-card="1">
  <h2>관심 업체 워치리스트 · 다음 에디션 2026-53 재확인 <span class="badge v5">localStorage · .ics</span></h2>
  <div class="watch-grid">
    <div>
      <h3>관심 업체 저장 <span class="tiny muted">이 기기 브라우저(localStorage)에만 저장 · 서버 전송 없음</span></h3>
      <p class="small muted">☆ 버튼을 누르면 이 기기의 워치리스트에 저장되고, 아래 패널에서 모아 봅니다. 로그인·쿠키·분석 도구는 없습니다.</p>
      <div class="actions-row">{buttons}</div>
      <div class="watch-panel" id="watchlist-panel" data-watchlist-list="sixeyes.watchlist.v1">
        <p class="small muted" id="watchlist-empty">저장한 관심 업체가 없습니다. ★ 버튼을 누르면 여기에 쌓입니다.</p>
        <ul class="watch-list" id="watchlist-items"></ul>
      </div>
    </div>
    <div>
      <h3>2026-53 에디션 재확인 캘린더 알림</h3>
      <p class="small muted">다음 에디션은 <strong>2026-12-27 00:00 KST</strong>에 바뀌고, <strong>2026-12-27 00:30 KST</strong> 이후 같은 입력으로 다시 대조하는 것이 안전합니다(방법론 v7.3 적용 예고).</p>
      <div class="actions-row no-print">
        <a class="button" href="/api/calendar/{esc(NEXT_EDITION)}.ics">2026-53 재확인 .ics 받기</a>
      </div>
      <p class="tiny muted">달력 앱에서 열면 15분 전 알림이 걸립니다. 서버에 일정을 저장하지 않고 파일로만 내려드립니다.</p>
      {export_row}
      <p class="tiny muted">RFP 제출용 검증 첨부 Export — 제안서·계약 품의서 첨부용 Markdown/JSON 모두 같은 SHA-256 봉인과 근거 5칸을 담습니다.</p>
    </div>
  </div>
</section>"""


def render_resilience_strip() -> str:
    """첫 HTML에 노출하는 상태별 폴백 UI 요약(실제 컴포넌트·테스트 증빙 포함)."""
    return f"""
<section class="card resilience-strip" id="state-fallbacks" data-resilience="empty-coldstart-429-5xx">
  <h2>상태별 폴백 UI <span class="badge v5">Empty · Cold start · 429 · 5xx</span> <span class="tiny muted">실제 화면 컴포넌트 — <a href="/resilience">상태별 폴백 데모</a></span></h2>
  <div class="resilience-grid">
    <div class="resilience-card" data-state="empty">
      <h3>① 검색 결과 없음</h3>
      <p class="small muted">업체 이름이 지수에 없으면 빈 화면을 내지 않습니다. 무엇을 다시 확인해야 하는지 안내하고 <strong>예시 1·2·3 바로가기</strong>를 함께 둡니다.</p>
      <p class="tiny"><a href="/audit?entity=%EC%97%86%EB%8A%94%EC%97%85%EC%B2%B4xyz&amp;category=services-home-electrical&amp;claim=national_1st">빈 결과 상태 실제 예시 열기</a></p>
    </div>
    <div class="resilience-card" data-state="cold-start">
      <h3>② 콜드 스타트 지연 안내</h3>
      <p class="small muted">첫 조회가 1~2초 이상 걸릴 때 버튼이 <strong>"조회 중… 잠시만 기다려 주세요"</strong>(aria-busy)로 바뀌고, 스켈레톤 상태 배지를 표시합니다. 대표 예시 3건은 저장본으로 즉시 열립니다.</p>
      <div class="skeleton" aria-hidden="true"><span></span><span></span><span></span></div>
    </div>
    <div class="resilience-card" data-state="rate-limit-minute">
      <h3>③ API 429 — 분당 한도</h3>
      <p class="small muted">"잠시 요청이 몰렸습니다" + <code>Retry-After: 60</code> + <strong>1분 뒤 다시 시도</strong> 안내. 일일 한도 소진("오늘 API 한도를 다 썼습니다 · 내일 00:00(KST)")과 문구·헤더를 분리합니다.</p>
    </div>
    <div class="resilience-card" data-state="server-error">
      <h3>④ API 5xx — 재시도 카드 + 마지막 정상 스냅샷</h3>
      <p class="small muted">502·503이면 재시도 카드와 함께 <strong>마지막 정상 스냅샷(2026-52 · 2026-12-20)</strong>과 예시 바로가기를 보여 줍니다. 실패 번들(entity=None)은 캐시하지 않습니다.</p>
    </div>
  </div>
</section>"""


def render_insight_sections(insights: CategoryInsights | None, sample: tuple[AuditBundle, VerdictResult] | None) -> str:
    """첫 화면 상단 3대 대표 제품 + 워치리스트 + 상태 폴백 스트립."""
    parts: list[str] = []
    parts.append(render_diff_board(insights, sample, compact=True))
    parts.append(render_drift_radar(insights, compact=True))
    parts.append(render_indices_card(insights, sample, compact=True))
    if sample is not None:
        epoch = passport_epoch(sample[0], sample[1])
        parts.append(render_passport_card(sample[0], sample[1], epoch, compact=True))
    parts.append(render_watchlist_card(sample, insights))
    parts.append(render_resilience_strip())
    return "\n".join(parts)


def render_home_sample(bundle: AuditBundle, verdict: VerdictResult, *, insights: CategoryInsights | None = None, epoch: dict | None = None) -> str:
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
      <thead><tr><th>AI 서비스</th><th class="num">언급/측정</th><th class="num">비율(CallSlip 계산)</th><th>원문</th></tr></thead>
      <tbody>{''.join(surf_rows)}</tbody>
    </table>''')}
    <p class="tiny muted">GenRank.com은 횟수만 공개합니다 — 비율은 CallSlip 자체 계산입니다.{excluded_note}</p>"""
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
    epoch = epoch or passport_epoch(bundle, verdict)
    passport_strip = f"""
  <div class="passport-strip" id="passport-seal" data-seal="{esc(epoch['seal'])}">
    {render_seal_badge(bundle, verdict, epoch, compact=True)}
    <span class="tiny">{render_passport_links(bundle, verdict, epoch)}</span>
    <span class="tiny muted">검증 시점 {esc(fmt_kst(bundle.meta.fetched_at))} · 에디션 {esc(edition)} · 봉인 대상: 에디션·입력·판정·근거 5칸·AI 6표면 수치</span>
  </div>"""
    radar_html = render_sample_radar(bundle, verdict, insights)
    rfp_base = urlencode(
        {
            "entity": (entity.slug if entity else inp.entity),
            "category": inp.category,
            "claim": inp.claim,
            **({"region": inp.region_id} if inp.region_id else {}),
            **({"n": str(inp.claim_n)} if inp.claim_n else {}),
            **({"need": inp.need} if inp.need else {}),
        }
    )
    sample_slug = entity.slug if entity else inp.entity
    watch_btn = _watch_button(entity_label, str(sample_slug), inp.category, audit_href)
    return f"""
<section class="card sample-card" id="sample-report" aria-labelledby="sample-title">
  <div class="sample-top">
    <h2 id="sample-title">{esc(edition)} / v{esc(methodology)} 실측 샘플 검증서 <span class="badge {esc(verdict.verdict)}">{esc(verdict.verdict_label)}</span></h2>
    {sample_badge}
  </div>
  {passport_strip}
  <p class="small" style="margin:4px 0 8px;"><strong>{esc(entity_label)}</strong> · {esc(category_label)}{(' · ' + esc(region_name)) if region_name else ''} · 발급번호 <span class="doc-id">{esc(verdict.doc_id)}</span> · 측정 주 {esc(edition)} ({esc(week_start)}) · 방법론 v{esc(methodology)}</p>
  <div class="claim-box sample-claim">
    <div class="claim-title small">접수한 주장</div>
    <p class="claim-line"><strong>{esc(verdict.claim_sentence)}</strong> — {esc(verdict.headline)}</p>
    <p class="verdict-reason small">{esc(verdict.reason)}</p>
  </div>
  {claim_vs_table}
  {surfaces_html}
  {radar_html}
  <p class="tiny muted">원문: {links_line} · 조회 {esc(fmt_kst(bundle.meta.fetched_at))}</p>
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(audit_href)}">이 샘플 검증서 전체 열기</a>
    <a class="button secondary" href="/api/export/rfp?{esc(rfp_base)}&amp;format=md">RFP 첨부용 Markdown</a>
    <a class="button secondary" href="/api/export/rfp?{esc(rfp_base)}&amp;format=json">RFP 증빙 JSON</a>
    <a class="button secondary" href="/api/calendar/{esc(NEXT_EDITION)}.ics">2026-53 재확인 .ics</a>
    {watch_btn}
  </div>
  {followup_block(bundle, verdict, compact=True)}
  <p class="small muted">판정·비율·근거 5칸은 CallSlip이 계산한 것이며 GenRank.com 공식 견해가 아닙니다. 출처: GenRank.com</p>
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
    insights: CategoryInsights | None = None,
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
        sample_html = render_home_sample(sample[0], sample[1], insights=insights)
    else:
        sample_html = f"""
<section class="card sample-card" id="sample-report" aria-labelledby="sample-title">
  <div class="sample-top">
    <h2 id="sample-title">{esc(LATEST_EDITION)} / v{esc(LATEST_METHODOLOGY)} 실측 샘플 검증서</h2>
    <span class="badge sample-badge">현재 보고 계신 화면은 {esc(LATEST_EDITION)} / v{esc(LATEST_METHODOLOGY)} 실측 샘플입니다</span>
  </div>
  <p class="small muted">샘플을 지금 불러오지 못했습니다. 아래 예시 1 버튼으로 같은 검증서를 바로 열 수 있습니다.</p>
  <p class="actions-row no-print"><a class="button secondary" href="{esc(ex1)}">예시 1 · 우일이엔씨 · 전국 1위 주장 열기</a></p>
</section>"""

    insight_sections = render_insight_sections(insights, sample)

    body = f"""
<section class="card hero hero-compact">
  <div>{mode_badge(mode)} <span class="badge">측정 주 {esc(LATEST_EDITION)} · 방법론 v{esc(LATEST_METHODOLOGY)}</span> <span class="tiny muted">출처: GenRank.com · 로그인 없음</span></div>
  <h1>협력업체가 보낸 "AI 추천 1위", 사실일까요?</h1>
  <p>업체 이름과 업종을 넣으면, 여섯 개 AI 서비스가 실제로 각각 무엇을 말했는지 대조해 한 장의 검증서로 만들어 드립니다.</p>
  <p class="hero-products no-print"><span class="tiny muted">v5 대표 제품 3종:</span> <a href="#passport">① 위변조 탐지 공개 검증 패스포트</a> · <a href="#diff-board">② 경쟁사 주장 맞대결 Diff 보드</a> · <a href="#consensus-radar">③ 주간 AI 합의 붕괴 경보</a> <span class="tiny muted">— 2026-52 실측 수치로 바로 계산</span></p>
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(ex1)}">예시 1 · 우일이엔씨 · 전국 1위 주장</a>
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
  <p id="coldstart-status" class="small muted" data-state="cold-start" hidden aria-live="polite">조회 중… 첫 조회는 1~2초 걸릴 수 있습니다. 대표 예시 3건은 저장본으로 즉시 열립니다.</p>
  <p class="small muted" style="margin-top:10px;">지수는 매주 일요일 00:00(KST)에 바뀝니다 · 계정·쿠키·분석 도구 없음</p>
</form>
{sample_html}
</div>
{insight_sections}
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
    epoch = passport_epoch(bundle, verdict)
    p_path = passport_path(bundle, verdict, epoch)
    a_path = passport_api_path(bundle, verdict)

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
    <h1>CallSlip · AI 추천 주장 검증서</h1>
    <div class="doc-id">발급번호 {esc(verdict.doc_id)}</div>
    <div class="passport-strip" data-seal="{esc(epoch['seal'])}">{render_seal_badge(bundle, verdict, epoch, compact=True)} <span class="tiny">{render_passport_links(bundle, verdict, epoch)}</span></div>
  </div>
  <div class="small" style="text-align:right;">
    {' '.join(top_badges)}<br>
    <span class="muted">원문: <a href="{esc(region_link(bundle))}" target="_blank" rel="noopener">GenRank.com {esc(inp.category)}</a>{entity_source_html} · 조회 {esc(fmt_kst(bundle.meta.fetched_at))}</span>
  </div>
</header>
"""

    # --- v5: 검색 결과 없음 빈 상태 -------------------------------------
    empty_state = ""
    if bundle.not_found or (entity is None and not bundle.needs_choice):
        empty_state = f"""
<section class="card empty-state" data-state="empty">
  <h2>검색 결과 없음 <span class="tiny muted">이 이름의 업체를 GenRank.com 한국어 지수에서 찾지 못했습니다</span></h2>
  <p class="small">철자를 다시 확인하거나, 업체가 제시한 공식 상호·업종을 바짝 다시 물어보세요. 아래 예시로 화면을 바로 확인할 수도 있습니다.</p>
  <div class="actions-row no-print">
    <a class="button secondary" href="/">업체 이름 다시 검색</a>
    <a class="button secondary" href="/audit?entity=%EC%9A%B0%EC%9D%BC%EC%9D%B4%EC%97%94%EC%94%A8&amp;category=services-home-electrical&amp;claim=national_1st">예시 1 · 우일이엔씨 · 전국 1위 주장</a>
    <a class="button secondary" href="/audit?entity=%EC%88%A8%EA%B3%A0&amp;category=services-home-electrical&amp;claim=national_1st">예시 2 · 숨고 · 전국 1위 기준선</a>
  </div>
  <p class="tiny muted">빈 결과일 때도 무엇을 다시 확인해야 하는지 안내하고, 예시 바로가기를 함께 둡니다.</p>
</section>"""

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
    <div class="small" style="font-weight:700;">CallSlip 판정</div>
    <div class="verdict-label">{esc(verdict.verdict_label)}</div>
    <div class="verdict-headline">{esc(verdict.headline)}</div>
    <p class="verdict-reason">{esc(verdict.reason)}</p>
  </div>
  <p class="small muted">리포트가 아니라 결정적 규칙 기반 판정서입니다 — 빈칸 근거는 숨기지 않고 표시하며, 업체 확인 체크리스트와 발급번호를 남깁니다. 판정은 결정적 규칙으로 계산한 CallSlip의 자체 판정이며 GenRank.com 공식 견해가 아닙니다.</p>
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
        surf_div = divergence_index([i.mentions for i in surfaces.items])
        omitted_surfaces = [i.name for i in surfaces.items if i.trials > 0 and i.mentions == 0]
        nat_pct = rank_percentile(national.rank, national.total)
        reg_pct = rank_percentile(regional.rank, regional.total) if (regional.measured and regional.rank is not None) else None
        diagnosis_html = (
            '<div class="diagnosis-strip">'
            f'<span><strong>합의 괴리 지수 D</strong> {esc(f"{surf_div:.1f} ({divergence_label(surf_div)})" if surf_div is not None else "N/A")}</span>'
            f'<span><strong>누락 표면</strong> {esc(", ".join(omitted_surfaces) if omitted_surfaces else "없음")}</span>'
            f'<span><strong>분위수</strong> 전국 {esc("상위 " + _pct(nat_pct) if nat_pct is not None else "N/A")}'
            + (f' · {esc(region_name or "지역")} 상위 {esc(_pct(reg_pct))}' if reg_pct is not None else "")
            + '</span></div>'
        )
        surfaces_block = f"""
<section class="card">
  <h2>2. AI 서비스별 차이 <span class="tiny muted">6개 점수 표면</span></h2>
  {window_note}
  {diagnosis_html}
  {table_wrap(f'<table class="data">\n    <thead><tr><th>AI 서비스</th><th class="num">언급/측정</th><th class="num">비율</th><th>원문</th></tr></thead>\n    <tbody>{"".join(surface_rows)}</tbody>\n  </table>')}
  {excluded_note}
  {weight_scale_note}
  <p class="tiny muted">GenRank.com은 횟수(counts)만 공개합니다 — 비율은 CallSlip 자체 계산입니다. AI 서비스 이름과 가중치는 응답의 표면 값을 그대로 표시합니다. 괴리 지수·누락 표면·분위수도 CallSlip 자체 계산입니다.</p>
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
    <li>이 검증서의 판정과 "자체 계산" 표시는 CallSlip이 만든 것이며 GenRank.com의 공식 견해가 아닙니다.</li>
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

    export_params = {
        "entity": entity.slug if entity else inp.entity,
        "category": inp.category,
        "claim": inp.claim,
    }
    if inp.region_id:
        export_params["region"] = inp.region_id
    if inp.claim_n:
        export_params["n"] = str(inp.claim_n)
    if inp.need:
        export_params["need"] = inp.need
    if inp.week:
        export_params["week"] = inp.week
    export_base = urlencode(export_params)
    watch_btn = _watch_button(entity_label, str(entity.slug if entity else inp.entity), inp.category, share_url)
    passport_section = render_passport_card(bundle, verdict, epoch, compact=True)

    footer = f"""
<section class="card">
  <div class="actions-row no-print">
    <button type="button" onclick="window.print()">인쇄 / PDF</button>
    <button type="button" class="secondary" data-copy-link data-share-url="{esc(share_url)}">링크 복사</button>
    <button type="button" class="secondary" {docket_attrs}>이 기기 대장에 저장</button>
    <a class="button secondary" href="/api/export/rfp?{esc(export_base)}&amp;format=md">RFP 첨부용 Markdown</a>
    <a class="button secondary" href="/api/export/rfp?{esc(export_base)}&amp;format=json">RFP 증빙 JSON</a>
    <a class="button secondary" href="/api/calendar/{esc(NEXT_EDITION)}.ics">2026-53 재확인 .ics</a>
    {watch_btn}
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
  <p class="tiny muted">GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도를 나타내며 제품·서비스 품질이나 판매 순위가 아닙니다. 이 검증서는 CallSlip이 발급한 것이며 GenRank.com의 공식 견해가 아닙니다.</p>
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

원자료(순위·점수·횟수)는 GenRank.com API v2 응답 값 그대로이며, 비율·근거 5칸·판정만 CallSlip 자체 계산입니다.
공유 링크: {esc(share_url)}</pre>
  </details>
</section>"""

    body = f"""
<article class="report" id="report">
{header}
{empty_state}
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
{passport_section}
{followup_block(bundle, verdict)}
{footer}
</article>
"""
    body_attrs = f'data-current-week="{esc(week_start)}" data-current-edition="{esc(edition)}"'
    report_desc = (
        f"{entity_label} · {category_label}"
        + (f" · {region_name}" if region_name else "")
        + f" · 주장: {claim_text} → CallSlip 판정 {verdict.verdict_label}. {verdict.headline}"
        f" GenRank.com 한국어 지수 측정 주 {edition}({week_start}) · 방법론 v{methodology} · 출처: GenRank.com"
    )[:300]
    report_jsonld = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"CallSlip 검증서 · {entity_label} · {claim_text}",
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
            "name": "검증 대장 — CallSlip",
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
    <li><strong>결정적 규칙 기반 판정서</strong> — 확인됨 / 조건부 / 명부 내 정확 일치 미확인 / 대조 불가를 LLM 추측 없이 숫자에서만 계산합니다.</li>
    <li><strong>빈칸 근거</strong> — 근거 5칸(순위·꾸준함·AI 합의·근거 출처·조건 일치)에서 없는 근거는 숨기지 않고 빈칸으로 표시합니다.</li>
    <li><strong>업체 확인 체크리스트</strong> — 계약 품의 전에 업체에 물어볼 질문과 확인 항목을 검증서에 남깁니다.</li>
    <li><strong>발급번호</strong> — 측정 주·방법론·발급번호로 같은 입력이면 같은 문서를 다시 열 수 있습니다.</li>
  </ul>
  <h2>데이터 원칙</h2>
  <ul class="notes">
    <li>원자료(순위·점수·횟수)는 GenRank.com API v2 응답 값을 변형 없이 표시합니다.</li>
    <li>비율·근거 5칸·최종 판정만 CallSlip이 계산하며 "자체 계산"으로 표시합니다.</li>
    <li>지역 지수는 전국 지수와 별개이며 더하지 않습니다.</li>
    <li>순위는 AI 답변에서 브랜드가 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다.</li>
    <li>API 키는 서버 환경변수에만 두고, 화면·저장소·브라우저에 내보내지 않습니다. 로그인·쿠키·분석 도구를 쓰지 않습니다.</li>
    <li>검증 대장은 이 기기의 브라우저에만 저장됩니다.</li>
  </ul>
  <h2>용어</h2>
  <div class="table-wrap"><table class="data">
    <thead><tr><th>용어</th><th>뜻</th></tr></thead>
    <tbody>
      <tr><td data-label="용어">측정 주 / 에디션</td><td data-label="뜻">일요일 00:00(KST)에 시작하는 GenRank.com의 주간 판 (예: 2026-52 = 2026-12-20 에디션)</td></tr>
      <tr><td data-label="용어">표면(AI 서비스)</td><td data-label="뜻">GPT-6 Luna · Naver AI Briefing · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Tab 6곳. 응답의 model_id를 2026-52 정식 표면명으로 통일해 표시</td></tr>
      <tr><td data-label="용어">mentions / trials</td><td data-label="뜻">해당 AI 서비스가 받은 답변 중 브랜드를 언급한 답변 수 / 측정한 답변 수</td></tr>
      <tr><td data-label="용어">근거 5칸</td><td data-label="뜻">순위 · 꾸준함 · AI 합의 · 근거 출처 · 조건 일치</td></tr>
      <tr><td data-label="용어">판정</td><td data-label="뜻">확인됨 / 조건부 / 명부 내 정확 일치 미확인 / 대조 불가 — 결정적 규칙으로 계산</td></tr>
    </tbody>
  </table></div>
  <h2>한도</h2>
  <p class="small muted">개발 트랙 한도: 평일 분 30 · 일 1,000 · 월 10,000 (일요일 KST는 분 10 · 일 100, 월 10,000 유지). 상향 기한은 2027-01-19 KST까지이며 이후에는 기본 키 한도(분 10 · 일 100 · 월 1,000)로 동작합니다.</p>
  <p class="small muted">CallSlip 내부 안전 상한: 평일 분 28회 · 일요일 분 8회. 대표 예시 3건은 기동 시 미리 계산해 둔 저장본으로 열여 한도와 무관하게 볼 수 있습니다. 내부 상한에 걸리면 "잠시 요청이 몰렸습니다" 안내와 함께 1분 뒤 다시 시도하게 합니다.</p>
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
            "name": "원칙·용어 — CallSlip",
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
        og_image_path=f"/og/c/{category}.png",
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
        og_image_path=f"/og/q/{question.slug}.png",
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
    <p class="small muted">합의 {esc(surfaces.consensus_count)}/6곳 · 합계 {esc(surfaces.total_mentions)}/{esc(surfaces.total_trials)} · 비율은 CallSlip 자체 계산</p>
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
  <p class="tiny muted">GenRank.com은 횟수(counts)만 공개합니다 — 비율은 CallSlip 자체 계산입니다.</p>
</section>
<section class="card">
  <h2>상위 질문</h2>
  {tq_html}
  <p class="small"><a href="/?category={esc(category)}">이 업종에서 업체 검증서 만들기</a> · <a href="{esc(genrank_category_url)}" target="_blank" rel="noopener">GenRank.com 업종 순위 보기</a></p>
</section>
{co_html}
<section class="card">
  <p class="small"><strong><a href="{GENRANK_URL}" target="_blank" rel="noopener">출처: GenRank.com</a></strong> · 측정 주 {esc(edition)} ({esc(week_start)}) · 방법론 v{esc(methodology)} · 조회 {esc(fmt_kst(bundle.meta.fetched_at))}</p>
  <p class="tiny muted">이 페이지는 CallSlip이 GenRank.com API v2 응답을 정리한 것이며 GenRank.com의 공식 견해가 아닙니다.</p>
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
        og_type="article",
        og_image_path=f"/og/b/{quote(str(entity_slug), safe='')}.png",
    )


# --- 오류 ---------------------------------------------------------------
def render_error(
    title: str,
    message: str,
    *,
    mode: str,
    status: int = 400,
    snapshot: dict[str, Any] | None = None,
    state: str | None = None,
) -> str:
    """오류 페이지. 429·5xx에는 재시도 카드 + 마지막 정상 스냅샷 + 예시 바로가기를 함께 둔다."""
    fallback_html = ""
    if snapshot is not None or status in {429, 502, 503}:
        snap = snapshot or {}
        snap_bits: list[str] = []
        if snap.get("week_start"):
            snap_bits.append(f"{snap.get('edition', '')} ({snap.get('week_start')})")
        if snap.get("fetched_at"):
            snap_bits.append(f"마지막 조회 {snap.get('fetched_at')}")
        snap_text = " · ".join(snap_bits) if snap_bits else "2026-52 (2026-12-20)"
        state_attr = state or ("rate-limit" if status == 429 else "server-error")
        fallback_html = f"""
  <section class="fallback-card" data-state="{esc(state_attr)}">
    <h2>지금 할 수 있는 것 <span class="tiny muted">재시도 카드 · 마지막 정상 스냅샷</span></h2>
    <p class="small"><strong>마지막 정상 스냅샷:</strong> {esc(snap_text)} — 대표 예시 3건은 저장본으로 계속 열립니다.</p>
    <div class="actions-row no-print">
      <a class="button" href="/">처음 화면으로</a>
      <a class="button secondary" href="/audit?entity=%EC%9A%B0%EC%9D%BC%EC%9D%B4%EC%97%94%EC%94%A8&amp;category=services-home-electrical&amp;claim=national_1st">예시 1 · 우일이엔씨</a>
      <a class="button secondary" href="/audit?entity=%EC%88%A8%EA%B3%A0&amp;category=services-home-electrical&amp;claim=national_1st">예시 2 · 숨고 · 전국 1위 기준선</a>
      <a class="button secondary" href="/api/health">/api/health 한도 확인</a>
    </div>
    <p class="tiny muted">실패한 번들(entity=None)은 캐시하지 않아, 다음 시도에서 정상 응답으로 바로 복구됩니다.</p>
  </section>"""
    body = f"""
<section class="card">
  <h1>{esc(title)}</h1>
  <div class="error-box" role="alert">{esc(message)}</div>
  {fallback_html}
  <p class="actions-row"><a class="button" href="/">처음으로 돌아가기</a></p>
  <p class="tiny muted">오류 코드: HTTP {esc(status)}</p>
</section>"""
    return layout(title, body, mode=mode, active="home", noindex=True, path=None)


# --- v5: 공개 재검증 패스포트 페이지 ---------------------------------------
PASSPORT_DESCRIPTION = (
    "CallSlip AI 추천 주장 검증서의 위변조 탐지 공개 검증 패스포트 — 발급번호·에디션·입력·판정·근거 5칸·"
    "AI 6표면 수치를 SHA-256 해시로 봉인하고, 같은 주·같은 입력이면 다시 계산해 같은 해시가 나오는지 검증합니다. "
    f"측정 주 {LATEST_EDITION} · 출처: GenRank.com."
)


def render_passport_page(
    bundle: AuditBundle,
    verdict: VerdictResult,
    epoch: dict,
    *,
    mode: str,
    h: str | None = None,
    verification: str = "none",
) -> str:
    entity_label = bundle.entity.name if bundle.entity else bundle.input.entity
    cat_label = category_display_name(bundle.input.category, bundle.category_name)
    audit_href = _sample_audit_href(bundle)
    if verification == "match":
        verify_box = '<div class="verify-box match" data-verify="match"><strong>봉인 일치</strong> — 링크의 지문과 다시 계산한 SHA-256 해시가 같습니다. 데이터가 바뀌지 않았습니다.</div>'
        verify_short = "봉인 일치"
    elif verification == "mismatch":
        verify_box = '<div class="verify-box mismatch" data-verify="mismatch" role="alert"><strong>봉인 불일치</strong> — 링크의 지문과 다시 계산한 해시가 다릅니다. 데이터가 갱신되었거나 링크의 <code>h</code> 값이 변조되었습니다. 아래 새 해시와 발급번호를 확인하세요.</div>'
        verify_short = "봉인 불일치"
    else:
        verify_box = '<div class="verify-box none" data-verify="none"><strong>재검증</strong> — 아래 정규 JSON을 정렬 키·공백 없이 UTF-8로 직렬화해 SHA-256을 계산하면 같은 해시가 나와야 합니다.</div>'
        verify_short = "지문 없음"

    other_params = {
        "claim": bundle.input.claim,
    }
    if bundle.input.claim_n:
        other_params["n"] = str(bundle.input.claim_n)
    if bundle.input.region_id:
        other_params["region"] = bundle.input.region_id
    if bundle.input.need:
        other_params["need"] = bundle.input.need
    api_query = urlencode(other_params)
    json_href = f"/api/passport/{epoch['doc_id']}.json?{api_query}"
    rfp_query = dict(other_params)
    rfp_query["entity"] = bundle.entity.slug if bundle.entity else bundle.input.entity
    rfp_query["category"] = bundle.input.category
    md_href = f"/api/export/rfp?{urlencode(rfp_query)}&format=md"
    ics_href = f"/api/calendar/{NEXT_EDITION}.ics"

    body = f"""
<section class="card passport-page" data-passport="{esc(epoch['doc_id'])}" data-verification="{esc(verification)}">
  <div>{mode_badge(mode)} <span class="badge v5">Tamper-Evident AI Claim Passport</span> <span class="badge">측정 주 {esc(bundle.meta.edition)} · 방법론 v{esc(bundle.meta.methodology_version or LATEST_METHODOLOGY)}</span></div>
  <h1>공개 검증 패스포트 <span class="tiny muted">{esc(entity_label)} · {esc(cat_label)}</span></h1>
  <p class="small muted">이 페이지는 검증서에 찍힌 SHA-256 봉인을 누구나 다시 계산해 대조할 수 있게 공개한 재검증용 문서입니다. 같은 주·같은 입력이면 같은 해시가 나옵니다.</p>
  {verify_box}
  <dl class="passport-grid">
    <dt>발급번호</dt><dd><span class="doc-id">{esc(epoch['doc_id'])}</span></dd>
    <dt>판정</dt><dd><span class="badge {esc(verdict.verdict)}">{esc(verdict.verdict_label)}</span> {esc(verdict.headline)}</dd>
    <dt>봉인 알고리즘</dt><dd>{esc(epoch['algorithm'])} · canonical JSON(정렬 키·공백 없음) UTF-8</dd>
    <dt>링크 지문 (h)</dt><dd>{esc(h) if h else '— (지문 없이 열림)'}</dd>
    <dt>다시 계산한 봉인</dt><dd>{render_seal_badge(bundle, verdict, epoch)} <code class="passport-hash" id="passport-seal-full" data-seal-full="true">{esc(epoch['seal'])}</code></dd>
    <dt>검증 시점</dt><dd>{esc(fmt_kst(bundle.meta.fetched_at))} <span class="tiny muted">(검증 시각은 봉인 대상에서 제외)</span></dd>
    <dt>에디션</dt><dd>{esc(bundle.meta.edition)} ({esc(bundle.meta.week_start)}) · 방법론 v{esc(bundle.meta.methodology_version or LATEST_METHODOLOGY)}</dd>
    <dt>출처</dt><dd><a href="{GENRANK_URL}" target="_blank" rel="noopener">출처: GenRank.com</a> · 한국어 지수 API v2</dd>
  </dl>
  <h2>봉인 대상 정규 JSON <span class="tiny muted">이 문자열 그대로 SHA-256 → {esc(epoch['seal_short'])}</span></h2>
  <pre id="passport-canonical" class="canonical-json">{esc(epoch['canonical_json'])}</pre>
  <div class="actions-row no-print">
    <button type="button" class="secondary" data-passport-verify data-verify-target="passport-verify-result">브라우저에서 해시 다시 계산</button>
    <a class="button secondary" href="{esc(json_href)}">봉인 JSON 내려받기</a>
    <a class="button secondary" href="{esc(audit_href)}">검증서 전체 보기</a>
    <a class="button secondary" href="{esc(md_href)}">RFP 첨부용 Markdown</a>
    <a class="button secondary" href="{esc(ics_href)}">{esc(NEXT_EDITION)} 재확인 .ics</a>
  </div>
  <p id="passport-verify-result" class="small" hidden aria-live="polite"></p>
  <p class="tiny muted">브라우저 계산은 Web Crypto(<code>crypto.subtle.digest('SHA-256')</code>)로 이 페이지 안에서만 하고, 어느 서버로도 보내지 않습니다. 서버 계산: <code>sha256(정규 JSON UTF-8)</code>.</p>
  <p class="tiny muted">봉인 대상: 에디션·방법론·입력·판정·근거 5칸 상태/값·AI 6표면 언급/측정·순위. 제외: 조회 시각. 판정·비율·봉인은 CallSlip 자체 계산이며 GenRank.com 공식 견해가 아닙니다.</p>
</section>"""
    return layout(
        f"공개 검증 패스포트 · {entity_label}",
        body,
        mode=mode,
        active="board",
        description=PASSPORT_DESCRIPTION,
        path=f"/passport/{epoch['doc_id']}",
        jsonld={
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": f"CallSlip 공개 검증 패스포트 · {entity_label}",
            "description": PASSPORT_DESCRIPTION,
            "dateModified": bundle.meta.week_start,
            "inLanguage": "ko",
            "mainEntityOfPage": f"{PUBLIC_BASE_URL}/passport/{epoch['doc_id']}",
            "isPartOf": _webapp_ref(),
        },
    )


# --- v5: 비교 보드 페이지 ----------------------------------------------------
BOARD_DESCRIPTION = (
    "CallSlip 비교 보드 — 같은 업종에서 '1위'를 주장하는 업체들의 AI 6표면 합의 구조를 육각 레이더와 "
    "Head-to-Head Diff 표로 맞대결하고, 주간 합의 균열 신호(점수·순위 드리프트), 합의 괴리 지수, "
    f"표면 누락 편향, 카테고리 분위수를 실측 2026-52 데이터에서 계산합니다. 출처: GenRank.com."
)


def render_board_page(insights: CategoryInsights | None, sample: tuple[AuditBundle, VerdictResult] | None, *, mode: str) -> str:
    epoch = passport_epoch(sample[0], sample[1]) if sample else None
    passport_links = ""
    if sample is not None and epoch is not None:
        passport_links = f"""
  <p class="small">샘플 패스포트: <a href="{esc(passport_path(sample[0], sample[1], epoch))}">공개 재검증 페이지</a> · <a href="{esc(passport_api_path(sample[0], sample[1]))}">봉인 JSON</a> · <span class="doc-id">{esc(epoch['doc_id'])}</span> · SHA-256 <code>{esc(epoch['seal_short'])}</code></p>"""
    body = f"""
<section class="card hero hero-compact">
  <div>{mode_badge(mode)} <span class="badge">측정 주 {esc(LATEST_EDITION)} · 방법론 v{esc(LATEST_METHODOLOGY)}</span> <span class="badge v5">v5 비교 보드</span> <span class="tiny muted">출처: GenRank.com · 로그인 없음</span></div>
  <h1>맞대결 Diff 보드 · 주간 AI 합의 붕괴 레이더</h1>
  <p>한 업종의 실측 응답을 교차 계산해 <strong>주장 맞대결</strong>, <strong>합의 균열 신호</strong>, <strong>표면 누락 편향</strong>, <strong>합의 괴리 지수</strong>를 한 화면에 정리했습니다. 모든 수치는 실측 응답에서만 계산하며 데이터가 없으면 <code>N/A</code>로 둡니다.</p>
  {passport_links}
</section>
{render_diff_board(insights, sample, compact=False)}
{render_drift_radar(insights, compact=False)}
{render_indices_card(insights, sample, compact=False)}
{render_passport_card(sample[0], sample[1], epoch, compact=True) if (sample is not None and epoch is not None) else ''}
{render_resilience_strip()}
<p class="small muted">출처: GenRank.com · 측정 주 {esc(LATEST_EDITION)} 기준 · CallSlip 자체 계산이며 GenRank.com 공식 견해가 아닙니다.</p>
"""
    return layout(
        "비교 보드 — 맞대결 Diff · 합의 균열 레이더",
        body,
        mode=mode,
        active="board",
        description=BOARD_DESCRIPTION,
        path="/board",
        jsonld={
            "@context": "https://schema.org",
            "@type": "CollectionPage",
            "name": "CallSlip 비교 보드",
            "description": BOARD_DESCRIPTION,
            "url": f"{PUBLIC_BASE_URL}/board",
            "inLanguage": "ko",
            "isPartOf": _webapp_ref(),
        },
    )


# --- v5: 상태별 폴백 데모 페이지 ---------------------------------------------
RESILIENCE_DESCRIPTION = (
    "CallSlip 상태별 폴백 UI — 검색 결과 없음(빈 상태 + 예시 바로가기), 콜드 스타트 지연 안내(스켈레톤·상태 배지), "
    "API 429 분당/일일 한도 분리, 5xx 재시도 카드 + 마지막 정상 스냅샷, 실패 번들(entity=None) 캐시 방지를 실제 컴포넌트로 보여 줍니다."
)


def render_resilience_page(*, mode: str) -> str:
    body = f"""
<section class="card">
  <div>{mode_badge(mode)} <span class="badge v5">Resilience & Fallbacks</span> <span class="badge">측정 주 {esc(LATEST_EDITION)}</span></div>
  <h1>상태별 폴백 UI <span class="tiny muted">빈 결과 · 지연 · 429 · 5xx</span></h1>
  <p class="small muted">오류마다 같은 화면을 보여 주지 않습니다. 지금 무엇이 문제이고, 지금 무엇을 볼 수 있는지(마지막 정상 스냅샷·예시 저장본)를 상태별로 나눠 안내합니다.</p>

  <h2>① 검색 결과 없음 (Empty state)</h2>
  <div class="fallback-card" data-state="empty">
    <h3>검색 결과 없음 — 이 이름의 업체를 찾지 못했습니다</h3>
    <p class="small">철자를 다시 확인하거나, 업체가 제시한 공식 상호·업종을 확인하세요.</p>
    <div class="actions-row">
      <a class="button secondary" href="/">업체 이름 다시 검색</a>
      <a class="button secondary" href="/audit?entity=%EC%9A%B0%EC%9D%BC%EC%9D%B4%EC%97%94%EC%94%A8&amp;category=services-home-electrical&amp;claim=national_1st">예시 1 · 우일이엔씨</a>
      <a class="button secondary" href="/audit?entity=%EC%88%A8%EA%B3%A0&amp;category=services-home-electrical&amp;claim=national_1st">예시 2 · 숨고 · 전국 1위 기준선</a>
      <a class="button secondary" href="/audit?entity=%EC%97%86%EB%8A%94%EC%97%85%EC%B2%B4xyz&amp;category=services-home-electrical&amp;claim=national_1st">예시 3 · 없는 업체</a>
    </div>
  </div>

  <h2>② 콜드 스타트 지연 안내 (Cold start)</h2>
  <div class="fallback-card" data-state="cold-start">
    <p class="small">첫 조회가 1~2초 이상 걸리면 제출 버튼이 <strong>"조회 중… 잠시만 기다려 주세요"</strong>로 바뀌고 <code>aria-busy="true"</code>가 붙습니다. 대표 예시 3건은 기동 시 미리 계산한 저장본으로 즉시 열립니다.</p>
    <div class="skeleton" aria-hidden="true"><span></span><span></span><span></span></div>
    <p class="tiny muted">스켈레톤은 CSS만으로 그리며 JavaScript 없이도 상태 배지가 보입니다. <a href="/audit?entity=%EC%9A%B0%EC%9D%BC%EC%9D%B4%EC%97%94%EC%94%A8&amp;category=services-home-electrical&amp;claim=national_1st">저장본 바로 열기 (예시 1)</a></p>
  </div>

  <h2>③ API 429 — 분당 한도와 일일 한도 분리</h2>
  <div class="fallback-grid">
    <div class="fallback-card" data-state="rate-limit-minute">
      <h3>분당 한도 (MINUTE_CAP)</h3>
      <p class="small">"잠시 요청이 몰렸습니다" · <code>Retry-After: 60</code> · "잠시 후 1분 뒤 다시 시도해 주세요" · HTTP 429. 일일 한도 문구("내일 00:00")는 나오지 않습니다.</p>
    </div>
    <div class="fallback-card" data-state="rate-limit-day">
      <h3>일일·월 한도 (QUOTA_EXCEEDED)</h3>
      <p class="small">"오늘 API 한도를 다 썼습니다" · "내일 00:00(KST) 이후 다시 열립니다" · HTTP 429 · <code>Retry-After</code> 없음. 1분 뒤 재시도 문구와 분리되어 있습니다.</p>
    </div>
  </div>

  <h2>④ API 5xx — 재시도 카드 + 마지막 정상 스냅샷</h2>
  <div class="fallback-card" data-state="server-error">
    <p class="small">502·503이면 "지금 GenRank.com 데이터를 불러오지 못했습니다" 안내와 함께 <strong>재시도 카드</strong>, <strong>마지막 정상 스냅샷(2026-52 · 2026-12-20)</strong>, 예시 바로가기, <code>/api/health</code> 한도 확인 링크를 보여 줍니다.</p>
  </div>

  <h2>⑤ 실패 번들(entity=None) 캐시 방지</h2>
  <div class="fallback-card" data-state="cache-guard">
    <p class="small">업체 검색이 일시 실패해 <code>entity=None</code>으로 끝난 번들은 예시·인사이트 캐시에 저장하지 않습니다. 진짜 "찾을 수 없음(ENTITY_NOT_FOUND)"만 캐시하고, 일시 실패는 다음 요청에서 다시 조회해 정상 응답으로 복구됩니다. 회귀 테스트: <code>tests/test_v5_patch.py</code>.</p>
  </div>

  <h2>증빙 (코드·테스트)</h2>
  <ul class="notes">
    <li><code>sixeyes/web/app.py</code> — <code>_handled_error_response</code>(429 분당/일일 분기), <code>_error_snapshot</code>(마지막 정상 스냅샷), <code>is_failure_bundle</code>(캐시 방지)</li>
    <li><code>sixeyes/web/render.py</code> — <code>render_error</code>의 <code>data-state</code> 폴백 카드, <code>empty_state</code>(검색 결과 없음), <code>render_resilience_strip</code></li>
    <li><code>sixeyes/web/static/app.js</code> — 제출 중 "조회 중…" 상태·<code>aria-busy</code>, 스켈레톤</li>
    <li><code>tests/test_v5_patch.py</code> — 빈 상태·429 분기·5xx 재시도 카드·실패 번들 캐시 방지 회귀</li>
  </ul>
  <p class="small"><a href="/">처음으로</a> · <a href="/board">비교 보드</a> · <a href="/api/health">/api/health</a></p>
</section>"""
    return layout(
        "상태별 폴백 UI — 빈 결과 · 지연 · 429 · 5xx",
        body,
        mode=mode,
        active="board",
        description=RESILIENCE_DESCRIPTION,
        path="/resilience",
        jsonld={
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": "CallSlip 상태별 폴백 UI",
            "description": RESILIENCE_DESCRIPTION,
            "url": f"{PUBLIC_BASE_URL}/resilience",
            "inLanguage": "ko",
            "isPartOf": _webapp_ref(),
        },
    )


# --- 예시 목록(접수 화면에서 사용) ---------------------------------------
def category_cards() -> list[dict[str, Any]]:
    return [dict(c) for c in REPRESENTATIVE_CATEGORIES if not c.get("reference")]
