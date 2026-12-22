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
    "chatgpt": "GPT-6 Luna",
    "naver_ai_briefing": "Naver AI Briefing",
    "naver_ai_tab": "Naver AI Tab",
    "claude": "Claude Haiku 5.5",
    "gemini": "Gemini 3.5 Flash-Lite",
    "google_ai_overview": "Google AI Overviews",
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


# --- v6: 한국 시·도 사각지대 히트맵 (인라인 SVG) ----------------------------
# 등장방형 투영 — blindspot.PROVINCE_COORDS / SIGUNGU_COORDS 위경도를 같은 상수로 옮긴다.
_MAP_LON0, _MAP_LAT1, _MAP_K, _MAP_COS, _MAP_PAD = 124.4, 38.8, 86.0, 0.82, 8.0

_MAP_LABEL_POS = {
    "seoul": (-14, 4, "end"),
    "incheon": (-12, 12, "end"),
    "gyeonggi-do": (16, 16, "start"),
    "gangwon-do": (2, -2, "middle"),
    "chungcheongnam-do": (-16, 20, "end"),
    "chungcheongbuk-do": (4, 0, "middle"),
    "sejong": (12, -6, "start"),
    "daejeon": (14, 10, "start"),
    "gyeongsangbuk-do": (4, -12, "middle"),
    "jeollabuk-do": (-16, 16, "end"),
    "jeollanam-do": (-4, 24, "middle"),
    "gwangju": (-12, 2, "end"),
    "daegu": (14, -2, "start"),
    "ulsan": (14, 6, "start"),
    "busan": (16, 20, "start"),
    "gyeongsangnam-do": (-4, 22, "middle"),
    "jeju-do": (0, 26, "middle"),
}


def project_latlon(lat: float, lon: float) -> tuple[float, float]:
    x = (lon - _MAP_LON0) * _MAP_COS * _MAP_K + _MAP_PAD
    y = (_MAP_LAT1 - lat) * _MAP_K + _MAP_PAD
    return round(x, 1), round(y, 1)


def _map_value_text(value: float | None, measured: bool) -> str:
    if not measured or value is None:
        return "측정 전"
    return f"{value:.1f}"


def korea_map_svg(
    spots,
    *,
    category: str,
    selected_slug: str | None = None,
    base_path: str = "/",
    province_shapes: list[dict] | None = None,
) -> str:
    """17개 시·도 사각지대 히트맵 + 시·군·구 마커. JavaScript 없이 첫 GET HTML에 바로 그린다.

    spots: blindspot.RegionSpot 목록(측정 전 시·도 포함). 값이 없는 지역은 `bs-na`(회색).
    각 지역은 `/` 로 가는 링크(`?category=…&region=slug#blind-spot-map`)라 JS 없이도 지역을 바꿀 수 있다.
    """
    from .korea_map import PROVINCE_SHAPES
    from ..insight.blindspot import PROVINCE_SHORT, heat_label

    shapes = province_shapes or PROVINCE_SHAPES
    by_slug = {s.slug: s for s in spots}
    # 시·도별 측정된 시·군·구 평균(시·도 자체 측정이 없을 때만 사용)
    child_vals: dict[str, list[float]] = {}
    for s in spots:
        if s.level != "sido" and s.measured and s.parent_slug and s.blind_spot_index is not None:
            child_vals.setdefault(s.parent_slug, []).append(s.blind_spot_index)

    def region_state(pslug: str):
        sp = by_slug.get(pslug)
        if sp is not None and sp.measured and sp.blind_spot_index is not None:
            return sp.measured, sp.blind_spot_index, sp.heat, "own"
        if child_vals.get(pslug):
            vals = child_vals[pslug]
            avg = round(sum(vals) / len(vals), 1)
            heat = 0 if avg < 10 else 1 if avg < 20 else 2 if avg < 30 else 3 if avg < 40 else 4
            return True, avg, heat, "child"
        return False, None, 0, "none"

    parts: list[str] = [
        f'<svg class="chart korea-map" viewBox="0 0 500 540" role="img" '
        f'aria-label="대한민국 시·도 AI 사각지대 히트맵 — 6개 AI 표면이 빼먹은 지역" '
        f'xmlns="http://www.w3.org/2000/svg" data-map-category="{_esc(category)}">',
        '<g class="map-shapes">',
    ]

    # 1) 시·도 polygon
    for shape in shapes:
        pslug = shape["slug"]
        name = PROVINCE_SHORT.get(pslug) or shape.get("name") or pslug
        measured, value, heat, kind = region_state(pslug)
        cls = f"bs-{heat}" if measured else "bs-na"
        if selected_slug == pslug:
            cls += " is-selected"
        title = f"{shape.get('name') or name} · 사각지대 지수 {_map_value_text(value, measured)}" + (
            " (시·군·구 평균)" if kind == "child" else ""
        )
        href = f"{base_path}?category={_esc(category)}&amp;region={_esc(pslug)}#blind-spot-map"
        parts.append(
            f'<a class="map-region {cls}" data-region="{_esc(pslug)}" data-heat="{heat if measured else -1}" '
            f'href="{href}" aria-label="{_esc(title)}">'
            f'<path class="map-shape" d="{shape["d"]}"><title>{_esc(title)}</title></path></a>'
        )

    # 2) 중심 마커 + 라벨 (작은 시·도도 누를 수 있게)
    parts.append("</g>")
    parts.append('<g class="map-markers">')
    for shape in shapes:
        pslug = shape["slug"]
        name = PROVINCE_SHORT.get(pslug) or shape.get("name") or pslug
        measured, value, heat, kind = region_state(pslug)
        cls = f"bs-{heat}" if measured else "bs-na"
        if selected_slug == pslug:
            cls += " is-selected"
        cx, cy = shape["cx"], shape["cy"]
        dx, dy, anchor = _MAP_LABEL_POS.get(pslug, (0, -10, "middle"))
        lx, ly = cx + dx, cy + dy
        href = f"{base_path}?category={_esc(category)}&amp;region={_esc(pslug)}#blind-spot-map"
        val_text = _map_value_text(value, measured)
        parts.append(
            f'<a class="map-marker {cls}" data-region="{_esc(pslug)}" data-heat="{heat if measured else -1}" href="{href}">'
            f'<circle class="map-dot" cx="{cx}" cy="{cy}" r="5.2"/>'
            f'<text class="map-label" x="{lx}" y="{ly}" text-anchor="{anchor}">{_esc(name)}</text>'
            f'<text class="map-value" x="{lx}" y="{ly + 11}" text-anchor="{anchor}">{_esc(val_text)}</text>'
            f"</a>"
        )

    # 3) 시·군·구 스팟 마커(예: 포항시) — 시·도 위에 별도 원
    for s in spots:
        if s.level == "sido" or not s.measured or s.lat is None or s.lon is None:
            continue
        x, y = project_latlon(s.lat, s.lon)
        cls = f"bs-{s.heat}" + (" is-selected" if selected_slug == s.slug else "")
        href = f"{base_path}?category={_esc(category)}&amp;region={_esc(s.slug)}#blind-spot-map"
        title = f"{s.name_ko} · 사각지대 지수 {_map_value_text(s.blind_spot_index, True)}"
        parts.append(
            f'<a class="map-city {cls}" data-region="{_esc(s.slug)}" data-heat="{s.heat}" href="{href}" aria-label="{_esc(title)}">'
            f'<circle class="map-city-dot" cx="{x}" cy="{y}" r="6.4"><title>{_esc(title)}</title></circle>'
            f'<text class="map-city-label" x="{x + 9}" y="{y + 3.5}">{_esc(s.name_ko)}</text>'
            f"</a>"
        )
    parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)


def heat_legend_html() -> str:
    """지도 범례 — 사각지대 지수 5단계."""
    rows = [
        ("bs-0", "0~10", "AI 만장일치"),
        ("bs-1", "10~20", "옅은 사각지대"),
        ("bs-2", "20~30", "주의"),
        ("bs-3", "30~40", "사각지대"),
        ("bs-4", "40+", "깊은 사각지대"),
        ("bs-na", "—", "측정 전"),
    ]
    items = "".join(
        f'<li><span class="legend-swatch {cls}" aria-hidden="true"></span>'
        f'<span class="legend-range">{_esc(rng)}</span> {_esc(label)}</li>'
        for cls, rng, label in rows
    )
    return f'<ul class="map-legend" aria-label="사각지대 지수 범례">{items}</ul>'
