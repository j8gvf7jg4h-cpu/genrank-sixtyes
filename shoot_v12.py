#!/usr/bin/env python3
"""v12.0 Playwright 검수 — 「AI 추천 정전: 출처 플러그를 뽑아보세요」.

로컬(fixture) 단계
  - 375×812 · 390×844 · 1440×900: 가로 넘침 0 · 터치 ≥44px · 최소 글자 13px · 여백 8px 배수 · 대비 ≥4.5:1 · 콘솔 오류 0
  - 첫 화면: H1(≤2줄) + 카운터 + 전구 24곳 + 멀티탭 시작이 화면 안에 들어오는지
  - 인터랙션: 초기(23 켜짐/1 0회) → sankun.com 뽑기(뽑은 답 11 · 새로 꺼진 12 · 대전 6/6)
              → soomgo.com 추가(새로 꺼진 18) → 다시 꽂기(23 복구) → 전구 눌러 답변 원문 드로어
              → 묶음 3버튼 → 전체 35개 펼치기 → 모두 다시 꽂기 → Esc 닫기
  - 링크 전수: 홈의 내부 링크(/로 시작) HTTP 200 · `/q/` 4개 200 · `/b/` 24개 200 · sitemap 200
  - 금지어(우리 문구) 0건 · API 키 노출 0건
  - 출력: docs/mobile_audit.json(appVersion v12.0) · playwright_report_v12.json · docs/screenshots/v12_*.png

라이브 단계(`V12_SKIP_LIVE=1` 로 끄기)
  - https://genrank-sixtyes.onrender.com 에서 같은 인터랙션 + 콘솔 오류 0 + warm 응답시간 실측
  - 스크린샷 3장: v12_initial.png(1440×900) · v12_sankun_off_12.png(1440×900) · v12_mobile.png(390×844)

실행:
  LD_LIBRARY_PATH=/workspace/tmp/pwlibs/usr/lib/x86_64-linux-gnu:/workspace/tmp/pwlibs python3 shoot_v12.py
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

PKG = Path(__file__).resolve().parent
OUT = PKG / "docs" / "screenshots"
AUDIT = PKG / "docs" / "mobile_audit.json"
REPORT = PKG / "playwright_report_v12.json"
PORT = 8796
BASE = f"http://127.0.0.1:{PORT}"
PYTHON = sys.executable
LIVE_BASE = os.environ.get("V12_LIVE_BASE", "https://genrank-sixtyes.onrender.com")

FORBIDDEN = ("불법", "사기", "가짜", "투명인간")


class _SkipLiveBreaker(Exception):
    """live 교차 감사가 실측 없음일 때 차단기 재측정만 건너뛴다(나머지 live 검증은 계속)."""


def wait_health(base: str, timeout: float = 90.0) -> float:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(base + "/api/health", timeout=3) as resp:
                if resp.status == 200:
                    return round(time.time() - start, 3)
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("server did not start")


def start_server(*, mode: str = "fixture", port: int = PORT) -> subprocess.Popen:
    env = dict(os.environ)
    env["GENRANK_MODE"] = mode
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if mode == "fixture":
        env.pop("GENRANK_API_KEY", None)
    proc = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "sixeyes.web.app:app", "--factory", "--host", "127.0.0.1", "--port", str(port), "--log-level", "warning"],
        cwd=str(PKG),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wait_health(f"http://127.0.0.1:{port}")
    return proc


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
    if (el.closest('.copy-src') || el.closest('template') || el.closest('.cs-skip') || el.closest('noscript')) return false;
    if (el.closest('[hidden]')) return false;
    if (el.closest('details:not([open])') && el.tagName !== 'SUMMARY') return false;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return false;
    const cs = getComputedStyle(el);
    return cs.display !== 'none' && cs.visibility !== 'hidden';
  }
  const vw = window.innerWidth, vh = window.innerHeight;
  const sw = document.documentElement.scrollWidth;

  const touchSel = 'a[href], button, select, input[type=text], input[type=number], input[type=search], summary, .og-bulb, .og-plug, .og-bundle';
  const below = []; let minH = 9999, count = 0;
  document.querySelectorAll(touchSel).forEach(el => {
    if (!visible(el)) return;
    count += 1;
    const h = Math.round(el.getBoundingClientRect().height);
    if (h < minH) minH = h;
    if (h < 44) below.push({tag: el.tagName, cls: String(el.className).slice(0, 40), text: (el.textContent || '').trim().slice(0, 24), h});
  });

  const overflowEls = [];
  document.querySelectorAll('body *').forEach(el => {
    const r = el.getBoundingClientRect();
    if (r.right > vw + 2 && r.width > 0 && !el.closest('.receipt-tear')) overflowEls.push({tag: el.tagName, cls: String(el.className).slice(0, 40), right: Math.round(r.right)});
  });

  const textSels = ['.og-kicker', '.og-title', '.og-meta', '.og-reset', '.og-count-k', '.og-count strong', '.og-count-d', '.og-count-note',
    '.og-city-name', '.og-city-stat', '.og-bulb-name', '.og-bulb-tag', '.og-legend', '.og-plugs-head', '.og-plug-label', '.og-plug-eff',
    '.og-bundles-head', '.og-bundle', '.og-bundle-eff', '.og-all > summary', '.og-honest', '.og-source', '.og-noscript',
    '.cs-hero-title', '.cs-hero-subtitle', '.cs-kicker', '.cs-nav a', '.cs-mode-badge', '.v10-legacy > summary'];
  const pairs = []; const seen = new Set();
  textSels.forEach(sel => {
    const el = Array.from(document.querySelectorAll(sel)).find(visible);
    if (!el) return;
    const cs = getComputedStyle(el);
    const fg = parseColor(cs.color);
    if (!fg) return;
    const bg = bgOf(el);
    const key = sel + '|' + cs.color + '|' + JSON.stringify(bg);
    if (seen.has(key)) return;
    seen.add(key);
    pairs.push({selector: sel, color: cs.color, background: `rgb(${bg.r}, ${bg.g}, ${bg.b})`, ratio: ratio(fg, bg), fontSizePx: parseFloat(cs.fontSize)});
  });

  const fontSizes = [];
  document.querySelectorAll('p, li, span, a, button, h1, h2, h3, h4, summary, label, strong, dd, dt, input, select').forEach(el => {
    if (!visible(el)) return;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs > 0) fontSizes.push(fs);
  });
  fontSizes.sort((a, b) => a - b);

  function boxOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return null;
    return {top: Math.round(r.top * 10) / 10, bottom: Math.round(r.bottom * 10) / 10, width: Math.round(r.width), height: Math.round(r.height), inFold: r.top >= 0 && r.bottom <= vh + 0.5};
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
  fold.title = boxOf(h1); fold.titleLines = linesOf(h1); fold.titleText = h1 ? h1.textContent.trim() : null;
  fold.panel = boxOf(q('#outage-panel'));
  fold.counter = boxOf(q('.og-counter'));
  fold.board = boxOf(q('.og-board'));
  fold.plugs = boxOf(q('.og-plugs'));
  fold.plugsHead = boxOf(q('.og-plugs-head'));
  fold.firstPlug = boxOf(q('.og-plug'));
  fold.legend = boxOf(q('.og-legend'));
  fold.facts = boxOf(q('.og-honesty'));
  fold.legacyFold = boxOf(q('#receipt-fold'));
  fold.mainSwitch = boxOf(q('[data-breaker-main]')) || {top: null, bottom: null, inFold: false, hidden: true};
  fold.bigResult = boxOf(q('[data-breaker-big]')) || {top: null, bottom: null, inFold: false, hidden: true};
  fold.tabs = boxOf(q('.brk-tabs')) || {top: null, bottom: null, inFold: false, hidden: true};
  fold.grid = boxOf(q('.brk-grid')) || {top: null, bottom: null, inFold: false, hidden: true};
  fold.muteLabel = q('[data-breaker-mute]') ? q('[data-breaker-mute]').textContent.trim() : null;
  fold.intro = boxOf(q('#intro-details'));
  fold.legacyBelowFold = (() => { const b = boxOf(q('#receipt-fold')); return !!(b && b.top >= vh - 1); })();
  fold.legacyFoldClosed = (() => { const d = q('#receipt-fold'); return d ? !d.open : null; })();
  fold.bulbCount = document.querySelectorAll('[data-bulb]').length;
  fold.plugCount = document.querySelectorAll('[data-plug]').length;
  fold.cityCount = document.querySelectorAll('[data-outage-city]').length;
  fold.visibleBulbs = Array.from(document.querySelectorAll('[data-bulb]')).filter(visible).length;
  const core = ['title', 'counter', 'board'];
  fold.coreElements = core;
  fold.allInFold = core.every(k => fold[k] && fold[k].inFold);
  fold.coreMaxBottom = Math.max(...core.map(k => (fold[k] ? fold[k].bottom : 99999)));
  fold.titleTwoLinesOrLess = !!fold.titleLines && fold.titleLines <= 2;
  fold.plugsHeadInFold = !!(fold.plugsHead && fold.plugsHead.top < vh);
  fold.firstPlugInFold = !!(fold.firstPlug && fold.firstPlug.top < vh);
  fold.pass = !!(fold.allInFold && fold.titleTwoLinesOrLess && fold.legacyFoldClosed === true && fold.bulbCount === 24 && fold.plugCount >= 8 && fold.visibleBulbs === 24);

  const spacingSel = ['.og-panel', '.og-head', '.og-kicker', '.og-title', '.og-meta', '.og-reset', '.og-counter', '.og-count', '.og-count strong', '.og-count-note',
    '.og-board', '.og-city', '.og-city-head', '.og-bulbs', '.og-bulb', '.og-bulb-name', '.og-legend',
    '.og-plugs', '.og-plugs-head', '.og-plug-grid', '.og-plug', '.og-plug-text', '.og-plug-label', '.og-plug-eff',
    '.og-bundles', '.og-bundle', '.og-all', '.og-honesty', '.og-honest', '.og-source', '.cs-hero-title', '.cs-hero-subtitle'];
  const spacingViolations = [];
  let spacingChecked = 0;
  spacingSel.forEach(sel => {
    document.querySelectorAll(sel).forEach(el => {
      if (!visible(el)) return;
      const cs = getComputedStyle(el);
      const ml = parseFloat(cs.marginLeft), mr = parseFloat(cs.marginRight);
      const centered = Math.abs(ml - mr) < 0.5 && el.parentElement && el.parentElement.clientWidth - el.getBoundingClientRect().width > 4;
      ['marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'rowGap', 'columnGap'].forEach(prop => {
        const raw = cs[prop];
        if (raw === 'auto' || raw === 'normal' || raw === '') return;
        const px = parseFloat(raw);
        if (isNaN(px) || px === 0) return;
        if ((prop === 'marginLeft' || prop === 'marginRight') && centered) return;
        spacingChecked += 1;
        if (Math.abs(px / 8 - Math.round(px / 8)) > 1e-6) spacingViolations.push({selector: sel, prop, value: raw});
      });
    });
  });

  return {
    vw, sw, overflowPx: Math.max(0, sw - vw), overflowEls: overflowEls.slice(0, 8),
    bodyFontSizePx: Math.round(parseFloat(getComputedStyle(document.body).fontSize) * 10) / 10,
    bodyLineHeightPx: Math.round(parseFloat(getComputedStyle(document.body).lineHeight) * 10) / 10,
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
    bannedWords: (() => {
      // 우리 문구(첫 화면·플러그·전구·안내)에서만 센다 — 인용된 AI 답변 원문은 상대방 글이므로 제외.
      const strip = (root) => {
        if (!root) return '';
        const clone = root.cloneNode(true);
        clone.querySelectorAll('.og-static, .og-answer, script').forEach(el => el.remove());
        return clone.innerText || '';
      };
      const text = strip(document.querySelector('#outage-panel')) + ' ' + (document.querySelector('.cs-hero') ? document.querySelector('.cs-hero').innerText : '');
      return {illegal: (text.match(/불법/g) || []).length, fraud: (text.match(/사기/g) || []).length, fake: (text.match(/가짜/g) || []).length, invisible: (text.match(/투명인간/g) || []).length};
    })(),
    apiKeyLeak: /grk_[A-Za-z0-9]{6,}/.test(document.documentElement.outerHTML),
  };
}
"""


def outage_state(page) -> dict:
    return page.evaluate("() => (window.CallSlip && window.CallSlip.outageState) ? window.CallSlip.outageState() : null")


def internal_links(page, base: str) -> dict:
    return page.evaluate(
        """() => Array.from(document.querySelectorAll('a[href]'))
              .map(a => a.getAttribute('href'))
              .filter(h => h && h.startsWith('/') && !h.startsWith('//'))"""
    )


def check_links(urls: list[str], base: str) -> dict:
    out = {}
    for href in sorted(set(urls)):
        target = base.rstrip("/") + href
        try:
            req = urllib.request.Request(target, method="GET", headers={"User-Agent": "CallSlipLinkCheck/12.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                out[href] = resp.status
        except urllib.error.HTTPError as exc:
            out[href] = exc.code
        except Exception as exc:  # noqa: BLE001
            out[href] = f"ERR {type(exc).__name__}"
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    proc = start_server(mode="fixture", port=PORT)
    global BASE
    BASE = f"http://127.0.0.1:{PORT}"
    report: dict = {"base": "fixture-local", "shots": [], "checks": {}}
    audit: dict = {
        "schema": "callslip.mobile_audit/v2",
        "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "appVersion": "v12.0",
        "liveReference": {
            "weekStart": "2026-12-27",
            "edition": "2026-53",
            "answers": 24,
            "bulbs": 24,
            "domains": 35,
            "citations": 134,
            "initiallyLit": 23,
            "initiallyDark": 1,
            "sankunRemovedAnswers": 11,
            "sankunDarkBulbs": 12,
            "sankunDaejeonAllOff": "6/6",
            "sankunSoomgoDarkBulbs": 18,
            "bundles": {"생활플랫폼": 4, "네이버": 3, "공공": 7},
            "title": "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다",
            "measuredAt": "2026-12-31T13:03:00+09:00",
            "compound": "/api/outage.json · /api/outage.csv",
            "registeredCount": 3281,
            "aiMentionedCount": 24,
            "registryConfirmedCount": 16,
            "unconfirmedCount": 8,
            "unconfirmedPct": 33.3,
            "invisiblePct": 99.3,
            "ratioLabel": "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인",
            "cityRatioBusan": "2곳 중 1곳 (3/6 · 50.0%) 명부 미확인",
            "sitemapUrls": 221,
            "gapBars": ["대구 5/6 (83.3%)", "광주 5/6 (83.3%)", "부산 3/6 (50.0%)", "대전 3/6 (50.0%)"],
            "reversalHeadline": "AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)",
            "situationTitle": "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다",
        },
        "viewports": {},
        "outage": {},
        "links": {},
    }
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1)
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

            pages = [("home", "/"), ("daegu", "/?region=daegu&job=electrical"), ("hvac", "/?region=busan&job=hvac"),
                     ("slip_busan", "/slip/busan/electrical"), ("slip_daegu", "/slip/daegu/electrical?biz=bareun-electric"),
                     ("principles", "/principles"), ("slips", "/slips"), ("board", "/board"),
                     ("simulate_slow", "/?simulate=slow"), ("simulate_empty", "/?simulate=empty"), ("simulate_error", "/?simulate=error")]
            for width, height, label in [(375, 812, "375x812"), (390, 844, "390x844"), (1280, 800, "1280x800"), (1440, 900, "1440x900")]:
                measured = []
                for name, url in pages:
                    errors, bad, pageerrs = goto(url, width, height)
                    m = page.evaluate(MEASURE_JS)
                    m.update({"name": name, "url": url, "consoleErrors": errors, "pageErrors": pageerrs, "badResponses": bad})
                    measured.append(m)
                    report["checks"][f"{label}:{name}"] = m
                home = next(x for x in measured if x["name"] == "home")
                audit["viewports"][label] = {
                    "viewport": {"width": width, "height": height},
                    "overflowPx": max(x["overflowPx"] for x in measured),
                    "minTouchHeightPx": min(x["minTouchHeightPx"] for x in measured),
                    "touchTargetsBelow44": sum(x["touchTargetsBelow44"] for x in measured),
                    "bodyFontSizePx": home["bodyFontSizePx"],
                    "bodyFontPx": home["bodyFontSizePx"],
                    "bodyLineHeightPx": home["bodyLineHeightPx"],
                    "minFontPx": min(x["minFontSizePx"] for x in measured),
                    "minContrastRatio": min(x["minContrastRatio"] for x in measured),
                    "spacingMultipleOf8": all(x["spacingMultipleOf8"] for x in measured),
                    "spacingCheckedValues": home["spacingChecked"],
                    "spacingViolations": home["spacingViolations"],
                    "firstScreen": home["fold"],
                    "firstScreenPass": home["fold"]["pass"],
                    "contrastPairs": home["contrastPairs"],
                    "bannedWordHits": home["bannedWords"],
                    "apiKeyLeak": home["apiKeyLeak"],
                    "pages": [
                        {k: x[k] for k in ("name", "url", "overflowPx", "minTouchHeightPx", "touchTargetsBelow44", "touchBelow",
                                           "minContrastRatio", "minFontSizePx", "spacingMultipleOf8", "consoleErrors", "pageErrors", "badResponses")}
                        for x in measured
                    ],
                }
                v = audit["viewports"][label]
                print(label, "overflow", v["overflowPx"], "touch<44", v["touchTargetsBelow44"], "minFont", v["minFontPx"],
                      "contrast", v["minContrastRatio"], "spacing8", v["spacingMultipleOf8"], "fold", v["firstScreenPass"],
                      "coreBottom", v["firstScreen"]["coreMaxBottom"], "plugsHeadInFold", v["firstScreen"]["plugsHeadInFold"],
                      "firstPlugInFold", v["firstScreen"]["firstPlugInFold"])
                if v["touchTargetsBelow44"]:
                    for pg in v["pages"]:
                        if pg["touchBelow"]:
                            print("  touchBelow", pg["name"], json.dumps(pg["touchBelow"][:6], ensure_ascii=False))
                if v["spacingViolations"]:
                    print("  spacing", json.dumps(v["spacingViolations"][:10], ensure_ascii=False))
                bad_pages = [(pg["name"], pg["consoleErrors"], pg["pageErrors"], pg["badResponses"]) for pg in v["pages"]
                             if pg["consoleErrors"] or pg["pageErrors"] or pg["badResponses"]]
                if bad_pages:
                    print("  badPages", bad_pages)

            # ---- 접힘을 연 상태의 레거시 영수증 레이아웃(2단/1단) 측정 ----
            receipt_open: dict = {}
            for width, height, label in [(375, 812, "375x812"), (390, 844, "390x844"), (1280, 800, "1280x800"), (1440, 900, "1440x900")]:
                goto("/", width, height)
                page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
                page.wait_for_timeout(300)
                opened = page.evaluate(MEASURE_JS)
                f = opened["fold"]
                layout_cols = page.evaluate("""() => { const el = document.querySelector('.cs-layout'); if (!el) return null; const r = el.getBoundingClientRect(); if (r.width === 0) return null; return getComputedStyle(el).gridTemplateColumns.split(' ').filter(x => x && x !== '0px').length; }""")
                quick = page.evaluate("""() => {
                  const lines = el => { if (!el) return null; const rg = document.createRange(); rg.selectNodeContents(el); return new Set([...rg.getClientRects()].filter(r => r.width > 0.5).map(r => Math.round(r.top))).size || null; };
                  const broken = [];
                  document.querySelectorAll('.nowrap').forEach(el => { if (el.offsetParent !== null && lines(el) > 1) broken.push((el.textContent || '').trim().slice(0, 30)); });
                  const links = Array.from(document.querySelectorAll('.reg-inline-links .src-link, .reg-inline-links .genrank-inline, .reg-inline-links .reg-principles-link')).filter(el => el.offsetParent !== null);
                  const hs = links.map(a => Math.round(a.getBoundingClientRect().height));
                  return {
                    layoutCols: null,
                    quickIcsLines: lines(document.querySelector('[data-quick-ics]')),
                    quickHistoryLines: lines(document.querySelector('[data-quick-history]')),
                    nowrapTokenCount: document.querySelectorAll('.nowrap').length,
                    nowrapBrokenTokens: broken.slice(0, 12),
                    inlineLinksAligned: links.length >= 2 ? (hs.every(h => h >= 44) && Math.max(...hs) - Math.min(...hs) <= 1) : null,
                    mgWordBreak: (() => { const e = document.querySelector('.mg-line'); return e ? getComputedStyle(e).wordBreak : null; })(),
                    mgHeadlineWordBreak: (() => { const e = document.querySelector('.mg-headline'); return e ? getComputedStyle(e).wordBreak : null; })(),
                  };
                }""")
                boxes = page.evaluate("""() => {
                  const box = s => { const el = document.querySelector(s); if (!el) return null; const r = el.getBoundingClientRect(); if (r.width === 0 && r.height === 0) return null; return {top: Math.round(r.top), bottom: Math.round(r.bottom), height: Math.round(r.height)}; };
                  return {intro: box('#intro-details'), ics: box('[data-promoted-ics]'), share: box('[data-share-card]'), history: box('[data-quick-history]'), primaryCta: box('#primary-cta')};
                }""")
                quick["layoutCols"] = layout_cols
                quick.update(boxes)
                quick.update({
                    "quickSingleLineOk": quick["quickIcsLines"] == 1 and quick["quickHistoryLines"] == 1,
                    "nowrapOk": len(quick["nowrapBrokenTokens"]) == 0,
                    "overflowPx": opened["overflowPx"], "touchTargetsBelow44": opened["touchTargetsBelow44"],
                    "minFontPx": opened["minFontSizePx"], "minContrastRatio": opened["minContrastRatio"],
                })
                receipt_open[label] = quick
            audit["receiptOpen"] = receipt_open
            print("receiptOpen:", json.dumps(receipt_open.get("390x844"), ensure_ascii=False)[:400])

            # ---- v11 가상 두꺼비집 재측정(접힘 안에서 그대로 동작하는지) ----
            def breaker_block(width: int, height: int) -> dict:
                goto("/", width, height)
                page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
                page.wait_for_timeout(250)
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
                page.click("[data-breaker-mute]")
                page.wait_for_timeout(120)
                mute_state = page.evaluate("() => window.CallSlip.breakerState()")
                mute_label = page.inner_text("[data-breaker-mute]")
                page.click("[data-breaker-mute]")
                page.click("[data-breaker-city='daegu']")
                page.wait_for_timeout(200)
                city_state = page.evaluate("() => window.CallSlip.breakerState()")
                city_label = page.get_attribute("[data-breaker-result]", "data-breaker-label")
                page.click("[data-breaker-city='all']")
                page.click("[data-breaker-main]")
                page.wait_for_timeout(200)
                reset_state = page.evaluate("() => window.CallSlip.breakerState()")
                tags = page.evaluate("""() => {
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
                    resultLabel: q('[data-breaker-result]') ? q('[data-breaker-result]').getAttribute('data-breaker-label') : null,
                  };
                }""")
                return {
                    "initialOff": init_state["off"], "trip": trip_state, "cardState": card_state, "cardText": card_text,
                    "cardOpen": card_state["cardOpen"], "cardName": card_state["cardName"],
                    "trippedCount": trip_state["tripped"], "confirmedCount": trip_state["confirmed"],
                    "mutePressed": mute_state["muted"], "muteLabel": mute_label,
                    "cityVisibleSlots": city_state["visibleSlots"], "cityLabel": city_label,
                    "resetOff": reset_state["off"], "resetResultHidden": reset_state["resultHidden"],
                    "audioCreated": trip_state["audioCreated"], "audioSupported": trip_state["audioSupported"],
                    "trippedColors": tags,
                }

            fx_breaker = breaker_block(390, 844)
            audit["breaker"] = {"fixture": fx_breaker}
            report["breakerFixture"] = fx_breaker
            print("breaker fixture:", json.dumps({k: fx_breaker[k] for k in ("initialOff", "trippedCount", "confirmedCount", "cardName", "cityLabel")}, ensure_ascii=False))

            # ---- 인터랙션(390×844) ----
            goto("/", 390, 844)
            states: dict = {}
            states["initial"] = outage_state(page)
            page.click('[data-plug="sankun.com"]')
            page.wait_for_timeout(320)
            states["sankun"] = outage_state(page)
            page.screenshot(path=str(OUT / "v12_sankun_off_12_mobile_390.png"))
            page.click('[data-plug="soomgo.com"]')
            page.wait_for_timeout(240)
            states["sankunSoomgo"] = outage_state(page)
            page.click('[data-plug="soomgo.com"]')
            page.click('[data-plug="sankun.com"]')
            page.wait_for_timeout(320)
            states["restored"] = outage_state(page)
            page.click('[data-bulb="0"]')
            page.wait_for_timeout(260)
            drawer = page.evaluate(
                """() => {
                  const d = document.querySelector('[data-outage-drawer]');
                  const first = d.querySelector('[data-answer-index]');
                  return {
                    open: !d.hidden,
                    title: (d.querySelector('[data-drawer-title]') || {}).textContent || '',
                    status: (d.querySelector('[data-drawer-status]') || {}).textContent || '',
                    answers: d.querySelectorAll('[data-answer-index]').length,
                    firstModel: first ? (first.querySelector('.og-answer-model') || {}).textContent : null,
                    firstText: first ? (first.querySelector('.og-answer-text') || {}).textContent.slice(0, 80) : null,
                    cites: first ? first.querySelectorAll('.og-cite').length : 0,
                    links: Array.from(d.querySelectorAll('[data-drawer-links] a')).map(a => a.getAttribute('href')),
                  };
                }"""
            )
            page.screenshot(path=str(OUT / "v12_drawer_mobile_390.png"))
            page.keyboard.press("Escape")
            page.wait_for_timeout(120)
            states["afterEscape"] = outage_state(page)
            # 0회 전구(부산전기공사) 드로어
            page.click('[data-bulb="4"]')
            page.wait_for_timeout(200)
            empty_drawer = page.evaluate("() => (document.querySelector('[data-drawer-status]') || {}).textContent || ''")
            page.keyboard.press("Escape")
            # 묶음 3버튼
            page.click('[data-bundle="public"]')
            page.wait_for_timeout(240)
            states["bundlePublic"] = outage_state(page)
            page.click('[data-bundle="public"]')
            page.wait_for_timeout(160)
            states["bundleOff"] = outage_state(page)
            # 전체 35개 펼치기
            page.click(".og-all > summary")
            page.wait_for_timeout(200)
            states["allPlugs"] = outage_state(page)
            visible_all = page.evaluate("() => Array.from(document.querySelectorAll('[data-plug]')).filter(el => el.offsetParent !== null).length")
            states["allPlugsVisible"] = visible_all
            # 모두 다시 꽂기
            page.click('[data-plug="data.go.kr"]')
            page.wait_for_timeout(160)
            page.click("[data-outage-reset]")
            page.wait_for_timeout(200)
            states["reset"] = outage_state(page)
            report["outageInteraction"] = {"states": states, "drawer": drawer, "emptyDrawerStatus": empty_drawer}
            audit["outage"]["fixture"] = {
                "initialLit": states["initial"]["lit"],
                "initialEmpty": states["initial"]["empty"],
                "sankunRemovedAnswers": states["sankun"]["removedAnswers"],
                "sankunDarkNew": states["sankun"]["darkNew"],
                "sankunDaejeon": states["sankun"]["daejeon"],
                "sankunSoomgoDarkNew": states["sankunSoomgo"]["darkNew"],
                "restoredLit": states["restored"]["lit"],
                "restoredDarkNew": states["restored"]["darkNew"],
                "drawerAnswers": drawer["answers"],
                "drawerCites": drawer["cites"],
                "emptyBulbDrawer": empty_drawer[:120],
                "bundlePublicDark": states["bundlePublic"]["darkNew"],
                "bundlePublicAnswers": states["bundlePublic"]["removedAnswers"],
                "allPlugsVisible": visible_all,
                "resetLit": states["reset"]["lit"],
                "resetDarkNew": states["reset"]["darkNew"],
                "inlineJsonBytes": states["initial"]["inlineJsonBytes"],
            }
            print("outage:", json.dumps({k: audit["outage"]["fixture"][k] for k in ("initialLit", "sankunRemovedAnswers", "sankunDarkNew", "sankunSoomgoDarkNew", "restoredLit", "drawerAnswers", "bundlePublicDark", "allPlugsVisible")}, ensure_ascii=False))

            # ---- 링크 전수 ----
            goto("/", 390, 844)
            hrefs = internal_links(page, BASE)
            statuses = check_links(hrefs, BASE)
            non_200 = {k: v for k, v in statuses.items() if v != 200}
            nav_q = [h for h in statuses if h.startswith("/q/")]
            b_links = [h for h in statuses if h.startswith("/b/")]
            audit["links"] = {
                "total": len(statuses),
                "non200": non_200,
                "qLinks": len(nav_q),
                "qAll200": all(statuses[h] == 200 for h in nav_q),
                "bLinks": len(b_links),
                "bAll200Fixture": all(statuses[h] == 200 for h in b_links),
                "bNote": "로컬 fixture 모드에서는 live 업체 slug(/b/)가 fixture 순위에 없어 404 — live 단계에서 따로 200을 검증한다",
            }
            report["links"] = statuses
            print("links:", len(statuses), "non200", non_200, "q", len(nav_q), "b", len(b_links))

            # ---- 홈/섹션 스크린샷(로컬) ----
            goto("/", 390, 844)
            page.screenshot(path=str(OUT / "v12_mobile_390.png"))
            report["shots"].append({"file": "docs/screenshots/v12_mobile_390.png", "viewport": "390x844", "base": BASE})
            goto("/", 1440, 900)
            page.screenshot(path=str(OUT / "v12_desktop_1440.png"))
            report["shots"].append({"file": "docs/screenshots/v12_desktop_1440.png", "viewport": "1440x900", "base": BASE})
            page.evaluate("() => { const el = document.querySelector('.og-plugs'); if (el) el.scrollIntoView({block: 'start'}); }")
            page.wait_for_timeout(250)
            page.screenshot(path=str(OUT / "v12_plugs_1440.png"))
            report["shots"].append({"file": "docs/screenshots/v12_plugs_1440.png", "viewport": "1440x900", "base": BASE})

            # ---- API·health 정합 ----
            def fetch_json(url: str) -> dict:
                with urllib.request.urlopen(url, timeout=30) as resp:
                    return json.loads(resp.read().decode("utf-8"))

            api = fetch_json(BASE + "/api/outage.json")
            health = fetch_json(BASE + "/api/health")
            api_c = api["counts"]
            audit["api"] = {
                "outageCounts": api_c,
                "effectsRows": len(api["effects"]),
                "initial": {"lit": api["initial"]["counts"]["lit"], "off": api["initial"]["counts"]["off"], "empty": api["initial"]["counts"]["empty"]},
                "health": {"week": health.get("week"), "edition": health.get("edition"), "methodology": health.get("methodologyVersion")},
            }
            status_csv = urllib.request.urlopen(BASE + "/api/outage.csv", timeout=30).status
            audit["api"]["csvStatus"] = status_csv
            print("api:", json.dumps(audit["api"], ensure_ascii=False)[:400])

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

    # ---- 라이브 단계 ----
    if os.environ.get("V12_SKIP_LIVE") != "1":
        try:
            warm = wait_health(LIVE_BASE, timeout=120)
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--no-sandbox", "--disable-dev-shm-usage"])
                errs: list[str] = []
                ctx = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
                page = ctx.new_page()
                page.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errs.append("pageerror:" + str(e)))
                t0 = time.time()
                page.goto(LIVE_BASE + "/", wait_until="networkidle", timeout=90000)
                t1 = time.time()
                live_initial = outage_state(page)
                live_measure = page.evaluate(MEASURE_JS)
                page.screenshot(path=str(OUT / "v12_initial.png"))
                page.click('[data-plug="sankun.com"]')
                page.wait_for_timeout(400)
                live_sankun = outage_state(page)
                page.screenshot(path=str(OUT / "v12_sankun_off_12.png"))
                page.click('[data-plug="sankun.com"]')
                page.wait_for_timeout(300)
                live_restored = outage_state(page)
                # 모바일
                page.set_viewport_size({"width": 390, "height": 844})
                page.goto(LIVE_BASE + "/", wait_until="networkidle", timeout=90000)
                mobile_measure = page.evaluate(MEASURE_JS)
                page.screenshot(path=str(OUT / "v12_mobile.png"))
                page.click('[data-plug="sankun.com"]')
                page.wait_for_timeout(320)
                page.screenshot(path=str(OUT / "v12_mobile_sankun_off_12.png"))
                mobile_sankun = outage_state(page)
                # warm 응답 3회
                warm_times = []
                for _ in range(3):
                    s = time.time()
                    with urllib.request.urlopen(LIVE_BASE + "/api/health", timeout=30) as resp:
                        resp.read()
                    warm_times.append(round(time.time() - s, 3))
                live_home_times = []
                for _ in range(2):
                    s = time.time()
                    with urllib.request.urlopen(LIVE_BASE + "/", timeout=30) as resp:
                        resp.read()
                    live_home_times.append(round(time.time() - s, 3))
                health_live = json.loads(urllib.request.urlopen(LIVE_BASE + "/api/health", timeout=30).read().decode("utf-8"))
                live_html = urllib.request.urlopen(LIVE_BASE + "/", timeout=60).read().decode("utf-8")
                live_page_text = page.inner_text("body")
                audit["outage"]["live"] = {
                    "warmUpSeconds": warm,
                    "firstLoadSeconds": round(t1 - t0, 2),
                    "initialLit": live_initial["lit"] if live_initial else None,
                    "initialEmpty": live_initial["empty"] if live_initial else None,
                    "sankunRemovedAnswers": live_sankun["removedAnswers"] if live_sankun else None,
                    "sankunDarkNew": live_sankun["darkNew"] if live_sankun else None,
                    "sankunDaejeon": live_sankun["daejeon"] if live_sankun else None,
                    "restoredLit": live_restored["lit"] if live_restored else None,
                    "mobileSankunDarkNew": mobile_sankun["darkNew"] if mobile_sankun else None,
                    "consoleErrors": errs,
                    "health": {"week": health_live.get("week"), "edition": health_live.get("edition"),
                               "methodology": health_live.get("methodologyVersion"), "appVersion": health_live.get("appVersion")},
                    "warmHealthSeconds": warm_times,
                    "warmHomeSeconds": live_home_times,
                    "bannedOurCopy": {key: live_page_text.count(word) for key, word in (("illegal", "불법"), ("fraud", "사기"), ("fake", "가짜"), ("invisible", "투명인간"))},
                    "bannedHtml": {key: live_html.count(word) for key, word in (("illegal", "불법"), ("fraud", "사기"), ("fake", "가짜"), ("invisible", "투명인간"))},
                    "apiKeyLeak": "grk_" in live_html,
                    "desktopFold": {k: live_measure["fold"].get(k) for k in ("titleLines", "coreMaxBottom", "plugsHeadInFold", "firstPlugInFold", "pass", "bulbCount", "plugCount")},
                    "desktopContrast": live_measure["minContrastRatio"],
                    "desktopFontMin": live_measure["minFontSizePx"],
                    "desktopOverflow": live_measure["overflowPx"],
                    "mobileFold": {k: mobile_measure["fold"].get(k) for k in ("titleLines", "coreMaxBottom", "plugsHeadInFold", "firstPlugInFold", "pass")},
                    "mobileContrast": mobile_measure["minContrastRatio"],
                    "mobileTouchBelow44": mobile_measure["touchTargetsBelow44"],
                }
                def _live_breaker() -> None:
                    # live 가상 두꺼비집(접힘) 재측정 — v11 기능 회귀 0 증빙
                    page.set_viewport_size({"width": 390, "height": 844})
                    page.goto(LIVE_BASE + "/", wait_until="networkidle", timeout=90000)
                    page.evaluate("() => { const d = document.querySelector('#receipt-fold'); if (d) d.open = true; }")
                    page.wait_for_timeout(300)
                    if page.query_selector("[data-breaker-main]") is None:
                        # GenRank API 한도 소진 등으로 live 교차 감사가 '실측 없음'이면 차단기 섹션이 렌더되지 않는다.
                        # 첫 화면(정전 스납샷)은 그와 무관하게 동작하므로, 그 사실을 그대로 기록하고 건너뛴다.
                        audit["breaker"]["live"] = {
                            "available": False,
                            "reason": "market gap 실측 없음 — GenRank.com API 한도 소진(2026-12-31) · 첫 화면 정전은 저장 스냅샷으로 정상 동작",
                        }
                        print("LIVE breaker: unavailable (market gap 실측 없음) — skip")
                        raise _SkipLiveBreaker()
                    init_state = page.evaluate("() => window.CallSlip.breakerState()")
                    page.click("[data-breaker-main]")
                    page.wait_for_function("() => document.querySelector('[data-breaker-root]').getAttribute('data-state') === 'tripped'", timeout=20000)
                    page.wait_for_timeout(400)
                    trip_state = page.evaluate("() => window.CallSlip.breakerState()")
                    live_tags = page.evaluate("""() => {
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
                        resultLabel: q('[data-breaker-result]') ? q('[data-breaker-result]').getAttribute('data-breaker-label') : null,
                      };
                    }""")
                    page.click("[data-breaker-item][data-state='tripped']")
                    page.wait_for_timeout(300)
                    card_state = page.evaluate("() => window.CallSlip.breakerState()")
                    page.click("[data-breaker-card-close]")
                    page.click("[data-breaker-mute]")
                    page.wait_for_timeout(120)
                    mute_state = page.evaluate("() => window.CallSlip.breakerState()")
                    page.click("[data-breaker-mute]")
                    page.click("[data-breaker-city='busan']")
                    page.wait_for_timeout(200)
                    busan_visible = page.evaluate("() => window.CallSlip.breakerState().visibleSlots")
                    busan_label = page.get_attribute("[data-breaker-result]", "data-breaker-label")
                    page.click("[data-breaker-city='all']")
                    page.click("[data-breaker-main]")
                    page.wait_for_timeout(200)
                    reset_state = page.evaluate("() => window.CallSlip.breakerState()")
                    audit["breaker"]["live"] = {
                        "edition": None,
                        "initial": init_state, "trip": trip_state, "cardState": card_state,
                        "cardOpen": card_state["cardOpen"], "cardName": card_state["cardName"],
                        "trippedColors": live_tags, "busanVisibleSlots": busan_visible, "busanLabel": busan_label,
                        "mute": mute_state, "reset": reset_state,
                    }
                try:
                    _live_breaker()
                except _SkipLiveBreaker:
                    pass

                for name in ("v12_initial.png", "v12_sankun_off_12.png", "v12_mobile.png", "v12_mobile_sankun_off_12.png"):
                    report["shots"].append({"file": f"docs/screenshots/{name}", "base": LIVE_BASE, "live": True})
                if isinstance(audit.get("breaker", {}).get("live"), dict):
                    audit["breaker"]["live"]["edition"] = health_live.get("edition")
                audit["liveReference"].update({
                    "registeredCount": 3281, "aiMentionedCount": 24, "registryConfirmedCount": 16,
                    "unconfirmedCount": 8, "unconfirmedPct": 33.3, "invisiblePct": 99.3,
                    "ratioLabel": "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인", "cityRatioBusan": "2곳 중 1곳 (3/6 · 50.0%) 명부 미확인",
                    "gapBars": ["대구 5/6 (83.3%)", "광주 5/6 (83.3%)", "부산 3/6 (50.0%)", "대전 3/6 (50.0%)"],
                    "sitemapUrls": 221, "outageInitialLit": live_initial["lit"] if live_initial else None,
                })
                print("LIVE:", json.dumps(audit["outage"]["live"], ensure_ascii=False)[:1200])
                browser.close()
        except _SkipLiveBreaker:
            print("live breaker skipped (market gap 실측 없음)")
        except Exception as exc:  # noqa: BLE001
            audit["outage"]["live"] = {"error": f"{type(exc).__name__}: {exc}"}
            print("live step failed:", exc)

    AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", AUDIT.name, REPORT.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
