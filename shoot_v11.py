#!/usr/bin/env python3
"""v11.0 Playwright 검수 — 가상 두꺼비집 + 개별 페이지 직링크 + 다음 행동 3가지.

- 375×812 · 390×844 · 1280×800 × 페이지 10개: 가로 넘침 0px · 콘솔 오류 0 · 대비 ≥4.5:1 · 터치 ≥44px · 최소 글자 13px · 8px 배수
- 첫 화면(390×844): H1 + 24칸 차단기 그리드(핵심 5요소) in-fold
- 인터랙션: 메인 스위치 → 24칸 ON → 명부에서 확인되지 않은 칸 빨간 '틱!' → 큰 숫자 · 떨어진 칸 → 근거 카드 · 4도시 탭 · 음소거 · 리셋
- live 모드(GENRANK_API_KEY 있음)로 390×844 실측 3장: v10_switch_off.png · v10_trip_8red.png · v10_card_open.png
- 출력: docs/mobile_audit.json · playwright_report_v10.json · docs/screenshots/v10_*.png

실행:
  LD_LIBRARY_PATH=/workspace/tmp/pwlibs/usr/lib/x86_64-linux-gnu:/workspace/tmp/pwlibs python3 shoot_v10.py
  V11_SKIP_LIVE=1 ...  # live 단계 건너뛰기
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
PKG = BASE_DIR
OUT = PKG / "docs" / "screenshots"
AUDIT = PKG / "docs" / "mobile_audit.json"
REPORT = PKG / "playwright_report_v11.json"
PORT = 8795
BASE = f"http://127.0.0.1:{PORT}"
PYTHON = sys.executable

LIVE_REFERENCE = {
    "weekStart": "2026-12-27",
    "edition": "2026-53",
    "registeredCount": 3281,
    "aiMentionedCount": 24,
    "registryConfirmedCount": 16,
    "unconfirmedCount": 8,
    "unconfirmedPct": 33.3,
    "invisiblePct": 99.3,
    "ratioLabel": "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인",
    "cityRatioBusan": "2곳 중 1곳 (3/6 · 50.0%) 명부 미확인",
    "gapBars": [
        "대구 5/6 (83.3%)",
        "광주 5/6 (83.3%)",
        "부산 3/6 (50.0%)",
        "대전 3/6 (50.0%)"
    ],
    "reversalHeadline": "AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)",
    "situationTitle": "AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다",
    "bySurfaceLine": "AI 6곳 1순위가 6개 다른 이름 — Claude Haiku 5.5 → 세호테크 · Gemini 3.5 Flash-Lite → 마린전기업체 (부산지사) · GPT-6 Luna → 케이제이에스 · Google AI Overviews → 우도전기 · Naver AI Tab → 신화전력 · Naver AI Briefing → 마린전기",
    "weekDeltaLine": "전주(2026-52) 대비 — 부산 3/6 → 3/6 (0) · 대구 6/6 → 5/6 (-1) · 대전 3/6 → 3/6 (0) · 광주 4/6 → 5/6 (+1)",
    "measuredAt": "2026-12-31T01:50:00+09:00",
    "sitemapUrls": 221
}



def wait_health(timeout: float = 90.0) -> None:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("server did not start")


def start_server(*, mode: str = "fixture", port: int = PORT) -> subprocess.Popen:
    env = dict(os.environ)
    env["GENRANK_MODE"] = mode
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if mode == "fixture":
        env.pop("GENRANK_API_KEY", None)
    else:
        env["SIXEYES_PREWARM"] = "0"
    proc = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "sixeyes.web.app:app", "--factory", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(PKG),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    global BASE
    BASE = f"http://127.0.0.1:{port}"
    wait_health()
    return proc


PAGES = [
    ("home", "/"),
    ("daegu", "/?region=daegu&job=electrical"),
    ("gwangju_phone", "/?region=gwangju&job=electrical&bizname=" + "%EB%82%A8%EA%B4%91%EA%B1%B4%EC%84%A4%20%EC%A3%BC%EC%8B%9D%ED%9A%8C%EC%82%AC"),
    ("hvac", "/?region=busan&job=hvac"),
    ("slip_daegu", "/slip/daegu/electrical?biz=bareun-electric"),
    ("simulate_slow", "/?simulate=slow"),
    ("simulate_empty", "/?simulate=empty"),
    ("simulate_error", "/?simulate=error"),
    ("principles", "/principles"),
    ("slips", "/slips"),
]

MEASURE_JS = r"""
() => {
  function parseColor(s) {
    const m = s.match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const p = m[1].split(',').map(x => parseFloat(x.trim()));
    return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
  }
  function lum(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function ratio(a, b) {
    const l1 = lum(a), l2 = lum(b); const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
    return Math.round(((hi + 0.05) / (lo + 0.05)) * 100) / 100;
  }
  function bgOf(el) {
    let node = el;
    while (node && node !== document.documentElement) {
      const cs = getComputedStyle(node);
      const c = parseColor(cs.backgroundColor);
      if (c && c.a > 0) return c;
      node = node.parentElement;
    }
    return parseColor(getComputedStyle(document.body).backgroundColor) || {r: 250, g: 249, b: 246, a: 1};
  }
  function visible(el) {
    if (!el) return false;
    if (el.closest('.copy-src') || el.closest('template') || el.closest('.cs-skip')) return false;
    if (el.closest('[hidden]')) return false;
    if (el.closest('details:not([open])') && el.tagName !== 'SUMMARY') return false;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return false;
    const cs = getComputedStyle(el);
    return cs.display !== 'none' && cs.visibility !== 'hidden';
  }
  const vw = window.innerWidth, vh = window.innerHeight;
  const sw = document.documentElement.scrollWidth;
  const bodyCs = getComputedStyle(document.body);

  // 터치타깃 ≥44
  const touchSel = 'a[href], button, select, input[type=text], input[type=number], input[type=search], summary, .cand, .reg-cand, .chip-link, .q-label';
  const below = [];
  let minH = 9999, count = 0;
  document.querySelectorAll(touchSel).forEach(el => {
    if (!visible(el)) return;
    count += 1;
    const h = Math.round(el.getBoundingClientRect().height);
    if (h < minH) minH = h;
    if (h < 44) below.push({tag: el.tagName, cls: String(el.className).slice(0, 48), text: (el.textContent || '').trim().slice(0, 28), h});
  });

  // 가로 넘침
  const overflowEls = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.right > vw + 2 && r.width > 0 && !el.closest('.receipt-tear')) overflowEls.push({tag: el.tagName, cls: String(el.className).slice(0, 40), right: Math.round(r.right)});
  });

  // 대비율
  const textSels = ['.brk-kicker', '.brk-title', '.brk-mute', '.brk-main', '.brk-main-meta', '.brk-hint', '.brk-ratio', '.brk-sub', '.brk-word', '.brk-subline',
    '.brk-tab', '.brk-tab[aria-selected="true"]', '.brk-row-head', '.brk-city', '.brk-row-stat', '.brk-tag', '.brk-legend', '.brk-facts', '.brk-source',
    '.brk-card-stamp', '.brk-card-name', '.brk-card-meta', '.brk-card-row dt', '.brk-card-row dd', '.brk-card-link', '.brk-card-copy', '.brk-card-foot',
    '.v10-legacy > summary',
    '.cs-hero-title', '.cs-hero-subtitle', '.cs-kicker', '.cs-select-label', '.cs-select-field select', '.receipt-tag', '.receipt-meta',
    '.reg-biz-name', '.reg-stamp', '.reg-entity-link', '.reg-primary-cta', '.reg-summary', '.reg-summary-sub', '.reg-inline-links a', '.reg-reason', '.reg-action',
    '.reg-cand-name', '.reg-cand-stamp', '.reg-cand-e', '.reg-kv dd', '.reg-kv dt', '.reg-search-field', '.reg-search-note', '.btn-ink', '.btn-ghost',
    '.cs-nav a', '.cs-mode-badge', '.q-text', '.q-why', '.q-basis', '.q-action', '.receipt-reuse', '.genrank-inline', '.src-link',
    '.cs-status-links', '.receipt-foot p', '.cand-name', '.cand-meter', '.pr-rule h2', '.pr-how', '.pr-why', '.pad-title', '.pad-empty',
    '.bs-line', '.bs-k', '.wd-line', '.wd-k', '.rev-headline', '.rev-k', '.rev-share', '.reg-head-ics', '.rev-mid', '.rev-em', '.gap-bars', '.sim-title', '.sim-lead', '.sim-note', '.sim-actions .btn-ink',
    '.brk-index-title', '.brk-idx-name', '.brk-idx-link', '.brk-idx-add', '.brk-page-link', '.brk-next-title', '.brk-next-lead', '.brk-btn', '.brk-next-status', '.brk-check-label', '.brk-cmp-link', '.brk-card-open', '.brk-card-add'];
  const pairs = [];
  const seen = new Set();
  textSels.forEach(sel => {
    const els = Array.from(document.querySelectorAll(sel));
    const el = els.find(visible);
    if (!el) return;
    const cs = getComputedStyle(el);
    const fg = parseColor(cs.color);
    if (!fg) return;
    const bg = bgOf(el);
    const key = sel + '|' + cs.color + '|' + JSON.stringify(bg);
    if (seen.has(key)) return;
    seen.add(key);
    pairs.push({selector: sel, color: cs.color, background: `rgb(${bg.r}, ${bg.g}, ${bg.b})`, ratio: ratio(fg, bg),
      fontSizePx: Math.round(parseFloat(cs.fontSize) * 10) / 10, lineHeightPx: Math.round(parseFloat(cs.lineHeight) * 10) / 10});
  });

  // 최소 글자 크기 (화면에 보이는 텍스트 요소)
  const fontSizes = [];
  document.querySelectorAll('p, li, span, a, button, h1, h2, h3, summary, label, dt, dd, input, select, option').forEach(el => {
    if (el.closest('.copy-src') || el.closest('template') || el.closest('.print-only') || el.closest('.cs-skip') || el.closest('[hidden]')) return;
    if (el.closest('details:not([open])') && el.tagName !== 'SUMMARY') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
    const fs = parseFloat(cs.fontSize);
    if (fs > 0) fontSizes.push(fs);
  });
  fontSizes.sort((a, b) => a - b);

  function boxOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return null;
    return {top: Math.round(r.top * 10) / 10, bottom: Math.round(r.bottom * 10) / 10, left: Math.round(r.left), right: Math.round(r.right),
      width: Math.round(r.width), height: Math.round(r.height), inFold: r.top >= 0 && r.bottom <= vh + 0.5};
  }
  function linesOf(el) {
    if (!el) return null;
    const range = document.createRange();
    range.selectNodeContents(el);
    const rects = Array.from(range.getClientRects()).filter(r => r.width > 0.5 && r.height > 0.5);
    return new Set(rects.map(r => Math.round(r.top))).size || null;
  }
  const q = s => document.querySelector(s);
  const h1 = q('#cs-hero-title');
  const fold = {scrollY: window.scrollY, viewport: {width: vw, height: vh}};
  fold.title = boxOf(h1); fold.titleLines = linesOf(h1);
  fold.titleText = h1 ? h1.textContent.trim() : null;
  // v10.0 — 가상 두꺼비집 첫 화면
  fold.breakerPanel = boxOf(q('#breaker-panel'));
  fold.mainSwitch = boxOf(q('[data-breaker-main]'));
  fold.bigResult = boxOf(q('[data-breaker-big]'));
  fold.tabs = boxOf(q('.brk-tabs'));
  fold.grid = boxOf(q('.brk-grid'));
  fold.legend = boxOf(q('.brk-legend'));
  fold.facts = boxOf(q('.brk-facts'));
  fold.source = boxOf(q('.brk-source'));
  fold.legacyFold = boxOf(q('#receipt-fold'));
  fold.legacyFoldClosed = (() => { const d = q('#receipt-fold'); return d ? !d.open : null; })();
  fold.slotCount = document.querySelectorAll('[data-breaker-item]').length;
  fold.tabCount = document.querySelectorAll('[data-breaker-city]').length;
  fold.mainSwitchLabel = q('[data-breaker-main]') ? q('[data-breaker-main]').getAttribute('aria-label') : null;
  fold.muteLabel = q('[data-breaker-mute]') ? q('[data-breaker-mute]').textContent.trim() : null;
  fold.hintText = q('[data-breaker-hint]') ? q('[data-breaker-hint]').textContent.trim() : null;
  const core = ['title', 'mainSwitch', 'bigResult', 'tabs', 'grid'];
  fold.coreElements = core;
  fold.allInFold = core.every(k => fold[k] && fold[k].inFold);
  fold.coreMaxBottom = Math.max(...core.map(k => (fold[k] ? fold[k].bottom : 99999)));
  fold.titleTwoLinesOrLess = !!fold.titleLines && fold.titleLines <= 2;
  fold.legacyBelowFold = !!(fold.legacyFold && fold.legacyFold.top >= vh - 1);
  fold.pass = !!(fold.allInFold && fold.titleTwoLinesOrLess && fold.legacyFoldClosed === true && fold.slotCount === 24 && fold.tabCount === 5);

  // 레거시(v9.0) 영수증 요소 — 접힘을 연 상태(receiptOpen)에서 측정
  fold.layoutCols = (() => { const layoutEl = q('.cs-layout'); if (!layoutEl) return null; const r = layoutEl.getBoundingClientRect(); if (r.width === 0) return null; return getComputedStyle(layoutEl).gridTemplateColumns.split(' ').filter(x => x && x !== '0px').length; })();
  fold.quickIcs = boxOf(q('[data-quick-ics]'));
  fold.quickHistory = boxOf(q('[data-quick-history]'));
  fold.share = boxOf(q('[data-share-card]'));
  fold.ics = boxOf(q('[data-promoted-ics]'));
  fold.history = boxOf(q('[data-quick-history]'));
  fold.intro = boxOf(q('#intro-details'));
  fold.nextActions = boxOf(q('#next-actions-section'));
  fold.secondary = boxOf(q('#secondary-actions'));
  fold.reversalBanner = boxOf(q('#reversal-banner'));
  fold.primaryCta = boxOf(q('#primary-cta'));
  fold.primaryCtaLines = linesOf(q('#primary-cta'));
  fold.primaryCtaText = q('#primary-cta') ? q('#primary-cta').textContent.trim() : null;
  fold.quickIcsLines = linesOf(q('[data-quick-ics]'));
  fold.quickHistoryLines = linesOf(q('[data-quick-history]'));
  fold.quickSingleLineOk = fold.quickIcsLines === 1 && fold.quickHistoryLines === 1;
  fold.mgWordBreak = (() => { const e = q('.mg-line'); return e ? getComputedStyle(e).wordBreak : null; })();
  fold.mgHeadlineWordBreak = (() => { const e = q('.mg-headline'); return e ? getComputedStyle(e).wordBreak : null; })();
  const nowrapBroken = [];
  document.querySelectorAll('.nowrap').forEach(el => {
    if (!visible(el)) return;
    if (linesOf(el) > 1) nowrapBroken.push((el.textContent || '').trim().slice(0, 30));
  });
  fold.nowrapTokenCount = document.querySelectorAll('.nowrap').length;
  fold.nowrapBrokenTokens = nowrapBroken.slice(0, 12);
  fold.nowrapOk = nowrapBroken.length === 0;
  fold.inlineLinksAligned = (() => {
    const links = Array.from(document.querySelectorAll('.reg-inline-links .src-link, .reg-inline-links .genrank-inline, .reg-inline-links .reg-principles-link')).filter(visible);
    if (links.length < 2) return null;
    const hs = links.map(a => Math.round(a.getBoundingClientRect().height));
    return hs.every(h => h >= 44) && Math.max(...hs) - Math.min(...hs) <= 1;
  })();

  // 여백 8px 배수 — 첫 화면 레이아웃 요소의 margin/padding/gap
  const spacingSel = ['.cs-top-inner', '.cs-main', '.cs-hero-registry', '.cs-hero-title', '.cs-hero-subtitle',
    '.brk-panel', '.brk-head', '.brk-kicker', '.brk-title', '.brk-mute', '.brk-top', '.brk-main', '.brk-big', '.brk-hint',
    '.brk-result', '.brk-subline', '.brk-tabs', '.brk-tab', '.brk-grid', '.brk-row', '.brk-row-head', '.brk-slots', '.brk-slot',
    '.brk-legend', '.brk-facts', '.brk-source', '.v10-legacy', '.v10-legacy > summary',
    '.cs-chooser', '.cs-registry-form', '.cs-select-row', '.cs-select-field', '#region-select', '#job-select', '.cs-layout', '.cs-receipt-col',
    '.receipt', '.receipt-head', '.receipt-brandline', '.receipt-rule', '.registry-hero', '.reg-badge-row', '.reg-stamp', '.reg-entity-link',
    '.reversal-banner', '.rev-headline', '.gap-bars', '.reg-primary-cta', '.bs-line', '.wd-line', '.reg-secondary-actions', '.reg-cand-item'];
  const spacingViolations = [];
  let spacingChecked = 0;
  spacingSel.forEach(sel => {
    document.querySelectorAll(sel).forEach(el => {
      if (el.closest('[hidden]') || el.closest('details:not([open])')) return;
      const cs = getComputedStyle(el);
      const vals = ['marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'rowGap', 'columnGap'];
      const ml = parseFloat(cs.marginLeft), mr = parseFloat(cs.marginRight);
      const centered = Math.abs(ml - mr) < 0.5 && el.parentElement && el.parentElement.clientWidth - el.getBoundingClientRect().width > 4;
      vals.forEach(prop => {
        const raw = cs[prop];
        if (raw === 'auto' || raw === 'normal' || raw === '') return;
        const px = parseFloat(raw);
        if (isNaN(px) || px === 0) return;
        if ((prop === 'marginLeft' || prop === 'marginRight') && centered) return;
        spacingChecked += 1;
        if (Math.abs(px / 8 - Math.round(px / 8)) > 1e-6) {
          spacingViolations.push({selector: sel, prop, value: raw});
        }
      });
    });
  });

  return {
    vw, sw,
    overflowPx: Math.max(0, sw - vw),
    overflowEls: overflowEls.slice(0, 8),
    bodyFontSizePx: Math.round(parseFloat(bodyCs.fontSize) * 10) / 10,
    bodyLineHeightPx: Math.round(parseFloat(bodyCs.lineHeight) * 10) / 10,
    minTouchHeightPx: count ? minH : 44,
    touchTargetCount: count,
    touchTargetsBelow44: below.length,
    touchBelow: below.slice(0, 12),
    contrastPairs: pairs,
    minContrastRatio: pairs.length ? Math.min(...pairs.map(p => p.ratio)) : 21,
    minFontSizePx: fontSizes.length ? Math.round(fontSizes[0] * 10) / 10 : 13,
    fold,
    spacingMultipleOf8: spacingViolations.length === 0,
    spacingChecked,
    spacingViolations: spacingViolations.slice(0, 20),
  };
}
"""

BREAKER_KEYS = ["title", "mainSwitch", "bigResult", "tabs", "grid"]


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    global BASE
    proc = start_server(mode="fixture", port=PORT)
    report: dict = {"base": "fixture-local", "shots": []}
    audit: dict = {
        "schema": "callslip.mobile_audit/v2",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "appVersion": "v11.0",
        "liveReference": LIVE_REFERENCE,
        "viewports": {},
        "receiptOpen": {},
        "breaker": {},
    }
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
            page = ctx.new_page()

            def goto(url: str, width: int, height: int) -> tuple[list[str], list[str], list[str]]:
                page.set_viewport_size({"width": width, "height": height})
                errors: list[str] = []
                bad: list[str] = []
                pageerrs: list[str] = []

                def _console(m):
                    if m.type == "error":
                        errors.append(m.text)

                def _resp(r):
                    if r.status >= 400:
                        bad.append(f"{r.status} {r.url}")

                def _pageerr(e):
                    pageerrs.append(str(e))

                page.on("console", _console)
                page.on("response", _resp)
                page.on("pageerror", _pageerr)
                page.goto(BASE + url, wait_until="networkidle")
                page.remove_listener("console", _console)
                page.remove_listener("response", _resp)
                page.remove_listener("pageerror", _pageerr)
                return errors, bad, pageerrs

            for width, height, label in [(375, 812, "375x812"), (390, 844, "390x844"), (1280, 800, "1280x800")]:
                pages_data = []
                for name, url in PAGES:
                    errors, bad, pageerrs = goto(url, width, height)
                    m = page.evaluate(MEASURE_JS)
                    m["name"] = name
                    m["url"] = url
                    m["consoleErrors"] = errors
                    m["pageErrors"] = pageerrs
                    m["badResponses"] = bad
                    pages_data.append(m)
                    report.setdefault("checks", {})[f"{label}:{name}"] = m
                home = next(x for x in pages_data if x["name"] == "home")
                audit["viewports"][label] = {
                    "viewport": {"width": width, "height": height},
                    "overflowPx": max(x["overflowPx"] for x in pages_data),
                    "minTouchHeightPx": min(x["minTouchHeightPx"] for x in pages_data),
                    "touchTargetsBelow44": sum(x["touchTargetsBelow44"] for x in pages_data),
                    "bodyFontSizePx": home["bodyFontSizePx"],
                    "bodyFontPx": home["bodyFontSizePx"],
                    "bodyLineHeightPx": home["bodyLineHeightPx"],
                    "minFontPx": min(x["minFontSizePx"] for x in pages_data),
                    "minContrastRatio": min(x["minContrastRatio"] for x in pages_data),
                    "spacingMultipleOf8": all(x["spacingMultipleOf8"] for x in pages_data),
                    "spacingCheckedValues": home["spacingChecked"],
                    "spacingViolations": home["spacingViolations"],
                    "firstScreen": home["fold"],
                    "firstScreenPass": home["fold"]["pass"],
                    "contrastPairs": home["contrastPairs"],
                    "pages": [
                        {
                            "name": x["name"], "url": x["url"], "overflowPx": x["overflowPx"],
                            "minTouchHeightPx": x["minTouchHeightPx"], "touchTargetsBelow44": x["touchTargetsBelow44"],
                            "touchBelow": x["touchBelow"], "minContrastRatio": x["minContrastRatio"],
                            "minFontSizePx": x["minFontSizePx"], "spacingMultipleOf8": x["spacingMultipleOf8"],
                            "consoleErrors": x["consoleErrors"], "pageErrors": x["pageErrors"], "badResponses": x["badResponses"],
                        }
                        for x in pages_data
                    ],
                }
                # 레거시 영수증은 접힘을 연 상태에서 따로 측정
                goto("/", width, height)
                page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
                page.wait_for_timeout(300)
                opened = page.evaluate(MEASURE_JS)
                f = opened["fold"]
                audit["receiptOpen"][label] = {
                    "layoutCols": f["layoutCols"],
                    "quickIcsLines": f["quickIcsLines"], "quickHistoryLines": f["quickHistoryLines"],
                    "quickSingleLineOk": f["quickSingleLineOk"],
                    "nowrapTokenCount": f["nowrapTokenCount"], "nowrapBrokenTokens": f["nowrapBrokenTokens"], "nowrapOk": f["nowrapOk"],
                    "mgWordBreak": f["mgWordBreak"], "mgHeadlineWordBreak": f["mgHeadlineWordBreak"],
                    "inlineLinksAligned": f["inlineLinksAligned"],
                    "share": f["share"], "ics": f["ics"], "history": f["history"], "intro": f["intro"],
                    "reversalBanner": f["reversalBanner"], "primaryCta": f["primaryCta"],
                    "primaryCtaLines": f["primaryCtaLines"], "primaryCtaText": f["primaryCtaText"],
                    "overflowPx": opened["overflowPx"], "touchTargetsBelow44": opened["touchTargetsBelow44"],
                    "minFontPx": opened["minFontSizePx"], "minContrastRatio": opened["minContrastRatio"],
                }
                v = audit["viewports"][label]
                print(label, "overflow", v["overflowPx"], "minTouch", v["minTouchHeightPx"], "below44", v["touchTargetsBelow44"],
                      "minFont", v["minFontPx"], "contrast", v["minContrastRatio"], "spacing8", v["spacingMultipleOf8"],
                      "fold", v["firstScreenPass"], "coreBottom", v["firstScreen"]["coreMaxBottom"])
                if v["spacingViolations"]:
                    print("  spacing:", json.dumps(v["spacingViolations"][:12], ensure_ascii=False))
                if v["touchTargetsBelow44"]:
                    for pg in v["pages"]:
                        if pg["touchBelow"]:
                            print("  touchBelow", pg["name"], json.dumps(pg["touchBelow"][:6], ensure_ascii=False))
                if not v["firstScreenPass"]:
                    print("  fold:", json.dumps({k: v["firstScreen"].get(k) for k in ("titleLines", "allInFold", "coreMaxBottom", "legacyFoldClosed", "slotCount", "tabCount")}, ensure_ascii=False))
                    print("  boxes:", json.dumps({k: v["firstScreen"].get(k) for k in BREAKER_KEYS}, ensure_ascii=False))
                bad_pages = [(pg["name"], pg["consoleErrors"], pg["pageErrors"], pg["badResponses"]) for pg in v["pages"] if pg["consoleErrors"] or pg["pageErrors"] or pg["badResponses"]]
                if bad_pages:
                    print("  badPages:", bad_pages)

            def shot(url: str, path: Path, width: int, height: int, full: bool = False, scroll_sel: str | None = None, block_css: bool = False) -> None:
                if block_css:
                    page.route("**/static/callslip.css", lambda route: route.abort())
                goto(url, width, height)
                if scroll_sel:
                    page.evaluate("(sel) => { const el = document.querySelector(sel); if (el) el.scrollIntoView({block: 'start'}); }", scroll_sel)
                    page.wait_for_timeout(250)
                page.screenshot(path=str(path), full_page=full)
                if block_css:
                    page.unroute("**/static/callslip.css")
                report["shots"].append({"file": str(path.relative_to(PKG)), "url": url, "viewport": f"{width}x{height}", "full": full, "blockedCss": block_css})

            # ---- fixture 인터랙션(오프라인 검증) ----
            goto("/", 390, 844)
            init_state = page.evaluate("() => window.CallSlip.breakerState()")
            page.click("[data-breaker-main]")
            page.wait_for_function("() => document.querySelector('[data-breaker-root]').getAttribute('data-state') === 'tripped'", timeout=15000)
            page.wait_for_timeout(300)
            trip_state = page.evaluate("() => window.CallSlip.breakerState()")
            page.click("[data-breaker-item][data-state='tripped']")
            page.wait_for_timeout(250)
            card_state = page.evaluate("() => window.CallSlip.breakerState()")
            card_text = page.inner_text("#breaker-card")
            page.click("[data-breaker-card-close]")
            mute_before = page.evaluate("() => window.CallSlip.breakerState()")
            page.click("[data-breaker-mute]")
            page.wait_for_timeout(100)
            mute_after = page.evaluate("() => window.CallSlip.breakerState()")
            mute_label = page.inner_text("[data-breaker-mute]")
            page.click("[data-breaker-mute]")
            page.click("[data-breaker-city='daegu']")
            page.wait_for_timeout(200)
            city_state = page.evaluate("() => window.CallSlip.breakerState()")
            city_label = page.get_attribute("[data-breaker-result]", "data-breaker-label")
            page.click("[data-breaker-main]")
            page.wait_for_timeout(200)
            reset_state = page.evaluate("() => window.CallSlip.breakerState()")
            report["fixtureInteraction"] = {
                "initial": init_state, "tripped": trip_state, "card": card_state, "cardText": card_text,
                "muteBefore": mute_before, "muteAfter": mute_after, "muteLabel": mute_label,
                "city": city_state, "cityLabel": city_label, "reset": reset_state,
            }
            audit["breaker"]["fixture"] = {
                "initialOff": init_state["off"], "trippedCount": trip_state["tripped"], "confirmedCount": trip_state["confirmed"],
                "resultLabelComputed": bool(trip_state["resultLabel"]), "resultHiddenAfterTrip": trip_state["resultHidden"],
                "cardOpen": card_state["cardOpen"], "cardName": card_state["cardName"],
                "mutePressed": mute_after["muted"], "muteLabel": mute_label,
                "cityVisibleSlots": city_state["visibleSlots"], "cityLabel": city_label,
                "resetOff": reset_state["off"], "resetResultHidden": reset_state["resultHidden"],
                "audioCreated": trip_state["audioCreated"], "audioSupported": trip_state["audioSupported"],
            }

            # ---- v11.0 인터랙션(오프라인): 개별 페이지 직링크 · 비교함 · 체크리스트 · 스냅샷 · .ics/RSS/CSV ----
            goto("/", 390, 844)
            v11_links = page.evaluate(r"""() => ({
              indexRows: document.querySelectorAll('[data-brk-index]').length,
              localLinks: document.querySelectorAll('a[data-entity-local]').length,
              genrankLinks: document.querySelectorAll('a[data-entity-genrank]').length,
              cardLocalSSR: !!document.querySelector('[data-card-local-link]'),
              cardToplinks: !!document.querySelector('[data-card-toplinks]'),
              pageLinks: document.querySelectorAll('.brk-page-link').length,
              addButtons: document.querySelectorAll('.brk-idx-add').length,
              checklistBoxes: document.querySelectorAll('[data-callcheck]').length,
              icsHref: (document.querySelector('[data-recheck-ics]')||{}).getAttribute ? document.querySelector('[data-recheck-ics]').getAttribute('href') : null,
              rssHref: (document.querySelector('[data-changes-rss]')||{}).getAttribute ? document.querySelector('[data-changes-rss]').getAttribute('href') : null,
              csvHref: (document.querySelector('[data-export-csv]')||{}).getAttribute ? document.querySelector('[data-export-csv]').getAttribute('href') : null,
            })""")
            page.evaluate("() => { try { localStorage.removeItem('callslip.compare.v1'); localStorage.removeItem('callslip.callcheck.v1'); localStorage.removeItem('callslip.snapshot.v1'); } catch(e) {} }")
            goto("/", 390, 844)
            page.click("[data-compare-add='0']")
            page.click("[data-compare-add='6']")
            page.wait_for_timeout(120)
            compare_state = page.evaluate("() => window.CallSlip.breakerState()")
            page.click("[data-compare-open]")
            page.wait_for_timeout(150)
            compare_panel = page.evaluate(r"""() => ({ cards: document.querySelectorAll('[data-compare-card]').length, text: (document.querySelector('[data-compare-panel]')||{}).innerText||'' })""")
            page.click("[data-compare-copy]")
            page.wait_for_timeout(200)
            compare_status = page.inner_text("[data-compare-status]")
            page.click("[data-compare-clear]")
            page.wait_for_timeout(100)
            compare_cleared = page.evaluate("() => window.CallSlip.breakerState()")
            page.check("[data-callcheck='regno']")
            page.check("[data-callcheck='price']")
            page.wait_for_timeout(100)
            callcheck_state = page.evaluate("() => window.CallSlip.breakerState()")
            callcheck_label = page.inner_text("[data-callcheck-state]")
            page.click("[data-snapshot-save]")
            page.wait_for_timeout(150)
            snap_state = page.evaluate(r"""() => ({ saved: window.CallSlip.breakerState().snapshotSaved, text: (document.querySelector('[data-snapshot-state]')||{}).textContent||'' })""")
            page.click("[data-callcheck-reset]")
            page.wait_for_timeout(80)
            page.click("[data-breaker-main]")
            page.wait_for_function("() => document.querySelector('[data-breaker-root]').getAttribute('data-state') === 'tripped'", timeout=15000)
            page.click("[data-breaker-item][data-state='tripped']")
            page.wait_for_timeout(200)
            card_links = page.evaluate(r"""() => { const c=document.querySelector('#breaker-card'); const l=c.querySelector('[data-card-local-link]'); const e=c.querySelector('[data-card-e-link]'); const a=c.querySelector('[data-card-compare-add]'); return { localHref: l?l.getAttribute('href'):null, localHidden: l?l.hidden:null, eHref: e?e.getAttribute('href'):null, eHidden: e?e.hidden:null, cardAddVisible: a?!a.disabled:null }; }""")
            # 이동 없이 끝나는지: 내부 /b/ 링크 href 패턴 + 외부 링크 새 탭 + noopener
            link_attrs = page.evaluate(r"""() => Array.from(document.querySelectorAll('a[data-entity-local]')).map(a => ({ href: a.getAttribute('href'), target: a.getAttribute('target') })).slice(0,3)""")
            ext_ok = page.evaluate(r"""() => Array.from(document.querySelectorAll('a[data-entity-genrank]')).every(a => a.getAttribute('target') === '_blank' && (a.getAttribute('rel')||'').includes('noopener'))""")
            page.evaluate("() => { try { localStorage.removeItem('callslip.compare.v1'); localStorage.removeItem('callslip.callcheck.v1'); localStorage.removeItem('callslip.snapshot.v1'); } catch(e) {} }")
            report["v11Interaction"] = {
                "links": v11_links, "compareState": compare_state, "comparePanel": compare_panel, "compareStatus": compare_status,
                "compareCleared": compare_cleared, "callcheckState": callcheck_state, "callcheckLabel": callcheck_label,
                "snapshot": snap_state, "cardLinks": card_links, "linkAttrs": link_attrs, "extOk": ext_ok,
            }
            audit["breaker"]["fixture"].update({
                "entityLocalLinks": v11_links["localLinks"], "entityGenrankLinks": v11_links["genrankLinks"],
                "indexRows": v11_links["indexRows"], "pageLinks": v11_links["pageLinks"],
                "cardLocalHref": card_links["localHref"], "cardEHref": card_links["eHref"],
                "compareAddCount": compare_state["compareCount"], "compareOpen": compare_state["compareOpen"],
                "comparePanelCards": compare_panel["cards"], "compareCleared": compare_cleared["compareCount"],
                "callcheckCount": callcheck_state["callcheckCount"], "callcheckLabel": callcheck_label,
                "snapshotSaved": snap_state["saved"], "snapshotText": snap_state["text"],
            })
            print("v11 fixture:", json.dumps({"links": v11_links, "compare": compare_state["compareCount"], "compareCards": compare_panel["cards"], "callcheck": callcheck_state["callcheckCount"], "snapshot": snap_state["saved"], "cardLinks": card_links}, ensure_ascii=False)[:900])

            # ---- fixture 스크린샷(보조) ----
            shot("/", OUT / "v10_fixture_home_390.png", 390, 844)

            # ---- critical CSS 차단 ----
            page.route("**/static/callslip.css", lambda route: route.abort())
            goto("/", 390, 844)
            nocss = page.evaluate(r"""
                () => {
                  const el = s => document.querySelector(s);
                  const cs = s => { const e = el(s); return e ? getComputedStyle(e) : null; };
                  const body = cs('body');
                  const stamp = cs('#confirm-badge .reg-stamp');
                  const banner = cs('#reversal-banner');
                  const cta = cs('#primary-cta');
                  const h1 = cs('#cs-hero-title');
                  const panel = cs('#breaker-panel');
                  const main = cs('.brk-main');
                  const tabOn = cs('.brk-tab[aria-selected="true"]');
                  return {
                    bodyBg: body ? body.backgroundColor : null,
                    bodyFont: body ? body.fontSize : null,
                    stampBorder: stamp ? stamp.borderTopColor + ' ' + stamp.borderTopWidth : null,
                    bannerBorder: banner ? banner.borderTopWidth : null,
                    bannerShadow: banner ? banner.boxShadow : null,
                    ctaBg: cta ? cta.backgroundColor : null,
                    ctaH: el('#primary-cta') ? Math.round(el('#primary-cta').getBoundingClientRect().height) : null,
                    h1Size: h1 ? Math.round(parseFloat(h1.fontSize)) : null,
                    panelBorder: panel ? panel.borderTopWidth + ' ' + panel.borderTopColor : null,
                    panelBg: panel ? panel.backgroundColor : null,
                    mainBg: main ? main.backgroundColor : null,
                    mainH: el('.brk-main') ? Math.round(el('.brk-main').getBoundingClientRect().height) : null,
                    tabOnBg: tabOn ? tabOn.backgroundColor : null,
                    slotCols: (() => { const e = el('.brk-slots'); return e ? getComputedStyle(e).gridTemplateColumns.split(' ').filter(x => x && x !== '0px').length : null; })(),
                    slotCount: document.querySelectorAll('[data-breaker-item]').length,
                    externalSheetLoaded: Array.from(document.styleSheets).some(sh => (sh.href || '').includes('callslip.css') && (() => { try { return sh.cssRules.length > 0; } catch(e) { return false; } })()),
                    criticalPresent: !!document.getElementById('cs-critical'),
                  };
                }
            """)
            page.screenshot(path=str(OUT / "v10_nocss_390.png"))
            page.unroute("**/static/callslip.css")
            report["criticalCssBlocked"] = nocss
            print("nocss:", json.dumps(nocss, ensure_ascii=False))

            # ---- 인쇄 PDF (영수증 1쪽) ----
            page.set_viewport_size({"width": 794, "height": 1123})
            page.emulate_media(media="print")
            page.goto(BASE + "/slip/daegu/electrical?biz=daesung-electric", wait_until="networkidle")
            pdf_path = PKG / "docs" / "callslip-print-preview.pdf"
            page.pdf(path=str(pdf_path), format="A4", print_background=True, margin={"top": "6mm", "bottom": "6mm", "left": "6mm", "right": "6mm"})
            page.emulate_media(media="screen")
            pdf_bytes = pdf_path.read_bytes()
            pdf_pages = pdf_bytes.count(b"/Type /Page") - pdf_bytes.count(b"/Type /Pages")
            report["printPdf"] = {"path": str(pdf_path.relative_to(PKG)), "bytes": len(pdf_bytes), "pages": pdf_pages}
            print("printPdf pages:", pdf_pages, "bytes:", len(pdf_bytes))

            # ---- 레거시 인터랙션(접힘 연 상태) ----
            goto("/", 390, 844)
            page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
            page.wait_for_timeout(200)
            page.select_option("#region-select", "daegu")
            page.wait_for_timeout(700)
            report["interaction"] = {"afterSelectUrl": page.url, "title": page.title()[:160]}
            page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
            page.wait_for_timeout(200)
            page.check("[data-q-check='1']")
            page.wait_for_timeout(120)
            page.fill("[data-q-memo='1']", "출장비 별도 확인 요청")
            page.select_option("[data-field='called']", "connected")
            page.fill("[data-field='quote']", "180000")
            page.click("[data-save-log]")
            page.wait_for_timeout(300)
            report["interaction"]["historyLen"] = page.evaluate("() => JSON.parse(localStorage.getItem('callslip.history.v1') || '[]').length")
            report["interaction"]["saveStatus"] = page.inner_text("[data-save-status]")
            goto("/", 390, 844)
            page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
            page.click("#primary-cta")
            page.wait_for_timeout(300)
            report["interaction"]["primaryCtaHash"] = page.evaluate("() => location.hash")
            goto("/?simulate=slow", 390, 844)
            t0 = page.inner_text("[data-sim-slow-text]")
            page.wait_for_timeout(1500)
            t1 = page.inner_text("[data-sim-slow-text]")
            report["interaction"]["simSlow"] = {"initial": t0, "after1200ms": t1}

            # 접힘 연 홈 스크린샷
            goto("/", 390, 844)
            page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
            page.wait_for_timeout(250)
            page.evaluate("() => { const el = document.querySelector('.cs-chooser'); if (el) el.scrollIntoView({block: 'start'}); }")
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "v10_details_open_390.png"))
            report["shots"].append({"file": "docs/screenshots/v10_details_open_390.png", "url": "/", "viewport": "390x844", "detailsOpen": True})

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

    # ---- live 단계: 2026-53 실측(24곳 중 8곳 33.3%)으로 390×844 스크린샷 3장 + 실측 인터랙션 ----
    if os.environ.get("V11_SKIP_LIVE") != "1" and os.environ.get("GENRANK_API_KEY"):
        lport = PORT + 1
        lproc = start_server(mode="live", port=lport)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                page = ctx.new_page()
                errs: list[str] = []
                page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                page.goto(BASE + "/", wait_until="networkidle", timeout=60000)
                # 1) 스위치 내림(초기)
                page.screenshot(path=str(OUT / "v10_switch_off.png"))
                page.screenshot(path=str(OUT / "v11_live_switch_off_390.png"))
                live_initial = page.evaluate("() => window.CallSlip.breakerState()")
                live_measure = page.evaluate(MEASURE_JS)
                # 2) 메인 스위치 ON → 트립 후 8칸 빨강
                page.click("[data-breaker-main]")
                page.wait_for_function("() => document.querySelector('[data-breaker-root]').getAttribute('data-state') === 'tripped'", timeout=15000)
                page.wait_for_timeout(400)
                page.screenshot(path=str(OUT / "v10_trip_8red.png"))
                page.screenshot(path=str(OUT / "v11_live_trip_8red_390.png"))
                live_trip = page.evaluate("() => window.CallSlip.breakerState()")
                tripped_colors = page.evaluate(r"""() => {
                  const q = s => document.querySelector(s);
                  const tri = q('[data-breaker-item][data-state="tripped"]');
                  const conf = q('[data-breaker-item][data-state="confirmed"]');
                  const g = e => e ? getComputedStyle(e) : null;
                  return {
                    trippedBorder: g(tri) ? g(tri).borderTopColor : null,
                    trippedTagText: tri ? (tri.querySelector('[data-breaker-tag]') || {}).textContent : null,
                    confirmedTagText: conf ? (conf.querySelector('[data-breaker-tag]') || {}).textContent : null,
                    chipText: q('[data-breaker-ratio]') ? q('[data-breaker-ratio]').textContent : null,
                    subText: q('[data-breaker-sub]') ? q('[data-breaker-sub]').textContent : null,
                    resultText: q('[data-breaker-result]') ? q('[data-breaker-result]').innerText.replace(/\s+/g, ' ').trim() : null,
                    resultLabel: q('[data-breaker-result]') ? q('[data-breaker-result]').getAttribute('data-breaker-label') : null,
                    hintOrResultVisible: q('[data-breaker-result]') ? !q('[data-breaker-result]').hidden : null,
                  };
                }""")
                # 3) 떨어진 8칸 중 첫 칸 눌러 근거 카드 오픈
                page.click("[data-breaker-item][data-state='tripped']")
                page.wait_for_timeout(300)
                page.screenshot(path=str(OUT / "v10_card_open.png"))
                page.screenshot(path=str(OUT / "v11_live_card_open_390.png"))
                live_card = page.evaluate("() => window.CallSlip.breakerState()")
                card_info = page.evaluate(r"""() => {
                  const card = document.querySelector('#breaker-card');
                  if (!card) return null;
                  const q = s => card.querySelector(s);
                  const link = s => { const a = card.querySelector(s); return a ? a.getAttribute('href') : null; };
                  return {
                    stamp: q('[data-card-stamp]') ? q('[data-card-stamp]').textContent : null,
                    name: q('[data-card-name]') ? q('[data-card-name]').textContent : null,
                    meta: q('[data-card-meta]') ? q('[data-card-meta]').textContent : null,
                    reasonLabel: q('[data-card-reason-label]') ? q('[data-card-reason-label]').textContent : null,
                    reason: q('[data-card-reason]') ? q('[data-card-reason]').textContent : null,
                    basis: q('[data-card-basis]') ? q('[data-card-basis]').textContent : null,
                    genrankHref: link('[data-card-link="genrank"]'),
                    dataGoKrHref: link('[data-card-link="data-go-kr"]'),
                    question: q('[data-card-question]') ? q('[data-card-question]').textContent : null,
                    foot: q('.brk-card-foot') ? q('.brk-card-foot').textContent : null,
                    text: card.innerText,
                  };
                }""")
                # v11 — 개별 페이지 직링크 · 비교함 · 체크리스트 · 스냅샷 (live)
                live_links = page.evaluate(r"""() => ({
                  indexRows: document.querySelectorAll('[data-brk-index]').length,
                  localLinks: document.querySelectorAll('a[data-entity-local]').length,
                  genrankLinks: document.querySelectorAll('a[data-entity-genrank]').length,
                  cardLocal: (() => { const l=document.querySelector('#breaker-card [data-card-local-link]'); return l ? {href:l.getAttribute('href'), hidden:l.hidden} : null; })(),
                  cardE: (() => { const l=document.querySelector('#breaker-card [data-card-e-link]'); return l ? {href:l.getAttribute('href'), hidden:l.hidden} : null; })(),
                  firstLocal: (document.querySelector('a[data-entity-local]')||{}).getAttribute ? document.querySelector('a[data-entity-local]').getAttribute('href') : null,
                })""")
                page.evaluate("() => { try { localStorage.removeItem('callslip.compare.v1'); localStorage.removeItem('callslip.callcheck.v1'); localStorage.removeItem('callslip.snapshot.v1'); } catch(e) {} }")
                page.click("[data-compare-add='0']")
                page.click("[data-compare-add='7']")
                page.wait_for_timeout(120)
                live_compare = page.evaluate("() => window.CallSlip.breakerState()")
                page.click("[data-compare-open]")
                page.wait_for_timeout(150)
                page.evaluate("() => { const el=document.querySelector('#breaker-next'); if (el) el.scrollIntoView({block:'start'}); }")
                page.wait_for_timeout(250)
                page.screenshot(path=str(OUT / "v11_live_next_actions_390.png"))
                live_compare_panel = page.evaluate(r"""() => ({ cards: document.querySelectorAll('[data-compare-card]').length, text: (document.querySelector('[data-compare-panel]')||{}).innerText||'' })""")
                page.click("[data-callcheck-copy]"); page.wait_for_timeout(150)
                page.click("[data-snapshot-save]"); page.wait_for_timeout(150)
                live_v11 = page.evaluate("() => window.CallSlip.breakerState()")
                live_v11_text = page.evaluate(r"""() => ({ snapshot: (document.querySelector('[data-snapshot-state]')||{}).textContent||'', callcheck: (document.querySelector('[data-callcheck-state]')||{}).textContent||'' })""")
                page.click("[data-compare-clear]")
                page.evaluate("() => { try { localStorage.removeItem('callslip.compare.v1'); localStorage.removeItem('callslip.callcheck.v1'); localStorage.removeItem('callslip.snapshot.v1'); } catch(e) {} }")
                page.evaluate("() => window.scrollTo(0, 0)")
                # 4도시 전환(부산) + 음소거 + 리셋
                page.click("[data-breaker-card-close]")
                page.click("[data-breaker-city='busan']")
                page.wait_for_timeout(200)
                page.screenshot(path=str(OUT / "v10_city_busan.png"))
                busan_label = page.get_attribute("[data-breaker-result]", "data-breaker-label")
                busan_visible = page.evaluate("() => window.CallSlip.breakerState().visibleSlots")
                page.click("[data-breaker-city='all']")
                page.click("[data-breaker-mute]")
                page.wait_for_timeout(100)
                mute_state = page.evaluate("() => window.CallSlip.breakerState()")
                page.click("[data-breaker-mute]")
                # 375×812 · 1280×800 실측 캡처
                page.set_viewport_size({"width": 375, "height": 812})
                page.goto(BASE + "/", wait_until="networkidle", timeout=60000)
                page.screenshot(path=str(OUT / "v10_mobile_375.png"))
                page.screenshot(path=str(OUT / "v11_live_mobile_375.png"))
                page.set_viewport_size({"width": 1280, "height": 800})
                page.goto(BASE + "/", wait_until="networkidle", timeout=60000)
                page.screenshot(path=str(OUT / "v10_desktop_1280.png"))
                page.screenshot(path=str(OUT / "v11_live_desktop_1280.png"))
                live_desktop = page.evaluate(MEASURE_JS)
                page.set_viewport_size({"width": 390, "height": 844})
                page.goto(BASE + "/", wait_until="networkidle", timeout=60000)
                page.click("[data-breaker-main]")
                page.wait_for_function("() => document.querySelector('[data-breaker-root]').getAttribute('data-state') === 'tripped'", timeout=15000)
                page.click("[data-breaker-main]")  # 리셋
                page.wait_for_timeout(200)
                reset_state = page.evaluate("() => window.CallSlip.breakerState()")
                # 다시 켜서 화면을 8칸 빨강 상태로 남겨 두지 않는다(초기 상태로 복귀 완료)
                live = {
                    "edition": page.evaluate("() => { const el=document.getElementById('slip-data'); if(!el) return null; try{return JSON.parse(el.textContent).edition;}catch(e){return null;} }"),
                    "initial": live_initial, "trip": live_trip, "cardState": live_card, "card": card_info,
                    "trippedColors": tripped_colors,
                    "busanLabel": busan_label, "busanVisibleSlots": busan_visible,
                    "mute": mute_state, "reset": reset_state,
                    "consoleErrors": errs,
                    "firstScreen": {k: live_measure["fold"].get(k) for k in ("titleLines", "allInFold", "coreMaxBottom", "slotCount", "tabCount", "pass", "legacyFoldClosed")},
                    "overflowPx": live_measure["overflowPx"], "touchTargetsBelow44": live_measure["touchTargetsBelow44"],
                    "minFontPx": live_measure["minFontSizePx"], "minContrastRatio": live_measure["minContrastRatio"],
                    "spacingMultipleOf8": live_measure["spacingMultipleOf8"],
                    "desktopFirstScreen": {k: live_desktop["fold"].get(k) for k in ("titleLines", "allInFold", "coreMaxBottom", "slotCount", "tabCount", "pass")},
                    "desktopOverflowPx": live_desktop["overflowPx"],
                    "v11": {"links": live_links, "compareCount": live_compare["compareCount"], "compareOpen": live_compare["compareOpen"],
                            "comparePanelCards": live_compare_panel["cards"], "snapshotSaved": live_v11["snapshotSaved"],
                            "text": live_v11_text},
                }
                audit["breaker"]["live"] = live
                for name in ("v10_switch_off.png", "v10_trip_8red.png", "v10_card_open.png", "v10_city_busan.png", "v10_mobile_375.png", "v10_desktop_1280.png",
                             "v11_live_switch_off_390.png", "v11_live_trip_8red_390.png", "v11_live_card_open_390.png", "v11_live_mobile_375.png", "v11_live_desktop_1280.png", "v11_live_next_actions_390.png"):
                    report["shots"].append({"file": f"docs/screenshots/{name}", "viewport": "live", "live": True})
                # v11.0 — 모바일(390×844) · 데스크톱(1280×800) 나란히 비교 이미지
                try:
                    from PIL import Image, ImageDraw, ImageFont
                    mob = Image.open(OUT / "v11_live_switch_off_390.png").convert("RGB")
                    desk = Image.open(OUT / "v11_live_desktop_1280.png").convert("RGB")
                    scale = mob.height / desk.height
                    desk2 = desk.resize((int(round(desk.width * scale)), mob.height), Image.LANCZOS)
                    gap_x, head = 24, 56
                    W = gap_x + mob.width + gap_x + desk2.width + gap_x
                    H = head + mob.height + gap_x
                    canvas = Image.new("RGB", (W, H), (233, 229, 217))
                    d = ImageDraw.Draw(canvas)
                    try:
                        f = ImageFont.truetype(str(PKG / "sixeyes" / "web" / "static" / "fonts" / "NanumGothic-Bold.ttf"), 30)
                    except Exception:
                        f = ImageFont.load_default()
                    d.text((gap_x, 12), "모바일 390×844", font=f, fill=(17, 17, 17))
                    d.text((gap_x + mob.width + gap_x, 12), "데스크톱 1280×800 · v11.0 live 2026-53", font=f, fill=(17, 17, 17))
                    canvas.paste(mob, (gap_x, head))
                    canvas.paste(desk2, (gap_x + mob.width + gap_x, head))
                    d.rectangle([gap_x - 2, head - 2, gap_x + mob.width + 1, head + mob.height + 1], outline=(17, 17, 17), width=3)
                    d.rectangle([gap_x + mob.width + gap_x - 2, head - 2, gap_x + mob.width + gap_x + desk2.width + 1, head + mob.height + 1], outline=(17, 17, 17), width=3)
                    canvas.save(OUT / "v11_responsive_pair.png", optimize=True)
                    report["shots"].append({"file": "docs/screenshots/v11_responsive_pair.png", "viewport": "mobile+desktop", "live": True})
                    print("pair:", canvas.size)
                except Exception as exc:
                    print("pair image failed:", exc)
                print("LIVE:", json.dumps({k: live[k] for k in ("edition", "trip", "trippedColors", "busanLabel", "busanVisibleSlots", "reset", "consoleErrors")}, ensure_ascii=False)[:1200])
                browser.close()
        finally:
            lproc.terminate()
            try:
                lproc.wait(timeout=5)
            except Exception:
                pass
        BASE = f"http://127.0.0.1:{PORT}"

    AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
