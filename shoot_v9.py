#!/usr/bin/env python3
"""v9.0 Playwright 검수 — 첫 화면 5요소 · 접근성/대비/8px · critical CSS 차단 · simulate 상태 · docs/mobile_audit.json + 스크린샷.

실행:
  python3 shoot_v9.py                # 로컬 fixture 서버(오프라인)로 실측·캡처
  V9_LIVE_PENDING=1 python3 shoot_v9.py   # + live 서버(프리워밍 0)로 대조 준비 중 화면(v9_pending.png) 캡처

환경: Playwright chromium (LD_LIBRARY_PATH=/workspace/tmp/pwlibs/usr/lib/x86_64-linux-gnu 가 필요할 수 있음).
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
REPORT = PKG / "playwright_report_v9.json"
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
    "measuredAt": "2026-12-31T00:24:00+09:00",
    "sitemapUrls": 221
}


def wait_health(timeout: float = 60.0) -> None:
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
  const vw = window.innerWidth, vh = window.innerHeight;
  const sw = document.documentElement.scrollWidth;
  const bodyCs = getComputedStyle(document.body);

  // 터치타깃 ≥44
  const touchSel = 'a[href], button, select, input[type=text], input[type=number], input[type=search], summary, .cand, .reg-cand, .chip-link, .q-label';
  const below = [];
  let minH = 9999, count = 0;
  document.querySelectorAll(touchSel).forEach(el => {
    if (el.closest('.copy-src') || el.closest('template') || el.closest('[hidden]') || el.closest('.cs-skip')) return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    const cs = getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none') return;
    if (el.closest('details:not([open])') && el.tagName !== 'SUMMARY') return;
    if (el.closest('[hidden]')) return;
    count += 1;
    const h = Math.round(r.height);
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
  const textSels = ['.cs-hero-title', '.cs-hero-subtitle', '.cs-kicker', '.cs-select-label', '.cs-select-field select', '.receipt-tag', '.receipt-meta',
    '.reg-biz-name', '.reg-stamp', '.reg-entity-link', '.reg-primary-cta', '.reg-summary', '.reg-summary-sub', '.reg-inline-links a', '.reg-reason', '.reg-action',
    '.reg-cand-name', '.reg-cand-stamp', '.reg-cand-e', '.reg-kv dd', '.reg-kv dt', '.reg-search-field', '.reg-search-note', '.btn-ink', '.btn-ghost',
    '.cs-nav a', '.cs-mode-badge', '.q-text', '.q-why', '.q-basis', '.q-action', '.receipt-reuse', '.genrank-inline', '.src-link',
    '.cs-status-links', '.receipt-foot p', '.cand-name', '.cand-meter', '.pr-rule h2', '.pr-how', '.pr-why', '.pad-title', '.pad-empty',
    '.bs-line', '.bs-k', '.wd-line', '.wd-k', '.rev-headline', '.rev-k', '.rev-share', '.reg-head-ics', '.rev-mid', '.rev-em', '.gap-bars', '.sim-title', '.sim-lead', '.sim-note', '.sim-actions .btn-ink'];
  const pairs = [];
  const seen = new Set();
  textSels.forEach(sel => {
    const el = document.querySelector(sel);
    if (!el) return;
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden') return;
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

  // 첫 화면 5요소 + 보조 요소가 접힘 밖에 있는지
  function boxOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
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
  fold.regionSelect = boxOf(q('#region-select')); fold.jobSelect = boxOf(q('#job-select'));
  fold.selectsSideBySide = !!(q('#region-select') && q('#job-select')) &&
    Math.abs(q('#region-select').getBoundingClientRect().top - q('#job-select').getBoundingClientRect().top) < 2 &&
    q('#region-select').getBoundingClientRect().right <= q('#job-select').getBoundingClientRect().left + 1;
  fold.selectHeightsOk = !!(q('#region-select') && q('#job-select')) && q('#region-select').getBoundingClientRect().height >= 44 && q('#job-select').getBoundingClientRect().height >= 44;
  fold.badge = boxOf(q('#confirm-badge'));
  fold.stamp = boxOf(q('#confirm-badge .reg-stamp'));
  fold.bizName = boxOf(q('[data-registry-name]'));
  fold.entityLink = boxOf(q('[data-inline-genrank="registry-entity"]'));
  fold.entityLinkHref = q('[data-inline-genrank="registry-entity"]') ? q('[data-inline-genrank="registry-entity"]').getAttribute('href') : null;
  fold.reversalBanner = boxOf(q('#reversal-banner'));
  fold.reversalHeadline = boxOf(q('#reversal-headline'));
  fold.reversalTextPresent = !!q('#reversal-headline');
  fold.gapBars = boxOf(q('#gap-bars'));
  fold.gapBarsRole = q('#gap-bars') ? q('#gap-bars').getAttribute('role') : null;
  fold.gapBarsHasAria = !!(q('#gap-bars') && q('#gap-bars').getAttribute('aria-label'));
  fold.gapBarCount = document.querySelectorAll('#gap-bars .gap-bar').length;
  fold.primaryCta = boxOf(q('#primary-cta'));
  fold.primaryCtaText = q('#primary-cta') ? q('#primary-cta').textContent.trim() : null;
  fold.primaryCtaLines = linesOf(q('#primary-cta'));
  fold.summaryPresent = !!q('[data-region-summary]');
  fold.marketGapTextPresent = !!document.querySelector('[data-market-gap-headline], [data-market-gap-line]');
  fold.bySurface = boxOf(q('#by-surface-line'));
  fold.bySurfaceItems = document.querySelectorAll('#by-surface-line .bs-item').length;
  fold.weekDelta = boxOf(q('#week-delta-line'));
  fold.inlineLinks = boxOf(q('.reg-inline-links'));
  fold.candidates = boxOf(q('#registry-candidates'));
  fold.questions = boxOf(q('#receipt-questions'));
  fold.nextActions = boxOf(q('#next-actions-section'));
  fold.secondary = boxOf(q('#secondary-actions'));
  fold.share = boxOf(q('[data-share-card]'));
  fold.ics = boxOf(q('[data-quick-ics]'));
  fold.history = boxOf(q('[data-quick-history]'));
  fold.intro = boxOf(q('#intro-details'));
  const core = ['title', 'regionSelect', 'jobSelect', 'badge', 'reversalHeadline', 'gapBars', 'primaryCta'];
  fold.coreElements = core;
  fold.allInFold = core.every(k => fold[k] && fold[k].inFold);
  fold.coreMaxBottom = Math.max(...core.map(k => (fold[k] ? fold[k].bottom : 99999)));
  const secondaryKeys = ['share', 'ics', 'history', 'intro', 'nextActions'];
  fold.secondaryKeys = secondaryKeys;
  fold.secondaryBelowFold = secondaryKeys.every(k => !fold[k] || fold[k].top >= vh - 1);
  fold.secondaryMinTop = Math.min(...secondaryKeys.map(k => (fold[k] ? fold[k].top : 99999)));
  fold.titleTwoLinesOrLess = !!fold.titleLines && fold.titleLines <= 2;
  fold.primaryCtaSingleLine = fold.primaryCtaLines === 1;
  // 안내 링크는 첫 화면 핵심 요소 밖
  const layoutEl = q('.cs-layout');
  fold.layoutCols = layoutEl ? getComputedStyle(layoutEl).gridTemplateColumns.split(' ').filter(x => x && x !== '0px').length : 1;
  fold.mobileOneColumn = fold.layoutCols === 1;
  fold.desktopTwoColumn = fold.layoutCols === 2;
  // nowrap 토큰 끊김
  const nowrapBroken = [];
  document.querySelectorAll('.nowrap').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.width === 0 || r.height === 0) return;
    if (el.closest('[hidden]') || el.closest('details:not([open])')) return;
    if (linesOf(el) > 1) nowrapBroken.push((el.textContent || '').trim().slice(0, 30));
  });
  fold.nowrapTokenCount = document.querySelectorAll('.nowrap').length;
  fold.nowrapBrokenTokens = nowrapBroken.slice(0, 12);
  fold.nowrapOk = nowrapBroken.length === 0;
  const qIcs = q('[data-quick-ics]'), qHist = q('[data-quick-history]');
  fold.quickIcsLines = linesOf(qIcs); fold.quickHistoryLines = linesOf(qHist);
  fold.quickSingleLineOk = fold.quickIcsLines === 1 && fold.quickHistoryLines === 1;
  const mg = q('.mg-line'), mgH = q('.mg-headline');
  fold.mgWordBreak = mg ? getComputedStyle(mg).wordBreak : null;
  fold.mgHeadlineWordBreak = mgH ? getComputedStyle(mgH).wordBreak : null;
  fold.inlineLinksAligned = (() => {
    const links = Array.from(document.querySelectorAll('.reg-inline-links .src-link, .reg-inline-links .genrank-inline, .reg-inline-links .reg-principles-link'));
    if (links.length < 2) return false;
    const hs = links.map(a => Math.round(a.getBoundingClientRect().height));
    return hs.every(h => h >= 44) && Math.max(...hs) - Math.min(...hs) <= 1;
  })();
  fold.desktopPass = !!(fold.desktopTwoColumn && fold.titleTwoLinesOrLess && fold.selectsSideBySide &&
    fold.selectHeightsOk && fold.primaryCtaSingleLine && fold.nowrapOk && fold.quickSingleLineOk && fold.gapBarCount === 4);
  fold.pass = fold.mobileOneColumn
    ? !!(fold.allInFold && fold.secondaryBelowFold && fold.titleTwoLinesOrLess && fold.selectsSideBySide &&
         fold.selectHeightsOk && fold.primaryCtaSingleLine && fold.nowrapOk && fold.quickSingleLineOk && fold.gapBarCount === 4)
    : fold.desktopPass;

  // 여백 8px 배수 — 첫 화면 레이아웃 요소의 margin/padding/gap
  const spacingSel = ['.cs-top-inner', '.cs-main', '.cs-hero-registry', '.cs-hero-title', '.cs-hero-subtitle', '.cs-chooser', '.cs-registry-form',
    '.cs-select-row', '.cs-select-field', '#region-select', '#job-select', '.cs-layout', '.cs-receipt-col', '#callslip-receipt', '.receipt-tear-top',
    '.receipt-head', '.receipt-brandline', '.receipt-rule', '.registry-hero', '.reg-badge-row', '.reg-stamp', '.reg-entity-link',
    '.reversal-banner', '.rev-headline', '.gap-bars', '.reg-primary-cta', '.reg-summary', '.reg-summary-sub', '.bs-line', '.wd-line',
    '.reg-inline-links', '.reg-inline-links .src-link', '.reg-inline-links .genrank-inline', '.reg-secondary-actions', '.reg-cand-item'];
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


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    global BASE
    proc = start_server(mode="fixture", port=PORT)
    report: dict = {"base": "fixture-local", "shots": []}
    audit: dict = {
        "schema": "callslip.mobile_audit/v2",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "appVersion": "v9.0",
        "liveReference": LIVE_REFERENCE,
        "viewports": {},
    }
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            ctx = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
            page = ctx.new_page()

            def goto(url: str, width: int, height: int) -> tuple[list[str], list[str]]:
                page.set_viewport_size({"width": width, "height": height})
                errors: list[str] = []
                bad: list[str] = []

                def _console(m):
                    if m.type == "error":
                        errors.append(m.text)

                def _resp(r):
                    if r.status >= 400:
                        bad.append(f"{r.status} {r.url}")

                page.on("console", _console)
                page.on("response", _resp)
                page.goto(BASE + url, wait_until="networkidle")
                page.remove_listener("console", _console)
                page.remove_listener("response", _resp)
                return errors, bad

            for width, height, label in [(375, 812, "375x812"), (390, 844, "390x844"), (1280, 900, "1280x900")]:
                pages_data = []
                for name, url in PAGES:
                    errors, bad = goto(url, width, height)
                    m = page.evaluate(MEASURE_JS)
                    m["name"] = name
                    m["url"] = url
                    m["consoleErrors"] = errors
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
                            "consoleErrors": x["consoleErrors"], "badResponses": x["badResponses"],
                        }
                        for x in pages_data
                    ],
                }
                v = audit["viewports"][label]
                print(label, "overflow", v["overflowPx"], "minTouch", v["minTouchHeightPx"], "below44", v["touchTargetsBelow44"],
                      "minFont", v["minFontPx"], "contrast", v["minContrastRatio"], "spacing8", v["spacingMultipleOf8"],
                      "fold", v["firstScreenPass"])
                if v["spacingViolations"]:
                    print("  spacing:", json.dumps(v["spacingViolations"][:12], ensure_ascii=False))
                if v["touchTargetsBelow44"]:
                    for pg in v["pages"]:
                        if pg["touchBelow"]:
                            print("  touchBelow", pg["name"], json.dumps(pg["touchBelow"][:6], ensure_ascii=False))
                if not v["firstScreenPass"]:
                    fs = v["firstScreen"]
                    print("  fold fail keys:", {k: (fs.get(k) or {}).get("bottom") if isinstance(fs.get(k), dict) else fs.get(k)
                                                for k in ("allInFold", "secondaryBelowFold", "titleTwoLinesOrLess", "selectsSideBySide", "selectHeightsOk", "primaryCtaSingleLine", "nowrapOk", "quickSingleLineOk", "gapBarCount")})
                    print("  core boxes:", {k: fs.get(k) for k in fs.get("coreElements", [])})
                    print("  secondary:", {k: fs.get(k) for k in fs.get("secondaryKeys", [])})

            def shot(url: str, path: Path, width: int, height: int, full: bool = False, clip_sel: str | None = None, media: str | None = None, scroll_sel: str | None = None, block_css: bool = False) -> None:
                if block_css:
                    page.route("**/static/callslip.css", lambda route: route.abort())
                goto(url, width, height)
                if media:
                    page.emulate_media(media=media)
                    page.goto(BASE + url, wait_until="networkidle")
                if scroll_sel:
                    page.evaluate("(sel) => { const el = document.querySelector(sel); if (el) el.scrollIntoView({block: 'start'}); }", scroll_sel)
                    page.wait_for_timeout(250)
                if clip_sel:
                    page.locator(clip_sel).first.screenshot(path=str(path))
                else:
                    page.screenshot(path=str(path), full_page=full)
                if media:
                    page.emulate_media(media="screen")
                if block_css:
                    page.unroute("**/static/callslip.css")
                report["shots"].append({"file": str(path.relative_to(PKG)), "url": url, "viewport": f"{width}x{height}", "full": full, "media": media, "blockedCss": block_css})

            # v9 필수 스크린샷 — 390×844 모바일 3장(홈 · 영수증 질문 · 대조 준비 중은 live 캡처)
            shot("/", OUT / "v9_mobile_home.png", 390, 844)
            shot("/", OUT / "v9_receipt.png", 390, 844, scroll_sel="#receipt-questions")
            shot("/", OUT / "v9_candidates_390.png", 390, 844, scroll_sel="#registry-candidates")
            shot("/", OUT / "v9_secondary_390.png", 390, 844, scroll_sel="#next-actions-section")
            shot("/", OUT / "v9_mobile_375.png", 375, 812)
            shot("/", OUT / "v9_desktop_1280_home.png", 1280, 900)
            shot("/", OUT / "v9_mobile_home_full.png", 390, 844, full=True)
            shot("/?simulate=slow", OUT / "v9_sim_slow.png", 390, 844)
            shot("/?simulate=empty", OUT / "v9_sim_empty.png", 390, 844)
            shot("/?simulate=error", OUT / "v9_sim_error.png", 390, 844)
            shot("/resilience", OUT / "v9_resilience_demo_links.png", 390, 844, scroll_sel="#simulate")
            shot("/?region=daegu&job=electrical&biz=daesung-electric", OUT / "v9_confirmed_390.png", 390, 844)
            shot("/?region=gwangju&job=electrical&bizname=" + "%EB%82%A8%EA%B4%91%EA%B1%B4%EC%84%A4%20%EC%A3%BC%EC%8B%9D%ED%9A%8C%EC%82%AC", OUT / "v9_gwangju_phone_390.png", 390, 844)
            shot("/slip/daegu/electrical?biz=daesung-electric", OUT / "v9_slip_detail_390.png", 390, 844)
            shot("/", OUT / "v9_market_gap_390.png", 390, 844, scroll_sel="#market-gap-card")
            shot("/principles", OUT / "v9_principles.png", 1280, 900)
            shot("/?simulate=slow", OUT / "v9_sim_slow_desktop.png", 1280, 900)
            shot("/?region=daegu&job=electrical&biz=daesung-electric", OUT / "v9_print_preview.png", 794, 1123, media="print")

            # critical CSS 차단 — 외부 callslip.css 없이도 첫 화면 스타일 유지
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
                  return {
                    bodyBg: body ? body.backgroundColor : null,
                    bodyFont: body ? body.fontSize : null,
                    stampBorder: stamp ? stamp.borderTopColor + ' ' + stamp.borderTopWidth : null,
                    bannerBorder: banner ? banner.borderTopWidth : null,
                    bannerShadow: banner ? banner.boxShadow : null,
                    ctaBg: cta ? cta.backgroundColor : null,
                    ctaH: el('#primary-cta') ? Math.round(el('#primary-cta').getBoundingClientRect().height) : null,
                    h1Size: h1 ? Math.round(parseFloat(h1.fontSize)) : null,
                    externalSheetLoaded: Array.from(document.styleSheets).some(sh => (sh.href || '').includes('callslip.css') && (() => { try { return sh.cssRules.length > 0; } catch(e) { return false; } })()),
                    criticalPresent: !!document.getElementById('cs-critical'),
                  };
                }
            """)
            page.screenshot(path=str(OUT / "v9_nocss_390.png"))
            page.unroute("**/static/callslip.css")
            report["criticalCssBlocked"] = nocss
            print("nocss:", json.dumps(nocss, ensure_ascii=False))

            # 인쇄 PDF — 영수증 1쪽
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

            # 인터랙션: select 자동 submit + 질문 체크 + 통화 저장 + simulate slow 1.2초 문구
            goto("/", 390, 844)
            page.select_option("#region-select", "daegu")
            page.wait_for_timeout(600)
            report["interaction"] = {"afterSelectUrl": page.url, "title": page.title()[:160]}
            page.select_option("#job-select", "electrical")
            page.wait_for_timeout(500)
            page.check("[data-q-check='1']")
            page.wait_for_timeout(120)
            page.fill("[data-q-memo='1']", "출장비 별도 확인 요청")
            page.select_option("[data-field='called']", "connected")
            page.fill("[data-field='quote']", "180000")
            page.click("[data-save-log]")
            page.wait_for_timeout(300)
            report["interaction"]["historyLen"] = page.evaluate("() => JSON.parse(localStorage.getItem('callslip.history.v1') || '[]').length")
            report["interaction"]["saveStatus"] = page.inner_text("[data-save-status]")
            # 첫 화면 주 버튼 → 질문 섹션 이동
            goto("/", 390, 844)
            page.click("#primary-cta")
            page.wait_for_timeout(300)
            report["interaction"]["primaryCtaHash"] = page.evaluate("() => location.hash")
            report["interaction"]["questionsTopAfterCta"] = page.evaluate("() => Math.round(document.querySelector('#receipt-questions').getBoundingClientRect().top)")
            # simulate slow — 초기 문구 → 1.2초 뒤 최종 문구
            goto("/?simulate=slow", 390, 844)
            t0 = page.inner_text("[data-sim-slow-text]")
            page.wait_for_timeout(1500)
            t1 = page.inner_text("[data-sim-slow-text]")
            report["interaction"]["simSlow"] = {"initial": t0, "after1200ms": t1}

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

    # live 서버(프리워밍 0)로 대조 준비 중 화면(v9_pending.png) 캡처 — hvac 은 live 에서 API 0회 pending
    if os.environ.get("V9_LIVE_PENDING") == "1" and os.environ.get("GENRANK_API_KEY"):
        lproc = start_server(mode="live", port=PORT + 1)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                page = ctx.new_page()
                page.goto(BASE + "/?region=busan&job=hvac", wait_until="networkidle")
                page.screenshot(path=str(OUT / "v9_pending.png"))
                report["shots"].append({"file": str(OUT / "v9_pending.png"), "url": "/?region=busan&job=hvac", "viewport": "390x844", "live": True})
                report["livePending"] = {"status": page.evaluate("() => document.querySelector('[data-registry-stamp]') ? document.querySelector('[data-registry-stamp]').getAttribute('data-registry-stamp') : null")}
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
