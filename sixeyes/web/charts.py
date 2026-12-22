"""인라인 SVG 차트 — JavaScript 없이 첫 GET HTML에 바로 그린다.

- `radar_svg`: 6개 AI 표면 합의 육각 레이더(여러 업체 오버레이)
- `stack_svg`: 업체별 합의 vs 괴리 수평 스택 바(표면별 언급 비중)
- `sparkline_svg`: 주간 점수 4주 스파크라인
- `gauge_svg`: 카테고리 합의 균열 지수 반원 게이지

모든 값은 호출자가 실측 응답에서 계산해 넘긴다. 수치가 없으면 N/A 문구를 돌려준다.
색은 CSS 변수와 클래스로만 칠한다(그라데이션 없음, 인쇄에서도 읽힘).
"""

from __future__ import annotations

import math
from html import escape

# 6개 점수 표면 순서(2026-52 /models·matrix 공통)
SURFACE_CSS = {
    "chatgpt": "s-chatgpt",
    "naver_ai_briefing": "s-briefing",
    "naver_ai_tab": "s-tab",
    "claude": "s-claude",
    "gemini": "s-gemini",
    "google_ai_overview": "s-overview",
}
SURFACE_SHORT = {
    "chatgpt": "ChatGPT",
    "naver_ai_briefing": "네이버 AI 브리핑",
    "naver_ai_tab": "네이버 AI탭",
    "claude": "Claude",
    "gemini": "Gemini",
    "google_ai_overview": "구글 AI 개요",
}


def surface_css(model_id: str) -> str:
    return SURFACE_CSS.get(model_id, "s-other")


def surface_short(model_id: str, fallback: str | None = None) -> str:
    return SURFACE_SHORT.get(model_id, fallback or model_id)


def _esc(value: object) -> str:
    return escape(str(value), quote=True)


def _pt(cx: float, cy: float, radius: float, index: int, count: int) -> tuple[float, float]:
    angle = -math.pi / 2 + (2 * math.pi * index / count)
    return cx + radius * math.cos(angle), cy + radius * math.sin(angle)


def _f(value: float) -> str:
    return f"{value:.1f}"


def radar_svg(
    labels: list[str],
    series: list[dict],
    *,
    size_label: str = "AI 6개 표면 합의 레이더",
    aria: str | None = None,
) -> str:
    """육각 레이더. series = [{"label","css","values":[0..1],"display":[str]}]"""
    n = len(labels)
    if n < 3:
        return '<p class="small muted">레이더 차트를 그릴 표면이 부족합니다.</p>'
    cx, cy, radius = 210.0, 158.0, 104.0
    parts: list[str] = []
    parts.append(
        f'<svg class="chart radar-svg" viewBox="0 0 420 316" role="img" '
        f'aria-label="{_esc(aria or size_label)}" xmlns="http://www.w3.org/2000/svg">'
    )
    # 격자 25/50/75/100%
    for frac in (0.25, 0.5, 0.75, 1.0):
        pts = " ".join(_f(v) + "," + _f(w) for v, w in (_pt(cx, cy, radius * frac, i, n) for i in range(n)))
        parts.append(f'<polygon class="radar-grid" points="{pts}"/>')
    # 축 선
    for i in range(n):
        x, y = _pt(cx, cy, radius, i, n)
        parts.append(f'<line class="radar-axis" x1="{_f(cx)}" y1="{_f(cy)}" x2="{_f(x)}" y2="{_f(y)}"/>')
    # 데이터 폴리곤
    for s in series:
        vals = list(s.get("values") or [])
        vals = [max(0.0, min(1.0, float(v))) for v in vals[:n]]
        while len(vals) < n:
            vals.append(0.0)
        pts = " ".join(_f(v) + "," + _f(w) for v, w in (_pt(cx, cy, radius * vals[i], i, n) for i in range(n)))
        parts.append(
            f'<polygon class="radar-shape {_esc(s.get("css", "radar-a"))}" points="{pts}" '
            f'data-series="{_esc(s.get("label", ""))}"/>'
        )
        for i in range(n):
            x, y = _pt(cx, cy, radius * vals[i], i, n)
            parts.append(f'<circle class="radar-dot {_esc(s.get("css", "radar-a"))}" cx="{_f(x)}" cy="{_f(y)}" r="2.6"/>')
    # 축 라벨 (이름 + 표시 값)
    for i in range(n):
        x, y = _pt(cx, cy, radius + 10, i, n)
        if abs(x - cx) < 2:
            anchor = "middle"
        elif x > cx:
            anchor = "start"
        else:
            anchor = "end"
        dy = 4
        if i == 0:
            dy = -2
        if i == n // 2 or (n % 2 == 0 and i == n // 2):
            dy = 12
        parts.append(
            f'<text class="radar-label" x="{_f(x)}" y="{_f(y + dy)}" text-anchor="{anchor}">{_esc(labels[i])}</text>'
        )
        if series:
            display = series[0].get("display") or []
            if i < len(display) and display[i]:
                parts.append(
                    f'<text class="radar-value" x="{_f(x)}" y="{_f(y + dy + 11)}" text-anchor="{anchor}">{_esc(display[i])}</text>'
                )
    parts.append("</svg>")
    return "".join(parts)


def stack_svg(segments: list[tuple[str, float, str]], *, aria: str = "", width: float = 300.0, height: float = 16.0) -> str:
    """수평 스택 바. segments = [(css, 비중 0..1, 툴팁/라벨)] → 100% 폭으로 비중만큼 칠한다."""
    parts = [
        f'<svg class="chart stack-svg" viewBox="0 0 {int(width)} {int(height)}" preserveAspectRatio="none" '
        f'role="img" aria-label="{_esc(aria)}" xmlns="http://www.w3.org/2000/svg">',
        f'<rect class="stack-track" x="0" y="0" width="{int(width)}" height="{int(height)}"/>',
    ]
    total = sum(max(0.0, s[1]) for s in segments)
    x = 0.0
    if total > 0:
        for css, share, tip in segments:
            share = max(0.0, share)
            if share <= 0:
                continue
            w = width * (share / total)
            parts.append(
                f'<rect class="stack-seg {_esc(css)}" x="{_f(x)}" y="0" width="{_f(max(w - 0.6, 0.6))}" '
                f'height="{int(height)}"><title>{_esc(tip)}</title></rect>'
            )
            x += w
    parts.append("</svg>")
    return "".join(parts)


def sparkline_svg(values: list[float | None], *, css: str = "spark-a", aria: str = "") -> str:
    """4주 점수 스파크라인(자체 최소·최대 스케일). 값이 2개 미만이면 N/A."""
    vals = [float(v) for v in values if v is not None]
    if len(vals) < 2:
        return '<span class="tiny muted">N/A</span>'
    w, h, pad = 132.0, 34.0, 4.0
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    step = (w - pad * 2) / (len(vals) - 1)
    pts = []
    for idx, v in enumerate(vals):
        x = pad + step * idx
        y = h - pad - ((v - lo) / span) * (h - pad * 2)
        pts.append((x, y))
    poly = " ".join(_f(x) + "," + _f(y) for x, y in pts)
    last_x, last_y = pts[-1]
    out = [
        f'<svg class="chart spark-svg" viewBox="0 0 {int(w)} {int(h)}" role="img" aria-label="{_esc(aria)}" '
        f'xmlns="http://www.w3.org/2000/svg">',
        f'<line class="spark-base" x1="{pad}" y1="{_f(h - pad)}" x2="{_f(w - pad)}" y2="{_f(h - pad)}"/>',
        f'<polyline class="spark-line {_esc(css)}" points="{poly}"/>',
    ]
    for x, y in pts[:-1]:
        out.append(f'<circle class="spark-dot {_esc(css)}" cx="{_f(x)}" cy="{_f(y)}" r="2"/>')
    out.append(f'<circle class="spark-dot last {_esc(css)}" cx="{_f(last_x)}" cy="{_f(last_y)}" r="3.2"/>')
    out.append("</svg>")
    return "".join(out)


def gauge_svg(value: float | None, *, max_value: float = 100.0, aria: str = "합의 균열 지수") -> str:
    """반원 게이지. value가 None이면 N/A."""
    if value is None:
        return '<span class="small muted">N/A</span>'
    cx, cy, r = 90.0, 78.0, 62.0
    frac = max(0.0, min(1.0, value / max_value)) if max_value else 0.0
    left = (cx - r, cy)
    right = (cx + r, cy)
    angle = math.pi * (1.0 - frac)
    ex = cx + r * math.cos(angle)
    ey = cy - r * math.sin(angle)
    parts = [
        f'<svg class="chart gauge-svg" viewBox="0 0 180 96" role="img" aria-label="{_esc(aria)}" '
        f'xmlns="http://www.w3.org/2000/svg">',
        f'<path class="gauge-track" d="M {_f(left[0])} {_f(left[1])} A {_f(r)} {_f(r)} 0 0 1 {_f(right[0])} {_f(right[1])}"/>',
    ]
    if frac > 0.001:
        large = 1 if frac > 0.5 else 0
        parts.append(
            f'<path class="gauge-fill" d="M {_f(left[0])} {_f(left[1])} A {_f(r)} {_f(r)} 0 {large} 1 {_f(ex)} {_f(ey)}"/>'
        )
    parts.append(
        f'<text class="gauge-value" x="{_f(cx)}" y="{_f(cy - 8)}" text-anchor="middle">{value:.1f}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)
