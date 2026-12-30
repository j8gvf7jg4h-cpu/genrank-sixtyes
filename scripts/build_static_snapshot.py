#!/usr/bin/env python3
"""v11.0 — 배포된 첫 화면(2026-53 live)을 GitHub Pages 용 정적 스냅샷(docs/index.html) 한 파일로 만든다.

- `https://genrank-sixtyes.onrender.com/` 의 SSR HTML(가상 두꺼비집 24칸 + 이전 확인증 영수증)을 받아
  `/static/callslip.css` 를 `<style id="cs-full-css">` 로, `/static/callslip.js` 를 `<script id="cs-inline-js">` 로
  인라인하고, 상대 링크(`href="/…"`, `action="/"`)를 배포 주소로 바꿔 어디서 열어도 동작하게 한다.
- `cs-breaker-data`(24곳 정적 JSON — 3,281곳 요약 포함)는 live HTML 에 이미 인라인되어 있어 그대로 실린다.
  → 네트워크 없이 가상 두꺼비집 체험(스위치 · 틱! · 근거 카드 · 4도시 전환)이 <1초에 뜬다.
- 페이지 맨 위·맨 아래에 「실시간 앱 열기」 배너를 넣는다.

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


def fetch(url: str, timeout: int = 90) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "CallSlipStaticSnapshot/1.0 (+https://genrank-sixtyes.onrender.com)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def absolute_links(html: str, base: str) -> str:
    # href="/xxx" · href='/xxx' → 절대 주소. href="#..." · http(s) · mailto · tel 은 그대로.
    html = re.sub(r'href="/(?!/)', f'href="{base}/', html)
    html = re.sub(r"href='/(?!/)", f"href='{base}/", html)
    html = re.sub(r'action="/(?!/)"', f'action="{base}/"', html)
    html = html.replace('content="/static/', f'content="{base}/static/')
    return html


def build(live_base: str = BASE, public_base: str = BASE) -> Path:
    html = fetch(live_base + "/")
    if 'id="cs-critical"' not in html:
        raise SystemExit("live HTML 에 critical CSS 가 없습니다 — v11.0 배포 후 실행하세요")
    if 'id="breaker-panel"' not in html or html.count("data-breaker-item") < 24:
        raise SystemExit("live HTML 에 가상 두꺼비집 24칸이 없습니다 — v11.0 배포 후 실행하세요")
    if 'id="cs-breaker-data"' not in html:
        raise SystemExit("live HTML 에 cs-breaker-data 정적 JSON 이 없습니다")
    if html.count("data-entity-local=") < 24:
        raise SystemExit("live HTML 에 업체별 개별 페이지(/b/) 직링크 24개가 없습니다 — v11.0 배포 후 실행하세요")
    if 'id="breaker-next"' not in html:
        raise SystemExit("live HTML 에 다음 행동 3가지(breaker-next)가 없습니다 — v11.0 배포 후 실행하세요")
    try:
        css = fetch(live_base + "/static/callslip.css")
    except Exception:
        css = (ROOT / "sixeyes" / "web" / "static" / "callslip.css").read_text(encoding="utf-8")
    try:
        js = fetch(live_base + "/static/callslip.js")
    except Exception:
        js = (ROOT / "sixeyes" / "web" / "static" / "callslip.js").read_text(encoding="utf-8")
    js = js.replace("</script", "<\\/script")

    banner = (
        f'<div class="v10-static-banner" style="background:#111;color:#faf9f6;padding:8px 16px;font:700 14px/1.5 sans-serif;display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between">'
        f'<span>정적 스냅샷 — 즉시 열리는 2026-53 실측 첫 화면 · 가상 두꺼비집 24칸 체험 포함 (CSS·JS·24곳 JSON 인라인)</span>'
        f'<a href="{public_base}/" style="display:inline-flex;align-items:center;min-height:44px;padding:0 16px;background:#c8372d;color:#fff;text-decoration:none;font-weight:800">실시간 앱 열기 →</a>'
        f"</div>"
    )
    footer_banner = (
        f'<p class="v10-static-footer" style="text-align:center;padding:16px"><a href="{public_base}/" '
        f'style="display:inline-flex;align-items:center;min-height:44px;padding:0 16px;background:#111;color:#faf9f6;text-decoration:none;font-weight:800">실시간 앱 열기 — 전화·복사·분기 재확인(.ics) 동작 →</a></p>'
    )

    # 외부 CSS 링크 → 인라인 <style> (critical 뒤에)
    html = html.replace(
        '<link rel="stylesheet" href="/static/callslip.css">',
        f'<style id="cs-full-css">{css}</style>',
    )
    html = html.replace(f'<link rel="stylesheet" href="{live_base}/static/callslip.css">', f'<style id="cs-full-css">{css}</style>')
    # (public_base 로 정규화하기 전에 fetch 주소를 그대로 치환한다)
    # 외부 JS → 인라인 <script> (가상 두꺼비집 체험이 네트워크 없이 동작)
    html = re.sub(
        r'<script src="/static/callslip\.js" defer></script>',
        lambda m: f'<script id="cs-inline-js">\n{js}\n</script>',
        html,
        count=1,
    )
    if 'id="cs-inline-js"' not in html:
        html = re.sub(
            r'<script src="https?://[^"]*/static/callslip\.js" defer></script>',
            lambda m: f'<script id="cs-inline-js">\n{js}\n</script>',
            html,
            count=1,
        )
    if 'id="cs-inline-js"' not in html:
        raise SystemExit("callslip.js 인라인 실패 — live HTML 의 script 태그 형태를 확인하세요")

    # 상대 링크 절대화 (배포 주소)
    html = absolute_links(html, public_base)

    # canonical + noindex + 배너 삽입
    html = html.replace(
        "</head>",
        f'<link rel="canonical" href="{public_base}/">\n<meta name="robots" content="noindex">\n</head>',
        1,
    )
    html = html.replace("<body", '<body data-static-snapshot="v11"', 1)
    html = html.replace('<a class="cs-skip"', banner + '\n<a class="cs-skip"', 1)
    html = html.replace("</body>", footer_banner + "\n</body>", 1)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(html, encoding="utf-8")
    (ROOT / "docs" / ".nojekyll").write_text("", encoding="utf-8")
    return OUT


if __name__ == "__main__":
    fetch_base = sys.argv[1] if len(sys.argv) > 1 else BASE
    public_base = sys.argv[2] if len(sys.argv) > 2 else BASE
    path = build(fetch_base, public_base)
    print("wrote", path, path.stat().st_size, "bytes")
