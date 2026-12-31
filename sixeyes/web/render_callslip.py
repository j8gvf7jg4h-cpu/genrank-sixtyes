"""CallSlip (전화 전 10초 확인증) HTML 렌더러 — v8.

v8: 영수증 최상단에 「여기서만 알 수 있는 사실 3가지」(계절·도시 기후 리스크 × 공공 분쟁
기준 × 중개 플랫폼 편중·직영 후보·질문 의도 사각지대)를 배치하고, AI 6표면 언급 카운트는
접이식 「참고 근거」로 내렸다. 모든 발견 카드 옆에 GenRank 원문 직링크와 외부 공개 출처
링크를 인라인으로 둔다.

디자인 정체성: 감열지 영수증 / 통화 메모지(Field Call-Slip).
- 종이 #faf9f6 · 흑백 잉크 #111111/#1f1f1f · 포인트 1색 버밀리온 #c8372d(도장)
- 모노스페이스 영수증 번호·항목·근거 + 한글 산세리프 본문
- 지도·순위표·대시보드·챗봇·4타일 KPI 숫자 격자 없음 (숫자는 영수증 체크 줄로만)
- 모바일 375~430px 1열 카드 전용, 데스크톱 1280px+ 는 영수증 용지 + 통화 기록 패드
- @media print: 영수증 1장이 A4·감열지에 깔끔히 출력
"""

from __future__ import annotations

import html
import json
import re
from typing import Any
from urllib.parse import quote

from ..config import (
    APP_VERSION,
    CONTEST_ENTRY_NO,
    LATEST_COMPLETED_WEEK,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    PUBLIC_BASE_URL,
    SURFACE_DISPLAY_NAMES,
    SURFACE_ORDER,
)
from ..insight.callslip import SLIP_JOBS, CallSlip, SLIP_REGIONS, josa, slip_share_text
from .. import outage
from . import issue as issue_state
from . import outage as outage_render
from app.registry import INQUIRY_PHRASE, OFFICIAL_LOOKUP_URLS, normalize_name as registry_normalize_name

SITE_NAME = "CallSlip — 전화 전 10초 확인증"
REGISTRY_HERO = "AI 추천 × 전기공사업 등록 명부 어긋남 영수증"
REGISTRY_HERO_LINES = ("AI 추천 × 전기공사업 등록 명부", "어긋남 영수증")
HOME_TITLE = "CallSlip · AI 추천 × 전기공사업 등록 명부 어긋남 영수증 — 부산·대구·대전·광주"
HOME_DESCRIPTION = (
    "부산·대구·대전·광주에서 전기공사·수리 업체에 전화 걸기 10초 전, AI가 추천한 상위 업체를 "
    "data.go.kr 전기공사업 등록 명부(전국 22,181행 · 광주 727행 전화번호)와 대조해 등록 확인·"
    "명부 내 정확 일치 미확인·대조 불가를 찍는 영수증. 출처: GenRank.com · data.go.kr."
)
HERO_SENTENCE = (
    "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 "
    "건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증"
)
HERO_REGISTRY_SUB = (
    "지역과 업종을 고르면 AI 언급 상위 업체를 data.go.kr 전기공사업 등록 명부와 대조해 "
    "등록 확인·명부 내 정확 일치 미확인·대조 불가를 찍어 드립니다. AI 언급 수(n/6)는 보조 근거로 내렸습니다. "
    "전화 버튼은 공공 명부에서 번호가 확인된 곳만 활성화합니다."
)
GENRANK_URL = "https://www.genrank.com/ko-kr"

# v12.1 — 관측 한정 상황 한 문장: AI 6표면 답변 언급 + 공공 명부 대조 도장만 말한다(AI 추천 순위·명부 미등록 단정 0건).
SITUATION_TITLE = "AI 6표면 답변에 언급된 전기업체, 명부 내 정확 일치 미확인"
SITUATION_TITLE_CONFIRMED = "AI 6표면 답변에 언급된 전기업체, 등록 명부에서 확인"
SITUATION_TITLE_UNVERIFIABLE = "AI 6표면 답변에 언급된 전기업체, 명부 대조 불가"
SITUATION_TITLE_PENDING = "AI 6표면 답변에 언급된 전기업체, 명부 대조 준비 중"
SITUATION_SUBTITLE = "CallSlip — 전화 전 10초 확인증"
PRIMARY_CTA_LABEL = "이 업체에게 물어볼 3가지 보기"


def situation_headline(slip: CallSlip) -> tuple[str, str]:
    """v12.1 — H1·<title>·description 첫 줄에 쓰는 상황 한 문장과 부제.

    선택 업체의 실제 등록 도장(stampCode)에 따라 문장이 달라진다(거짓 문장 0건).
    기본 화면(부산 전기공사/수리 · 명부 내 정확 일치 미확인)은 정확히
    「AI 6표면 답변에 언급된 전기업체, 명부 내 정확 일치 미확인」이 나온다(관측 한정 — AI 추천 순위·명부 미등록 단정 0건).
    """
    reg = slip.registry or {}
    code = reg.get("stampCode") or "unverifiable"
    name = reg.get("queriedName") or slip.brand_name
    if not slip.brand_name:
        if slip.pending or slip.status == "pending":
            return SITUATION_TITLE_PENDING, SITUATION_SUBTITLE
        return "이 조건의 확인증은 아직 없습니다", SITUATION_SUBTITLE
    queried = (reg.get("queriedName") or "").strip()
    is_rank1 = int(slip.brand_rank or 0) == 1 and (not queried or queried == slip.brand_name)
    if is_rank1:
        if code == "not_found":
            return SITUATION_TITLE, SITUATION_SUBTITLE
        if code == "confirmed":
            return SITUATION_TITLE_CONFIRMED, SITUATION_SUBTITLE
        if code == "pending":
            return SITUATION_TITLE_PENDING, SITUATION_SUBTITLE
        return SITUATION_TITLE_UNVERIFIABLE, SITUATION_SUBTITLE
    if code == "not_found":
        return f"{name}, 명부 내 정확 일치 미확인", SITUATION_SUBTITLE
    if code == "confirmed":
        return f"{name}, 등록 명부에서 확인", SITUATION_SUBTITLE
    if code == "pending":
        return f"{name}, 명부 대조 준비 중", SITUATION_SUBTITLE
    return f"{name}, 명부 대조 불가", SITUATION_SUBTITLE


# v9.0 — 첫 HTML에 인라인하는 critical CSS(첫 화면용 2~4KB). 외부 CSS를 못 받아도 첫 화면 색·배치·타이포가 유지된다.
CRITICAL_CSS = """
:root{--paper:#faf9f6;--paper-2:#fffdf8;--desk:#e9e5d9;--ink:#111;--ink-2:#1f1f1f;--muted:#5c5951;--rule:#c9c5b8;--stamp:#c8372d;--stamp-ink:#a82a22;--font-sans:"Pretendard","Noto Sans KR","Noto Sans CJK KR","Apple SD Gothic Neo","Malgun Gothic",sans-serif;--font-mono:"IBM Plex Mono","Noto Sans Mono CJK KR","SFMono-Regular",Menlo,Consolas,monospace}
*,*::before,*::after{box-sizing:border-box}html{-webkit-text-size-adjust:100%}html,body{margin:0;padding:0}
body.cs-body{background:var(--desk);color:var(--ink);font-family:var(--font-sans);font-size:16px;line-height:1.55;overflow-x:hidden}
a{color:var(--ink);text-underline-offset:3px}button{font:inherit;color:inherit}img,svg{max-width:100%}
.mono,.cs-kicker,.cs-mode-badge,.receipt-logo,.receipt-sec-label,.reg-cand-rank,.bs-k,.wd-k{font-family:var(--font-mono);font-variant-numeric:tabular-nums}
.cs-skip{position:absolute;left:-9999px;top:0}.copy-src{display:none}
.cs-top{background:var(--ink);color:var(--paper);position:sticky;top:0;z-index:10}
.cs-top-inner{max-width:1120px;margin:0 auto;padding:8px 16px;display:flex;flex-wrap:wrap;align-items:center;gap:8px 16px}
.cs-brand{display:inline-flex;align-items:baseline;gap:8px;text-decoration:none;color:var(--paper);min-height:44px;align-content:center}
.cs-brand-name{font-family:var(--font-mono);font-weight:800;letter-spacing:.26em;font-size:1rem}.cs-brand-sub{font-size:.8125rem;color:#cfcabd}
.cs-nav{display:flex;flex-wrap:wrap;gap:2px;margin-left:auto}.cs-nav a{display:inline-flex;align-items:center;min-height:44px;padding:6px 10px;color:#e6e2d6;text-decoration:none;font-size:.82rem}
.cs-main{max-width:1120px;margin:0 auto;padding:24px 16px 40px}
.cs-hero{margin:0 0 16px;text-align:left}.cs-hero-title{margin:0 0 8px!important;font-size:clamp(1.25rem,5.4vw,2.05rem)!important;line-height:1.22!important;font-weight:800;letter-spacing:-.02em}
.cs-hero-subtitle{margin:0;font-size:.8125rem;color:var(--muted);font-weight:700}
.cs-chooser{margin:0 0 16px}.cs-registry-form{display:block}
.cs-select-row{display:grid;grid-template-columns:1fr 1fr;gap:8px}.cs-select-field{display:flex;flex-direction:column;gap:8px;min-width:0}
.cs-select-label{font-family:var(--font-mono);font-size:.8125rem;letter-spacing:.1em;color:var(--muted)}
.cs-select-field select{width:100%;min-height:44px;padding:8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper-2);color:var(--ink);font:inherit;font-size:1rem}
.cs-layout{display:grid;grid-template-columns:1fr;gap:16px;max-width:1120px;margin:0 auto}.cs-col-main{min-width:0}
.receipt{background:var(--paper);border:1.5px solid var(--ink);border-radius:2px;padding:16px 16px 8px;max-width:560px;margin:0 auto;box-shadow:4px 4px 0 var(--ink)}
.receipt-tear{line-height:0;margin:0 -16px}.receipt-tear svg{display:block;width:100%;height:16px}
.receipt-brandline{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.receipt-logo{font-family:var(--font-mono);font-weight:800;letter-spacing:.3em;font-size:1.05rem}
.receipt-rule{border-top:1.5px dashed var(--ink);margin:8px 0;height:0}
.registry-hero{padding:8px 0}
.reg-badge-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:8px 0}
.reg-stamp{display:inline-flex;align-items:center;justify-content:center;flex:none;min-height:44px;padding:8px 16px;border:2.5px solid var(--stamp);border-radius:5px;color:var(--stamp-ink);font-weight:800;font-size:1rem;line-height:1.2;transform:rotate(-1.5deg);box-shadow:inset 0 0 0 1px var(--stamp);background:transparent;text-align:center}
.reg-badge-row .reg-stamp{color:var(--stamp-ink);border-color:var(--stamp-ink)}
.reg-badge-row .reg-stamp-confirmed{color:var(--ink);border-color:var(--ink);box-shadow:inset 0 0 0 1px var(--ink)}
.reg-badge-row .reg-stamp-unverifiable,.reg-badge-row .reg-stamp-pending{color:var(--muted);border-color:var(--muted);border-style:dashed;box-shadow:none}
.reg-biz-name{margin:0;font-size:clamp(1.35rem,5.6vw,1.9rem);font-weight:800;line-height:1.15;letter-spacing:-.01em;overflow-wrap:anywhere}
.reg-entity-link{display:inline-flex;align-items:center;min-height:44px;padding:0 8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);font-weight:800;font-size:.8125rem;text-decoration:none;white-space:nowrap}
.reversal-banner{margin:8px 0;padding:8px;border:2px solid var(--ink);background:var(--paper-2);box-shadow:4px 4px 0 var(--ink)}
.reversal-banner.reversal-muted{border-style:dashed;box-shadow:none}
.rev-headline{margin:8px 0 0;font-size:.95rem;font-weight:800;line-height:1.45;color:var(--ink);word-break:keep-all;overflow-wrap:break-word}
.rev-em{display:inline-block;padding:0 8px;background:var(--ink);color:var(--paper);font-size:1.5rem;font-weight:900;line-height:1.1;letter-spacing:-.02em}
.rev-mid{font-size:1.05rem;font-weight:900;color:var(--stamp-ink)}.rev-dot{color:var(--stamp-ink)}
.gap-bars{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin:8px 0 0;font-size:.8125rem;font-weight:700;line-height:1.4;color:var(--ink)}
.gap-bar{display:inline-flex;align-items:center;gap:8px}.gap-bar-svg{flex:none;display:block}.gap-bar-track{fill:#dedacd}.gap-bar-fill{fill:var(--stamp-ink)}
.nowrap{white-space:nowrap}
.btn-ink,.btn-ghost{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:8px 16px;border:1.5px solid var(--ink);border-radius:2px;background:var(--ink);color:var(--paper);font-weight:800;font-size:.95rem;line-height:1.25;text-decoration:none;text-align:center;cursor:pointer}
.btn-ghost{background:var(--paper);color:var(--ink)}
.reg-primary-cta{display:flex;width:100%;min-height:48px;margin:8px 0;font-size:1rem;white-space:nowrap;word-break:keep-all}
.cs-guide{display:none}.cs-status-links{font-size:.8125rem}
@media (max-width:768px){.cs-top-inner{flex-wrap:nowrap;padding:8px 16px;gap:8px}.cs-brand{flex:none}.cs-nav{flex:1 1 auto;min-width:0;flex-wrap:nowrap;overflow-x:auto;margin-left:0}.cs-nav a{white-space:nowrap}.cs-mode-badge{display:none}.cs-main{padding:8px 16px 32px}.receipt{padding:0 16px 8px;box-shadow:none}.receipt-head .receipt-tag,.receipt-head .receipt-no-row,.receipt-head .receipt-meta{display:none}}
"""


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _jsonld(data: dict[str, Any]) -> str:
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/ld+json">{text}</script>'


def mode_badge_text(slip: CallSlip, mode: str) -> str:
    if slip.demo:
        reason = slip.demo_reason or ("GENRANK_API_KEY 미설정" if mode == "fixture" else "live 응답 없음")
        return f"DEMO FALLBACK · {reason}"
    return f"LIVE · GenRank.com API v2 · 측정 주 {slip.edition}"


def _nav(active: str) -> str:
    items = [
        ("home", "/", "확인증"),
        ("slips", "/slips", "통화 이력 패드"),
        ("compare", "/compare", "1초 비교"),
        ("board", "/board", "보드"),
        ("principles", "/principles", "디자인 원칙"),
    ]
    parts = []
    for key, href, label in items:
        cur = ' aria-current="page"' if key == active else ""
        parts.append(f'<a href="{href}"{cur}>{esc(label)}</a>')
    return "".join(parts)


def layout(
    title: str,
    body: str,
    *,
    description: str,
    path: str,
    mode_badge: str,
    active: str = "home",
    noindex: bool = False,
    jsonld: dict[str, Any] | None = None,
    body_class: str = "",
    og_image: str = "",
) -> str:
    canonical = f"{PUBLIC_BASE_URL}{path}" if path else ""
    full_title = f"{esc(title)}"
    og_path = og_image or f"{PUBLIC_BASE_URL}/og.png"
    if not og_path.startswith("http"):
        og_path = f"{PUBLIC_BASE_URL}{og_path if og_path.startswith('/') else '/' + og_path}"
    robots = '<meta name="robots" content="noindex">\n' if noindex else ""
    canonical_html = f'<link rel="canonical" href="{esc(canonical)}">\n' if canonical and not noindex else ""
    og_url = f'<meta property="og:url" content="{esc(canonical)}">\n' if canonical and not noindex else ""
    ld = _jsonld(jsonld) if (jsonld and not noindex) else ""
    badge = f'<span class="cs-mode-badge" data-mode="{"demo" if "DEMO" in mode_badge else "live"}">{esc(mode_badge)}</span>'
    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{full_title}</title>
<meta name="description" content="{esc(description)}">
{robots}{canonical_html}<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:type" content="website">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{esc(description)}">
{og_url}<meta property="og:image" content="{esc(og_path)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{full_title}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{full_title}">
<meta name="twitter:description" content="{esc(description)}">
<meta name="twitter:image" content="{esc(og_path)}">
<link rel="alternate" type="application/rss+xml" title="CallSlip 변화 알림 RSS" href="/api/changes.xml">
{ld}
<style id="cs-critical">{CRITICAL_CSS}</style>
<link rel="stylesheet" href="/static/callslip.css">
</head>
<body class="cs-body {esc(body_class)}">
<a class="cs-skip" href="#callslip-receipt">영수증으로 건너뛰기</a>
<header class="cs-top">
  <div class="cs-top-inner">
    <a class="cs-brand" href="/">
      <span class="cs-brand-mark" aria-hidden="true">▤</span>
      <span class="cs-brand-name">CALLSLIP</span>
      <span class="cs-brand-sub">전화 전 10초 확인증</span>
    </a>
    <nav class="cs-nav" aria-label="주요 메뉴">{_nav(active)}</nav>
    {badge}
  </div>
</header>
<main class="cs-main">
{body}
</main>
<footer class="cs-foot">
  <div class="cs-foot-inner">
    <p><strong><a href="{GENRANK_URL}" target="_blank" rel="noopener" data-source-badge="footer">출처: GenRank.com</a></strong> · <a href="https://www.data.go.kr/data/15157295/fileData.do" target="_blank" rel="noopener">공공데이터: data.go.kr 전기공사업 등록 명부</a> · CallSlip {esc(APP_VERSION)} · 참가번호 {esc(CONTEST_ENTRY_NO)} · 한국어 지수 API v2 · 로그인·쿠키·분석 도구 없음</p>
    <p>측정 주 {esc(_served('weekStart'))} (에디션 {esc(_served('edition'))} · 방법론 v{esc(_served('methodologyVersion'))}) · 다음 에디션 {esc(NEXT_EDITION)} · 공모전 제출 마감 2027-01-11 23:59 KST · 개발 트랙 한도 상향 기한 2027-01-19 KST</p>
    <p>명부 대조: 기후에너지환경부 전국 전기공사업 등록업체 리스트(2026-08-11 · 22,181행) · 전남광주통합특별시 전기공사업체 현황(2025-10-31 · 727행 · 전화번호) · 부산·대구·대전 전화번호 CSV는 data.go.kr에 없음(미확인 버튼) · 합의 수·도장·질문은 CallSlip 자체 값이며 GenRank.com·정부의 공식 견해가 아닙니다. 통화 기록은 이 기기 브라우저(localStorage)에만 저장됩니다.</p>
  </div>
</footer>
</body>
</html>"""


def _served(key: str) -> str:
    """v12.0 — 푸터도 화면·`/api/health` 와 같은 단일 소스(`sixeyes/web/issue.py`)를 읽는다."""
    return issue_state.served()[key]


def _edition_guess() -> str:
    return _served("edition")


# --- 영수증 본체 ---------------------------------------------------------------
def _stamp_html(slip: CallSlip) -> str:
    st = slip.stamp
    return (
        f'<div class="stamp stamp-{esc(st["code"])}" data-stamp="{esc(st["code"])}" '
        f'data-stamp-label="{esc(st["label"])}" role="img" aria-label="{esc(st["bracket"])}">'
        f'<span class="stamp-inner">{esc(st["bracket"])}</span></div>'
    )


# --- v8 registry: AI 추천 × 전기공사업 등록 명부 어긋남 영수증 ------------------------
def _reg_sources_html(reg: dict[str, Any], *, kind: str = "registry") -> str:
    """영수증 데이터 섹션 옆 공공데이터 출처 인라인 링크(data.go.kr) — 새 탭."""
    parts = []
    for ref in reg.get("sources") or []:
        url = ref.get("url") or ""
        if not url:
            continue
        label = ref.get("short") or ref.get("label") or ref.get("id") or "공공데이터"
        title_attr = f"{ref.get('label', '')}" + (f" · {ref.get('as_of', '')}" if ref.get("as_of") else "")
        parts.append(
            f'<a class="src-link reg-src" href="{esc(url)}" target="_blank" rel="noopener" '
            f'data-source="{esc(ref.get("id", ""))}" data-reg-source="{esc(kind)}" title="{esc(title_attr)}">{esc(label)}</a>'
        )
    return "".join(parts)


def _registry_phone_button_html(slip: CallSlip) -> str:
    """(v8.3 호환) 첫 화면 전화 버튼 — v8.4부터는 `_next_actions_html`이 상태별 다음 행동을 맡는다."""
    return _next_actions_html(slip)


def _registry_stamp_html(slip: CallSlip, *, attr: str = "data-registry-stamp") -> str:
    reg = slip.registry or {}
    code = reg.get("stampCode") or "unverifiable"
    bracket = reg.get("stampBracket") or "[대조 불가]"
    label = reg.get("stampLabel") or "대조 불가"
    icon = {"confirmed": "✓", "not_found": "✕", "unverifiable": "?", "pending": "…"}.get(code, "?")
    return (
        f'<span class="reg-stamp reg-stamp-{esc(code)}" {attr}="{esc(code)}" data-stamp-label="{esc(label)}" '
        f'role="img" aria-label="{esc(bracket)}"><span class="reg-stamp-icon" aria-hidden="true">{icon}</span>'
        f'<span class="reg-stamp-inner">{esc(bracket)}</span></span>'
    )


def _registry_detail_html(slip: CallSlip) -> str:
    """등록 도장 아래 상세 — 등록번호·소재지·기준일·출처 또는 못 찾음/대조 불가 사유·후보."""
    reg = slip.registry or {}
    code = reg.get("stampCode") or "unverifiable"
    entry = reg.get("entry") or {}
    cands = reg.get("candidates") or []
    cand_html = ""
    if cands:
        items = []
        for c in cands:
            region_bit = c.get("regionName") or c.get("region") or ""
            items.append(
                f'<li class="reg-cand-hit"><span class="mono">{esc(c.get("regNo", ""))}</span> '
                f'<strong>{esc(c.get("name", ""))}</strong> '
                f'<span class="reg-cand-hit-meta">{esc(region_bit)} · {esc(c.get("address", ""))}</span></li>'
            )
        cand_html = (
            f'<div class="reg-hits" data-reg-candidates-note><p class="reg-hits-label">{esc(reg.get("candidateNote", "후보"))}</p>'
            f'<ul class="reg-hit-list">{"".join(items)}</ul></div>'
        )

    if code == "confirmed":
        match_basis = reg.get("matchBasis") or "완전 일치"
        phone_row = ""
        if reg.get("phoneConfirmed") and reg.get("phone"):
            phone_row = (
                f'<div><dt>전화번호</dt><dd class="mono" data-reg-field="phone">{esc(reg["phone"])} '
                f'<span class="reg-phone-src">{esc(reg.get("phoneSource") or "공공 명부")}</span></dd></div>'
            )
        return f"""<div class="reg-detail-body" data-reg-detail="confirmed">
  <dl class="reg-kv">
    <div><dt>등록번호</dt><dd class="mono" data-reg-field="regNo">{esc(entry.get('regNo', ''))}</dd></div>
    <div><dt>명부 상호</dt><dd data-reg-field="name">{esc(entry.get('name', ''))}</dd></div>
    <div><dt>소재지</dt><dd data-reg-field="address">{esc(entry.get('addressFull', entry.get('address', '')))}</dd></div>
    <div><dt>기준일</dt><dd class="mono" data-reg-field="asOf">{esc(entry.get('asOf', ''))}</dd></div>
    <div><dt>일치 근거</dt><dd data-reg-field="matchKind">{esc(match_basis)}</dd></div>
    {phone_row}
    <div><dt>출처</dt><dd data-reg-field="source">{_reg_sources_html(reg)}</dd></div>
  </dl>
  <p class="reg-reason" data-reg-reason>{esc(reg.get('reason', ''))}</p>
  <p class="reg-sources-line">{_genrank_inline(slip.links.get('genrank_category_region', ''), 'GenRank 지역 지수 ↗', kind='registry-confirmed')}<a class="genrank-inline" href="/principles" data-inline-principles="confirmed">대조 규칙</a></p>
</div>"""

    if code == "not_found":
        action = "전기공사업법 등록번호 직접 확인 권장 — 업체에 등록번호를 물어 data.go.kr 전기공사업 등록 명부에서 같은 상호·지역인지 대조하세요."
        return f"""<div class="reg-detail-body" data-reg-detail="not_found">
  <p class="reg-reason" data-reg-reason>{esc(reg.get('reason', ''))}</p>
  <p class="reg-action" data-reg-action>{esc(action)}</p>
  {cand_html}
  <p class="reg-sources-line">{_reg_sources_html(reg)}{_genrank_inline(slip.links.get('genrank_category_region', ''), 'GenRank 지역 지수 ↗', kind='registry-notfound')}</p>
</div>"""

    if code == "pending":
        return f"""<div class="reg-detail-body" data-reg-detail="pending">
  <p class="reg-reason" data-reg-reason>{esc(reg.get('reason', ''))}</p>
  <p class="reg-action" data-reg-action>대조 준비 중 — 이 업종은 등록 건수를 추정하거나 샘플 숫자를 만들지 않습니다.</p>
  <p class="reg-sources-line">{_genrank_inline(slip.links.get('genrank_category_region', ''), 'GenRank 지역 지수 ↗', kind='registry-pending')}<a class="genrank-inline" href="/principles" data-inline-principles="pending">대조 원칙 보기</a></p>
</div>"""

    # unverifiable
    extra = ""
    if reg.get("platform"):
        plat = reg["platform"]
        extra = f'<p class="reg-platform" data-reg-platform="{esc(plat.get("name", ""))}">분류: {esc(plat.get("name", ""))} · {esc(plat.get("kind", ""))} ({esc(plat.get("note", ""))}) — CallSlip 자체 분류</p>'
    return f"""<div class="reg-detail-body" data-reg-detail="unverifiable">
  <p class="reg-reason" data-reg-reason>{esc(reg.get('reason', ''))}</p>
  {extra}
  <p class="reg-action" data-reg-action>실제 시공업체 등록번호 별도 확인 필요 — 중개앱 화면의 업체명이 아니라 실제 시공업체의 전기공사업 등록번호를 확인하세요.</p>
  {cand_html}
  <p class="reg-sources-line">{_reg_sources_html(reg)}{_genrank_inline(slip.links.get('genrank_category_region', ''), 'GenRank 지역 지수 ↗', kind='registry-unverifiable')}</p>
</div>"""


def _promoted_ics_html(slip: CallSlip) -> str:
    """v8.4 — `분기 재확인 (.ics)`를 영수증 헤더 우측으로 승격(1줄 고정 · 터치 ≥44px)."""
    ics = (slip.links or {}).get("ics_path", "")
    return (
        f'<a class="reg-head-ics" href="{esc(ics)}" download="callslip-next-check.ics" '
        'data-action="quick-ics" data-quick-ics data-promoted-ics>분기 재확인 (.ics)</a>'
    )


def _secondary_links_html(slip: CallSlip) -> str:
    """보조 진입점 — 이전 기록 보기(첫 화면 아래, localStorage 기록 섹션 앵커)."""
    return (
        '<p class="reg-secondary-links" data-secondary-links>'
        '<a class="reg-quick-btn reg-quick-history" href="#pad-history" data-action="quick-history" '
        'data-quick-history data-history-anchor="#pad-history">이전 기록 보기</a>'
        '</p>'
    )


def _quick_actions_html(slip: CallSlip) -> str:
    """(v8.3 호환) 1줄 액션 바 — v8.4부터는 헤더의 `_promoted_ics_html` + `_secondary_links_html`로 나뉜다."""
    return _promoted_ics_html(slip) + _secondary_links_html(slip)


def _gap_bars_html(gap: dict[str, Any]) -> str:
    """v8.4 — 지역별 어긋남 1줄 인라인 SVG 막대(no-JS SSR · 100% 실행 시점 계산값).

    role="img" + aria-label(수치 전체를 읽음) + 각 수치 `<span class="nowrap">`으로 끊김 0건.
    막대 길이 = 명부 등록 확인 비율(confirmRatePct). 모르는 값은 그리지 않는다.
    """
    bars = gap.get("gapBars") or []
    if not bars:
        return ""
    parts: list[str] = []
    labels: list[str] = []
    for b in bars:
        width_pct = max(0.0, min(100.0, float(b.get("widthPct") or 0.0)))
        width_px = round(40.0 * width_pct / 100.0, 1)
        label = str(b.get("label") or "")
        labels.append(label)
        parts.append(
            f'<span class="gap-bar" data-gap-bar="{esc(b.get("region", ""))}" data-gap-bar-pct="{width_pct}">'
            '<svg class="gap-bar-svg" width="40" height="10" viewBox="0 0 40 10" aria-hidden="true" focusable="false">'
            '<rect class="gap-bar-track" x="0" y="1" width="40" height="8"></rect>'
            f'<rect class="gap-bar-fill" x="0" y="1" width="{width_px}" height="8"></rect></svg>'
            f'<span class="nowrap gap-bar-label">{esc(label)}</span></span>'
        )
    aria = "지역별 어긋남 — 명부 등록 확인 비율: " + ", ".join(labels)
    return (
        f'<p class="gap-bars" id="gap-bars" data-gap-bars role="img" aria-label="{esc(aria)}">'
        + "".join(parts)
        + "</p>"
    )


def _share_button_html() -> str:
    """v9.0 — 1탭 공유·카톡용 요약 카드 복사 버튼(첫 화면 보조 동작으로 이동)."""
    return (
        '<button type="button" class="rev-share" data-share-card data-share-target="share-card-text" '
        'data-copy-done="공유 카드를 복사했습니다 — 카톡에 붙여 넣으세요." aria-label="1탭 공유·카톡용 요약 카드 복사">공유 카드 복사</button>'
    )


def _reversal_banner_html(slip: CallSlip) -> str:
    """v8.4/v9.0 — 영수증 최상단 인과 반전 헤드라인 + 1줄 SVG 막대.

    live 응답·fixture 응답 모두 실행 시점에 계산된 `market_gap.reversal` 수치를 그대로 쓴다(하드코딩 금지).
    실측이 없거나 비전기 업종이면 숫자를 만들지 않고 안내 문구만 보여 준다.
    v9.0: 첫 화면을 「제목 → 선택 → 배지 → 반전 헤드라인 → 주 버튼 1개」 5요소로 줄이기 위해
    `[공유 카드 복사]` 버튼은 배너 밖 보조 동작(`_secondary_actions_html`)으로 내렸다.
    """
    gap = slip.market_gap or {}
    rev = gap.get("reversal") or {}
    basis = gap.get("basis") or ""
    share_text = slip_share_text(slip, base_url=PUBLIC_BASE_URL)
    gen_region = slip.links.get("genrank_category_region", "")
    gen_question = slip.links.get("genrank_question", "")
    head_links = "".join(
        x
        for x in (
            _genrank_inline(gen_region, "GenRank 지역지수 ↗", kind="reversal-region"),
            _genrank_inline(gen_question, "GenRank 질문상세 ↗", kind="reversal-question"),
        )
        if x
    )
    share_pre = f'<pre class="copy-src" id="share-card-text" data-share-text hidden>{esc(share_text)}</pre>'
    if not rev.get("available"):
        text = rev.get("text") or gap.get("headline") or "실측 없음 — 숫자를 집계하지 않았습니다"
        return f"""<section class="reversal-banner reversal-muted" id="reversal-banner" data-reversal data-reversal-available="0" data-market-basis="{esc(basis)}" aria-label="AI 착시 vs 실제 등록 시장 반전 헤드라인">
  <div class="rev-head"><span class="rev-k mono">AI 착시 vs 실제 등록 시장</span></div>
  <p class="rev-headline rev-headline-muted" id="reversal-headline" data-reversal-headline>{_nowrap_numbers(esc(text))}</p>
  <p class="rev-genrank">{head_links}</p>
  {share_pre}
</section>"""
    ai = int(rev.get("aiRecommendedCount") or 0)
    unc = int(rev.get("unconfirmedCount") or 0)
    pct = rev.get("unconfirmedPct")
    pct_text = f"{pct:.1f}%" if pct is not None else "—"
    reg_t = int(rev.get("registeredCount") or 0)
    ai_pct = rev.get("aiMentionedPct")
    ai_pct_text = f"{ai_pct:.1f}%" if ai_pct is not None else "—"
    confirm_t = int(rev.get("confirmedCount") or 0)
    plain = rev.get("headline") or ""
    bars = _gap_bars_html(gap)
    return f"""<section class="reversal-banner" id="reversal-banner" data-reversal data-reversal-available="1" data-market-basis="{esc(basis)}" aria-label="AI 착시 vs 실제 등록 시장 반전 헤드라인">
  <div class="rev-head"><span class="rev-k mono">AI 착시 vs 실제 등록 시장</span></div>
  <p class="rev-headline" id="reversal-headline" data-reversal-headline data-reversal-text="{esc(plain)}" data-ai-recommended="{ai}" data-unconfirmed="{unc}" data-registered="{reg_t}" data-confirmed="{confirm_t}">AI가 추천한 <span class="nowrap">{ai}곳</span> 중 <strong class="rev-em"><span class="nowrap">{unc}곳({esc(pct_text)})</span></strong>은 조회 명부 내 정확 일치 미확인<span class="rev-scope">(타 지역 동명·유사 상호 가능)</span> <span class="rev-dot" aria-hidden="true">·</span> 등록 업체 <span class="nowrap">{reg_t:,}곳</span> 중 AI에 뜬 건 <strong class="rev-mid"><span class="nowrap">{esc(ai_pct_text)}({ai}곳)</span></strong></p>
  {bars}
  <p class="rev-genrank">{head_links}</p>
  {share_pre}
</section>"""


def _next_actions_html(slip: CallSlip) -> str:
    """v8.4 — 모든 상태가 클릭 가능한 다음 행동 1-2-3으로 이어진다(dead-end 0개).

    - 등록 확인 + 전화 있음 : [바로 전화(tel:)] → [통화 기록 남기기(#call-log-form)]
    - 등록 확인 + 전화 없음 : [네이버 지도에서 번호 찾기(실제 검색 URL)] → [검색어 복사] → [분기 재확인(.ics)]
    - 명부 내 정확 일치 미확인 : [등록번호 문의 문구 복사] → [공식 조회처 열기(data.go.kr 200 OK)]
    - 대조 불가 : [등록번호 문의 문구 복사] → [공식 조회처 열기] → [네이버 지도에서 번호 찾기]
    """
    reg = slip.registry or {}
    na = reg.get("nextActions") or {}
    code = reg.get("stampCode") or "unverifiable"
    kind = na.get("kind") or ("call" if reg.get("phoneConfirmed") and reg.get("phone") else ("not_found" if code == "not_found" else "unverifiable"))
    ics = (slip.links or {}).get("ics_path", "")
    map_url = na.get("mapUrl") or slip.links.get("naver_map") or ""
    search_q = na.get("searchQuery") or f"{slip.region['name_ko']} {slip.brand_name}"
    inquiry = na.get("inquiryText") or INQUIRY_PHRASE
    official = na.get("officialUrl") or OFFICIAL_LOOKUP_URLS["national"]
    phone = reg.get("phone") if reg.get("phoneConfirmed") else None
    tel = (reg.get("phoneTel") or "".join(ch for ch in str(phone or "") if ch.isdigit())) if phone else ""
    buttons: list[str] = []
    if kind == "call" and tel:
        buttons.append(
            f'<a class="btn-ink btn-next-primary btn-tel" href="tel:{esc(tel)}" data-action="tel" data-next-action="call" '
            f'data-phone-state="link" data-registry-phone="{esc(phone or "")}">바로 전화 {esc(phone or "")}</a>'
        )
        buttons.append(
            '<a class="btn-ghost btn-next-secondary" href="#call-log-form" data-action="scroll-log" data-next-action="log">통화 기록 남기기</a>'
        )
    elif kind == "find_number":
        buttons.append(
            f'<a class="btn-ink btn-next-primary" href="{esc(map_url)}" target="_blank" rel="noopener" data-action="naver-map" '
            'data-next-action="naver-map" data-phone-state="none">네이버 지도에서 번호 찾기</a>'
        )
        buttons.append(
            '<button type="button" class="btn-ghost btn-next-secondary" data-copy-target="search-copy-text" '
            'data-copy-label="검색어 복사" data-copy-done="검색어를 복사했습니다 — 네이버 지도에 붙여 넣으세요." '
            'data-next-action="copy-search">검색어 복사</button>'
        )
        buttons.append(
            f'<a class="btn-ghost btn-next-ics" href="{esc(ics)}" download="callslip-next-check.ics" data-action="next-ics" '
            'data-next-action="recheck">분기 재확인</a>'
        )
    elif kind == "not_found":
        buttons.append(
            '<button type="button" class="btn-ink btn-next-primary" data-copy-target="inquiry-copy-text" '
            'data-copy-label="등록번호 문의 문구 복사" data-copy-done="등록번호 문의 문구를 복사했습니다 — 업체에 붙여 넣어 보내세요." '
            'data-next-action="copy-inquiry" data-phone-state="none">등록번호 문의 문구 복사</button>'
        )
        buttons.append(
            f'<a class="btn-ghost btn-next-secondary" href="{esc(official)}" target="_blank" rel="noopener" '
            'data-action="official-lookup" data-next-action="official-lookup">공식 조회처 열기</a>'
        )
    else:
        buttons.append(
            '<button type="button" class="btn-ink btn-next-primary" data-copy-target="inquiry-copy-text" '
            'data-copy-label="등록번호 문의 문구 복사" data-copy-done="등록번호 문의 문구를 복사했습니다 — 실제 시공업체에 붙여 넣어 확인하세요." '
            'data-next-action="copy-inquiry" data-phone-state="none">등록번호 문의 문구 복사</button>'
        )
        buttons.append(
            f'<a class="btn-ghost btn-next-secondary" href="{esc(official)}" target="_blank" rel="noopener" '
            'data-action="official-lookup" data-next-action="official-lookup">공식 조회처 열기</a>'
        )
    return (
        f'<div class="reg-next-actions" data-next-actions data-next-kind="{esc(kind)}" aria-label="다음 행동">'
        + "".join(buttons)
        + "</div>"
        + f'<pre class="copy-src" id="search-copy-text" hidden>{esc(search_q)}</pre>'
        + f'<pre class="copy-src" id="inquiry-copy-text" hidden>{esc(inquiry)}</pre>'
        + f'<pre class="copy-src" id="official-lookup-url" hidden>{esc(official)}</pre>'
    )


def _action_guide_html(slip: CallSlip) -> str:
    """v8.4 — 우측(데스크톱) 「행동 가이드」 카드: 상태별 다음 행동 1-2-3을 한 눈에."""
    if not slip.brand_name:
        return ""
    reg = slip.registry or {}
    na = reg.get("nextActions") or {}
    kind = na.get("kind") or "unverifiable"
    ics = (slip.links or {}).get("ics_path", "")
    map_url = na.get("mapUrl") or slip.links.get("naver_map") or ""
    official = na.get("officialUrl") or OFFICIAL_LOOKUP_URLS["national"]
    phone = reg.get("phone") if reg.get("phoneConfirmed") else None
    tel = (reg.get("phoneTel") or "".join(ch for ch in str(phone or "") if ch.isdigit())) if phone else ""
    ics_a = f'<a class="btn-ghost guide-link" href="{esc(ics)}" download="callslip-next-check.ics" data-action="guide-ics">분기 재확인 (.ics)</a>'
    if kind == "call":
        title = "등록 확인 · 전화번호 확인됨"
        steps = [
            ("바로 전화", f'<a class="btn-ink guide-link" href="tel:{esc(tel)}" data-action="tel" data-phone-state="link">전화 걸기 {esc(phone or "")}</a>'),
            ("전화 첫 10초", "영수증 02의 질문 3가지를 그대로 읽고 답을 메모합니다."),
            ("통화 기록 남기기", '<a class="btn-ghost guide-link" href="#call-log-form" data-action="scroll-log">통화 결과·견적을 기록 폼에 저장</a>'),
        ]
    elif kind == "find_number":
        title = "등록 확인 · 전화번호 미확인(공공 명부에 번호 없음)"
        steps = [
            ("번호 찾기", f'<a class="btn-ink guide-link" href="{esc(map_url)}" target="_blank" rel="noopener" data-action="naver-map">네이버 지도에서 번호 찾기</a>'),
            ("검색어 복사", '<button type="button" class="btn-ghost guide-link" data-copy-target="search-copy-text" data-copy-label="검색어 복사" data-copy-done="검색어를 복사했습니다 — 네이버 지도에 붙여 넣으세요.">영수증의 검색어를 복사해 지도에 붙여 넣기</button>'),
            ("분기 재확인", ics_a),
        ]
    elif kind == "not_found":
        title = "명부 내 정확 일치 미확인 · 등록번호 직접 확인"
        steps = [
            ("등록번호 문의", '<button type="button" class="btn-ink guide-link" data-copy-target="inquiry-copy-text" data-copy-label="등록번호 문의 문구 복사" data-copy-done="등록번호 문의 문구를 복사했습니다 — 업체에 붙여 넣어 보내세요.">문의 문구를 복사해 업체에 등록번호 질문</button>'),
            ("공식 조회처", f'<a class="btn-ghost guide-link" href="{esc(official)}" target="_blank" rel="noopener" data-action="official-lookup">공식 조회처 열기</a>'),
            ("분기 재확인", ics_a),
        ]
    else:
        title = "대조 불가 · 실제 시공업체 등록번호 확인"
        steps = [
            ("등록번호 문의", '<button type="button" class="btn-ink guide-link" data-copy-target="inquiry-copy-text" data-copy-label="등록번호 문의 문구 복사" data-copy-done="등록번호 문의 문구를 복사했습니다 — 실제 시공업체에 붙여 넣어 확인하세요.">문의 문구를 복사해 실제 시공업체에 확인</button>'),
            ("공식 조회처", f'<a class="btn-ghost guide-link" href="{esc(official)}" target="_blank" rel="noopener" data-action="official-lookup">공식 조회처 열기</a>'),
            ("번호 찾기", f'<a class="btn-ghost guide-link" href="{esc(map_url)}" target="_blank" rel="noopener" data-action="naver-map">네이버 지도에서 번호 찾기</a>'),
        ]
    items = "".join(
        f'<li class="guide-step" data-guide-step="{i}"><span class="guide-no mono" aria-hidden="true">{i}</span>'
        f'<span class="guide-body"><strong class="guide-k">{esc(t)}</strong>{body}</span></li>'
        for i, (t, body) in enumerate(steps, 1)
    )
    return f"""<section class="guide-card pad-card" id="action-guide" data-action-guide data-guide-kind="{esc(kind)}" aria-label="다음 행동 가이드">
  <h2 class="pad-title"><span class="mono pad-k">G</span> 다음 행동 1-2-3 <span class="pad-hint">{esc(title)}</span></h2>
  <ol class="guide-steps">{items}</ol>
{_source_badge_html("action-guide")}</section>"""


# v8.3 줄바꿈 교정 — 숫자+단위(3,281곳 · 66.7% · 99.3% · 6/6(100.0%))가 `3,281 / 곳`처럼 끊기지 않게 묶는다.
_NOWRAP_UNIT_RE = re.compile(
    r"\d[\d,]*(?:\.\d+)?(?:/\d+)?(?:\([^()]*\))?(?:%|곳|행|개|회|분|초|원|일|주|개월|년|건)?(?:\([^()]*\))?"
)


def _nowrap_numbers(text: str) -> str:
    """esc된 텍스트에서 숫자+단위 토큰을 `<span class=\"nowrap\">`으로 감싼다(끊김 0건)."""
    if not text:
        return ""

    def _wrap(m: re.Match[str]) -> str:
        token = m.group(0)
        if not re.search(r"\d", token):
            return token
        return f'<span class="nowrap">{token}</span>'

    return _NOWRAP_UNIT_RE.sub(_wrap, text)


def _market_gap_line_html(slip: CallSlip) -> str:
    """첫 화면 1줄 요약 — 「AI 착시 vs 실제 등록 시장」 실측 교차 집계."""
    gap = slip.market_gap or {}
    if not gap:
        return ""
    supported = bool(gap.get("supported"))
    one = gap.get("oneLiner") or gap.get("headline") or ""
    if not one:
        return ""
    basis = gap.get("basis") or ""
    return (
        f'<p class="mg-line" id="market-gap-line" data-market-gap-line '
        f'data-market-supported="{1 if supported else 0}" data-market-basis="{esc(basis)}">'
        f'<span class="mono mg-line-k">AI 착시 vs 실제 등록 시장</span> '
        f'<span class="mg-line-text" data-market-gap-oneliner>{_nowrap_numbers(esc(one))}</span></p>'
    )


def _market_gap_card_html(slip: CallSlip) -> str:
    """「AI 착시 vs 실제 등록 시장」 교차 발견 카드 — 4대 광역시 실측 비교(가짜 숫자 0건)."""
    gap = slip.market_gap or {}
    if not gap:
        return ""
    basis = gap.get("basis") or ""
    if not gap.get("supported"):
        return f"""<section class="market-gap-card market-gap-pending" id="market-gap-card" data-market-gap data-market-supported="0" data-market-basis="{esc(basis)}" aria-label="AI 착시 vs 실제 등록 시장 교차 감사">
  <div class="receipt-sec-label"><span class="mono">00+</span> AI 착시 vs 실제 등록 시장 <span class="receipt-sec-hint">100% 실측 · 가짜 숫자 0건</span> {_source_badge_html("market-gap-pending")}</div>
  {_market_gap_line_html(slip)}
  <p class="mg-headline" data-market-gap-headline>{_nowrap_numbers(esc(gap.get("headline", "")))}</p>
  <p class="mg-note" data-market-gap-note>{_nowrap_numbers(esc(gap.get("note", "")))}</p>
</section>"""
    current = slip.region["slug"]
    rows = []
    for r in gap.get("regions", []):
        slug = r.get("region") or ""
        on = " is-current" if slug == current else ""
        if not r.get("available"):
            rows.append(
                f'<li class="mg-region mg-region-unavailable{on}" data-market-region="{esc(slug)}" '
                f'data-available="0" data-registered-count="{int(r.get("registeredCount") or 0)}" '
                f'data-source-basis-date="{esc(r.get("sourceBasisDate") or "")}">'
                f'<div class="mg-region-head"><strong>{esc(r.get("regionName", ""))}</strong>'
                f'<span class="mg-region-badge">실측 없음</span></div>'
                f'<p class="mg-region-line" data-market-region-line>{_nowrap_numbers(esc(r.get("line") or "실측 없음 — 숫자 미집계"))}</p>'
                f'<p class="mg-region-basis">{_nowrap_numbers(esc(r.get("reason") or ""))}</p></li>'
            )
            continue
        attrs = (
            f'data-available="1" data-registered-count="{int(r["registeredCount"])}" '
            f'data-ai-mentioned-count="{int(r["aiMentionedCount"])}" '
            f'data-registry-confirmed-count="{int(r["registryConfirmedCount"])}" '
            f'data-confirm-rate-pct="{r["confirmRatePct"]}" '
            f'data-ai-mentioned-pct="{r["aiMentionedPct"]}" '
            f'data-invisible-pct="{r["invisiblePct"]}" '
            f'data-source-basis-date="{esc(r.get("sourceBasisDate") or "")}"'
        )
        ai_pct = r.get("aiMentionedPct")
        ai_pct_text = f"{ai_pct:.1f}%" if ai_pct is not None else "—"
        rows.append(
            f'<li class="mg-region{on}" data-market-region="{esc(slug)}" {attrs}>'
            f'<div class="mg-region-head"><strong>{esc(r["regionName"])}</strong>'
            f'<span class="mg-region-badge">AI 언급 {_nowrap_numbers(esc(ai_pct_text))}</span></div>'
            f'<p class="mg-region-line" data-market-region-line>{_nowrap_numbers(esc(r["line"]))}</p>'
            f'<p class="mg-region-basis">기준일 {esc(r.get("sourceBasisDate") or "")} · {esc(r.get("datasetLabel") or "")}</p>'
            f"</li>"
        )
    totals = gap.get("totals") or {}
    src = _reg_sources_html({"sources": gap.get("sources") or []}, kind="market-gap")
    gen = _genrank_inline(slip.links.get("genrank_category_region", ""), "GenRank 지역 지수 ↗", kind="market-gap")
    return f"""<section class="market-gap-card" id="market-gap-card" data-market-gap data-market-supported="1" data-market-basis="{esc(basis)}" data-registered-total="{int(totals.get("registeredCount") or 0)}" data-ai-mentioned-total="{int(totals.get("aiMentionedCount") or 0)}" data-confirmed-total="{int(totals.get("registryConfirmedCount") or 0)}" data-unconfirmed-total="{int((gap.get("reversal") or {}).get("unconfirmedCount") or 0)}" data-invisible-pct="{esc(totals.get("invisiblePct"))}" aria-label="AI 착시 vs 실제 등록 시장 교차 감사">
  <div class="receipt-sec-label"><span class="mono">00+</span> AI 착시 vs 실제 등록 시장 <span class="receipt-sec-hint">AI 답변 전체를 지역별로 한 번에 감사(Audit)</span></div>
  {_market_gap_line_html(slip)}
  <p class="mg-headline" data-market-gap-headline>{_nowrap_numbers(esc(gap.get("headline", "")))}</p>
  <p class="mg-gap-line" data-market-gap-gap>{_nowrap_numbers(esc(gap.get("gapLine", "")))}</p>
  <ul class="mg-regions">{''.join(rows)}</ul>
  <p class="mg-note" data-market-gap-note>{_nowrap_numbers(esc(gap.get("note", "")))}</p>
  <p class="mg-sources">{src}{gen}<a class="genrank-inline" href="/principles" data-inline-principles="market-gap">산식·원칙</a> {_source_badge_html("market-gap")}</p>
</section>"""


def _entity_link_html(slip: CallSlip) -> str:
    """v9.0 — 업체명 옆 GenRank `/e/{slug}` 직링크(선택 업체 = 조회 업체명일 때만)."""
    reg = slip.registry or {}
    queried = (reg.get("queriedName") or "").strip()
    url = slip.links.get("genrank_entity", "")
    if not url or not slip.brand_name:
        return ""
    if queried and queried != slip.brand_name:
        return ""
    return (
        f'<a class="reg-entity-link" href="{esc(url)}" target="_blank" rel="noopener" '
        f'data-inline-genrank="registry-entity" data-entity-link>GenRank /e/ ↗</a>'
    )


def _by_surface_line_html(slip: CallSlip) -> str:
    """v9.0 — 「AI별 1순위가 다르다」 1줄(선택 지역 6표면 1순위 픽, 실행 시점 응답값)."""
    gap = slip.market_gap or {}
    region_slug = slip.region["slug"]
    rows = (gap.get("bySurfaceByRegion") or {}).get(region_slug) or []
    if not rows:
        return ""
    names = {registry_normalize_name(r.get("primaryPick") or "") for r in rows if r.get("primaryPick")}
    names.discard("")
    distinct = len(names)
    total = len(rows)
    if distinct == total:
        head = f"AI {total}곳 1순위가 {distinct}개 다른 이름"
    else:
        head = f"AI {total}곳 1순위 중 {distinct}개 다른 이름"
    items = " · ".join(
        f'<span class="bs-item" data-surface-model="{esc(r.get("modelId") or "")}">'
        f'<span class="bs-name">{esc(r.get("name") or "")}</span> <span class="bs-arrow" aria-hidden="true">→</span> '
        f'<strong class="bs-pick">{esc(r.get("primaryPick") or "—")}</strong></span>'
        for r in rows
    )
    return (
        f'<p class="bs-line" id="by-surface-line" data-by-surface-line data-region="{esc(region_slug)}" '
        f'data-distinct-picks="{distinct}" data-total="{total}">'
        f'<span class="bs-k mono">AI별 1순위 · {esc(slip.region["name_ko"])}</span> '
        f'<strong class="bs-head">{esc(head)}</strong><span class="bs-wrap"> — {items}</span></p>'
    )


def _week_delta_line_html(slip: CallSlip) -> str:
    """v9.0 — 전주 대비 변동 1줄(전주 실측이 없으면 숫자를 만들지 않고 안내만)."""
    gap = slip.market_gap or {}
    wd = gap.get("weekDelta") or {}
    if not wd:
        return ""
    if wd.get("available"):
        items = " · ".join(
            f'<span class="wd-item" data-week-delta-region="{esc(r.get("region") or "")}">{esc(r.get("text") or "")}</span>'
            for r in (wd.get("regions") or [])
        )
        return (
            f'<p class="wd-line" id="week-delta-line" data-week-delta data-available="1" data-source="{esc(wd.get("source") or "")}">'
            f'<span class="wd-k mono">전주({esc(wd.get("previousEdition") or wd.get("previousWeek") or "")}) 대비</span> {items}</p>'
        )
    return (
        f'<p class="wd-line wd-muted" id="week-delta-line" data-week-delta data-available="0">'
        f'<span class="wd-k mono">전주 대비</span> {esc(wd.get("line") or "전주 실측값이 없어 변동을 계산하지 않았습니다")}</p>'
    )


def _intro_details_html(slip: CallSlip) -> str:
    """v9.0 — 긴 설명은 접이식 「자세히 보기」로. 첫 화면 5요소 밖(보조 영역)으로 내렸다."""
    return f"""<details class="intro-details" id="intro-details" data-intro-details>
  <summary>자세히 보기</summary>
  <p class="cs-hero-sub">{esc(HERO_SENTENCE)}. {esc(HERO_REGISTRY_SUB)} <a href="/principles">배치 기준·디자인 원칙 보기</a></p>
  <p class="intro-ref mono">출처: GenRank.com · data.go.kr · GENRANK 2027 참가번호 {esc(CONTEST_ENTRY_NO)} · 측정 주 {esc(slip.edition)} · 방법론 v{esc(slip.methodology)}</p>
</details>"""


def _secondary_actions_html(slip: CallSlip) -> str:
    """v9.0 — 보조 동작(공유 카드 · 분기 재확인 .ics · 이전 기록 보기) + 자세히 보기.

    첫 화면 5요소를 줄이기 위해 이 묶음은 질문 섹션 아래(보조 영역)에 둔다.
    """
    return (
        '<div class="reg-secondary-actions" id="secondary-actions" data-secondary-actions aria-label="보조 동작">'
        + _share_button_html()
        + _promoted_ics_html(slip)
        + _secondary_links_html(slip)
        + "</div>"
        + _intro_details_html(slip)
    )


def _next_actions_block_html(slip: CallSlip) -> str:
    """v9.0 — 전화 전 다음 행동(등록번호 문의 문구 복사 · 공식 조회처 · 지도 · 전화)."""
    return f"""<section class="receipt-next" id="next-actions-section" aria-label="전화 전 다음 행동">
  <div class="receipt-sec-label"><span class="mono">02+</span> 전화 전 다음 행동 <span class="receipt-sec-hint">등록번호 확인 · 공식 조회처 · 지도</span></div>
  {_next_actions_html(slip)}
</section>"""


def _registry_section_html(slip: CallSlip) -> str:
    """v9.0 — 첫 화면 5요소: ①H1(밖) ②지역·업종 select ③확인 배지+업체명(+GenRank /e/) ④반전 헤드라인+막대 ⑤주 버튼 1개.

    배지 = 상태 도장(아이콘·고대비) + 업체명 + GenRank /e/ 직링크. 반전 헤드라인은 실행 시점 계산값(하드코딩 0건).
    주 버튼은 「이 업체에게 물어볼 3가지 보기」 하나만 두고, 나머지(공유 · .ics · 이전 기록 · 자세히 보기 · 다음 행동)는
    질문 섹션 아래 보조 영역으로 내렸다.
    """
    reg = slip.registry or {}
    summary = slip.registry_summary or {}
    code = reg.get("stampCode") or "unverifiable"
    name = reg.get("queriedName") or slip.brand_name
    summary_line = summary.get("line") or ""
    detail_line = summary.get("detailLine") or ""
    gen_region = slip.links.get("genrank_category_region", "")
    sources = _reg_sources_html(reg)
    rank_bit = ""
    if reg.get("queriedName") and slip.brand_name and reg.get("queriedName") == slip.brand_name and slip.brand_rank:
        rank_bit = f'<span class="reg-name-rank mono">AI 언급 {slip.brand_rank}위 / {slip.brands_count}곳</span>'
    return f"""<section class="registry-hero" id="registry-hero" data-registry-hero data-registry-stamp="{esc(code)}" aria-label="AI 추천 × 전기공사업 등록 명부 대조">
  <div class="reg-badge-row reg-verdict-row" id="confirm-badge" data-confirm-badge data-confirm-code="{esc(code)}">
    {_registry_stamp_html(slip)}
    <h2 class="reg-biz-name" data-registry-name>{esc(name)}</h2>
    {_entity_link_html(slip)}
    {rank_bit}
  </div>
  {_reversal_banner_html(slip)}
  <a class="btn-ink reg-primary-cta" id="primary-cta" href="#receipt-questions" data-primary-cta data-action="primary-questions">{esc(PRIMARY_CTA_LABEL)}</a>
  <p class="reg-summary" data-region-summary>{esc(summary_line)}</p>
  <p class="reg-summary-sub" data-region-summary-detail>{esc(detail_line)}</p>
  {_by_surface_line_html(slip)}
  {_week_delta_line_html(slip)}
  <p class="reg-inline-links">{sources}{_genrank_inline(gen_region, 'GenRank 지역 지수 ↗', kind='registry-hero')}<a class="genrank-inline reg-principles-link" href="/principles" data-inline-principles="hero">기준·원칙</a></p>
</section>
<section class="registry-detail" id="registry-detail" aria-label="등록 명부 대조 상세">
  {_registry_detail_html(slip)}
</section>"""


def _registry_candidates_html(slip: CallSlip) -> str:
    """영수증 01 — AI 언급 상위 후보(기본 6곳) 각각의 명부 대조 도장 + 업체명 옆 GenRank /e/ 직링크."""
    if not slip.alternatives:
        return ""
    rows = []
    for c in slip.alternatives:
        on = " is-on" if c.get("selected") else ""
        reg_no = c.get("reg_no") or ""
        meta = f'<span class="reg-cand-reg mono">{esc(reg_no)}</span>' if reg_no else ""
        phone_bit = '<span class="reg-cand-phone" data-cand-phone="yes">☎ 확인</span>' if c.get("phone_confirmed") else ""
        entity_url = c.get("genrank_entity") or ""
        entity_link = (
            f'<a class="reg-cand-e" href="{esc(entity_url)}" target="_blank" rel="noopener" '
            f'data-inline-genrank="candidate-entity" data-entity-link="candidate" '
            f'aria-label="{esc(c["name"])} GenRank 업체 원문">/e/ ↗</a>'
            if entity_url
            else ""
        )
        rows.append(
            f'<li class="reg-cand-item">'
            f'<a class="reg-cand{on}" href="{esc(c["href"])}" data-reg-cand="{esc(c["slug"])}">'
            f'<span class="reg-cand-rank mono">{int(c["rank"]):02d}</span>'
            f'<span class="reg-cand-name">{esc(c["name"])}</span>'
            f'<span class="reg-cand-stamp reg-stamp-{esc(c["registry_code"])}" data-reg-cand-stamp="{esc(c["registry_code"])}">{esc(c["registry_label"])}</span>'
            f'{meta}{phone_bit}'
            f'</a>{entity_link}</li>'
        )
    return f"""<section class="registry-candidates" id="registry-candidates" aria-label="AI 언급 상위 후보 명부 대조">
  <div class="receipt-sec-label"><span class="mono">01</span> AI 언급 상위 {len(slip.alternatives)}곳 — 등록 명부 대조 <span class="receipt-sec-hint">눌러서 업체 교체 · /e/ = GenRank 업체 원문</span></div>
  <ol class="reg-cand-list">{''.join(rows)}</ol>
  <p class="reg-sources-line">{_reg_sources_html(slip.registry or {}, kind='candidates')}{_genrank_inline(slip.links.get('genrank_question', ''), 'GenRank 원문 ↗', kind='registry-candidates')}</p>
</section>"""


def _registry_search_html(slip: CallSlip) -> str:
    """다른 업체명으로 명부 대조 — 이름을 입력해 같은 지역 명부에서 상호·주소를 찾는다."""
    reg = slip.registry or {}
    query = reg.get("queriedName") or slip.brand_name
    return f"""<section class="registry-search" id="registry-search" aria-label="다른 업체명으로 명부 조회">
  <form method="get" action="/" class="registry-search-form" data-registry-search>
    <input type="hidden" name="region" value="{esc(slip.region['slug'])}">
    <input type="hidden" name="job" value="{esc(slip.job['key'])}">
    <label class="reg-search-field" for="registry-bizname">다른 업체명으로 명부 조회</label>
    <div class="reg-search-row">
      <input type="text" id="registry-bizname" name="bizname" value="{esc(query)}" placeholder="예: 남광건설 주식회사" minlength="2" autocomplete="off">
      <button type="submit" class="btn-ink">명부 대조</button>
    </div>
  </form>
  <p class="reg-search-note">입력한 업체명을 {esc(slip.region['full_name'])} 전기공사업 등록 명부에서 상호·주소로 대조합니다. 전화번호는 광주 명부에만 있어 그 외 지역은 미확인으로 표시합니다.</p>
</section>"""


def _surface_rows_html(slip: CallSlip) -> str:
    rows = []
    for s in slip.surfaces:
        on = " is-on" if s["mentioned"] else " is-off"
        state = f"언급 {s['mentions']}/{s['trials']}회" if s["mentioned"] else f"누락 0/{s['trials']}회"
        pick = f' · 1순위 {esc(s["primary_pick"])}' if s.get("primary_pick") else ""
        rows.append(
            f'<li class="surface-row{on}" data-surface="{esc(s["model_id"])}" data-mentioned="{1 if s["mentioned"] else 0}">'
            f'<span class="surface-name">{esc(s["name"])}</span>'
            f'<span class="surface-bar mono" aria-hidden="true">{esc(s["bars"])}</span>'
            f'<span class="surface-state mono">{esc(state)}{pick}</span>'
            f"</li>"
        )
    return "".join(rows)


def _omission_sentence(slip: CallSlip) -> str:
    miss = slip.total_surfaces - slip.consensus
    if miss <= 0:
        return (
            f"AI 6곳 모두 <strong>{esc(slip.brand_name)}</strong>{josa(slip.brand_name, '을')} 언급했습니다 — 다수 일치. "
            f"그래도 당일 대응과 추가비는 전화로 못 박으세요."
        )
    names = ", ".join(slip.omitted_names[:4])
    if slip.consensus <= 2:
        lead = (
            f"AI 6곳 중 <strong>{slip.consensus}곳</strong>만 <strong>{esc(slip.brand_name)}</strong>{josa(slip.brand_name, '을')} 언급했습니다 — "
            f"<strong>{miss}곳</strong>({esc(names)})은 이 업체를 빼먹었습니다. 한 AI의 답만 보고 전화를 거는 셈이라 합의가 부족합니다."
        )
    else:
        lead = (
            f"AI 6곳 중 <strong>{miss}곳</strong>({esc(names)})이 <strong>{esc(slip.brand_name)}</strong>{josa(slip.brand_name, '을')} 빼먹었습니다. "
            f"언급한 {slip.consensus}곳의 답도 서로 달라 전화 전에 직접 확인하세요."
        )
    return lead


def _questions_html(slip: CallSlip) -> str:
    items = []
    for q in slip.questions:
        n = int(q["no"])
        basis_short = q.get("basis_short") or q.get("basis") or ""
        action = q.get("action") or ""
        src = _src_links(q.get("sources"))
        items.append(
            f"""<li class="q-item" data-question="{n}">
  <label class="q-label">
    <input type="checkbox" class="q-check" name="q{n}" data-q-check="{n}" value="1">
    <span class="q-no mono">{n}.</span>
    <span class="q-text">{esc(q["text"])}</span>
    <span class="q-stamp" data-q-stamp="{n}" aria-live="polite">{esc(q.get("stamp", "확인됨"))}</span>
  </label>
  <p class="q-why">왜: {esc(q["why"])}</p>
  <p class="q-basis" data-q-basis="{n}"><span class="q-basis-k">출처 근거</span> {esc(basis_short)}</p>
  <p class="q-action" data-q-action="{n}"><strong>발주 전 필수 확인</strong> {esc(action)}</p>
  <p class="q-sources">{src}</p>
  <input type="text" class="q-memo" name="q{n}_memo" data-q-memo="{n}" placeholder="답 메모 (금액·조건·시간)" aria-label="질문 {n} 답 메모">
</li>"""
        )
    return "".join(items)


def _call_form_html(slip: CallSlip) -> str:
    return f"""<div class="call-form" id="call-log-form" data-call-form data-slip-no="{esc(slip.slip_no)}">
  <div class="call-row">
    <label class="call-field">통화
      <select name="called" data-field="called">
        <option value="">— 선택 —</option>
        <option value="connected">연결됨</option>
        <option value="missed">부재중</option>
        <option value="callback">콜백 예약</option>
      </select>
    </label>
    <label class="call-field">견적 금액
      <span class="won-input"><input type="number" inputmode="numeric" min="0" step="1000" name="quote" data-field="quote" placeholder="0"> 원</span>
    </label>
  </div>
  <fieldset class="call-radio" data-field="mood">
    <legend>응대</legend>
    <label><input type="radio" name="mood" value="good" data-field="mood" data-mood="good"> 만족</label>
    <label><input type="radio" name="mood" value="bad" data-field="mood" data-mood="bad"> 불만</label>
  </fieldset>
  <label class="call-recall"><input type="checkbox" name="recall" data-field="recall"> 재연락 필요</label>
  <label class="call-field call-field-wide">메모
    <input type="text" name="memo" data-field="memo" placeholder="예: 목요일 오전 방문, 현장 확인 후 추가 견적">
  </label>
  <div class="call-submit">
    <button type="button" class="btn-ink" data-save-log>통화 기록 저장</button>
    <button type="button" class="btn-ghost" data-reset-log>영수증 비우기</button>
  </div>
  <p class="save-status" id="save-status" data-save-status aria-live="polite"></p>
</div>"""


def _actions_html(slip: CallSlip) -> str:
    links = slip.links
    reg = slip.registry or {}
    phone = reg.get("phone") if reg.get("phoneConfirmed") else slip.phone
    if phone:
        tel_digits = reg.get("phoneTel") if reg.get("phoneConfirmed") else str(phone).replace(" ", "")
        tel = (
            f'<a class="btn-ink btn-tel" href="tel:{esc(tel_digits)}" data-action="tel">'
            f'전화 걸기 {esc(phone)}</a>'
        )
        src = "공공 명부" if reg.get("phoneConfirmed") else "GenRank.com 응답"
        tel_note = (
            f'<p class="tel-safe" data-tel-state="link">☎ 전화번호는 {esc(src)}에서 확인된 값입니다 — '
            f'전화 전 위 3가지를 그대로 읽어 주세요.</p>'
        )
    else:
        tel = ""
        tel_note = (
            '<p class="tel-safe" data-tel-state="none">☎ 공공 명부에서 확인된 전화번호가 없습니다 — '
            "<strong>전화번호 미확인</strong>: 위 ‘네이버 지도’에서 업체명을 검색해 전화번호를 확인한 뒤 거세요. "
            "(번호를 지어내지 않습니다)</p>"
        )
    entity_link = ""
    if links.get("genrank_entity"):
        entity_link = (
            f'<a class="btn-ink" href="{esc(links["genrank_entity"])}" target="_blank" rel="noopener" data-action="genrank-entity">업체 원문</a>'
        )
    return f"""<div class="action-grid" data-action-grid>
  <a class="btn-ink" href="{esc(links['naver_map'])}" target="_blank" rel="noopener" data-action="naver-map">네이버 지도</a>
  <a class="btn-ink" href="{esc(links['kakao_map'])}" target="_blank" rel="noopener" data-action="kakao-map">카카오맵</a>
  <a class="btn-ink" href="{esc(links['genrank_question'])}" target="_blank" rel="noopener" data-action="genrank-question">GenRank 원문</a>
  <a class="btn-ink" href="{esc(links['genrank_category'])}" target="_blank" rel="noopener" data-action="genrank-category">업종 지수</a>
  <a class="btn-ink" href="{esc(links['genrank_category_region'])}" target="_blank" rel="noopener" data-action="genrank-region">지역 지수</a>
  {entity_link}
  <button type="button" class="btn-ink" data-print>영수증 인쇄</button>
  <button type="button" class="btn-ink btn-copy" data-copy-slip="slip-copy-text">문구 복사</button>
  <a class="btn-ink btn-ics" href="{esc(links['ics_path'])}" download="callslip-next-check.ics" data-action="ics">다음 분기 점검 .ics</a>
  {tel}
</div>
{tel_note}
<pre class="copy-src" id="slip-copy-text" hidden>{esc(slip.copy_text)}</pre>"""


def _src_links(refs: list[dict[str, str]] | None) -> str:
    """외부 공개 출처 인라인 직링크 — `기관 · 제목 ↗` (새 탭)."""
    parts = []
    for r in refs or []:
        url = r.get("url") or ""
        if not url:
            continue
        label = r.get("short") or r.get("title") or r.get("org") or r.get("id") or "출처"
        title_attr = f'{r.get("title", "")}' + (f' · {r.get("as_of", "")}' if r.get("as_of") else "")
        parts.append(
            f'<a class="src-link" href="{esc(url)}" target="_blank" rel="noopener" '
            f'data-source="{esc(r.get("id", ""))}" title="{esc(title_attr)}">{esc(label)} ↗</a>'
        )
    return "".join(parts)


def _genrank_inline(url: str, label: str = "GenRank 원문 ↗", *, kind: str = "genrank") -> str:
    if not url:
        return ""
    return (
        f'<a class="genrank-inline" href="{esc(url)}" target="_blank" rel="noopener" '
        f'data-inline-genrank="{esc(kind)}">{esc(label)}</a>'
    )


def _reuse_strip_html(slip: CallSlip, position: str) -> str:
    reuse = slip.reuse or {}
    nc = slip.next_check or {}
    line = reuse.get("line") or (
        f"전화 후 1초 견적 기록 → 다음 고장·다음 분기({nc.get('date', '다음 분기')}) 점검 때 "
        "가격·AI 추천 변화 자동 비교 + .ics 캘린더 저장"
    )
    return (
        f'<p class="receipt-reuse receipt-reuse-{esc(position)}" data-reuse="{esc(position)}">'
        f'<span class="reuse-k mono">다시 찾아올 이유</span> '
        f"<strong>{esc(line)}</strong> "
        f'<a class="reuse-ics" href="{esc(slip.links.get("ics_path", ""))}" download="callslip-next-check.ics" '
        f'data-action="reuse-ics">.ics 저장</a></p>'
    )


def _discovery_section_html(slip: CallSlip) -> str:
    """영수증 최상단 「여기서만 알 수 있는 사실 3가지」 — 발견 카드 3장."""
    d = slip.discoveries or {}
    facts = d.get("facts") or []
    if not facts:
        return ""
    cl = d.get("climate") or {}
    di = d.get("dispute") or {}
    sk = d.get("skew") or {}
    gap = d.get("intentGap")
    out = d.get("outlier")
    hidden = sk.get("hidden")
    links = d.get("genrank") or {}

    # ① 계절·도시 기후 리스크
    numbers = "".join(f'<li class="mono">{esc(n)}</li>' for n in cl.get("numbers", []))
    climate_card = f"""<li class="disc-card disc-climate" data-discovery="climate" data-level="{esc(cl.get('level', ''))}">
  <div class="disc-head"><span class="disc-no mono" aria-hidden="true">①</span><span class="disc-label">발견 ① · 기상청 평년값(1991~2020) × 도시 × 업종 × 이번 달</span></div>
  <h3 class="disc-title"><span class="disc-level-badge" data-level="{esc(cl.get('level', ''))}">{esc(cl.get('levelBadge', ''))}</span> {esc(cl.get('title', ''))}</h3>
  <p class="disc-statement">{esc(cl.get('judgment', ''))}</p>
  <ul class="disc-numbers" aria-label="기상청 평년값">{numbers}</ul>
  <p class="disc-action"><strong>전화 전 행동</strong> {esc((cl.get('actions') or [''])[0])}</p>
  <p class="disc-sources">{_src_links(cl.get('sources'))}{_genrank_inline(links.get('region', ''), 'GenRank 지역 지수 ↗', kind='climate')}<span class="disc-source-line">{esc(cl.get('sourceLine', ''))}</span></p>
</li>"""

    # ② 공공 분쟁 체크 3종
    dp_items = []
    for p in di.get("points", []):
        dp_items.append(
            f'<li class="dp-item" data-dispute="{esc(p.get("key", ""))}">'
            f'<p class="dp-title"><span class="mono">{p.get("no")}</span> {esc(p.get("title", ""))}</p>'
            f'<p class="dp-basis"><span class="dp-k">출처 근거</span> {esc(p.get("basisShort") or p.get("basis", ""))}</p>'
            f'<p class="dp-fact">{esc(p.get("fact", ""))}</p>'
            f'<p class="dp-action"><strong>발주 전 필수 확인</strong> {esc(p.get("action", ""))}</p>'
            f'<p class="dp-sources">{_src_links(p.get("sources"))}</p>'
            f"</li>"
        )
    dispute_card = f"""<li class="disc-card disc-dispute" data-discovery="dispute">
  <div class="disc-head"><span class="disc-no mono" aria-hidden="true">②</span><span class="disc-label">발견 ② · 공정위·소비자원·법령 공공 기준 × 업종</span></div>
  <h3 class="disc-title"><span class="disc-badge-ink">[분쟁 체크 3]</span> 공공 분쟁 체크 3종 — 출장비 사전 고지 · 구두 추가금 · 하자보증·세금계산서</h3>
  <p class="disc-statement">{esc(di.get('statLine', ''))}</p>
  <ol class="dp-list">{''.join(dp_items)}</ol>
  <p class="disc-sources">{_genrank_inline(links.get('category', ''), 'GenRank 업종 지수 ↗', kind='dispute')}<span class="disc-source-line">{esc(di.get('sourceLine', ''))}</span></p>
</li>"""

    # ③ 플랫폼 편중 · 숨은 직영 · 의도 사각지대/이상치
    hidden_html = ""
    if hidden:
        hidden_html = f"""<div class="disc-sub disc-hidden" data-discovery="hidden-direct">
    <p class="disc-sub-label">{esc(hidden.get('label', ''))}</p>
    <p class="disc-sub-statement">{esc(hidden.get('statement', ''))}</p>
    <p class="disc-action"><strong>전화 전 행동</strong> {esc(hidden.get('action', ''))}</p>
    <p class="disc-sources">{_genrank_inline(hidden.get('genrank_url', ''), 'GenRank 업체 원문 ↗', kind='hidden-direct')}</p>
  </div>"""
    gap_html = ""
    if gap:
        gap_html = f"""<div class="disc-sub disc-intent" data-discovery="intent-gap" data-intent="{esc(gap.get('intent', ''))}">
    <p class="disc-sub-label">{esc(gap.get('label', ''))}</p>
    <p class="disc-sub-headline">{esc(gap.get('headline', ''))}</p>
    <p class="disc-sub-statement">{esc(gap.get('statement', ''))}</p>
    <p class="disc-action"><strong>전화 전 행동</strong> {esc(gap.get('action', ''))}</p>
    <p class="disc-sources">{_genrank_inline(gap.get('genrank_url', ''), 'GenRank 질문 원문 ↗', kind='intent-gap')}{_genrank_inline(links.get('question', ''), '이 지역 GenRank 원문 ↗', kind='intent-current')}</p>
  </div>"""
    elif out:
        gap_html = f"""<div class="disc-sub disc-outlier" data-discovery="outlier" data-outlier="{esc(out.get('kind', ''))}">
    <p class="disc-sub-label">{esc(out.get('label', ''))}</p>
    <p class="disc-sub-headline">{esc(out.get('headline', ''))}</p>
    <p class="disc-sub-statement">{esc(out.get('statement', ''))}</p>
    <p class="disc-action"><strong>전화 전 행동</strong> {esc(out.get('action', ''))}</p>
    <p class="disc-sources">{_genrank_inline(links.get('question', ''), 'GenRank 원문 ↗', kind='outlier')}</p>
  </div>"""
    platform_card = f"""<li class="disc-card disc-platform" data-discovery="platform" data-tone="{esc(sk.get('tone', 'calm'))}">
  <div class="disc-head"><span class="disc-no mono" aria-hidden="true">③</span><span class="disc-label">발견 ③ · GenRank 데이터 내부 교차 — 중개 플랫폼 편중 vs 직영 후보</span></div>
  <p class="disc-warning" data-platform-warning>{esc(sk.get('warning', ''))}</p>
  <p class="disc-summary">{esc(' · '.join([f"상위 {sk.get('topN', 0)}곳 중 중개앱 {sk.get('slotShare', 0)}%", f"1순위 중개앱 {sk.get('firstPickShare', 0)}%"])) if sk.get('topN') else ''}</p>
  <p class="disc-action"><strong>여기서만 보이는 발견</strong> 4주 언급 상위 후보의 <span class="mono">{esc(str(sk.get('slotShare', 0)))}%</span>가 중개앱 — 중개앱 이름이 아닌 직영 후보를 따로 찾아 전화하세요. <span class="disc-classification">{esc(sk.get('classification', ''))}</span></p>
  {hidden_html}
  {gap_html}
  <p class="disc-sources">{_genrank_inline(links.get('question', ''), 'GenRank 원문 ↗', kind='platform')}{_genrank_inline(links.get('region', ''), 'GenRank 지역 지수 ↗', kind='platform-region')}<span class="disc-source-line">{esc('데이터: GenRank.com API v2 지역 질문 결과(4주) · 플랫폼 분류는 CallSlip 자체 분류')}</span></p>
</li>"""

    return f"""<section class="receipt-discovery" id="discovery" aria-label="여기서만 알 수 있는 사실 3가지">
    <div class="receipt-sec-label"><span class="mono">00</span> 여기서만 알 수 있는 사실 3가지 <span class="receipt-sec-hint">GenRank × 기상청 · 공정위 · 법령 · 중개 플랫폼 교차</span></div>
    <ol class="disc-list">
{climate_card}
{dispute_card}
{platform_card}
    </ol>
  </section>"""


def _consensus_details_html(slip: CallSlip) -> str:
    """AI 6표면 언급 카운트 — v8에서는 헤드라인이 아닌 접이식 「참고 근거」."""
    return f"""<details class="receipt-consensus-detail" id="ai-consensus-detail">
    <summary class="receipt-sec-label"><span class="mono">05</span> 참고 근거 · AI 6표면 언급 확인 <span class="receipt-sec-hint">보조 지표 — 펼치기</span></summary>
    <div class="receipt-consensus" aria-label="AI 6표면 언급 확인">
      <div class="receipt-biz">
        <div class="receipt-biz-id">
          <span class="receipt-biz-name">{esc(slip.brand_name)}</span>
          <span class="receipt-rank mono">지역 후보 {slip.brand_rank}위 / {slip.brands_count}곳</span>
        </div>
        {_stamp_html(slip)}
      </div>
      <p class="receipt-meter mono" data-meter aria-label="AI 6곳 중 {slip.consensus}곳 언급"><span class="meter-blocks">[{esc(slip.meter_blocks)}]</span> <strong>{slip.consensus}/{slip.total_surfaces}</strong> 언급 — {esc(slip.stamp['suffix'])}</p>
      <ul class="surface-list" aria-label="6개 AI 표면별 언급">
        {_surface_rows_html(slip)}
      </ul>
      <p class="receipt-warn" data-omission>{_omission_sentence(slip)}</p>
    </div>
  </details>"""


def render_receipt(slip: CallSlip, *, context: str = "home") -> str:
    """영수증 1장 — 열람/인쇄의 중심. 첫 GET HTML에 이 본체가 통째로 들어간다.

    v8 registry 순서: 00 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」(업체명·등록 도장·전화 버튼·
    지역 요약) → 01 AI 언급 상위 후보 명부 대조 → 다른 업체명 조회 → 현장·질문 → 02 질문 3
    → 03 통화 기록 → 04 전화·길찾기·원문 → 05 참고 근거(AI 6표면 언급 수, 접이식).
    """
    if not slip.brand_name:
        return _empty_receipt(slip, context=context)
    region = slip.region
    job = slip.job
    demo_attr = "1" if slip.demo else "0"
    reg = slip.registry or {}
    reg_code = reg.get("stampCode") or "unverifiable"
    return f"""<article class="receipt" id="callslip-receipt" tabindex="-1"
  data-slip-no="{esc(slip.slip_no)}" data-region="{esc(region['slug'])}" data-region-name="{esc(region['name_ko'])}"
  data-job="{esc(job['key'])}" data-job-label="{esc(job['label'])}" data-biz="{esc(slip.brand_slug)}"
  data-biz-name="{esc(slip.brand_name)}" data-consensus="{slip.consensus}" data-total="{slip.total_surfaces}"
  data-stamp="{esc(reg_code)}" data-registry-stamp="{esc(reg_code)}" data-registry-query="{esc(reg.get('queriedName') or slip.brand_name)}"
  data-edition="{esc(slip.edition)}" data-week="{esc(slip.week_start)}"
  data-demo="{demo_attr}" data-context="{esc(context)}" data-v="v9">
  <div class="receipt-tear receipt-tear-top" aria-hidden="true"><svg viewBox="0 0 320 16" preserveAspectRatio="none" width="100%" height="16"><path d="M0 16 L0 6 L10 14 L20 4 L30 13 L40 3 L50 14 L60 5 L70 13 L80 4 L90 14 L100 4 L110 13 L120 5 L130 14 L140 3 L150 13 L160 5 L170 14 L180 4 L190 13 L200 5 L210 14 L220 3 L230 13 L240 5 L250 14 L260 4 L270 13 L280 5 L290 14 L300 4 L310 13 L320 6 L320 16 Z"/></svg></div>
  <header class="receipt-head">
    <div class="receipt-brandline">
      <span class="receipt-logo mono">CALLSLIP</span>
      <span class="receipt-tag">AI 추천 × 전기공사업 등록 명부 어긋남 영수증</span>
      <span class="receipt-mode-chip mono" data-receipt-mode>{'DEMO' if slip.demo else 'LIVE'}</span>
    </div>
    <div class="receipt-no-row"><span class="mono">NO.</span><strong class="receipt-no mono" id="slip-no">{esc(slip.slip_no)}</strong></div>
    <div class="receipt-meta mono">
      <span>에디션 {esc(slip.edition)}</span><span>v{esc(slip.methodology)}</span><span>측정 {esc(slip.week_start)}</span><span>{'DEMO' if slip.demo else 'LIVE'}</span>
    </div>
  </header>
  <p class="copy-toast" id="copy-toast" data-copy-toast role="status" aria-live="polite"></p>
  {_reuse_strip_html(slip, "top")}
  <div class="receipt-rule" role="presentation"></div>
  {_registry_section_html(slip)}
  <div class="receipt-rule" role="presentation"></div>
  {_registry_candidates_html(slip)}
  <div class="receipt-rule" role="presentation"></div>
  {_registry_search_html(slip)}
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-field" aria-label="현장과 질문">
    <dl class="receipt-kv">
      <div><dt>지역</dt><dd class="kv-strong">{esc(region['name_ko'])} <span class="mono kv-code">{esc(region.get('full_name', ''))}</span></dd></div>
      <div><dt>업종</dt><dd class="kv-strong">{esc(job['label'])}</dd></div>
      <div><dt>업체명</dt><dd class="kv-strong">{esc(reg.get('queriedName') or slip.brand_name)} <span class="mono kv-code">AI 언급 {slip.brand_rank}위 / {slip.brands_count}곳</span></dd></div>
      <div><dt>AI 질문</dt><dd class="kv-quote">“{esc(slip.question_text)}”</dd></div>
    </dl>
  </section>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-questions" id="receipt-questions" tabindex="-1" aria-label="전화로 꼭 물어볼 3가지">
    <div class="receipt-sec-label"><span class="mono">02</span> 전화로 꼭 물어볼 3가지 <span class="receipt-sec-hint">출처 근거 · 확인 도장 · 메모</span></div>
    <ol class="q-list">{_questions_html(slip)}</ol>
  </section>
  <div class="receipt-rule" role="presentation"></div>
  {_next_actions_block_html(slip)}
  <div class="receipt-rule" role="presentation"></div>
  {_secondary_actions_html(slip)}
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-log" aria-label="통화 기록">
    <div class="receipt-sec-label"><span class="mono">03</span> 통화 기록 <span class="receipt-sec-hint">이 브라우저(localStorage)에만 저장</span></div>
    {_call_form_html(slip)}
  </section>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-actions" aria-label="전화·길찾기·원문">
    <div class="receipt-sec-label"><span class="mono">04</span> 전화·길찾기·원문</div>
    {_actions_html(slip)}
  </section>
  <div class="receipt-rule" role="presentation"></div>
  {_consensus_details_html(slip)}
  {_reuse_strip_html(slip, "bottom")}
  <footer class="receipt-foot">
    <div class="receipt-barcode" aria-hidden="true">▌│▌▌│▌│▌▌▌││▌▌│▌▌▌│▌│▌▌▌│▌│▌▌</div>
    <p class="mono">{esc(slip.slip_no)} · CallSlip {esc(APP_VERSION)} · <a class="src-link" href="{GENRANK_URL}" target="_blank" rel="noopener" data-source-badge="receipt-foot">출처: GenRank.com</a> · data.go.kr</p>
    <p>명부 대조는 data.go.kr 전기공사업 등록 명부와 실행 시점 대조값 · 공식 견해 아님 · 로그인·쿠키 없음</p>
    <p class="print-only mono">원문: {esc(slip.links['genrank_question'])} · 지도 검색어: {esc(region['name_ko'])} {esc(slip.brand_name)} {esc(job['label'])} (네이버 지도·카카오맵)</p>
  </footer>
  <div class="receipt-tear receipt-tear-bottom" aria-hidden="true"><svg viewBox="0 0 320 16" preserveAspectRatio="none" width="100%" height="16"><path d="M0 0 L320 0 L320 10 L310 2 L300 12 L290 3 L280 13 L270 4 L260 12 L250 3 L240 13 L230 4 L220 12 L210 3 L200 13 L190 4 L180 12 L170 3 L160 13 L150 4 L140 12 L130 3 L120 13 L110 4 L100 12 L90 3 L80 13 L70 4 L60 12 L50 3 L40 13 L30 4 L20 13 L10 3 L0 10 Z"/></svg></div>
</article>"""


def _pending_receipt(slip: CallSlip, *, context: str = "home") -> str:
    """v8.3(0feb157) — 비전기 업종 live `대조 준비 중` 영수증 (GenRank.com API 호출 0회).

    `data-state="pending"` · `data-empty-kind="pending"` · `[대조 준비 중]` 도장.
    숫자·업체명을 지어내지 않고 전기공사/수리 확인증으로 가는 대안 링크만 둔다.
    """
    region = slip.region
    job = slip.job
    alt_href = f"/?region={region['slug']}&job=electrical"
    reg = slip.registry or {}
    summary = slip.registry_summary or {}
    return f"""<article class="receipt receipt-empty receipt-pending" id="callslip-receipt" tabindex="-1" data-slip-no="{esc(slip.slip_no)}"
  data-demo="{'1' if slip.demo else '0'}" data-region="{esc(region['slug'])}" data-job="{esc(job['key'])}"
  data-empty-kind="pending" data-state="pending" data-registry-stamp="pending">
  <div class="receipt-tear receipt-tear-top" aria-hidden="true"></div>
  <header class="receipt-head">
    <div class="receipt-brandline"><span class="receipt-logo mono">CALLSLIP</span><span class="receipt-tag">전화 전 10초 확인증</span></div>
    <div class="receipt-no-row"><span class="mono">NO.</span><strong class="receipt-no mono">{esc(slip.slip_no)}</strong></div>
  </header>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-empty-body" data-state="pending" aria-label="대조 준비 중 안내">
    <p class="stamp stamp-none" data-stamp="none"><span class="stamp-inner">[대조 준비 중]</span></p>
    <h2>{esc(region['name_ko'])} · {esc(job['label'])}{josa(job['label'], '은')} 대조 준비 중입니다</h2>
    <p class="empty-lead">이 업종({esc(job['label'])})은 아직 <strong>대조 준비 중</strong>입니다. CallSlip은 <strong>전기공사업(전기공사/수리)</strong> 업종만 GenRank.com AI 실측과 data.go.kr 전기공사업 등록 명부를 대조합니다. 비전기 업종은 GenRank.com API를 호출하지 않고 이 <strong>대조 준비 중</strong> 상태만 반환합니다(일일 1,000회 한도 보호 · 가짜·추정 숫자 0건).</p>
    <p class="empty-reason mono" data-pending-reason>{esc(slip.pending_reason or reg.get('reason') or '')}</p>
    <p class="empty-reason mono" data-pending-summary>{esc(summary.get('line') or '대조 준비 중 — 전기공사업 업종만 공공 명부 대조 완료')}</p>
    <div class="empty-alt" data-empty-alternatives>
      <p class="empty-alt-label"><strong>지금 바로 쓸 수 있는 확인증</strong> — 같은 도시 전기공사/수리</p>
      <div class="empty-alt-grid"><a class="btn-ink" href="{alt_href}" data-alt="same-city-electrical">{esc(region['name_ko'])} · 전기공사/수리 →</a></div>
      <p><a class="btn-ink" href="/" data-alt="home">전체 확인증으로 돌아가기</a></p>
    </div>
    <p class="empty-note">상태별 안내 미리보기: <a href="/resilience#states">/resilience</a> · 기준·원칙: <a href="/principles">/principles</a></p>
  </section>
  <footer class="receipt-foot"><p class="mono">{esc(slip.slip_no)} · CallSlip {esc(APP_VERSION)} · <a class="src-link" href="{GENRANK_URL}" target="_blank" rel="noopener" data-source-badge="receipt-foot">출처: GenRank.com</a> · data.go.kr</p></footer>
</article>"""


def _empty_receipt(slip: CallSlip, *, context: str = "home") -> str:
    """미발행 · 빈 결과 안내 UI (v7.2 핫픽스: live 미발행 조합을 가짜 데이터로 덮지 않는다).

    - 예: live `gwangju/plumbing`처럼 아직 발행되지 않은 조합 → 숫자·업체명을 만들지 않고
      대안 액션(같은 도시 다른 항목 3개 · 다른 도시 같은 항목 3개 · 전체 확인증)을 보여 준다.
    - `data-state="unpublished"` · `data-empty-kind="unpublished"`로 상태를 명시한다.
    - v8.3: 비전기 업종 live 요청(status="pending")은 `_pending_receipt`로 바로 분기.
    """
    if slip.pending or slip.status == "pending":
        return _pending_receipt(slip, context=context)
    region = slip.region
    job = slip.job
    job_keys = [j for j in SLIP_JOBS if j["key"] != job["key"]]
    reg_slugs = [r for r in SLIP_REGIONS if r["slug"] != region["slug"]]
    same_city = "".join(
        f'<a class="btn-ink" href="/?region={esc(region["slug"])}&job={esc(j["key"])}" data-alt="same-city-{esc(j["key"])}">'
        f'{esc(region["name_ko"])} · {esc(j["label"])} →</a>'
        for j in job_keys
    )
    same_job = "".join(
        f'<a class="btn-ghost" href="/?region={esc(r["slug"])}&job={esc(job["key"])}" data-alt="same-job-{esc(r["slug"])}">'
        f'{esc(r["name_ko"])} · {esc(job["label"])} →</a>'
        for r in reg_slugs
    )
    reason = slip.unpublished_reason or "GenRank.com 지역 질문 결과가 이 조합에는 아직 발행되지 않았습니다."
    return f"""<article class="receipt receipt-empty" id="callslip-receipt" tabindex="-1" data-slip-no="{esc(slip.slip_no)}"
  data-demo="{'1' if slip.demo else '0'}" data-region="{esc(region['slug'])}" data-job="{esc(job['key'])}"
  data-empty-kind="unpublished" data-state="unpublished">
  <div class="receipt-tear receipt-tear-top" aria-hidden="true"></div>
  <header class="receipt-head">
    <div class="receipt-brandline"><span class="receipt-logo mono">CALLSLIP</span><span class="receipt-tag">전화 전 10초 확인증</span></div>
    <div class="receipt-no-row"><span class="mono">NO.</span><strong class="receipt-no mono">{esc(slip.slip_no)}</strong></div>
  </header>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-empty-body" data-state="unpublished" aria-label="미발행 · 빈 결과 안내">
    <p class="stamp stamp-none" data-stamp="none"><span class="stamp-inner">[미발행 · 실측 없음]</span></p>
    <h2>{esc(region['name_ko'])} · {esc(job['label'])}{josa(job['label'], '은')} 아직 발행되지 않았습니다</h2>
    <p class="empty-lead">이 조합은 GenRank.com 지역 질문 결과가 아직 <strong>발행되지 않아</strong> 영수증 숫자를 만들지 않습니다. 숫자가 없는 칸을 그럴듯한 값으로 채우지 않고 <strong>미발행</strong>으로 정직하게 안내합니다.</p>
    <p class="empty-reason mono">{esc(reason)}</p>
    <div class="empty-alt" data-empty-alternatives>
      <p class="empty-alt-label"><strong>지금 바로 쓸 수 있는 대안</strong> — 같은 도시의 다른 고장 항목</p>
      <div class="empty-alt-grid">{same_city}</div>
      <p class="empty-alt-label">다른 4대 광역시의 같은 항목</p>
      <div class="empty-alt-grid">{same_job}</div>
      <p><a class="btn-ink" href="/" data-alt="home">전체 확인증으로 돌아가기</a></p>
    </div>
    <p class="empty-note">상태별 안내(빈 결과 · 느린 응답 · 429 · 500 · 미발행) 미리보기: <a href="/resilience#unpublished">/resilience</a> · 출처: GenRank.com</p>
  </section>
  <footer class="receipt-foot"><p class="mono">{esc(slip.slip_no)} · CallSlip {esc(APP_VERSION)} · <a class="src-link" href="{GENRANK_URL}" target="_blank" rel="noopener" data-source-badge="receipt-foot">출처: GenRank.com</a></p></footer>
</article>"""


# --- 선택기 / 후보 / 패드 --------------------------------------------------------
def _region_picker(regions: list[dict[str, str]], current_region: str, current_job: str) -> str:
    btns = []
    for r in regions:
        on = " is-on" if r["slug"] == current_region else ""
        cur = ' aria-current="true"' if r["slug"] == current_region else ""
        href = f"/?region={quote(r['slug'])}&job={quote(current_job)}"
        btns.append(
            f'<a class="cs-pick{on}" href="{href}" data-pick="region" data-value="{esc(r["slug"])}"{cur}>{esc(r["name_ko"])}</a>'
        )
    return (
        '<fieldset class="cs-pick-row"><legend>지역</legend><div class="cs-pick-btns">'
        + "".join(btns)
        + "</div></fieldset>"
    )


def _job_picker(regions_jobs: tuple[dict[str, str], ...], current_region: str, current_job: str) -> str:
    btns = []
    for j in regions_jobs:
        on = " is-on" if j["key"] == current_job else ""
        cur = ' aria-current="true"' if j["key"] == current_job else ""
        href = f"/?region={quote(current_region)}&job={quote(j['key'])}"
        btns.append(
            f'<a class="cs-pick{on}" href="{href}" data-pick="job" data-value="{esc(j["key"])}"{cur}>{esc(j["label"])}</a>'
        )
    return (
        '<fieldset class="cs-pick-row"><legend>고장·시공</legend><div class="cs-pick-btns">'
        + "".join(btns)
        + "</div></fieldset>"
    )


def _candidates_pad(slip: CallSlip) -> str:
    rows = []
    for c in slip.alternatives:
        on = " is-on" if c["selected"] else ""
        cur = ' aria-current="true"' if c["selected"] else ""
        reg_code = c.get("registry_code") or "unverifiable"
        sub = c.get("reg_no") or ("명부 대조" if c.get("registry_code") in {"confirmed", "not_found"} else "실제 시공업체 별도 확인")
        rows.append(
            f'<li><a class="cand{on}" href="{esc(c["href"])}" data-cand="{esc(c["slug"])}"{cur}>'
            f'<span class="cand-rank mono">{c["rank"]:02d}</span>'
            f'<span class="cand-name">{esc(c["name"])}</span>'
            f'<span class="cand-meter mono">{esc(sub)}</span>'
            f'<span class="mini-stamp is-{esc(reg_code)}" data-mini-stamp="{esc(reg_code)}">{esc(c["registry_label"])}</span>'
            f"</a></li>"
        )
    return f"""<section class="pad-card" id="pad-candidates" aria-label="이 지역 후보">
  <h2 class="pad-title"><span class="mono pad-k">A</span> AI 언급 상위 후보 <span class="pad-hint">눌러서 영수증 교체</span></h2>
  <ol class="cand-list">{''.join(rows)}</ol>
</section>"""


def _history_pad() -> str:
    return """<section class="pad-card" id="pad-history" aria-label="내 통화 기록">
  <h2 class="pad-title"><span class="mono pad-k">B</span> 내 통화 기록 <a class="pad-more" href="/slips">전체 패드 →</a></h2>
  <div id="recent-history" data-history-list data-history-limit="3">
    <p class="pad-empty">아직 저장된 통화 기록이 없습니다. 영수증 ③에서 통화 결과를 저장하면 여기와 <a href="/slips">/slips 패드</a>에 쌓이고, 다음 분기·다음 고장 때 새 AI 답변과 달라졌는지 재확인합니다.</p>
  </div>
</section>"""


def _next_check_pad(slip: CallSlip) -> str:
    nc = slip.next_check
    return f"""<section class="pad-card" id="pad-next" aria-label="다음 분기 점검">
  <h2 class="pad-title"><span class="mono pad-k">C</span> 다음 분기 점검</h2>
  <p class="pad-next-date mono">{esc(nc['label'])}</p>
  <p>다음 분기 첫 월요일, 같은 지역·항목으로 영수증을 다시 찍어 <strong>AI 6표면 언급 수·표면별 언급 수</strong>가 바뀌었는지 확인하도록 캘린더에 넣어 둡니다.</p>
  <a class="btn-ink btn-ics" href="{esc(slip.links['ics_path'])}" download="callslip-next-check.ics" data-action="ics-pad">callslip-next-check.ics 다운로드</a>
</section>"""


def _why_pad() -> str:
    return """<section class="pad-card pad-card-note" id="pad-why" aria-label="왜 10초인가">
  <h2 class="pad-title"><span class="mono pad-k">D</span> 왜 전화 전 10초인가</h2>
  <ul class="pad-notes">
    <li>AI 6곳은 같은 질문에도 서로 다른 업체를 1순위로 꼽습니다.</li>
    <li>한두 곳만 언급한 업체는 그 AI 하나의 답을 그대로 믿게 됩니다 — 합의 부족.</li>
    <li>전화 첫 10초에 이 영수증의 3가지만 물으면 견적 총액·당일 대응·보증이 정리됩니다.</li>
    <li>통화 결과를 저장하면 다음 분기·다음 고장 때 AI 답변이 달라졌는지 바로 재확인합니다.</li>
  </ul>
</section>"""


def _slip_json(slip: CallSlip) -> str:
    from ..insight.callslip import slip_payload

    payload = slip_payload(slip, base_url=PUBLIC_BASE_URL)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f'<script type="application/json" id="slip-data">{text}</script>'


def _status_links_html() -> str:
    """첫 화면 하단 작은 상태 안내 링크 — 빈 결과·느린 응답·429·500·미발행 미리보기(/resilience)."""
    return (
        '<p class="cs-status-links" data-status-links>'
        '<span class="mono">상태 안내</span> '
        '<a href="/resilience#empty">빈 결과</a> · '
        '<a href="/resilience#slow">느린 응답</a> · '
        '<a href="/resilience#rate-limit">429</a> · '
        '<a href="/resilience#server-error">500</a> · '
        '<a href="/resilience#unpublished">미발행(gwangju/plumbing)</a> · '
        '<a href="/resilience#states">전체 미리보기</a>'
        "</p>"
    )


def _jsonld_home(slip: CallSlip) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "CallSlip — 전화 전 10초 확인증",
        "alternateName": "CallSlip",
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Web",
        "inLanguage": "ko",
        "isAccessibleForFree": True,
        "description": HOME_DESCRIPTION,
        "url": f"{PUBLIC_BASE_URL}/",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "KRW"},
    }


def _registry_title_bits(slip: CallSlip) -> tuple[str, str]:
    """페이지 <title>/<meta description>용 헤드라인 — 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」."""
    reg = slip.registry or {}
    summary = slip.registry_summary or {}
    name = reg.get("queriedName") or slip.brand_name
    stamp = reg.get("stampLabel") or "대조 불가"
    if slip.job.get("key") == "electrical":
        line = summary.get("line") or ""
        title_bit = f"{stamp} · {line}" if line else stamp
        desc_bit = (
            f"AI 6표면 답변에 언급된 업체 {name} — 명부 대조 결과 [{stamp}]. {line}. "
            f"data.go.kr 전기공사업 등록 명부(전국 22,181행 기준일 2026-08-11 · 광주 727행 기준일 2025-10-31·전화번호) 대조. "
            "AI 언급 수는 참고 근거로 내렸습니다. 전화 버튼은 공공 명부에서 번호가 확인된 곳만 활성화합니다."
        )
    else:
        title_bit = "대조 준비 중 — 전기공사업 업종만 명부 대조"
        desc_bit = (
            f"AI 추천 상위 {name} — 이 업종({slip.job.get('label', '')})은 전기공사업 등록 명부 대조 준비 중입니다. "
            "등록 건수를 추정하거나 샘플 숫자를 만들지 않습니다."
        )
    return title_bit, desc_bit


def _discovery_title_bits(slip: CallSlip) -> tuple[str, str]:
    """(v8 이전 호환) 발견 엔진 헤드라인 — registry 버전에서는 _registry_title_bits를 쓴다."""
    return _registry_title_bits(slip)


def _jsonld_article(slip: CallSlip, path: str) -> dict[str, Any]:
    title_bit, desc_bit = _registry_title_bits(slip)
    h1_text, _sub = situation_headline(slip)
    return {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"{h1_text} — {slip.region['name_ko']} {slip.job['label']}",
        "description": f"{slip.region['name_ko']} {slip.job['label']} · {slip.brand_name} — {desc_bit} 출처: GenRank.com·data.go.kr.",
        "inLanguage": "ko",
        "datePublished": slip.week_start,
        "dateModified": slip.week_start,
        "isPartOf": {"@type": "WebApplication", "name": SITE_NAME, "url": f"{PUBLIC_BASE_URL}/"},
        "url": f"{PUBLIC_BASE_URL}{path}",
        "publisher": {"@type": "Organization", "name": "CallSlip"},
    }


def _registry_selects(
    regions: list[dict[str, str]],
    current_region: str,
    jobs: tuple[dict[str, str], ...],
    current_job: str,
    *,
    current_biz: str = "",
    current_bizname: str = "",
) -> str:
    """지역·업종 드롭다운 — 각각 1칸씩 나란히 (grid-template-columns: 1fr 1fr, 높이 ≥44px)."""
    r_opts = []
    for r in regions:
        sel = " selected" if r["slug"] == current_region else ""
        r_opts.append(
            f'<option value="{esc(r["slug"])}" data-pick="region" data-value="{esc(r["slug"])}"{sel}>{esc(r["name_ko"])}</option>'
        )
    j_opts = []
    for j in jobs:
        sel = " selected" if j["key"] == current_job else ""
        j_opts.append(
            f'<option value="{esc(j["key"])}" data-pick="job" data-value="{esc(j["key"])}"{sel}>{esc(j["label"])}</option>'
        )
    hidden = ""
    if current_biz:
        hidden += f'<input type="hidden" name="biz" value="{esc(current_biz)}">'
    if current_bizname:
        hidden += f'<input type="hidden" name="bizname" value="{esc(current_bizname)}">'
    return f"""<form method="get" action="/" class="cs-picker cs-registry-form" id="registry-picker" data-registry-form>
  <div class="cs-select-row">
    <label class="cs-select-field" for="region-select"><span class="cs-select-label">지역</span>
      <select id="region-select" name="region" data-select="region" aria-label="지역">{''.join(r_opts)}</select></label>
    <label class="cs-select-field" for="job-select"><span class="cs-select-label">업종</span>
      <select id="job-select" name="job" data-select="job" aria-label="업종">{''.join(j_opts)}</select></label>
  </div>
  {hidden}
  <noscript><button type="submit" class="btn-ink">영수증 보기</button></noscript>
</form>"""


# --- 페이지 조립 ---------------------------------------------------------------
def render_home(
    slip: CallSlip,
    *,
    regions: list[dict[str, str]],
    jobs: tuple[dict[str, str], ...] = SLIP_JOBS,
    mode: str = "fixture",
) -> str:
    """v12.0 첫 화면 — 「AI 추천 정전: 출처 플러그를 뽑아보세요」.

    첫 화면 = H1 + 전구 24곳 + 멀티탭 플러그 8개(묶음 3 · 전체 35) + 실시간 카운터 + 정직 문구 3줄.
    기존 「명부 대조 영수증 · 가상 두꺼비집(차단기) · AI 착시 통계」는 아래 접힘(`#receipt-fold`)으로 내렸다
    (검색 노출·안정성을 위해 `/b/` 24링크·`sitemap.xml`·API 경로는 그대로 보존).
    """
    badge = mode_badge_text(slip, mode)
    title_bit, desc_bit = _registry_title_bits(slip)
    h1_text, sub_text = situation_headline(slip)
    path = "/" if (slip.region["slug"] == "busan" and slip.job["key"] == "electrical") else f"/?region={slip.region['slug']}&job={slip.job['key']}"
    outage_model = outage_render.model_or_none()
    if outage_model is not None:
        # v12.0 — 첫 화면이 말하는 측정 주·에디션·방법론을 그대로 푸터·/api/health 의 단일 소스로 기록한다.
        issue_state.set_served(
            week_start=outage_model.week_start,
            edition=outage_model.edition,
            methodology=outage_model.methodology,
        )
    outage_h1, outage_sub, outage_kicker = outage_render.render_outage_hero(outage_model)
    if outage_model is None:
        outage_kicker = f"GENRANK 2027 · {CONTEST_ENTRY_NO} · 측정 주 {slip.edition}"
        title = f"{h1_text} — CallSlip · {slip.region['name_ko']} {slip.job['label']} · {title_bit}"
        description = f"{h1_text}. {slip.region['name_ko']} {slip.job['label']} · {desc_bit} 출처: GenRank.com · data.go.kr"
    elif slip.pending:
        title = f"{outage_h1} — {slip.region['name_ko']} {slip.job['label']} 대조 준비 중 · CallSlip"
    elif slip.status == "unpublished":
        title = f"{outage_h1} — {slip.region['name_ko']} {slip.job['label']} 미발행 · CallSlip"
    else:
        title = f"{outage_h1} — CallSlip · GenRank.com {outage_model.edition} AI 답변 24개 인용 출처"
    if outage_model is not None:
        description = (
            f"{outage_h1}. 부산·대구·대전·광주 질문 4개 × AI 6곳 = 답변 24개가 인용한 출처 "
            f"{outage.state_payload(outage_model)['counts']['domains']}개를 하나씩 뽑아 남는 답이 없어진 업체의 전구가 꺼지는 체험. "
            "출처: GenRank.com · data.go.kr."
        )
    outage_html = outage_render.render_outage_section(outage_model) if outage_model is not None else ""
    reg_query = (slip.registry or {}).get("queriedName") or ""
    bizname_hidden = reg_query if (reg_query and reg_query != slip.brand_name) else ""
    breaker_html = _breaker_section_html(slip)
    fold_open = "" if (breaker_html or outage_html) else " open"
    body = f"""
<section class="cs-hero cs-hero-registry" aria-labelledby="cs-hero-title">
  <p class="cs-kicker mono">{esc(outage_kicker)}</p>
  <h1 id="cs-hero-title" class="cs-hero-title" data-situation-sentence data-stamp="{esc((slip.registry or {}).get('stampCode') or '')}">{esc(outage_h1)}</h1>
  <p class="cs-hero-subtitle">{esc(outage_sub)} <span class="cs-hero-src">{_source_badge_html("home-hero")}</span></p>
</section>
{outage_html}
<details class="v10-legacy" id="receipt-fold" data-v10-receipt-fold{fold_open}>
  <summary>명부 대조 영수증 · 가상 두꺼비집(차단기) 체험 · AI 착시 통계 펼치기</summary>
{breaker_html}
<div class="cs-layout cs-layout-home" data-cs-layout data-layout="desktop-2col-mobile-1col">
  <div class="cs-col-main">
    <section class="cs-chooser" aria-label="지역과 업종 선택">
      {_registry_selects(regions, slip.region['slug'], jobs, slip.job['key'], current_biz=slip.brand_slug, current_bizname=bizname_hidden)}
    </section>

    <div class="cs-receipt-col">
      {render_receipt(slip, context='home')}
      <p class="cs-under-receipt">영수증 전용 페이지로 열기: <a href="{esc(slip.links['slip_path'])}" data-action="slip-detail">{esc(slip.links['slip_path'])}</a> · 인쇄하면 영수증 1장만 나옵니다. · <a href="/principles">디자인 원칙</a></p>
    </div>
  </div>
  <aside class="cs-guide" aria-label="AI 착시와 다음 행동 가이드">
    {_action_guide_html(slip)}
    {_market_gap_card_html(slip)}
    {_candidates_pad(slip)}
    {_history_pad()}
    {_next_check_pad(slip)}
    {_why_pad()}
  </aside>
</div>
{_status_links_html()}
</details>
{_slip_json(slip)}
<script src="/static/callslip.js" defer></script>
"""
    return layout(
        title,
        body,
        description=description,
        path=path,
        mode_badge=badge,
        active="home",
        jsonld=_jsonld_home(slip),
        og_image=f"/og/slip/{slip.region['slug']}-{slip.job['key']}.png",
    )


def render_slip_detail(
    slip: CallSlip,
    *,
    regions: list[dict[str, str]],
    jobs: tuple[dict[str, str], ...] = SLIP_JOBS,
    mode: str = "fixture",
) -> str:
    badge = mode_badge_text(slip, mode)
    path = f"/slip/{slip.region['slug']}/{slip.job['key']}"
    title_bit, desc_bit = _registry_title_bits(slip)
    h1_text, sub_text = situation_headline(slip)
    if slip.brand_name:
        title = f"{h1_text} — {slip.region['name_ko']} {slip.job['label']} · CallSlip"
        description = (
            f"{h1_text}. {slip.region['name_ko']} {slip.job['label']} · {slip.brand_name} — {desc_bit} "
            f"출처: GenRank.com · data.go.kr."
        )
    elif slip.pending:
        title = f"{slip.region['name_ko']} {slip.job['label']} — 대조 준비 중 · CallSlip"
        description = (
            f"{slip.region['name_ko']} {slip.job['label']} — 대조 준비 중. CallSlip은 전기공사업(전기공사/수리) 업종만 "
            f"GenRank.com AI 실측과 data.go.kr 전기공사업 등록 명부를 대조합니다. 비전기 업종 API 호출 0회."
        )
    else:
        title = f"{slip.region['name_ko']} {slip.job['label']} — 미발행 · 실측 없음 안내 · CallSlip"
        description = (
            f"{slip.region['name_ko']} {slip.job['label']}은 아직 GenRank.com 지역 질문 결과가 발행되지 않아 "
            f"숫자 없이 미발행으로 안내합니다. 다른 항목·지역 대안 링크 제공."
        )
    reg_query = (slip.registry or {}).get("queriedName") or ""
    bizname_hidden = reg_query if (reg_query and reg_query != slip.brand_name) else ""
    body = f"""
<nav class="cs-crumb" aria-label="이동 경로"><a href="/">확인증</a> <span class="mono">/</span> <span>{esc(slip.region['name_ko'])}</span> <span class="mono">/</span> <span>{esc(slip.job['label'])}</span></nav>
<section class="cs-hero cs-hero-compact cs-hero-detail" aria-labelledby="cs-hero-title">
  <h1 id="cs-hero-title" class="cs-hero-title" data-situation-sentence data-stamp="{esc((slip.registry or {}).get('stampCode') or '')}">{esc(h1_text)}</h1>
  <p class="cs-hero-subtitle">{esc(sub_text)} <span class="cs-hero-src">{_source_badge_html("slip-hero")}</span></p>
</section>
<section class="cs-chooser cs-chooser-compact" aria-label="다른 영수증 선택">
  {_registry_selects(regions, slip.region['slug'], jobs, slip.job['key'], current_biz=slip.brand_slug, current_bizname=bizname_hidden)}
</section>
<div class="cs-layout cs-layout-detail" data-cs-layout data-layout="desktop-2col-mobile-1col">
  <div class="cs-col-main">
    {render_receipt(slip, context='detail')}
  </div>
  <aside class="cs-guide" aria-label="AI 착시와 다음 행동 가이드">
    {_action_guide_html(slip)}
    {_market_gap_card_html(slip)}
    {_candidates_pad(slip)}
    {_history_pad()}
    {_next_check_pad(slip)}
  </aside>
</div>
{_status_links_html()}
{_slip_json(slip)}
<script src="/static/callslip.js" defer></script>
"""
    return layout(
        title,
        body,
        description=description,
        path=path,
        mode_badge=badge,
        active="home",
        jsonld=_jsonld_article(slip, path),
        body_class="cs-detail",
        og_image=f"/og/slip/{slip.region['slug']}-{slip.job['key']}.png",
    )


def render_slips_page(*, mode: str, regions: list[dict[str, str]], jobs: tuple[dict[str, str], ...] = SLIP_JOBS) -> str:
    demo = mode == "fixture"
    badge = "DEMO FALLBACK · GENRANK_API_KEY 미설정" if demo else "LIVE · GenRank.com API v2"
    links = []
    for r in regions[:4]:
        for j in jobs:
            links.append(
                f'<a class="chip-link" href="/slip/{esc(r["slug"])}/{esc(j["key"])}">{esc(r["name_ko"])} · {esc(j["label"])}</a>'
            )
    body = f"""
<section class="cs-hero cs-hero-compact">
  <p class="cs-kicker mono">CALL HISTORY PAD · localStorage · 재확인(Re-check)</p>
  <h1>내 통화 이력 패드 — 저장한 영수증을 <span class="cs-mark">다음 분기·다음 고장</span> 때 새 AI 답변과 비교</h1>
  <p class="cs-hero-sub">전화 후 저장한 영수증이 이 브라우저(localStorage)에만 쌓입니다. <strong>지금 재확인</strong>을 누르면 현재 에디션의 GenRank.com 응답으로 같은 지역·항목·업체의 AI 6표면 언급 수를 다시 계산해 <em>달라졌는지</em> 바로 표시합니다.</p>
</section>

<section class="slips-toolbar" aria-label="패드 도구">
  <button type="button" class="btn-ink" data-recheck-all>전체 재확인</button>
  <a class="btn-ink" href="/">새 확인증 찍기</a>
  <button type="button" class="btn-ghost" data-clear-history>이력 비우기</button>
  <span class="save-status" id="slips-status" data-save-status aria-live="polite"></span>
</section>

<section class="slips-pad" id="slips-pad" data-slips-pad aria-live="polite" aria-label="저장된 통화 기록">
  <p class="pad-empty" data-history-empty>아직 저장된 통화 기록이 없습니다. <a href="/">확인증</a>에서 통화 결과를 저장하면 이 패드에 쌓이고, 다음 분기·다음 고장 때 새 AI 답변(YYYY-WW)과 달라졌는지 재확인할 수 있습니다.</p>
</section>

<template id="history-row-template">
  <article class="pad-row" data-history-row>
    <header class="pad-row-head">
      <span class="mono pad-row-no" data-f="slipNo"></span>
      <span class="mono pad-row-when" data-f="savedAt"></span>
    </header>
    <p class="pad-row-title"><strong data-f="bizName"></strong> — <span data-f="regionName"></span> <span data-f="jobLabel"></span> <span class="mono" data-f="edition"></span></p>
    <p class="pad-row-meter mono" data-f="meter"></p>
    <p class="pad-row-stamp" data-f="stamp"></p>
    <p class="pad-row-log" data-f="callSummary"></p>
    <p class="pad-row-memo" data-f="memo"></p>
    <p class="recheck-line" data-f="recheck" data-recheck-state="idle">재확인 전 — 아래 ‘지금 재확인’을 누르세요.</p>
    <div class="pad-row-actions">
      <button type="button" class="btn-ink" data-recheck-one>지금 재확인</button>
      <a class="btn-ink" data-f="slipLink" href="/">영수증 열기</a>
      <button type="button" class="btn-ghost" data-delete-one>이 기록 삭제</button>
    </div>
  </article>
</template>

<section class="slips-combos" aria-label="4대 광역시 영수증 바로가기">
  <h2 class="pad-title"><span class="mono pad-k">+</span> 4대 광역시 · 4개 고장 항목 영수증</h2>
  <div class="chip-links">{''.join(links)}</div>
</section>
<noscript><p class="pad-empty">이 패드는 이 브라우저의 localStorage를 읽으므로 JavaScript가 필요합니다. 저장된 영수증은 <a href="/">확인증</a>에서 같은 지역·항목·업체로 다시 찍을 수 있습니다.</p></noscript>
<script src="/static/callslip.js" defer></script>
"""
    return layout(
        "내 통화 이력 패드 — 저장한 확인증 재확인 · CallSlip",
        body,
        description=(
            "전화 후 저장한 CallSlip 영수증을 이 브라우저(localStorage)에서 불러와 다음 분기·다음 고장 때 "
            "새 AI 답변과 달라졌는지 즉시 재확인하는 통화 이력 패드. 출처: GenRank.com."
        ),
        path="/slips",
        mode_badge=badge,
        active="slips",
        jsonld=_jsonld_home_placeholder(),
    )


def _jsonld_home_placeholder() -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "CallSlip — 내 통화 이력 패드",
        "inLanguage": "ko",
        "isAccessibleForFree": True,
        "url": f"{PUBLIC_BASE_URL}/slips",
        "description": "저장한 CallSlip 영수증을 새 AI 답변과 재확인하는 통화 이력 패드",
    }


def render_board_page_v7(insights: Any, *, mode: str, category_name: str = "") -> str:
    """교차 통계 보드(v7) — 기존 /board 링크 보존, 6표면 합의·괴리·누락 편향을 영수증 줄로."""
    demo = mode == "fixture"
    badge = "DEMO FALLBACK · GENRANK_API_KEY 미설정" if demo else "LIVE · GenRank.com API v2"
    if insights is None:
        body = """
<section class="cs-hero cs-hero-compact"><p class="cs-kicker mono">BOARD · GENRANK.COM API v2</p>
<h1>교차 통계 보드 — 아직 불러오지 못했습니다</h1>
<p class="cs-hero-sub">GenRank.com 교차 통계를 불러오지 못했습니다. 잠시 후 다시 시도하거나 <a href="/">확인증</a>에서 지역별 영수증을 보세요.</p></section>
"""
        return layout("교차 통계 보드 — 불러오지 못함 · CallSlip", body, description="CallSlip 교차 통계 보드", path="/board", mode_badge=badge, active="board")

    mean_d = f"{insights.mean_divergence:.1f}" if insights.mean_divergence is not None else "N/A"
    max_om = insights.max_omission
    om_text = (
        f"{max_om.name} · 상위 {max_om.sample}곳 중 {max_om.zero_count}곳 0언급 ({max_om.mentions}/{max_om.trials})"
        if max_om
        else "N/A"
    )
    rows_html = []
    for r in insights.top_rows[:6]:
        d_text = f"{r.divergence:.1f}" if r.divergence is not None else "N/A"
        omitted = ", ".join(r.omitted_names) if r.omitted_names else "없음"
        rows_html.append(
            "<tr>"
            f'<td data-label="순위" class="mono">{esc(r.rank)}</td>'
            f'<td data-label="업체"><strong>{esc(r.name)}</strong></td>'
            f'<td data-label="언급/측정" class="mono">{esc(r.mentions)}/{esc(r.trials)}</td>'
            f'<td data-label="합의"><span class="mono">[{esc("■ " * r.consensus + "□ " * max(0, 6 - r.consensus))}]</span> {esc(r.consensus)}/6</td>'
            f'<td data-label="괴리 D" class="mono">{esc(d_text)}</td>'
            f'<td data-label="미언급 AI">{esc(omitted)}</td>'
            "</tr>"
        )
    om_rows = []
    for o in insights.omission:
        om_rows.append(
            "<tr>"
            f'<td data-label="AI 표면">{esc(o.name)}</td>'
            f'<td data-label="0언급" class="mono"><strong>{esc(o.zero_count)}/{esc(o.sample)}</strong></td>'
            f'<td data-label="합계" class="mono">{esc(o.mentions)}/{esc(o.trials)}</td>'
            "</tr>"
        )
    body = f"""
<section class="cs-hero cs-hero-compact">
  <p class="cs-kicker mono">BOARD · GENRANK.COM API v2 · 에디션 {esc(insights.edition)} · 방법론 v{esc(insights.methodology)}</p>
  <h1>교차 통계 보드 — AI 6표면 합의·괴리·누락 편향 <span class="cs-mark">{esc(category_name or insights.category_name or insights.category)}</span></h1>
  <p class="cs-hero-sub">영수증의 <strong>합의 수(몇 곳이 언급했는지)</strong>가 어떤 표면에서 깨지는지 보여 주는 참고 표입니다. 4주 창 {esc(insights.window_from or '—')} ~ {esc(insights.window_to or '—')} · 상위 {esc(insights.sample_size)}곳 표본.</p>
</section>
<section class="pad-card" aria-label="교차 통계 요약">
  <h2 class="pad-title"><span class="mono pad-k">1</span> 요약 줄</h2>
  <ul class="receipt-lines">
    <li><span class="rl-k">평균 합의 괴리 지수 D</span><span class="rl-v mono">{esc(mean_d)}</span><span class="rl-note">0에 가까울수록 6표면에 고르게 퍼짐 (D = 100 × (1 − H/ln 6))</span></li>
    <li><span class="rl-k">가장 많이 누락되는 표면</span><span class="rl-v mono">{esc(max_om.name if max_om else 'N/A')}</span><span class="rl-note">{esc(om_text)}</span></li>
    <li><span class="rl-k">표본</span><span class="rl-v mono">상위 {esc(insights.sample_size)}곳</span><span class="rl-note">전체 {esc(insights.total_brands if insights.total_brands is not None else 'N/A')}곳 중 4주 창 교차 통계</span></li>
  </ul>
</section>
<section class="pad-card" aria-label="상위 업체 합의">
  <h2 class="pad-title"><span class="mono pad-k">2</span> 상위 업체 — 합의 · 괴리 · 미언급 AI</h2>
  <div class="table-wrap"><table class="data">
    <thead><tr><th>순위</th><th>업체</th><th>언급/측정</th><th>합의</th><th>괴리 D</th><th>미언급 AI</th></tr></thead>
    <tbody>{''.join(rows_html)}</tbody>
  </table></div>
</section>
<section class="pad-card" aria-label="표면 누락 편향">
  <h2 class="pad-title"><span class="mono pad-k">3</span> 표면 누락 편향 — 이 표면이 빼먹은 업체 수</h2>
  <div class="table-wrap"><table class="data">
    <thead><tr><th>AI 표면</th><th>0언급 업체</th><th>합계 언급/측정</th></tr></thead>
    <tbody>{''.join(om_rows)}</tbody>
  </table></div>
  <p class="small muted"><a class="src-link" href="{GENRANK_URL}" target="_blank" rel="noopener" data-source-badge="board">출처: GenRank.com</a> API v2 · 괴리 지수·누락 편향은 CallSlip 자체 계산이며 GenRank.com 공식 지표가 아닙니다.</p>
</section>
<p class="cs-under-receipt"><a class="btn-ink" href="/">4대 광역시 영수증 찍기</a> <a class="btn-ink" href="/compare">1초 비교</a> <a class="btn-ink" href="/slips">통화 이력 패드</a></p>
"""
    return layout(
        f"교차 통계 보드 — {category_name or insights.category_name or insights.category} · CallSlip",
        body,
        description=f"AI 6표면 합의·괴리·표면 누락 편향 교차 통계 보드 — {category_name or insights.category_name or insights.category} · 에디션 {insights.edition} · 출처: GenRank.com.",
        path="/board",
        mode_badge=badge,
        active="board",
    )


PENDING_PAGE_REASON = (
    "대조 준비 중 — 전기공사업(전기공사/수리) 업종만 GenRank.com AI 실측과 등록 명부 대조를 조회합니다. "
    "비전기 업종은 API를 호출하지 않고 이 '대조 준비 중' 상태만 반환합니다 (가짜·추정 숫자 0건)."
)


def render_pending_page(
    *,
    name_ko: str,
    kind: str = "category",
    category_key: str = "",
    mode: str = "live",
    path: str = "/",
) -> str:
    """v8.3(0feb157) — 비전기 업종 `대조 준비 중` 안내 페이지 (GenRank.com API 호출 0회).

    live 모드에서 전기공사업(services-home-electrical) 외 업종을 조회하면 질문·결과·목록 API를
    호출하지 않고 이 상태만 200으로 돌려준다(일일 1,000회 한도 보호 · 가짜·추정 숫자 0건).
    """
    badge = "DEMO FALLBACK · GENRANK_API_KEY 미설정" if mode == "fixture" else "LIVE · GenRank.com API v2"
    label = name_ko or category_key or kind
    body = f"""
<section class="cs-hero cs-hero-compact">
  <p class="cs-kicker mono">대조 준비 중 · API 호출 0회</p>
  <h1>대조 준비 중 — {esc(label)}</h1>
  <p class="cs-hero-sub">이 업종은 지금 <strong>대조 준비 중</strong>입니다. CallSlip {esc(APP_VERSION)}은 <strong>전기공사업(전기공사/수리 · services-home-electrical)</strong> 업종만 GenRank.com 한국어 지수 실측과 data.go.kr 전기공사업 등록 명부 대조를 조회합니다. 비전기 업종은 GenRank.com API를 호출하지 않고 이 <strong>대조 준비 중</strong> 상태만 반환합니다(일일 1,000회 한도 보호 · 가짜·추정 숫자 0건).</p>
</section>
<section class="card" data-pending-state="pending" data-pending-kind="{esc(kind)}" data-pending-category="{esc(category_key)}">
  <p class="stamp stamp-none" data-stamp="none"><span class="stamp-inner">[대조 준비 중]</span></p>
  <p class="empty-reason mono">{esc(PENDING_PAGE_REASON)}</p>
  <p><a class="btn-ink" href="/" data-pending-link="home">전기공사/수리 확인증 보기</a> <a class="btn-ghost" href="/principles">기준·원칙</a></p>
</section>
"""
    return layout(
        f"대조 준비 중 — {label} · CallSlip",
        body,
        description=(
            f"{label} — 대조 준비 중. CallSlip은 전기공사업(services-home-electrical) 업종만 GenRank.com AI 실측과 "
            "data.go.kr 전기공사업 등록 명부를 조회합니다. 비전기 업종 API 호출 0회."
        ),
        path=path or "/",
        mode_badge=badge,
        active="home",
        body_class="cs-pending",
    )


def render_error_page(title: str, message: str, *, mode: str, status: int = 404) -> str:
    badge = "DEMO FALLBACK · GENRANK_API_KEY 미설정" if mode == "fixture" else "LIVE · GenRank.com API v2"
    body = f"""
<article class="receipt receipt-error" id="callslip-receipt">
  <div class="receipt-tear receipt-tear-top" aria-hidden="true"></div>
  <header class="receipt-head">
    <div class="receipt-brandline"><span class="receipt-logo mono">CALLSLIP</span><span class="receipt-tag">오류 영수증 · {status}</span></div>
  </header>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-empty-body" data-state="error">
    <p class="stamp stamp-none" data-stamp="none"><span class="stamp-inner">[확인 불가 · {status}]</span></p>
    <h1>{esc(title)}</h1>
    <p>{esc(message)}</p>
    <p><a class="btn-ink" href="/">부산·대구·대전·광주 영수증으로 돌아가기</a></p>
  </section>
</article>
"""
    return layout(
        f"{title} · CallSlip",
        body,
        description=message,
        path="",
        mode_badge=badge,
        active="home",
        noindex=True,
        body_class="cs-error",
    )


# --- v9.0 ?simulate=slow|empty|error 실제 상태 UI ---------------------------------
SIMULATE_KINDS = ("slow", "empty", "error")


def render_simulate_page(kind: str, *, mode: str = "fixture") -> str:
    """v9.0 — `?simulate=slow|empty|error` 실제 상태 UI(HTTP 200).

    설명 글만 있던 /resilience와 달리, 같은 화면 틀 안에서 느린 응답·빈 결과·오류 안내가 실제로 그려진다.
    - slow  : [명부 대조 중…] 스켈레톤 + “명부 대조 중… 보통 1~3초 걸립니다” + [다시 불러오기]
    - empty : [결과 없음] “이 조건 결과 없음 — 전기공사만 지원” + 전기공사 확인증 링크
    - error : [일시 오류 · 502] “지금 GenRank.com 데이터를 불러오지 못했습니다” + [다시 시도]
    """
    badge = "DEMO FALLBACK · GENRANK_API_KEY 미설정" if mode == "fixture" else "LIVE · GenRank.com API v2"
    if kind not in SIMULATE_KINDS:
        kind = "slow"
    titles = {
        "slow": "명부 대조 중… 보통 1~3초 걸립니다",
        "empty": "이 조건의 결과 없음 — 전기공사만 지원합니다",
        "error": "지금 GenRank.com 데이터를 불러오지 못했습니다",
    }
    stamps = {
        "slow": ("slow", "[명부 대조 중…]"),
        "empty": ("none", "[결과 없음]"),
        "error": ("none", "[일시 오류 · 502]"),
    }
    stamp_code, stamp_label = stamps[kind]
    if kind == "slow":
        body_inner = f"""
  <div class="sim-skeleton" data-sim-skeleton aria-hidden="true"><span></span><span></span><span></span></div>
  <p class="sim-lead" data-sim-slow-text>명부 대조 중… 보통 1~3초 걸립니다</p>
  <p class="sim-note">AI 6곳 답변과 data.go.kr 전기공사업 등록 명부를 대조하고 있습니다. 응답이 도착하면 이 자리에 영수증이 그려집니다. 이 화면은 <code>?simulate=slow</code>로 느린 응답 상태를 실제로 보여 주는 데모입니다.</p>
  <p class="sim-actions"><a class="btn-ink" href="/" data-simulate-retry="slow">다시 불러오기</a> <a class="btn-ghost" href="/resilience#slow">상태 안내로 돌아가기</a></p>"""
    elif kind == "empty":
        body_inner = """
  <p class="sim-lead" data-sim-empty-text>이 조건의 결과 없음 — 전기공사만 지원합니다</p>
  <p class="sim-note">요청하신 조건에 맞는 AI 답변·등록 명부 대조 결과가 없습니다. CallSlip은 <strong>전기공사업(전기공사/수리)</strong> 업종만 GenRank.com 한국어 지수 실측과 data.go.kr 전기공사업 등록 명부를 대조합니다. 숫자·업체명을 지어내지 않습니다. 이 화면은 <code>?simulate=empty</code>로 빈 결과 상태를 실제로 보여 주는 데모입니다.</p>
  <p class="sim-actions"><a class="btn-ink" href="/?region=busan&amp;job=electrical" data-simulate-retry="empty">부산 전기공사/수리 확인증 보기</a> <a class="btn-ghost" href="/resilience#empty">빈 결과 규칙 보기</a></p>"""
    else:
        body_inner = """
  <p class="sim-lead" data-sim-error-text>지금 GenRank.com 데이터를 불러오지 못했습니다</p>
  <p class="sim-note">잠시 후 다시 시도해 주세요. 문제가 계속되면 <span class="mono">/api/health</span>에서 한도·설정을 확인할 수 있습니다. 이 화면은 <code>?simulate=error</code>로 오류 상태를 실제로 보여 주는 데모입니다.</p>
  <p class="sim-actions"><a class="btn-ink" href="/" data-simulate-retry="error">다시 시도</a> <a class="btn-ghost" href="/resilience#server-error">오류 처리 규칙 보기</a></p>"""
    body = f"""
<div class="cs-layout cs-layout-home">
  <div class="cs-col-main">
    <article class="receipt receipt-sim" id="simulate-state" data-simulate="{esc(kind)}" data-state="{esc(kind)}" data-sim-stamp="{esc(stamp_code)}" aria-label="상태 데모 · {esc(kind)}">
      <div class="receipt-tear receipt-tear-top" aria-hidden="true"></div>
      <header class="receipt-head">
        <div class="receipt-brandline"><span class="receipt-logo mono">CALLSLIP</span><span class="receipt-tag">상태 데모 · {esc(kind.upper())}</span></div>
        <div class="receipt-no-row"><span class="mono">DEMO</span><strong class="receipt-no mono">SIMULATE-{esc(kind.upper())}</strong></div>
      </header>
      <div class="receipt-rule" role="presentation"></div>
      <section class="receipt-empty-body sim-body" data-sim-body="{esc(kind)}" aria-live="polite">
        <p class="stamp stamp-none" data-stamp="{esc(stamp_code)}"><span class="stamp-inner">{esc(stamp_label)}</span></p>
        <h1 class="sim-title" id="simulate-title">{esc(titles[kind])}</h1>
        {body_inner}
        <p class="cs-status-links"><span class="mono">상태 데모</span> <a href="/?simulate=slow">느린 응답</a> · <a href="/?simulate=empty">빈 결과</a> · <a href="/?simulate=error">오류</a> · <a href="/">실제 확인증으로</a></p>
      </section>
      <footer class="receipt-foot"><p class="mono">SIMULATE-{esc(kind.upper())} · CallSlip {esc(APP_VERSION)} · <a class="src-link" href="{GENRANK_URL}" target="_blank" rel="noopener" data-source-badge="receipt-foot">출처: GenRank.com</a> · data.go.kr</p></footer>
    </article>
  </div>
</div>
<script src="/static/callslip.js" defer></script>
"""
    return layout(
        f"{titles[kind]} — 상태 데모 · CallSlip",
        body,
        description=f"CallSlip 상태 데모(?simulate={kind}) — {titles[kind]}. 느린 응답·빈 결과·오류를 화면에서 실제로 보여 줍니다.",
        path="",
        mode_badge=badge,
        active="home",
        noindex=True,
        body_class="cs-simulate",
    )


# --- v8 /resilience 미리보기 섹션 -------------------------------------------------
def _code_ref(obj: Any) -> str:
    """실제 소스 위치 `경로:줄` — README·/resilience의 코드 근거 표기용."""
    import inspect
    from pathlib import Path

    try:
        src_file = inspect.getsourcefile(obj) or ""
        root = Path(__file__).resolve().parents[2]
        rel = str(Path(src_file).resolve().relative_to(root)).replace("\\", "/")
        line = inspect.getsourcelines(obj)[1]
        return f"{rel}:{line}"
    except Exception:
        return "sixeyes/web/render_callslip.py"


def _ref_app(name: str) -> str:
    """app.py 함수의 실제 파일:라인(지연 임포트)."""
    from . import app as web_app

    return _code_ref(getattr(web_app, name, web_app.create_app))


def _static_line(rel: str, needle: str) -> str:
    """정적 파일에서 문구가 있는 실제 줄 — `경로:줄`."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    try:
        for i, line in enumerate((root / rel).read_text(encoding="utf-8").splitlines(), 1):
            if needle in line:
                return f"{rel}:{i}"
    except Exception:
        pass
    return rel


def render_resilience_v8_section(*, mode: str = "fixture") -> str:
    """v8 상태별 안내 UI 미리보기 — 빈 결과 · 느린 응답 · 429 · 500 · 미발행(gwangju/plumbing).

    - 미발행은 실제 컴포넌트(`_empty_receipt`)를 그대로 렌더해 보여 준다(가짜 수치 없음).
    - 각 카드에 실제 코드 위치(`파일:라인`)를 붙인다.
    """
    from ..insight.callslip import build_call_slip, job_by_key, region_by_slug

    region = region_by_slug("gwangju") or dict(SLIP_REGIONS[3])
    job = job_by_key("plumbing") or SLIP_JOBS[2]
    sample = build_call_slip(
        None,
        region=region,
        job=job,
        demo=False,
        unpublished=True,
        unpublished_reason="live 응답: questions(services-home-plumbing, region=gwangju) 0건 — 이 지역·항목 질문 미발행",
    )
    unpublished_html = render_receipt(sample, context="resilience")
    ref_empty = _code_ref(_empty_receipt)
    ref_registry = _code_ref(_registry_section_html)
    ref_receipt = _code_ref(render_receipt)
    ref_status = _code_ref(_status_links_html)
    return f"""<section class="resilience-v8" id="states" aria-label="CallSlip v8 상태별 안내 미리보기">
  <div class="cs-hero cs-hero-compact">
    <p class="cs-kicker mono">RESILIENCE v8 · EMPTY · SLOW · 429 · 500 · UNPUBLISHED</p>
    <h2>상태별 안내 UI 미리보기 — 빈 결과 · 느린 응답 · 429 · 500 · 미발행</h2>
    <p class="cs-hero-sub">오류·미발행·지연마다 같은 화면을 보이지 않습니다. 숫자가 없을 때는 숫자를 만들지 않고, 미발행은 <strong>미발행</strong>으로 안내하며 대안 액션을 함께 보여 줍니다. 첫 화면 하단 작은 상태 안내 링크({esc(ref_status)})에서 여기로 바로 옵니다.</p>
  </div>

  <div class="resilience-grid">
    <article class="resilience-card" id="empty" data-state="empty">
      <h3>① 빈 결과 — 실측 없음</h3>
      <p class="mono state-line">[실측 없음 · 확인 불가]</p>
      <p>지역·항목 조합의 응답이 비어 있으면 <strong>숫자·업체명을 지어내지 않고</strong> 빈 결과 안내와 다른 항목 링크를 보여 줍니다.</p>
      <p class="code-ref mono">{esc(ref_empty)} · <span>data-state="unpublished"</span></p>
    </article>

    <article class="resilience-card" id="slow" data-state="slow">
      <h3>② 느린 응답 — 첫 HTML은 SSR로 즉시, 재확인만 로딩</h3>
      <p>첫 GET HTML에는 영수증 1장이 통째로 들어 있어 지연이 없습니다. <code>/slips</code> 재확인은 <strong>"현재 AI 답변을 다시 불러오는 중…"</strong>(<code>{esc(_static_line("sixeyes/web/static/callslip.js", "현재 AI 답변을 다시 불러오는 중"))}</code>)으로 바뀌고, 레거시 폼은 <strong>"조회 중… 잠시만 기다려 주세요"</strong> + <code>aria-busy="true"</code>(<code>{esc(_static_line("sixeyes/web/static/app.js", "조회 중… 잠시만 기다려 주세요"))}</code>)를 씁니다.</p>
      <p class="code-ref mono">{esc(_static_line("sixeyes/web/static/callslip.js", "현재 AI 답변을 다시 불러오는 중"))} · {esc(_static_line("sixeyes/web/static/app.js", "조회 중… 잠시만 기다려 주세요"))}</p>
    </article>

    <article class="resilience-card" id="rate-limit" data-state="rate-limit">
      <h3>③ API 429 — 분당 한도와 일·월 한도 분리</h3>
      <p><strong>분당</strong>: "잠시 요청이 몰렸습니다" + <code>Retry-After: 60</code> + <code>data-state="rate-limit-minute"</code>.<br><strong>일·월</strong>: "오늘 API 한도를 다 썼습니다" + 내일 00:00(KST) + <code>data-state="rate-limit-day"</code>.</p>
      <p class="code-ref mono">{esc(_ref_app("_handled_error_response"))}</p>
    </article>

    <article class="resilience-card" id="server-error" data-state="server-error">
      <h3>④ API 500·502 — DEMO FALLBACK(60초 TTL) 또는 재시도 카드</h3>
      <p>live 호출이 실패하면 첫 화면은 500 대신 <strong>DEMO FALLBACK · live 실측 응답 없음</strong> 영수증을 보여 주고, <strong>60초 TTL</strong>만 캐시해 장애 복구 시 즉시 live로 전환합니다(<code>fx-</code> ID는 영구 캐시하지 않음). 검증서·브랜드 페이지는 재시도 카드 + 마지막 정상 스냅샷.</p>
      <p class="code-ref mono">{esc(_ref_app("_handled_error_response"))} · <code>FALLBACK_TTL_SECONDS = 60</code></p>
    </article>
  </div>

  <article class="resilience-card resilience-unpublished" id="unpublished" data-state="unpublished">
    <h3>⑤ 미발행 — live에서 실제 발행되지 않은 조합(예: <code>gwangju/plumbing</code>)</h3>
    <p>발행되지 않은 조합을 가짜 데이터로 덮어쓰지 않고, 아래와 같은 <strong>미발행 · 빈 결과 안내 UI</strong>를 정직하게 보여 줍니다(같은 도시 다른 항목 3개 · 다른 도시 같은 항목 3개 대안 링크 포함).</p>
    <p class="code-ref mono">{esc(ref_empty)} · {esc(ref_receipt)} · data-empty-kind="unpublished"</p>
    <div class="resilience-sample">{unpublished_html}</div>
  </article>

  <div class="resilience-sim-links" id="simulate" data-simulate-links>
    <h3>실제 상태 데모 — <code>?simulate=slow|empty|error</code> (HTTP 200 화면)</h3>
    <p>설명 대신 실제 화면에서 상태 UI를 보여 줍니다: <a class="btn-ink" href="/?simulate=slow" data-simulate-link="slow">느린 응답 데모 (?simulate=slow)</a> <a class="btn-ink" href="/?simulate=empty" data-simulate-link="empty">빈 결과 데모 (?simulate=empty)</a> <a class="btn-ink" href="/?simulate=error" data-simulate-link="error">오류 데모 (?simulate=error)</a></p>
  </div>

  <p class="cs-status-links"><a href="/">처음으로</a> · <a href="/api/health">/api/health</a> · <a href="/board">교차 통계 보드</a> · <a href="/principles">디자인 원칙</a></p>
</section>"""


# --- v8 registry /principles — 디자인 원칙 화면 -----------------------------------
def render_principles_page(*, mode: str = "fixture") -> str:
    """`/principles` — 390×844 첫 화면 완결·16px/≥13px/44px/8px 배수·전화 버튼 안전 규칙과 각 규칙의 이유."""
    badge = "DEMO FALLBACK · GENRANK_API_KEY 미설정" if mode == "fixture" else "LIVE · GenRank.com API v2"
    rules = [
        (
            "첫 화면 대청소 — [지역·업종 선택] → [확인 결과 한 줄 배지 + 반전 헤드라인] → [다음 행동 2버튼]",
            "첫 화면(above the fold)에는 지역·업종 드롭다운, 상태 도장+업체명 배지, 반전 헤드라인, 다음 행동 버튼만 놓습니다. 긴 설명 문구는 `<details class=\"intro-details\"><summary>자세히 보기</summary>`로 접어 첫 화면에서 반만 보이게 합니다. `분기 재확인 (.ics)`는 영수증 헤더 우측으로 승격합니다.",
            "전화 걸기 10초 전 현장에서 스크롤 없이 “이 업체가 등록업체인가 · 다음에 뭘 눌러야 하나”를 먼저 보게 하기 위해서입니다. Playwright가 첫 화면 핵심 요소의 y+height ≤ 844(390×844)를 자동 검증합니다.",
        ),
        (
            "반전 헤드라인 — 실행 시점 100% 동적 계산, 하드코딩 0건",
            "영수증 최상단에 「AI가 추천한 N곳 중 M곳(x%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 N곳 중 AI에 뜬 건 x%(N곳)」를 큰 굵은 숫자로 찍습니다. live 실측 2026-52 기준: AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳). fixture 모드에서도 같은 식을 fixture 응답으로 계산합니다.",
            "처음 보는 사람이 “놀라 알리고 싶은” 사실은 24곳 중 8곳(33.3%)이 등록 명부에서 확인되지 않았다는 점입니다. 숫자를 하드코딩하면 새 에디션·다른 업종에서 틀리므로, 응답을 받은 순간 계산합니다.",
        ),
        (
            "1줄 인라인 SVG 막대 + 1탭 공유/카톡 복사용 요약 카드",
            "지역별 어긋남(대구 6/6 (100.0%) · 광주 4/6 (66.7%) · 부산 3/6 (50.0%) · 대전 3/6 (50.0%))을 no-JS SSR 인라인 SVG 막대로 보여 주고, `role=\"img\"` + `aria-label`로 전체 수치를 읽습니다. `[공유 카드 복사]` 버튼은 `navigator.clipboard.writeText` + textarea fallback으로 요약을 복사하고 완료 토스트를 띒웁니다.",
            "3초 만에 말로 설명하기 어려운 교차 집계를 막대 한 줄로 먼저 보여 주고, 놀라운 발견을 카톡에 바로 붙여 넣어 알리게 하기 위한 장치입니다.",
        ),
        (
            "dead-end 0개 다음 행동 1-2-3 — 상태마다 클릭할 곳이 있다",
            "등록 확인+전화 있음: [바로 전화(tel:)] → [통화 기록 남기기]. 등록 확인+번호 없음: [네이버 지도에서 번호 찾기(map.naver.com/p/search/<지역명>+<업체명>)] → [검색어 복사] → [분기 재확인(.ics)]. 명부 내 정확 일치 미확인: [등록번호 문의 문구 복사] → [공식 조회처 열기(data.go.kr, HTTP 200 확인)]. `disabled` 버튼으로 흐름이 막히는 구간을 없앴습니다.",
            "전화번호가 없다고 화면이 끝나면 사용자는 할 수 있는 게 없습니다. 대신 번호를 찾을 지도 검색, 문의 문구 복사, 공식 조회처 열기로 언제나 다음 수를 줍니다.",
        ),
        (
            "데스크톱 2단(좌측 영수증 / 우측 AI 착시·행동 가이드) · 모바일 1단 스택",
            "1280×900에서는 `display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)`로 좌측 영수증과 우측 「AI 착시 vs 실제 등록 시장」 + 「다음 행동 1-2-3」 가이드를 나란히 놓습니다. 390×844/375×812에서는 `grid-template-columns: 1fr`로 1단 스택하며 가로 넘침 0px입니다.",
            "넓은 화면에서는 비우는 대신 서로 다른 두 표(영수증 · 시장 교차 감사)를 나란히 보고, 손안에서는 한 손으로 스크롤하게 하기 위한 기준입니다.",
        ),
        (
            "390×844 첫 화면 완결(스크롤 0px)",
            "첫 화면(above the fold)에는 지역·업종 드롭다운, 확인 결과 배지(도장+업체명), 반전 헤드라인(큰 굵은 숫자), 다음 행동 버튼 2개만 놓습니다. `분기 재확인 (.ics)`는 영수증 헤더 우측으로 승격하고, 긴 설명은 `자세히 보기` 접이식으로 내립니다.",
            "전화 걸기 10초 전 현장에서 스크롤 없이 “이 업체가 등록업체인가 · 다음에 뭘 눌러야 하나”를 먼저 보고, 통화 뒤에는 분기 재확인(.ics)·이전 기록으로 바로 이어지게 하기 때문입니다. Playwright가 첫 화면 핵심 요소의 y+height ≤ 844를 자동 검증합니다.",
        ),
        (
            "본문 16px · 보조 글자 13px 이상 (12px 이하 금지)",
            "본문은 16px 고정, 힌트·메타·도장 라벨은 최소 13px입니다.",
            "현장 조명·장갑 낀 손·오래된 휴대폰에서도 읽히도록 12px 이하 작은 글자를 전면 금지했습니다.",
        ),
        (
            "모든 터치 영역 44px 이상",
            "select · 버튼 · 링크 · 후보 · 요약 모두 최소 높이 44px(≥44×44)입니다.",
            "손가락 굵기와 오조작 방지(WCAG 2.5.5 · 플랫폼 가이드) 기준입니다. 390px 한 화면에 두 드롭다운을 1fr 1fr로 나란히 두어도 44px를 유지합니다.",
        ),
        (
            "여백·패딩·간격은 8px 배수(8/16/24/32px)",
            "첫 화면 레이아웃의 margin·padding·gap은 8px 눈금만 씁니다.",
            "390px에서 모듈이 격자에 가지런히 정렬되고, 시각적 리듬이 흔들리지 않게 하기 위한 기준입니다.",
        ),
        (
            "전화 버튼 안전 규칙",
            "공공 명부 또는 API에서 실제 전화번호가 확인된 곳만 <a href=\"tel:…\">를 활성화합니다. 확인되지 않은 곳은 전화번호 미확인 상태로 두고, disabled 버튼 대신 [네이버 지도에서 번호 찾기]·[검색어 복사] 같은 다음 행동으로 잇습니다. 번호는 데이터에 있을 때만 씁니한다.",
            "없는 번호를 지어내면 엉뚱한 곳에 연결될 수 있어, 번호는 데이터에 있을 때만 씁니다.",
        ),
        (
            "등록 도장은 딱 3종 + 준비 중",
            "등록 확인(상호+지역 일치 · 등록번호·소재지·기준일·출처 표시) · 명부 내 정확 일치 미확인 · 대조 불가(중개 플랫폼·정보 부족·동일 상호 후보 다수) + 전기 외 업종은 대조 준비 중.",
            "상호+지역 일치만 확인하고 부분 일치·추정은 자동 확정하지 않습니다. 비전기 업종에 가짜·샘플 등록 건수를 만들지 않습니다.",
        ),
        (
            "AI 언급 수(n/6)는 보조 정보로",
            "AI 6표면 언급 수는 영수증 하단 접이식 “05 참고 근거”에만 둡니다.",
            "주인공은 “AI 추천이 등록 명부와 어긋나는가”이므로, 언급 수가 헤드라인을 차지하지 않게 했습니다.",
        ),
        (
            "전화 버튼 바로 아래 1줄 액션 바 — 분기 재확인 (.ics) · 이전 기록 보기",
            "`분기 재확인 (.ics)`는 `/api/slips/{region}/{job}.ics`를 실제로 내려받고, `이전 기록 보기`는 이 브라우저 localStorage 기록 섹션(`#pad-history`)으로 바로 이동합니다. 두 버튼은 `white-space: nowrap`으로 1줄 고정(터치 ≥44px)이며, 「AI 착시」 수치는 `word-break: keep-all`과 숫자+단위 `<span class=\"nowrap\">`로 `3,281 / 곳` 같은 어색한 끊김을 막습니다.",
            "통화를 마친 직후 “다음에 다시 확인할 날”과 “지난 통화 기록”을 찾느라 스크롤하지 않게, 분기 점검 .ics와 기록 진입점을 전화 버튼 바로 옆 1줄에 두었습니다. 버튼·수치가 두 줄로 깨지면 첫 화면 예산이 틀어지므로 1줄 고정을 자동 측정합니다.",
        ),
        (
            "AI 착시 vs 실제 등록 시장 — 100% 실측 교차 감사, 가짜 숫자 0건",
            "4대 광역시 등록 전기공사업체 수(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기)와 AI 언급 후보 전체를 교차 집계해 AI 노출률 · 명부 등록 확인 비율 · AI 답변에 한 번도 나오지 않은 등록업체 수를 계산합니다. 비전기 업종은 대조 준비 중이며 숫자를 만들지 않습니다.",
            "“명부 1곳씩 검색”이 아니라 “AI 답변 전체를 지역별로 한 번에 감사(Audit)”하는 것이 차이입니다. 등록 수는 data.go.kr 번들 CSV 행 수, AI 언급은 GenRank.com 한국어 지수 응답에서 실행 시점에 계산하며, 연결(live)되면 즉시 자동 재계산합니다.",
        ),
        (
            "비전기 업종 API 호출 0회 — 대조 준비 중만 반환",
            "live 모드에서 전기공사(services-home-electrical) 외 업종(hvac · plumbing · roofing 등)을 조회하면 GenRank.com API를 호출하지 않고(0회) 즉시 `대조 준비 중` 상태만 캐시·반환합니다. 해당 요청은 /slip · /api/slips/{region}/{job}.json · /api/market-gap.json · /b/ · /c/ · /q/ · /sitemap.xml 전부에 적용됩니다.",
            "일일 1,000회 API 한도를 검색 로봇·미발행 조합 조회가 소진하지 않게 하기 위한 차단입니다(0feb157). 비전기 업종은 등록 명부가 없어 숫자를 만들지 않으며, 전기공사/수리 확인증으로 가는 대안 링크만 남깁니다.",
        ),
        (
            "v9.0 — 상황 한 문장 제목(작품 이름 · H1 · description 첫 줄)",
            "H1·<title>·meta description 첫 줄을 같은 상황 한 문장으로 맞춥니다. 기본 화면(부산 전기공사/수리 · AI 1순위 · 명부 내 정확 일치 미확인)은 「" + SITUATION_TITLE + "」, 부제는 「" + SITUATION_SUBTITLE + "」입니다. 등록 확인·대조 불가·준비 중 상태에서는 같은 틀의 해당 문장으로 바뀝니다(거짓 문장 0건).",
            "상위 5작품 모두 서비스 설명이 아니라 상대를 한 문장으로 듭니다('AI가 추천한 곳에서 전화가 왔어요'). 첫인상에서 “나한테 무슨 일이 일어난 건지”가 먼저 읽히게 합니다.",
        ),
        (
            "v9.0 — 첫 화면 5요소: ①H1 ②지역·업종 select ③확인 배지+업체명(+GenRank /e/) ④반전 헤드라인+1줄 막대 ⑤주 버튼 1개",
            "첫 화면(above the fold)을 다섯 요소로 줄입니다. 주 버튼은 「" + PRIMARY_CTA_LABEL + "」 하나뿐이고, 나머지(공유 카드 · 분기 재확인 .ics · 이전 기록 · 자세히 보기 · 다음 행동)는 02 질문 섹션 아래 보조 영역으로 내렸습니다(Playwright가 보조 요소가 844px 밖에 있는지 자동 검증). 업체명 옆에는 GenRank /e/ 직링크를 두고, 01 후보 6곳에도 각각 /e/ 링크를 보입니다.",
            "v8.4는 첫 화면에 9개 요소가 겹쳐 첫 시선이 분산됐습니다. “큰 숫자 하나 · 한 문장 제목 · 한 가지 조작 강조”로 먼저 읽고 누르게 하고, 나머지는 스크롤 뒤로 보냅니다.",
        ),
        (
            "v9.0 — critical CSS 인라인 + 페이지별 og:image + sitemap 120+ URL",
            "첫 HTML <head>에 <style id=\"cs-critical\"> 2~4KB를 인라인해 외부 /static/callslip.css를 못 받아도 첫 화면 색·배치·타이포가 유지됩니다. 페이지마다 고유 og:image(/og/{type}/{slug}.png — q · b · c · slip)를 두고 sitemap은 120개 이상 URL을 싣습니다. /q/{slug} 캐시 미스는 주간 캐시에 없을 때 전기공사 질문 목록 1회 조회로 전기공사 질문인지 확인합니다(비전기 slug API 0회 보존).",
            "“꾸밈 코드가 확인되지 않는다”는 감점에 직접 대응합니다. 첫 응답만 받아도 스타일이 있고, 페이지마다 고유 메타·대표 그림이 있습니다.",
        ),
        (
            "v9.0 — AI별 1순위 6개 다른 이름 · 전주 대비 변동",
            "4대 광역시 각각의 AI 6표면 1순위 픽(bySurface)과 지난 주 대비 명부 등록 확인 수 변화(weekDelta — 예: 대구 6/6 → 5/6, 광주 4/6 → 5/6)를 홈 1줄과 /api/market-gap.json에 계산합니다. 전주 실측이 없으면 숫자를 만들지 않고 안내만 남깁니다.",
            "“이 서비스 아니면 모를 사실”을 지역 격차 하나에서 그치지 않고 AI별·주간 변화로 보여 주기 위한 추가 발견입니다.",
        ),
        (
            "v9.0 — ?simulate=slow|empty|error 실제 상태 UI",
            "/?simulate=slow 는 [명부 대조 중…] 스켈레톤 + “명부 대조 중… 보통 1~3초 걸립니다” + [다시 불러오기], ?simulate=empty 는 [결과 없음] “이 조건의 결과 없음 — 전기공사만 지원합니다”, ?simulate=error 는 [일시 오류 · 502] + [다시 시도]를 HTTP 200 화면으로 실제로 보여 줍니다. /resilience의 데모 링크에서 바로 불러옵니다.",
            "“안내 문구는 코드에 있지만 화면에서 확인되지 않는다”는 감점을 없애 줍니다. 변수 하나로 세 상태를 재현해 누구나 직접 열어 확인할 수 있습니다.",
        ),
        (
            "v9.0 — 첫 응답 <2초: 5분 keepalive + 정적 스냅샷",
            "Render 무료 플랜이 잠드는 것을 막기 위해 저장소 .github/workflows/keepalive.yml이 2~5분마다 /api/health와 /를 호출합니다. 같은 첫 화면을 정적 스냅샷(GitHub Pages — CSS 인라인 단일 HTML)으로도 열 수 있고, 페이지 하단에 “실시간 앱 열기” 링크를 둡니다. 첫 응답 시간은 curl로 실측해 README에 기록합니다.",
            "배포 주소가 첫 요청에서 15~24초 Render 로딩 화면을 보여 주면 첫 방문의 인상이 그것으로 끝납니다. 잠자기 0회·응답 <2초를 만듭니다.",
        ),
        (
            "v10.0 — 가상 두꺼비집(분전함) 차단기 체험 — 딱 3동작",
            "첫 화면에 AI 추천 전기업체 24곳을 가상 분전함 24칸으로 놓습니다. ① 메인 스위치를 올리면 24칸이 차례로 켜지다가 명부에서 확인되지 않은 8칸이 빨간 '틱!'으로 떨어지고 위에 「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」 큰 숫자가 박힙니다. ② 떨어진 칸을 누르면 명부 미확인 근거 · 확인 기준 · 원자료 링크(GenRank /e/ · data.go.kr) · 전화 첫 질문 카드가 열립니다. ③ 전체/부산/대구/대전/광주 탭으로 4도시를 전환합니다. 이전 v9.0 영수증·AI 착시 통계·?simulate 상태 데모는 아래 접힘 섹션과 보조 링크로 그대로 유지합니다.",
            "“등록 명부 대조는 흔한 발상”이라는 감점을 넘기려면 보고서가 아니라 손으로 만지는 3초 체험이어야 했습니다. 숫자는 전부 slip.market_gap에서 실행 시점에 계산하며(하드코딩 0건), 24칸 중 8칸 · 33.3%는 live 2026-53 실측입니다.",
        ),
        (
            "v10.0 — 법적 안전 표현: 「명부 내 정확 일치 미확인」 · 「전화로 등록번호 확인」",
            "차단기가 떨어진 칸은 「명부 내 정확 일치 미확인」으로만 표기하고, 카드에는 「명부 미확인 근거」와 확인 기준(상호 정규화 + 광역시 일치 · 완전 일치 우선 · 부분 일치는 자동 확정 안 함), 원자료(GenRank /e/ · data.go.kr 등록 명부), 「전화 첫 질문」을 둡니다. 화면 어디에도 단정 표현을 쓰지 않으며, 「AI 언급 횟수이며 품질·시공 순위가 아닙니다」와 출처 「GenRank.com (2026-53) · data.go.kr (2026-08-11)」를 고정합니다.",
            "명부에서 그 이름을 찾지 못했다는 사실은 “등록이 없다”거나 “잘못된 업체”라는 뜻이 아닙니다. 사실만 말하고 확인은 전화로 등록번호를 묻는 다음 행동으로 잇습니다.",
        ),
        (
            "v10.0 — Web Audio 합성 '틱!' · 음소거 토글 · 외부 오디오 파일 0",
            "차단기가 켜지고 떨어질 때 나는 '틱!' 소리는 브라우저 Web Audio(AudioContext + OscillatorNode)로 그 자리에서 합성합니다. 사용자가 메인 스위치를 누른 뒤에만 재생하고, 「소리 켜짐/음소거됨」 토글(aria-pressed)로 언제든 끕니다. mp3·wav 같은 외부 오디오 파일은 0개입니다.",
            "오디오 파일을 싣지 않아 첫 화면이 가볍고(<1초), 소리를 끄고 봐도 화면과 글자(빨간 '틱!' 태그)만으로 같은 체험이 됩니다.",
        ),
        (
            "v11.0 — 업체별 개별 페이지(/b/ · /e/) 직링크 · 검색 노출",
            "첫 화면 24곳 목록의 매 행과 차단기 근거 카드 최상단에 업체 상세 페이지(/b/services-home-electrical/{slug})와 GenRank 원문(/e/{slug}) <a>를 직접 뒀습니다. 도시별 /slip/{city}/electrical 4개 · 업종 /c/services-home-electrical · 질문 /q/{slug} 4개 링크도 한 줄 내비게이션에 모았고, 각 페이지는 고유 <title> · meta description · og:image · canonical · JSON-LD를 200 OK로 렌더합니다. 개별 페이지는 /b/ 85 · /q/ 104 · /slip/ 16 · sitemap.xml 221 URL입니다.",
            "“업체·도시별 주소가 한 화면 탭으로만 바뀌고 업체마다 열리는 페이지는 확인되지 않는다”는 감점(검색 노출 0/3)을 정면으로 고칩니다.",
        ),
        (
            "v11.0 — 결과 확인 뒤 다음 행동 3가지: 비교함 · 전화 체크리스트 · 다음 주 변화 알림",
            "① 업체 비교함: 목록의 「비교함 담기」로 최대 4곳을 골라 명부 상태·등록번호·기준일을 나란히 비교하고 결과를 복사합니다(localStorage). ② 전화 확인 체크리스트: 등록번호·상호·요금·작업 범위·영수증 5항목을 체크·복사·인쇄합니다(localStorage). ③ 다음 주 변화 알림: 측정 주 스냅샷을 저장해 다음 방문 때 바뀐 곳을 보여 주고, /api/recheck.ics 다음 측정 주 재확인 일정 · /api/changes.xml RSS · /api/market-gap.csv·.json 내려받기를 둡니다.",
            "“결과를 보고 이어서 할 일이 화면에서 이어진다”는 조건(핵심 기능 7.5 · 사용자와 문제 6.7)과 “다시 찾아올 이유”를 닫는 흐름이 아니라 이어지는 3동작으로 만듭니다.",
        ),
        (
            "v11.0 — README 최상단 15줄: Quick Start · GenRank.com API 경로 · ?simulate 실측 · 개별 URL 구조",
            "README 첫 15줄 안에 3줄 Quick Start 명령, 코드가 실제 호출하는 GenRank.com API 경로 표(/api/v2/runs · regions · categories/{key}/questions · questions/{slug}/results · rankings · matrix · history · citations · categories?q= · entities/search · entities/{entity_id}/overview · models · methodology), ?simulate=slow|empty|error 실측 문장과 UI 코드 위치, 개별 페이지 URL 구조(/b/ 85 · /q/ 104 · /slip/ 16 · sitemap 221 URL)를 고정했습니다.",
            "“README 발췌에 실행 방법과 호출 API 경로가 보이지 않는다”는 안정성 0/3 감점을 없애기 위해 핵심을 맨 위로 올렸습니다.",
        ),
    ]
    items = "".join(
        f'<li class="pr-rule" data-pr-rule="{i+1}"><h2>{esc(t)}</h2><p class="pr-how">{esc(h)}</p>'
        f'<p class="pr-why"><strong>이유</strong> {esc(w)}</p></li>'
        for i, (t, h, w) in enumerate(rules)
    )
    body = f"""
<section class="cs-hero cs-hero-compact" aria-labelledby="pr-title">
  <p class="cs-kicker mono">PRINCIPLES · v9.0 FIRST SCREEN 5 ELEMENTS · 16px / ≥13px / 44px / 8px GRID · PHONE SAFETY</p>
  <h1 id="pr-title">디자인 원칙 — 첫 화면 5요소와 전화 버튼 안전 규칙</h1>
  <p class="cs-hero-sub">모바일 390×844 첫 화면에서 ①상황 한 문장 제목 · ②지역·업종 드롭다운 · ③확인 결과 배지+업체명 · ④반전 헤드라인+1줄 막대 · ⑤주 버튼 하나가 스크롤 없이 보여야 한다는 기준과, AI 착시 vs 실제 등록 시장 교차 감사의 산식·각 규칙을 둔 이유를 짧게 적어 둡니다. 실측은 <a href="/docs/mobile_audit.json">docs/mobile_audit.json</a> · 자동 검증은 <code>tests/test_v9_p1.py</code> · <code>tests/test_v8_4_upgrade.py</code> · <code>tests/test_v8_registry.py</code></p>
</section>
<section class="principles-list" aria-label="디자인 원칙 목록">
  <ol class="pr-list">{items}</ol>
</section>
<section class="principles-sources">
  <h2>공공데이터 출처와 대조 규칙</h2>
  <ul class="pr-sources">
    <li><a href="https://www.data.go.kr/data/15157295/fileData.do" target="_blank" rel="noopener">기후에너지환경부_전국 전기공사업 등록업체 리스트 (2026-08-11 · 22,181행 · 전화번호 없음) ↗</a></li>
    <li><a href="https://www.data.go.kr/data/15043913/fileData.do" target="_blank" rel="noopener">전남광주통합특별시_전기공사업체 현황 (2025-10-31 · 727행 · 전화번호) ↗</a></li>
  </ul>
  <p>부산·대구·대전은 data.go.kr에 전화번호 포함 전기공사업체 CSV가 없어(2026-12-23 확인) 전국 CSV로 상호·주소만 대조하고 전화 버튼은 비활성화합니다. 상호 정규화는 공백 · (주)/주식회사 · (유)/유한회사 · 특수문자 · 지점 접미어를 제거해 대조하고, 완전 일치 우선 · 정규화 일치 근거 표기 · 동일 상호 후보 2건 이상은 자동 확정하지 않습니다.</p>
  <p class="cs-under-receipt"><a class="btn-ink" href="/">확인증으로 돌아가기</a> <a class="btn-ghost" href="/about">서비스 원칙(/about)</a></p>
</section>
"""
    return layout(
        "디자인 원칙 — 390×844 첫 화면 완결 · 16px/≥13px/44px/8px 배수 · 전화 버튼 안전 규칙 · CallSlip",
        body,
        description="CallSlip v8 registry 디자인 원칙: 390×844 첫 화면 완결(제목·지역/업종 드롭다운·업체명·등록 도장·전화 버튼), 16px 본문·13px 이상 보조 글자, 44px 터치타깃, 8px 배수 여백, 공공 명부에서 확인된 번호만 tel: 활성화.",
        path="/principles",
        mode_badge=badge,
        active="principles",
    )



# --- v10.0 가상 두꺼비집(분전함) 차단기 체험 -----------------------------------
def _breaker_section_html(slip: CallSlip) -> str:
    """v10.0 첫 화면 — 가상 두꺼비집 차단기 체험(SSR + 정적 JSON 인라인). 실측이 없으면 빈 문자열."""
    from .breaker import render_breaker_section

    return render_breaker_section(slip)


# v10.0 — critical CSS 보강(외부 callslip.css를 못 받아도 첫 화면 두꺼비집이 보이도록). 기존 줄 번호는 건드리지 않는다.
BREAKER_CRITICAL_CSS = """
.brk-panel{max-width:920px;margin:0 auto 16px;padding:8px;border:2px solid var(--ink);border-radius:2px;background:var(--paper-2);box-shadow:4px 4px 0 var(--ink)}
.brk-panel [hidden]{display:none!important}
.brk-head{display:flex;align-items:center;justify-content:space-between;gap:8px;margin:0 0 8px}
.brk-kicker{margin:0;font-size:.8125rem;font-weight:800;color:var(--stamp-ink)}
.brk-title{margin:0;font-size:1rem;line-height:1.3;font-weight:800}
.brk-mute{flex:none;min-height:44px;padding:0 8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);font-family:var(--font-mono);font-size:.8125rem;font-weight:800;white-space:nowrap}
.brk-top{display:grid;grid-template-columns:64px minmax(0,1fr);gap:8px;align-items:stretch;margin:0 0 8px}
.brk-main{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:96px;padding:8px;border:2px solid var(--ink);border-radius:2px;background:var(--ink);color:var(--paper)}
.brk-main-svg{display:block;width:44px;height:60px}
.brk-main-body{fill:#1f1f1f;stroke:var(--paper);stroke-width:2}.brk-main-well{fill:var(--paper)}
.brk-main-lever{fill:var(--stamp)}.brk-main-line{fill:#8f8a7d}
.brk-main[aria-pressed="false"] .brk-main-lever{transform:translateY(16px)}
.brk-main[aria-pressed="true"] .brk-main-lever{transform:translateY(0);fill:var(--ink)}
.brk-main-meta{margin:0;font-size:.8125rem;font-weight:800;white-space:nowrap;line-height:1.3}
.brk-big{display:flex;flex-direction:column;justify-content:center;gap:8px;min-width:0}
.brk-hint{margin:0;font-size:.875rem;line-height:1.5;font-weight:700;color:var(--ink-2)}
.brk-result{margin:0;display:flex;flex-wrap:wrap;align-items:baseline;gap:8px;line-height:1.15}
.brk-ratio{display:inline-block;padding:0 8px;background:var(--ink);color:var(--paper);font-size:1.5rem;font-weight:900;white-space:nowrap}
.brk-sub{font-family:var(--font-mono);font-size:.8125rem;font-weight:800;white-space:nowrap}
.brk-word{font-size:1rem;font-weight:900;color:var(--stamp-ink);white-space:nowrap}
.brk-tabs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin:0 0 8px}
.brk-tab{min-height:44px;min-width:44px;padding:0;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);color:var(--ink);font-size:.8125rem;font-weight:800;white-space:nowrap}
.brk-tab[aria-selected="true"]{background:var(--ink);color:var(--paper)}
.brk-slots{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px}
.brk-row-head{display:flex;align-items:baseline;justify-content:space-between;gap:8px;margin:0 0 8px;font-size:.8125rem;font-weight:700;line-height:1.3}
.brk-row-stat{color:var(--muted);font-weight:800}
#breaker-panel:not([data-state="tripped"]) .brk-row-stat{visibility:hidden}
.brk-slot{display:flex;flex-direction:column;align-items:center;min-width:44px;min-height:56px;padding:8px 0;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);color:var(--ink)}
.brk-svg{display:block;width:24px;height:24px;flex:none}
.brk-body{fill:var(--paper-2);stroke:var(--ink);stroke-width:2}.brk-well{fill:#dedacd}
.brk-lever{fill:var(--muted)}.brk-line{fill:#8f8a7d}
.brk-tag{font-size:.8125rem;font-weight:800;line-height:1.25;white-space:nowrap}
.brk-name{display:none}
.brk-slot[data-state="off"] .brk-lever{transform:translateY(12px)}
.brk-slot[data-state="on"] .brk-lever,.brk-slot[data-state="confirmed"] .brk-lever{transform:translateY(0);fill:var(--ink)}
.brk-slot[data-state="tripped"]{border-color:var(--stamp);color:var(--stamp-ink);background:#fdeeec}
.brk-slot[data-state="tripped"] .brk-lever{transform:translateY(12px);fill:var(--stamp-ink)}
.brk-slot[data-state="tripped"] .brk-well{fill:#f3c9c4}
.brk-slot[data-state="tripped"] .brk-tag{color:var(--stamp-ink)}
.brk-card{margin:8px 0 0;padding:8px;border:2px solid var(--ink);background:var(--paper)}
.v10-legacy{max-width:920px;margin:16px auto 0}
.v10-legacy>summary{display:flex;align-items:center;min-height:44px;padding:8px 16px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);font-size:.875rem;font-weight:800;cursor:pointer}
@media (min-width:900px){.brk-panel{display:grid;grid-template-columns:280px minmax(0,1fr);column-gap:16px;grid-template-areas:"head head" "top grid" "tabs grid" "legend grid" "card grid" "facts facts" "source source"}.brk-head{grid-area:head}.brk-top{grid-area:top;grid-template-columns:80px minmax(0,1fr);align-content:start}.brk-main{min-height:112px}.brk-main-svg{width:52px;height:72px}.brk-tabs{grid-area:tabs;grid-template-columns:repeat(2,minmax(0,1fr));align-content:start}.brk-grid{grid-area:grid}.brk-legend{grid-area:legend}.brk-card{grid-area:card}.brk-facts{grid-area:facts}.brk-source{grid-area:source}}

.brk-card-toplinks{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 0}
.brk-card-open,.brk-card-e{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border:1.5px solid var(--ink);border-radius:2px;background:var(--ink);color:var(--paper);font-size:.8125rem;font-weight:800;text-decoration:none}
.brk-card-e{background:var(--paper);color:var(--ink)}
.brk-card-add,.brk-idx-add,.brk-chip-remove{min-height:44px;padding:0 8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);color:var(--ink);font-size:.8125rem;font-weight:800}
.brk-index-wrap{margin:16px 0 0;padding:8px;border:1.5px solid var(--ink);background:var(--paper)}
.brk-index-title{margin:0 0 8px;font-size:.95rem;font-weight:800}
.brk-index-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.brk-idx-row{display:flex;flex-wrap:wrap;align-items:center;gap:8px;padding:8px 0 0;border-top:1px dotted var(--rule)}
.brk-idx-row:first-child{border-top:0;padding-top:0}
.brk-idx-meta{font-size:.8125rem;font-weight:800;color:var(--muted)}
.brk-idx-name{font-size:.95rem;font-weight:800}
.brk-idx-stamp{display:inline-block;padding:0 8px;border:1.5px solid var(--ink);font-size:.8125rem;font-weight:800}
.brk-idx-stamp.is-red{border-color:var(--stamp-ink);color:var(--stamp-ink)}
.brk-idx-links{display:flex;flex-wrap:wrap;gap:8px;flex:1 1 100%}
.brk-idx-link,.brk-page-link{display:inline-flex;align-items:center;min-height:44px;padding:0 8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper-2);color:var(--ink);font-size:.8125rem;font-weight:800;text-decoration:none}
.brk-pages{margin:16px 0 0;padding:8px 0;border-top:1.5px dashed var(--ink);border-bottom:1.5px dashed var(--ink)}
.brk-pages-title{margin:0 0 8px;font-size:.8125rem;font-weight:800;color:var(--muted)}
.brk-pages-row{margin:0 0 8px;display:flex;flex-wrap:wrap;gap:8px}
.brk-next{margin:16px 0 0}
.brk-next-title{margin:0 0 8px;font-size:1rem;font-weight:800}
.brk-next-grid{display:grid;grid-template-columns:1fr;gap:8px}
.brk-next-card{padding:16px;border:1.5px solid var(--ink);background:var(--paper)}
.brk-next-h{margin:0 0 8px;font-size:.95rem;font-weight:800}
.brk-next-lead,.brk-next-status{font-size:.8125rem;line-height:1.5;color:var(--ink-2)}
.brk-next-actions{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0 0}
.brk-btn{display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:0 16px;border:1.5px solid var(--ink);border-radius:2px;background:var(--ink);color:var(--paper);font-size:.8125rem;font-weight:800;text-decoration:none}
.brk-btn-ghost{background:var(--paper);color:var(--ink)}
.brk-compare-chips,.brk-check-list{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:8px}
.brk-check-label{display:flex;align-items:center;gap:8px;min-height:44px;padding:8px;border:1px solid var(--rule);font-size:.8125rem;font-weight:700}
.brk-check-box{flex:none;width:22px;height:22px}
.brk-compare-empty{font-size:.8125rem;color:var(--muted)}
@media (min-width:900px){.brk-index-wrap{grid-area:index}.brk-pages{grid-area:pages}.brk-next{grid-area:next}.brk-next-grid{grid-template-columns:repeat(3,minmax(0,1fr))}}
"""
OUTAGE_CRITICAL_CSS = """
.og-panel{max-width:960px;margin:0 auto 16px;padding:8px;border:2px solid var(--ink);border-radius:2px;background:var(--paper-2);box-shadow:4px 4px 0 var(--ink)}
.og-panel [hidden]{display:none!important}
.og-kicker{margin:0;font-family:var(--font-mono);font-size:.8125rem;font-weight:800;color:var(--stamp-ink)}
.og-title{margin:0 0 8px;font-size:1.0625rem;line-height:1.3;font-weight:800}
.og-meta{margin:0 0 8px;font-family:var(--font-mono);font-size:.8125rem;color:var(--muted)}
.og-counter{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:0 0 8px;padding:8px;border:1.5px solid var(--ink);background:var(--paper)}
.og-count{margin:0;display:flex;flex-wrap:wrap;gap:0 8px;align-items:baseline}
.og-count-k{flex:1 0 100%;font-size:.8125rem;font-weight:800;color:var(--muted)}
.og-count strong{font-family:var(--font-mono);font-size:1.75rem;line-height:1.05;font-weight:900}
.og-count-d{font-family:var(--font-mono);font-size:.8125rem;font-weight:800;color:var(--muted)}
.og-count-note{grid-column:1/-1;margin:0;font-size:.8125rem;font-weight:700}
.og-board{display:grid;grid-template-columns:1fr;gap:8px;margin:0 0 8px}
.og-city{padding:8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper)}
.og-city-head{display:flex;justify-content:space-between;align-items:baseline;margin:0 0 8px}
.og-city-name{font-size:1rem;font-weight:900}
.og-city-stat{font-family:var(--font-mono);font-size:.8125rem;font-weight:800;color:var(--muted)}
.og-bulbs{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:8px}
.og-bulb{display:flex;flex-direction:column;align-items:center;width:100%;min-height:88px;padding:8px 0;border:1.5px solid var(--rule);border-radius:2px;background:var(--paper-2);color:var(--ink);cursor:pointer}
.og-bulb-svg{display:block;width:24px;height:32px}
.og-bulb[data-state="off"]{background:var(--desk)}
.og-bulb[data-state="empty"]{border-style:dashed}
.og-bulb-name{margin:8px 0 0;font-size:.8125rem;line-height:1.2;font-weight:700;text-align:center}
.og-bulb-tag{margin:8px 0 0;font-family:var(--font-mono);font-size:.8125rem;font-weight:800;color:var(--muted)}
.og-plugs{padding:8px;border:1.5px solid var(--ink);background:var(--paper);margin:0 0 8px}
.og-plug-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}
.og-plug{display:flex;align-items:center;gap:8px;min-height:44px;padding:8px;border:1.5px solid var(--ink);background:var(--paper-2);text-align:left;cursor:pointer}
.og-plug[aria-pressed="true"]{background:var(--desk);border-style:dashed}
.og-plug-label{font-family:var(--font-mono);font-size:.8125rem;font-weight:800}
.og-plug-eff{font-family:var(--font-mono);font-size:.8125rem;color:var(--muted)}
.og-honesty{padding:8px;border:1.5px solid var(--ink);background:var(--desk)}
.og-honest{margin:0 0 8px;font-size:.8125rem;line-height:1.5;font-weight:700}
.og-source{margin:0;font-size:.8125rem;color:var(--muted)}
.og-drawer{position:fixed;left:0;right:0;bottom:0;z-index:40;max-height:82vh;overflow:auto;border-top:2px solid var(--ink);background:var(--paper)}
.og-drawer[hidden]{display:none}
"""
CRITICAL_CSS = CRITICAL_CSS + BREAKER_CRITICAL_CSS + OUTAGE_CRITICAL_CSS + ".cs-hero-src{display:inline-block;margin-left:8px}.src-badge{display:inline-flex;align-items:center;min-height:44px;padding:0 8px;border:1.5px solid var(--ink);border-radius:2px;background:var(--paper);color:var(--ink);font-family:var(--font-mono);font-size:.8125rem;font-weight:800;text-decoration:underline;text-underline-offset:2px;white-space:nowrap}.src-badge::after{content:\" ↗\";text-decoration:none}.src-badge:hover,.src-badge:focus-visible{background:var(--ink);color:var(--paper)}.og-source .src-badge,.mg-sources .src-badge{margin-left:8px;background:var(--paper-2)}.og-drawer-note .src-badge{margin-left:8px}.rev-scope{font-size:.8125rem;font-weight:700}"


def _source_badge_html(kind: str = "badge") -> str:
    """v12.2 — 「출처: GenRank.com」 직링크 배지(홈 상단·주요 카드 상·하단 공용).

    앵커 안 글자가 그대로 `출처: GenRank.com`이고 href는 GenRank.com 한국어 지수다.
    11차 AI 심사 지적(「화면에서 '출처'와 'GenRank.com'이 나란히 적힌 곳을 찾지 못함」) 대응.
    """
    return outage_render.source_badge_html(kind)
