#!/usr/bin/env python3
"""v9.0 — 배포된 첫 화면(2026-53 live)을 GitHub Pages 용 정적 스냅샷(docs/index.html) 한 파일로 만든다.

- `https://genrank-sixtyes.onrender.com/` 의 SSR HTML(영수증 1장 전체)을 받아
  `/static/callslip.css` 를 `<style>` 로 인라인하고, 상대 링크(`href="/…"`, `action="/"` )를
  배포 주소로 바꿔 어디서 열어도 실제 앱으로 이어지게 한다.
- JS(`callslip.js`)는 스냅샷에서 제거하고, 페이지 맨 위·맨 아래에 「실시간 앱 열기」 배너를 넣는다.
- Render 무료 슬립(15~24초)과 무관하게 첫 화면이 즉시 뜨는 미러다.

실행: python3 scripts/build_static_snapshot.py
출력: docs/index.html · docs/.nojekyll
"""
from __future__ import annotations

import re
import sys
import urllib.request
from pathlib import Path

BASE = "https://genrank-sixtyes.onrender.com"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "index.html"


def fetch(url: str, timeout: int = 60) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "CallSlipStaticSnapshot/1.0 (+https://genrank-sixtyes.onrender.com)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def absolute_links(html: str, base: str) -> str:
    # href="/xxx" · href='/xxx' → 절대 주소. href="#..." · http(s) · mailto · tel 은 그대로.
    html = re.sub(r'href="/(?!/)', f'href="{base}/', html)
    html = re.sub(r'href=\'/(?!/)', f"href='{base}/", html)
    html = re.sub(r'action="/(?!/)"', f'action="{base}/"', html)
    html = html.replace('content="/static/', f'content="{base}/static/')
    return html


def build(live_base: str = BASE) -> Path:
    html = fetch(live_base + "/")
    if "id=\"cs-critical\"" not in html:
        raise SystemExit("live HTML 에 critical CSS 가 없습니다 — v9.0 배포 후 실행하세요")
    try:
        css = fetch(live_base + "/static/callslip.css")
    except Exception:
        css = (ROOT / "sixeyes" / "web" / "static" / "callslip.css").read_text(encoding="utf-8")

    banner = (
        f'<div class="v9-static-banner" style="background:#111;color:#faf9f6;padding:8px 16px;font:700 14px/1.5 sans-serif;display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between">'
        f'<span>정적 스냅샷 — 즉시 열리는 2026-53 실측 첫 화면 (CSS 인라인 · JS 없음)</span>'
        f'<a href="{live_base}/" style="display:inline-flex;align-items:center;min-height:44px;padding:0 16px;background:#c8372d;color:#fff;text-decoration:none;font-weight:800">실시간 앱 열기 →</a>'
        f'</div>'
    )
    footer_banner = (
        f'<p class="v9-static-footer" style="text-align:center;padding:16px"><a href="{live_base}/" '
        f'style="display:inline-flex;align-items:center;min-height:44px;padding:0 16px;background:#111;color:#faf9f6;text-decoration:none;font-weight:800">실시간 앱 열기 — 전화·복사·분기 재확인(.ics) 동작 →</a></p>'
    )

    # 외부 CSS 링크 → 인라인 <style> (critical 뒤에), JS 링크 제거
    html = html.replace(
        '<link rel="stylesheet" href="/static/callslip.css">',
        f'<style id="cs-full-css">{css}</style>',
    )
    html = html.replace(f'<link rel="stylesheet" href="{live_base}/static/callslip.css">', f'<style id="cs-full-css">{css}</style>')
    html = re.sub(r'<script src="/static/callslip\.js" defer></script>', "", html)
    html = re.sub(r'<script src="https?://[^"]*/static/callslip\.js" defer></script>', "", html)

    # 상대 링크 절대화 (배포 주소)
    html = absolute_links(html, live_base)

    # canonical + noindex + 배너 삽입
    html = html.replace(
        "</head>",
        f'<link rel="canonical" href="{live_base}/">\n<meta name="robots" content="noindex">\n</head>',
        1,
    )
    html = html.replace("<body", "<body data-static-snapshot=\"v9\"", 1)
    html = html.replace('<a class="cs-skip"', banner + '\n<a class="cs-skip"', 1)
    html = html.replace("</body>", footer_banner + "\n</body>", 1)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("", encoding="utf-8")
    return OUT


if __name__ == "__main__":
    base = sys.argv[1] if len(sys.argv) > 1 else BASE
    path = build(base)
    print("wrote", path, path.stat().st_size, "bytes")
