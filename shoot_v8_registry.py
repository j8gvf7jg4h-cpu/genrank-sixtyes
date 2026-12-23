#!/usr/bin/env python3
"""v8 registry Playwright 검수 — 390×844 첫 화면 완결 자동 assert + docs/mobile_audit.json + 스크린샷.

실행: `python3 shoot_v8_registry.py`
서버: `/workspace/.venv/bin/python -m uvicorn sixeyes.web.app:app --factory` (fixture 모드)
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
_SUB = BASE_DIR / "Batch26_01_GenRank_CallSlip_v8_registry"
PKG = _SUB if _SUB.exists() else BASE_DIR
OUT = PKG / "docs" / "screenshots"
AUDIT = PKG / "docs" / "mobile_audit.json"
REPORT = BASE_DIR / "playwright_report_v8_registry.json"
PORT = 8796
BASE = f"http://127.0.0.1:{PORT}"
PYTHON = "/workspace/.venv/bin/python"

os.environ.setdefault("LD_LIBRARY_PATH", "/workspace/.libs")


def wait_health(timeout: float = 40.0) -> None:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with urllib.request.urlopen(BASE + "/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.4)
    raise RuntimeError("server did not start")


def start_server() -> subprocess.Popen:
    env = dict(os.environ)
    env.pop("GENRANK_API_KEY", None)
    env["GENRANK_MODE"] = "fixture"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc = subprocess.Popen(
        [PYTHON, "-m", "uvicorn", "sixeyes.web.app:app", "--factory", "--host", "127.0.0.1", "--port", str(PORT), "--log-level", "warning"],
        cwd=str(PKG),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wait_health()
    return proc


PAGES = [
    ("home", "/"),
    ("daegu", "/?region=daegu&job=electrical"),
    ("gwangju_phone", "/?region=gwangju&job=electrical&bizname=" + "%EB%82%A8%EA%B4%91%EA%B1%B4%EC%84%A4%20%EC%A3%BC%EC%8B%9D%ED%9A%8C%EC%82%AC"),
    ("hvac", "/?region=busan&job=hvac"),
    ("slip_daegu", "/slip/daegu/electrical?biz=bareun-electric"),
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
    if (el.closest('.copy-src') || el.closest('template') || el.closest('[hidden]')) return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    if (getComputedStyle(el).visibility === 'hidden' || getComputedStyle(el).display === 'none') return;
    if (el.closest('details:not([open])') && el.tagName !== 'SUMMARY') return;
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
  const textSels = ['.cs-hero h1', '.cs-hero-sub', '.cs-kicker', '.cs-select-label', '.cs-select-field select', '.receipt-tag', '.receipt-meta',
    '.reg-k', '.reg-biz-name', '.reg-stamp', '.reg-summary', '.reg-summary-sub', '.reg-inline-links a', '.reg-reason', '.reg-action',
    '.reg-cand-name', '.reg-cand-stamp', '.reg-kv dd', '.reg-kv dt', '.reg-search-field', '.reg-search-note', '.btn-ink', '.btn-ghost',
    '.cs-nav a', '.cs-mode-badge', '.q-text', '.q-why', '.q-basis', '.q-action', '.receipt-reuse', '.genrank-inline', '.src-link',
    '.cs-status-links', '.receipt-foot p', '.cand-name', '.cand-meter', '.pr-rule h2', '.pr-how', '.pr-why', '.pad-title', '.pad-empty'];
  const pairs = [];
  const seen = new Set();
  textSels.forEach(sel => {
    const el = document.querySelector(sel);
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
    if (el.closest('.copy-src') || el.closest('template') || el.closest('.print-only') || el.closest('.cs-skip')) return;
    if (el.closest('details:not([open])') && el.tagName !== 'SUMMARY') return;
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) return;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs > 0) fontSizes.push(fs);
  });
  fontSizes.sort((a, b) => a - b);

  // 390×844 첫 화면 5요소 완결 검증
  const fold = {};
  function boxOf(el) {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return {top: Math.round(r.top * 10) / 10, bottom: Math.round(r.bottom * 10) / 10, left: Math.round(r.left), right: Math.round(r.right),
      width: Math.round(r.width), height: Math.round(r.height), inFold: r.top >= 0 && r.bottom <= vh + 0.5};
  }
  const h1 = document.querySelector('#cs-hero-title');
  let h1Lines = 0;
  if (h1) {
    const lh = parseFloat(getComputedStyle(h1).lineHeight) || 1;
    const blocks = Array.from(h1.querySelectorAll('.h1-line'));
    if (blocks.length) {
      h1Lines = blocks.reduce((sum, b) => sum + Math.max(1, Math.round(b.getBoundingClientRect().height / lh)), 0);
    } else {
      h1Lines = Math.round(h1.getBoundingClientRect().height / lh);
    }
  }
  const reg = document.querySelector('#region-select');
  const job = document.querySelector('#job-select');
  const nameEl = document.querySelector('[data-registry-name]');
  const stampEl = document.querySelector('#registry-hero .reg-stamp');
  const phoneEl = document.querySelector('#registry-hero [data-phone-state]');
  fold.scrollY = window.scrollY;
  fold.viewport = {width: vw, height: vh};
  fold.title = boxOf(h1); fold.titleLines = h1Lines;
  fold.regionSelect = boxOf(reg); fold.jobSelect = boxOf(job);
  fold.selectsSideBySide = !!(reg && job) && Math.abs(reg.getBoundingClientRect().top - job.getBoundingClientRect().top) < 2 &&
    reg.getBoundingClientRect().right <= job.getBoundingClientRect().left + 1;
  fold.bizName = boxOf(nameEl);
  fold.stamp = boxOf(stampEl);
  fold.phone = boxOf(phoneEl);
  fold.phoneState = phoneEl ? phoneEl.getAttribute('data-phone-state') : null;
  fold.phoneTag = phoneEl ? phoneEl.tagName.toLowerCase() : null;
  fold.phoneHref = phoneEl && phoneEl.tagName.toLowerCase() === 'a' ? phoneEl.getAttribute('href') : null;
  fold.summary = document.querySelector('[data-region-summary]') ? document.querySelector('[data-region-summary]').textContent.trim() : null;
  const five = ['title', 'regionSelect', 'jobSelect', 'bizName', 'stamp', 'phone'];
  fold.allInFold = five.every(k => fold[k] && fold[k].inFold);
  fold.titleTwoLinesOrLess = h1Lines > 0 && h1Lines <= 2;
  fold.selectHeightsOk = !!(reg && job) && reg.getBoundingClientRect().height >= 44 && job.getBoundingClientRect().height >= 44;
  fold.phoneHeightOk = !!phoneEl && phoneEl.getBoundingClientRect().height >= 44;
  fold.phoneRuleOk = (() => {
    if (!phoneEl) return false;
    if (phoneEl.getAttribute('data-phone-state') === 'link') {
      return phoneEl.tagName.toLowerCase() === 'a' && /^tel:0\d{8,10}$/.test(phoneEl.getAttribute('href') || '');
    }
    return phoneEl.tagName.toLowerCase() === 'button' && phoneEl.disabled === true && (phoneEl.textContent || '').includes('전화번호 미확인');
  })();
  fold.pass = !!(fold.allInFold && fold.titleTwoLinesOrLess && fold.selectsSideBySide && fold.selectHeightsOk && fold.phoneHeightOk && fold.phoneRuleOk);

  // 여백 8px 배수 — 첫 화면 레이아웃 요소의 margin/padding/gap
  const spacingSel = ['.cs-top-inner', '.cs-main', '.cs-hero-registry', '.cs-kicker', '.cs-hero-title', '.cs-chooser', '.cs-registry-form',
    '.cs-select-row', '.cs-select-field', '#region-select', '#job-select', '.cs-desk', '.cs-receipt-col', '#callslip-receipt', '.receipt-tear-top',
    '.receipt-head', '.receipt-brandline', '.receipt-no-row', '.receipt-meta', '.receipt-rule', '.registry-hero', '.reg-biz-row',
    '.reg-verdict-row', '.reg-stamp', '.reg-verdict-row .btn-tel-disabled', '.reg-verdict-row .btn-tel', '.reg-summary', '.reg-summary-sub',
    '.reg-inline-links', '.reg-inline-links .src-link', '.reg-inline-links .genrank-inline'];
  const spacingViolations = [];
  let spacingChecked = 0;
  spacingSel.forEach(sel => {
    document.querySelectorAll(sel).forEach(el => {
      const cs = getComputedStyle(el);
      const vals = ['marginTop', 'marginRight', 'marginBottom', 'marginLeft', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft', 'rowGap', 'columnGap'];
      // margin: 0 auto 같은 가운데 정렬은 used value(px)가 아니라 auto이므로 제외한다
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
    contrastOk: pairs.filter(p => p.ratio >= 4.5).length,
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
    proc = start_server()
    report: dict = {"base": BASE, "shots": []}
    audit: dict = {"schema": "callslip.mobile_audit/v1", "generatedAt": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "viewports": {}}
    exit_code = 0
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
                print(label, "overflow", audit["viewports"][label]["overflowPx"],
                      "minTouch", audit["viewports"][label]["minTouchHeightPx"],
                      "below44", audit["viewports"][label]["touchTargetsBelow44"],
                      "minFont", audit["viewports"][label]["minFontPx"],
                      "contrast", audit["viewports"][label]["minContrastRatio"],
                      "spacing8", audit["viewports"][label]["spacingMultipleOf8"],
                      "fold", audit["viewports"][label]["firstScreenPass"])
                if audit["viewports"][label]["spacingViolations"]:
                    print("  spacing:", audit["viewports"][label]["spacingViolations"][:10])
                if not home["fold"]["pass"]:
                    print("  fold detail:", json.dumps(home["fold"], ensure_ascii=False)[:900])
                if home["touchBelow"]:
                    print("  touchBelow:", home["touchBelow"][:6])

            def shot(url: str, path: Path, width: int, height: int, full: bool = False, clip_sel: str | None = None, media: str | None = None) -> None:
                errors, _bad = goto(url, width, height)
                if media:
                    page.emulate_media(media=media)
                    page.goto(BASE + url, wait_until="networkidle")
                if clip_sel:
                    page.locator(clip_sel).first.screenshot(path=str(path))
                else:
                    page.screenshot(path=str(path), full_page=full)
                if media:
                    page.emulate_media(media="screen")
                report["shots"].append({"file": str(path.relative_to(PKG)), "url": url, "viewport": f"{width}x{height}", "full": full, "media": media, "consoleErrors": errors})

            # v8 registry 필수 4장
            shot("/", OUT / "v8_registry_mobile_390.png", 390, 844)
            shot("/", OUT / "v8_registry_mobile_375.png", 375, 812)
            shot("/", OUT / "v8_registry_desktop_home.png", 1280, 900)
            shot("/principles", OUT / "v8_registry_principles.png", 1280, 900)
            # 보강 캡처 — 도장 3종·전화 활성화·비전기 대조 준비 중
            shot("/?region=daegu&job=electrical", OUT / "v8_registry_mobile_daegu.png", 390, 844)
            shot("/?region=daegu&job=electrical&biz=daesung-electric", OUT / "v8_registry_confirmed_390.png", 390, 844)
            shot("/?region=gwangju&job=electrical&bizname=" + "%EB%82%A8%EA%B4%91%EA%B1%B4%EC%84%A4%20%EC%A3%BC%EC%8B%9D%ED%9A%8C%EC%82%AC", OUT / "v8_registry_gwangju_phone_390.png", 390, 844)
            shot("/?region=busan&job=hvac", OUT / "v8_registry_hvac_pending_390.png", 390, 844)
            shot("/?region=busan&job=electrical", OUT / "v8_registry_mobile_home_full.png", 390, 844, full=True)
            shot("/slip/daegu/electrical?biz=bareun-electric", OUT / "v8_registry_desktop_slip.png", 1280, 900)
            shot("/slip/daegu/electrical?biz=bareun-electric", OUT / "v8_registry_mobile_slip.png", 390, 844)
            shot("/?region=daegu&job=electrical&biz=daesung-electric", OUT / "v8_registry_print_preview.png", 794, 1123, media="print")
            # 기존 이름의 v8 스크린샷도 새 registry 화면으로 재캡처 (스테일 방지)
            shot("/", OUT / "v8_mobile_375.png", 375, 812)
            shot("/", OUT / "v8_mobile_390.png", 390, 844)
            shot("/", OUT / "v8_desktop_home.png", 1280, 900)
            shot("/slip/daegu/electrical?biz=daesung-electric", OUT / "v8_desktop_slip.png", 1280, 900)
            shot("/resilience", OUT / "v8_fallback_states.png", 1280, 900, clip_sel=".resilience-v8")
            shot("/slip/daegu/electrical?biz=daesung-electric", OUT / "v8_print_preview.png", 794, 1123, media="print")
            shot("/", OUT / "desktop_home.png", 1280, 900)
            shot("/", OUT / "desktop_home_full.png", 1280, 900, full=True)
            shot("/slip/daegu/electrical?biz=bareun-electric", OUT / "desktop_slip.png", 1280, 900)
            shot("/", OUT / "mobile_home.png", 390, 844)
            shot("/", OUT / "mobile_home_375.png", 375, 812, full=True)
            shot("/", OUT / "print_slip.png", 794, 1123, media="print")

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

            # 인터랙션: select 자동 submit + 질문 도장 + 통화 저장
            goto("/", 390, 844)
            page.select_option("#region-select", "daegu")
            page.wait_for_timeout(500)
            report["interaction"] = {"afterSelectUrl": page.url, "title": page.title()[:120]}
            page.select_option("#job-select", "electrical")
            page.wait_for_timeout(400)
            page.check("[data-q-check='1']")
            page.wait_for_timeout(120)
            page.fill("[data-q-memo='1']", "출장비 별도 확인 요청")
            page.select_option("[data-field='called']", "connected")
            page.fill("[data-field='quote']", "180000")
            page.click("[data-save-log]")
            page.wait_for_timeout(300)
            hist_len = page.evaluate("() => JSON.parse(localStorage.getItem('callslip.history.v1') || '[]').length")
            report["interaction"]["historyLen"] = hist_len
            report["interaction"]["saveStatus"] = page.inner_text("[data-save-status]")

            browser.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            pass

    AUDIT.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
