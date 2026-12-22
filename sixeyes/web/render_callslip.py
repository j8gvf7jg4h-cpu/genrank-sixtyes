"""CallSlip (전화 전 10초 확인증) HTML 렌더러 — v7.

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
from ..insight.callslip import SLIP_JOBS, CallSlip, SLIP_REGIONS, josa

SITE_NAME = "CallSlip — 전화 전 10초 확인증"
HOME_TITLE = "CallSlip · 전화 전 10초 확인증 — 부산·대구·대전·광주 통화 체크 영수증"
HOME_DESCRIPTION = (
    "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 "
    "1인 자영업자를 위한 통화 체크 영수증. AI 6표면이 그 업체를 몇 곳에서 언급했는지, 전화로 꼭 물어볼 "
    "3가지와 다음 분기 점검(.ics)까지 영수증 한 장으로. 출처: GenRank.com."
)
HERO_SENTENCE = (
    "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 "
    "건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증"
)
GENRANK_URL = "https://www.genrank.com/ko-kr"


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
        ("about", "/about", "원칙"),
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
) -> str:
    canonical = f"{PUBLIC_BASE_URL}{path}" if path else ""
    full_title = f"{esc(title)}"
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
{og_url}<meta property="og:image" content="{esc(PUBLIC_BASE_URL)}/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
{ld}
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
    <p><strong><a href="{GENRANK_URL}" target="_blank" rel="noopener">출처: GenRank.com</a></strong> · CallSlip {esc(APP_VERSION)} · 참가번호 {esc(CONTEST_ENTRY_NO)} · 한국어 지수 API v2 · 로그인·쿠키·분석 도구 없음</p>
    <p>측정 주 {esc(LATEST_COMPLETED_WEEK)} (에디션 {esc(_edition_guess())} · 방법론 v{esc(LATEST_METHODOLOGY)}) · 다음 에디션 {esc(NEXT_EDITION)} · 공모전 제출 마감 2027-01-11 23:59 KST · 개발 트랙 한도 상향 기한 2027-01-19 KST</p>
    <p>합의 수·도장·질문은 GenRank.com API v2 응답에서 실행 시점에 계산한 CallSlip 자체 값이며 GenRank.com의 공식 견해가 아닙니다. 통화 기록은 이 기기 브라우저(localStorage)에만 저장됩니다.</p>
  </div>
</footer>
</body>
</html>"""


def _edition_guess() -> str:
    from ..config import LATEST_EDITION

    return LATEST_EDITION


# --- 영수증 본체 ---------------------------------------------------------------
def _stamp_html(slip: CallSlip) -> str:
    st = slip.stamp
    return (
        f'<div class="stamp stamp-{esc(st["code"])}" data-stamp="{esc(st["code"])}" '
        f'data-stamp-label="{esc(st["label"])}" role="img" aria-label="{esc(st["bracket"])}">'
        f'<span class="stamp-inner">{esc(st["bracket"])}</span></div>'
    )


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
        items.append(
            f"""<li class="q-item" data-question="{n}">
  <label class="q-label">
    <input type="checkbox" class="q-check" name="q{n}" data-q-check="{n}" value="1">
    <span class="q-no mono">{n}.</span>
    <span class="q-text">{esc(q["text"])}</span>
  </label>
  <p class="q-why">왜: {esc(q["why"])}</p>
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
    if slip.phone:
        tel = (
            f'<a class="btn-ink btn-tel" href="tel:{esc(slip.phone.replace(" ", ""))}" data-action="tel">'
            f'전화 걸기 {esc(slip.phone)}</a>'
        )
        tel_note = (
            f'<p class="tel-safe" data-tel-state="link">☎ 전화번호는 GenRank.com 응답에 있는 값입니다 — '
            f'전화 전 위 3가지를 그대로 읽어 주세요.</p>'
        )
    else:
        tel = ""
        tel_note = (
            '<p class="tel-safe" data-tel-state="none">☎ 전화번호는 GenRank.com 응답에 포함되지 않습니다 — '
            "<strong>업체 검색 후 전화</strong>: 위 ‘네이버 지도’에서 업체명을 검색해 전화번호를 확인한 뒤 거세요. "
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


def render_receipt(slip: CallSlip, *, context: str = "home") -> str:
    """영수증 1장 — 열람/인쇄의 중심. 첫 GET HTML에 이 본체가 통째로 들어간다."""
    if not slip.brand_name:
        return _empty_receipt(slip, context=context)
    region = slip.region
    job = slip.job
    demo_attr = "1" if slip.demo else "0"
    return f"""<article class="receipt" id="callslip-receipt" tabindex="-1"
  data-slip-no="{esc(slip.slip_no)}" data-region="{esc(region['slug'])}" data-region-name="{esc(region['name_ko'])}"
  data-job="{esc(job['key'])}" data-job-label="{esc(job['label'])}" data-biz="{esc(slip.brand_slug)}"
  data-biz-name="{esc(slip.brand_name)}" data-consensus="{slip.consensus}" data-total="{slip.total_surfaces}"
  data-stamp="{esc(slip.stamp['code'])}" data-edition="{esc(slip.edition)}" data-week="{esc(slip.week_start)}"
  data-demo="{demo_attr}" data-context="{esc(context)}">
  <div class="receipt-tear receipt-tear-top" aria-hidden="true"><svg viewBox="0 0 320 16" preserveAspectRatio="none" width="100%" height="16"><path d="M0 16 L0 6 L10 14 L20 4 L30 13 L40 3 L50 14 L60 5 L70 13 L80 4 L90 14 L100 4 L110 13 L120 5 L130 14 L140 3 L150 13 L160 5 L170 14 L180 4 L190 13 L200 5 L210 14 L220 3 L230 13 L240 5 L250 14 L260 4 L270 13 L280 5 L290 14 L300 4 L310 13 L320 6 L320 16 Z"/></svg></div>
  <header class="receipt-head">
    <div class="receipt-brandline">
      <span class="receipt-logo mono">CALLSLIP</span>
      <span class="receipt-tag">전화 전 10초 확인증</span>
    </div>
    <div class="receipt-no-row"><span class="mono">NO.</span><strong class="receipt-no mono" id="slip-no">{esc(slip.slip_no)}</strong></div>
    <div class="receipt-meta mono">
      <span>에디션 {esc(slip.edition)}</span><span>v{esc(slip.methodology)}</span><span>측정 {esc(slip.week_start)}</span><span>{'DEMO' if slip.demo else 'LIVE'}</span>
    </div>
  </header>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-field" aria-label="현장과 질문">
    <dl class="receipt-kv">
      <div><dt>지역</dt><dd class="kv-strong">{esc(region['name_ko'])} <span class="mono kv-code">{esc(region.get('full_name', ''))}</span></dd></div>
      <div><dt>고장·시공</dt><dd class="kv-strong">{esc(job['label'])}</dd></div>
      <div><dt>AI 질문</dt><dd class="kv-quote">“{esc(slip.question_text)}”</dd></div>
    </dl>
  </section>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-consensus" aria-label="AI 6표면 언급 확인">
    <div class="receipt-sec-label"><span class="mono">01</span> AI 6표면 언급 확인</div>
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
  </section>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-questions" aria-label="전화로 꼭 물어볼 3가지">
    <div class="receipt-sec-label"><span class="mono">02</span> 전화로 꼭 물어볼 3가지 <span class="receipt-sec-hint">체크·메모 가능</span></div>
    <ol class="q-list">{_questions_html(slip)}</ol>
  </section>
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
  <footer class="receipt-foot">
    <div class="receipt-barcode" aria-hidden="true">▌│▌▌│▌│▌▌▌│▌│▌▌│▌▌│▌│▌▌▌│▌│▌▌</div>
    <p class="mono">{esc(slip.slip_no)} · CallSlip {esc(APP_VERSION)} · 출처: GenRank.com</p>
    <p>수치는 GenRank.com API v2 응답에서 실행 시점 계산 · 공식 견해 아님 · 로그인·쿠키 없음</p>
    <p class="print-only mono">원문: {esc(slip.links['genrank_question'])} · 지도 검색어: {esc(region['name_ko'])} {esc(slip.brand_name)} {esc(job['label'])} (네이버 지도·카카오맵)</p>
  </footer>
  <div class="receipt-tear receipt-tear-bottom" aria-hidden="true"><svg viewBox="0 0 320 16" preserveAspectRatio="none" width="100%" height="16"><path d="M0 0 L320 0 L320 10 L310 2 L300 12 L290 3 L280 13 L270 4 L260 12 L250 3 L240 13 L230 4 L220 12 L210 3 L200 13 L190 4 L180 12 L170 3 L160 13 L150 4 L140 12 L130 3 L120 13 L110 4 L100 12 L90 3 L80 13 L70 4 L60 12 L50 3 L40 13 L30 4 L20 12 L10 3 L0 10 Z"/></svg></div>
</article>"""


def _empty_receipt(slip: CallSlip, *, context: str = "home") -> str:
    return f"""<article class="receipt receipt-empty" id="callslip-receipt" tabindex="-1" data-slip-no="{esc(slip.slip_no)}" data-demo="{'1' if slip.demo else '0'}">
  <div class="receipt-tear receipt-tear-top" aria-hidden="true"></div>
  <header class="receipt-head">
    <div class="receipt-brandline"><span class="receipt-logo mono">CALLSLIP</span><span class="receipt-tag">전화 전 10초 확인증</span></div>
    <div class="receipt-no-row"><span class="mono">NO.</span><strong class="receipt-no mono">{esc(slip.slip_no)}</strong></div>
  </header>
  <div class="receipt-rule" role="presentation"></div>
  <section class="receipt-empty-body" data-state="empty">
    <p class="stamp stamp-none" data-stamp="none"><span class="stamp-inner">[실측 없음 · 확인 불가]</span></p>
    <h2>{esc(slip.region['name_ko'])} · {esc(slip.job['label'])}의 실측 응답이 아직 없습니다</h2>
    <p>이 지역·항목은 GenRank.com 지역 질문 결과가 발행되지 않아 영수증 숫자를 만들 수 없습니다. 다른 항목을 고르거나 잠시 후 다시 시도해 주세요. 숫자가 없는 칸을 그럴듯한 값으로 채우지 않습니다.</p>
    <p><a class="btn-ink" href="/">다른 항목으로 영수증 찍기</a></p>
  </section>
  <footer class="receipt-foot"><p class="mono">{esc(slip.slip_no)} · CallSlip {esc(APP_VERSION)} · 출처: GenRank.com</p></footer>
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
        rows.append(
            f'<li><a class="cand{on}" href="{esc(c["href"])}" data-cand="{esc(c["slug"])}"{cur}>'
            f'<span class="cand-rank mono">{c["rank"]:02d}</span>'
            f'<span class="cand-name">{esc(c["name"])}</span>'
            f'<span class="cand-meter mono">{esc(c["meter_short"])}</span>'
            f'<span class="mini-stamp is-{esc(c["stamp_code"])}">{esc(c["stamp_short"])}</span>'
            f"</a></li>"
        )
    return f"""<section class="pad-card" id="pad-candidates" aria-label="이 지역 후보">
  <h2 class="pad-title"><span class="mono pad-k">A</span> 이 지역 후보 <span class="pad-hint">눌러서 영수증 교체</span></h2>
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
  <p>다음 분기 첫 월요일, 같은 지역·항목으로 영수증을 다시 찍어 <strong>AI 6표면 언급 수·누락 표면</strong>이 바뀌었는지 확인하도록 캘린더에 넣어 둡니다.</p>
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


def _jsonld_article(slip: CallSlip, path: str) -> dict[str, Any]:
    return {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": f"{slip.region['name_ko']} {slip.job['label']} 전화 전 10초 확인증 — {slip.brand_name}",
        "description": f"{slip.region['name_ko']} {slip.job['label']} · {slip.brand_name} — AI 6표면 중 {slip.consensus}곳 언급. 전화로 꼭 물어볼 3가지와 다음 분기 점검(.ics).",
        "inLanguage": "ko",
        "datePublished": slip.week_start,
        "dateModified": slip.week_start,
        "isPartOf": {"@type": "WebApplication", "name": SITE_NAME, "url": f"{PUBLIC_BASE_URL}/"},
        "url": f"{PUBLIC_BASE_URL}{path}",
        "publisher": {"@type": "Organization", "name": "CallSlip"},
    }


# --- 페이지 조립 ---------------------------------------------------------------
def render_home(
    slip: CallSlip,
    *,
    regions: list[dict[str, str]],
    jobs: tuple[dict[str, str], ...] = SLIP_JOBS,
    mode: str = "fixture",
) -> str:
    badge = mode_badge_text(slip, mode)
    title = (
        f"CallSlip · {slip.region['name_ko']} {slip.job['label']} 전화 전 10초 확인증 — "
        f"{slip.brand_name} {slip.consensus}/{slip.total_surfaces} 언급"
        if slip.brand_name
        else HOME_TITLE
    )
    path = "/" if (slip.region["slug"] == "busan" and slip.job["key"] == "electrical") else f"/?region={slip.region['slug']}&job={slip.job['key']}"
    description = (
        f"{HERO_SENTENCE}. {slip.region['name_ko']} {slip.job['label']} — "
        f"{slip.brand_name} AI 6표면 중 {slip.consensus}곳 언급({slip.stamp['label']}). "
        f"전화로 꼭 물어볼 3가지와 다음 분기 점검(.ics). 출처: GenRank.com."
    )
    body = f"""
<section class="cs-hero" aria-labelledby="cs-hero-title">
  <p class="cs-kicker mono">FIELDSLIP · GENRANK 2027 · 참가번호 {esc(CONTEST_ENTRY_NO)} · 측정 주 {esc(slip.edition)} · 방법론 v{esc(slip.methodology)} · 출처: GenRank.com</p>
  <h1 id="cs-hero-title">{esc(HERO_SENTENCE)}</h1>
  <p class="cs-hero-sub">지역과 고장 항목을 고르면 <strong>AI 6표면이 그 업체를 몇 곳에서 언급했는지</strong>를 감열지 영수증으로 찍어 드립니다. 전화로 꼭 물어볼 3가지, 통화 기록, 다음 분기 재확인 일정까지 한 장에.</p>
</section>

<section class="cs-chooser" aria-label="지역과 고장 항목 선택">
  <form method="get" action="/" class="cs-picker" id="slip-picker">
    {_region_picker(regions, slip.region['slug'], slip.job['key'])}
    {_job_picker(jobs, slip.region['slug'], slip.job['key'])}
    <noscript><button type="submit" class="btn-ink">영수증 찍기</button></noscript>
  </form>
</section>

<div class="cs-desk">
  <div class="cs-receipt-col">
    {render_receipt(slip, context='home')}
    <p class="cs-under-receipt">영수증 전용 페이지로 열기: <a href="{esc(slip.links['slip_path'])}" data-action="slip-detail">{esc(slip.links['slip_path'])}</a> · 인쇄하면 영수증 1장만 나옵니다.</p>
  </div>
  <aside class="cs-pad" aria-label="통화 기록 및 재확인 패드">
    {_candidates_pad(slip)}
    {_history_pad()}
    {_next_check_pad(slip)}
    {_why_pad()}
  </aside>
</div>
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
    title = (
        f"{slip.region['name_ko']} {slip.job['label']} 전화 전 10초 확인증 — {slip.brand_name} "
        f"[{slip.stamp['label']}] · CallSlip"
    )
    description = (
        f"{slip.region['name_ko']} {slip.job['label']} · {slip.brand_name}: AI 6표면 중 {slip.consensus}곳 언급, "
        f"도장 {slip.stamp['bracket']}. 전화로 꼭 물어볼 3가지·통화 기록·다음 분기 점검(.ics). 출처: GenRank.com."
    )
    body = f"""
<nav class="cs-crumb" aria-label="이동 경로"><a href="/">확인증</a> <span class="mono">/</span> <span>{esc(slip.region['name_ko'])}</span> <span class="mono">/</span> <span>{esc(slip.job['label'])}</span></nav>
<section class="cs-chooser cs-chooser-compact" aria-label="다른 영수증 선택">
  <form method="get" action="/" class="cs-picker" id="slip-picker">
    {_region_picker(regions, slip.region['slug'], slip.job['key'])}
    {_job_picker(jobs, slip.region['slug'], slip.job['key'])}
  </form>
</section>
<div class="cs-desk cs-desk-detail">
  <div class="cs-receipt-col">
    {render_receipt(slip, context='detail')}
  </div>
  <aside class="cs-pad" aria-label="통화 기록 및 재확인 패드">
    {_candidates_pad(slip)}
    {_history_pad()}
    {_next_check_pad(slip)}
  </aside>
</div>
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
            f'<td data-label="누락 표면">{esc(omitted)}</td>'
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
  <h2 class="pad-title"><span class="mono pad-k">2</span> 상위 업체 — 합의 · 괴리 · 누락 표면</h2>
  <div class="table-wrap"><table class="data">
    <thead><tr><th>순위</th><th>업체</th><th>언급/측정</th><th>합의</th><th>괴리 D</th><th>누락 표면</th></tr></thead>
    <tbody>{''.join(rows_html)}</tbody>
  </table></div>
</section>
<section class="pad-card" aria-label="표면 누락 편향">
  <h2 class="pad-title"><span class="mono pad-k">3</span> 표면 누락 편향 — 이 표면이 빼먹은 업체 수</h2>
  <div class="table-wrap"><table class="data">
    <thead><tr><th>AI 표면</th><th>0언급 업체</th><th>합계 언급/측정</th></tr></thead>
    <tbody>{''.join(om_rows)}</tbody>
  </table></div>
  <p class="small muted">출처: GenRank.com API v2 · 괴리 지수·누락 편향은 CallSlip 자체 계산이며 GenRank.com 공식 지표가 아닙니다.</p>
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
