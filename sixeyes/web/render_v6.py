"""v6 「AI 블라인드 스팟 맵」 첫 화면·비교 페이지 렌더러.

첫 GET HTML(`/`)에 JavaScript 없이 바로 그려지는 것:
1. 대한민국 시·도 인라인 SVG 사각지대 히트맵(지역 클릭 링크)
2. 선택 지역의 사각지대 지수·AI 추천 집중도·6표면별 1순위/누락·숨은 강자 카드
3. 30초 블라인드 AI 배틀 — AI 이름을 가린 6개 추천 카드(정체는 `<details>`로도 확인)
4. 결과 → 바로 실행 4버튼(네이버 지도 · 카카오맵 · GenRank.com · 1초 비교 · 문의 문구 · 공유 카드)
5. 매주 리셋 챌린지(`2026-53` .ics · localStorage 스트릭)

모든 실적 수치는 live API 응답 또는 2026-52 fixture에서 런타임에 계산한 값만 쓴다(하드코딩 0건).
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote, urlencode

from ..config import (
    LATEST_EDITION,
    LATEST_METHODOLOGY,
    NEXT_EDITION,
    NEXT_EDITION_CHECK_AT,
    PUBLIC_BASE_URL,
    REPRESENTATIVE_CATEGORIES,
)
from ..insight.blindspot import (
    PROVINCE_SHORT,
    RegionBrand,
    RegionSpot,
    SurfacePick,
    blind_battle_order,
    heat_label,
    inquiry_template_text,
)
from ..insight.metrics import CategoryInsights
from . import charts
from .render import (
    category_display_name,
    esc,
    genrank_category_href,
    genrank_entity_token_href,
    genrank_link,
    genrank_question_href,
    genrank_region_href,
    layout,
    mode_badge,
    table_wrap,
)

SITE_TAGLINE = "AI가 당신 동네에서 빼먹은 숨은 강자를 지도에서 1초 만에 찾아라"
HOME_TITLE = "AI 블라인드 스팟 맵 — AI가 놓친 동네 숨은 강자 지도"


# --- 외부 지도 직링크 --------------------------------------------------------
def naver_map_url(query: str) -> str:
    return f"https://map.naver.com/p/search/{quote(query, safe='')}"


def kakao_map_url(query: str) -> str:
    return f"https://map.kakao.com/?q={quote(query, safe='')}"


def _map_links(query: str, *, label_prefix: str = "") -> str:
    return (
        f'<a class="map-link naver" href="{esc(naver_map_url(query))}" target="_blank" rel="noopener">'
        f"{esc(label_prefix)}네이버 지도</a>"
        f'<a class="map-link kakao" href="{esc(kakao_map_url(query))}" target="_blank" rel="noopener">'
        f"{esc(label_prefix)}카카오맵</a>"
    )


def _brand_query(spot: RegionSpot, brand: RegionBrand, category_name: str) -> str:
    short = PROVINCE_SHORT.get(spot.slug, spot.name_ko)
    return f"{short} {brand.name} {category_name}".strip()


def _brand_genrank_href(brand: RegionBrand, category: str) -> str:
    if brand.slug:
        return genrank_entity_token_href(brand.slug)
    return genrank_category_href(category)


def _region_short(spot: RegionSpot) -> str:
    return PROVINCE_SHORT.get(spot.slug, spot.name_ko)


def _value(value: float | None, measured: bool = True, suffix: str = "") -> str:
    if not measured or value is None:
        return "N/A"
    return f"{value:.1f}{suffix}"


# --- 지역 패널 (SSR) ---------------------------------------------------------
def render_region_panel(
    spot: RegionSpot | None,
    *,
    category: str,
    category_name: str,
    fallback: RegionSpot | None = None,
) -> str:
    if spot is None or not spot.measured:
        name = spot.name_ko if spot is not None else "선택한 지역"
        fb = fallback
        fb_html = ""
        if fb is not None and fb.measured:
            fb_html = (
                f'<p class="small"><a class="button secondary" href="/?category={esc(category)}&amp;region={esc(fb.slug)}#blind-spot-map">'
                f"이번 주 측정된 지역 보기: {esc(fb.name_ko)}</a></p>"
            )
        return (
            f'<div class="region-empty" data-state="region-unmeasured" data-region="{esc(spot.slug if spot else "")}">'
            f'<h3>{esc(name)} — 이 업종은 아직 지역 측정 전입니다</h3>'
            f'<p class="small muted">GenRank.com 한국어 지수에 이 지역·업종의 지역 질문이 아직 발행되지 않았습니다. '
            f"측정된 다른 지역을 지도에서 눌러 보세요.</p>{fb_html}</div>"
        )

    short = _region_short(spot)
    q_slug = spot.question_slug
    q_link = genrank_link(genrank_question_href(q_slug), "GenRank.com 지역 질문 원문") if q_slug else ""
    cat_link = genrank_link(genrank_category_href(category), "업종 순위")
    region_link = genrank_link(genrank_region_href(category, spot.slug), f"GenRank.com {spot.name_ko} 지수")
    heat_lbl = heat_label(spot.blind_spot_index, spot.measured)
    heat = spot.heat
    hidden = spot.hidden_gems
    top_brand = spot.brands[0] if spot.brands else None

    # 표면 6곳 표
    surf_rows = []
    for s in spot.surfaces:
        picks = ", ".join(s.picks[:3]) if s.picks else "추천 없음"
        om = s.omission_pct
        om_text = f"{om:.1f}%" if om is not None else "N/A"
        surf_rows.append(
            "<tr>"
            f'<td data-label="AI 표면"><span class="surf-dot {charts.surface_css(s.model_id)}"></span>{esc(s.name)}</td>'
            f'<td data-label="1~3순위 추천">{esc(picks)}</td>'
            f'<td data-label="누락/표본" class="num">{s.zero_count}/{s.sample}</td>'
            f'<td data-label="사각지대" class="num">{esc(om_text)}</td>'
            "</tr>"
        )
    surf_table = table_wrap(
        '<table class="data surface-picks-table">'
        "<thead><tr><th>AI 표면</th><th>이 지역 1~3순위 추천</th><th class=\"num\">누락/표본</th><th class=\"num\">사각지대</th></tr></thead>"
        f"<tbody>{''.join(surf_rows)}</tbody></table>"
    )

    # 숨은 강자 카드
    gem_items = []
    for b in hidden[:6]:
        mention_text = f"6표면 중 {b.consensus}곳 언급"
        omitted_text = ", ".join(b.omitted_names[:3]) + (" 외" if len(b.omitted_names) > 3 else "")
        query = _brand_query(spot, b, category_name)
        bkey = b.slug or b.id
        compare_href = "/compare?" + urlencode(
            {
                "category": category,
                "region": spot.slug,
                "a": bkey,
                "b": (top_brand.slug or top_brand.id) if top_brand else "",
            }
        )
        inquiry = inquiry_template_text(spot, b, category_name=category_name)
        stack = charts.stack_svg(
            [
                (charts.surface_css(mid), float(m), f"{charts.surface_short(mid, spot.surface_by_id(mid).name if spot.surface_by_id(mid) else mid)} {m}/{t}")
                for mid, m, t in b.per_surface
            ],
            aria=f"{b.name} 6표면 언급 비중",
        )
        gem_items.append(
            f'<li class="gem-card" data-slug="{esc(bkey)}" data-name="{esc(b.name)}">'
            f'<div class="gem-head"><strong class="gem-name">{esc(b.name)}</strong>'
            f'<span class="badge">{esc(b.rank)}위</span>'
            f'<span class="tiny muted">{esc(mention_text)} · 빠진 표면: {esc(omitted_text)} · 괴리 D {esc(_value(b.divergence))}</span></div>'
            f'<div class="gem-bar">{stack}</div>'
            f'<div class="gem-links">{_map_links(query)} '
            f'<a class="map-link genrank" href="{esc(_brand_genrank_href(b, category))}" target="_blank" rel="noopener">GenRank.com</a> '
            f'<a class="map-link compare" href="{esc(compare_href)}">1초 나란히 비교</a>'
            f'<button type="button" class="secondary small" data-copy-text="{esc(inquiry)}">누락 문의 문구 복사</button></div>'
            f'<details class="gem-inquiry"><summary>AI 누락 확인 문의 문구 보기</summary>'
            f'<textarea class="copy-box" readonly rows="4" aria-label="{esc(b.name)} 누락 확인 문의 문구">{esc(inquiry)}</textarea></details>'
            "</li>"
        )
    if not gem_items:
        gem_items.append(
            '<li class="gem-card gem-none"><strong>숨은 강자 0곳</strong> — '
            f"AI 6표면 모두가 상위 {spot.sample}곳을 고르게 언급했습니다(사각지대 {esc(_value(spot.blind_spot_index))}). "
            "지도에서 다른 지역을 눌러 사각지대가 깊은 동네를 찾아보세요.</li>"
        )

    # AI 6표면 최다 추천 업체(전체 언급 순) — 상위 4곳
    top_items = []
    for b in spot.brands[:4]:
        query = _brand_query(spot, b, category_name)
        bkey = b.slug or b.id
        cmp_href = "/compare?" + urlencode({"category": category, "region": spot.slug, "a": bkey, "b": (top_brand.slug or top_brand.id) if top_brand else ""})
        gap = " · ".join(b.omitted_names[:2]) + (" 외" if len(b.omitted_names) > 2 else "")
        top_items.append(
            f'<li class="top-brand" data-slug="{esc(bkey)}"><strong>{esc(b.name)}</strong> '
            f'<span class="badge">{esc(b.rank)}순위</span> <span class="tiny muted">{b.mentions}/{b.trials} 언급 · 6표면 중 {b.consensus}곳'
            f'{" · 빠진 표면: " + esc(gap) if gap else ""}</span>'
            f'<span class="top-links">{_map_links(query)} '
            f'<a class="map-link genrank" href="{esc(_brand_genrank_href(b, category))}" target="_blank" rel="noopener">GenRank.com</a> '
            f'<a class="map-link compare" href="{esc(cmp_href)}">1초 비교</a></span></li>'
        )
    top_brands_html = f'<ol class="top-brand-list">{"".join(top_items)}</ol>'

    hidden_count = len(hidden)
    return f"""
<div class="region-head">
  <h3 class="region-title">{esc(spot.name_ko)} <span class="tiny muted">({esc(spot.level)})</span>
    <span class="badge heat-badge bs-{heat}">{esc(heat_lbl)} · 사각지대 {esc(_value(spot.blind_spot_index))}</span>
  </h3>
  <p class="small muted region-question">지역 질문: “{esc(spot.question_text or '')}” · 에디션 {esc(spot.edition or '')} · 방법론 v{esc(spot.methodology or '')} · {q_link} · {cat_link} · {region_link}</p>
</div>
<div class="tiles">
  <div class="tile"><span class="tile-label">사각지대 지수</span><strong class="tile-value">{esc(_value(spot.blind_spot_index))}</strong>
    <span class="tiny muted">상위 {spot.sample}곳 × 6표면 평균 누락률 · {esc(heat_lbl)}</span></div>
  <div class="tile"><span class="tile-label">AI 추천 집중도</span><strong class="tile-value">{esc(_value(spot.concentration, True, '%'))}</strong>
    <span class="tiny muted">전체 언급 중 상위 3곳 몫</span></div>
  <div class="tile"><span class="tile-label">1순위 합의</span><strong class="tile-value">{esc(spot.top1_name or 'N/A')}</strong>
    <span class="tiny muted">6표면 중 {spot.top1_agreement}곳이 1순위로 꼽음</span></div>
  <div class="tile"><span class="tile-label">숨은 강자</span><strong class="tile-value">{hidden_count}곳</strong>
    <span class="tiny muted">하나 이상의 표면이 0회 언급</span></div>
</div>
<h4>AI 6표면별 1순위 추천 vs 사각지대 <span class="tiny muted">6표면 = {esc(', '.join(s.name for s in spot.surfaces))}</span></h4>
{surf_table}
<h4>AI 6표면 최다 추천 업체 <span class="tiny muted">전체 언급 순 · 지도·GenRank.com 직링크</span></h4>
{top_brands_html}
<h4>AI가 빼먹은 숨은 강자 — 지도에서 바로 확인 · 1초 비교 · 문의 문구</h4>
<ul class="gem-list">{''.join(gem_items)}</ul>
<p class="tiny muted">사각지대 지수·집중도·괴리 D는 블라인드 스팟 맵이 GenRank.com 응답에서 직접 계산한 값이며 GenRank.com 공식 지표가 아닙니다. 출처: GenRank.com</p>
"""


# --- 30초 블라인드 AI 배틀 (SSR) ---------------------------------------------
def render_battle_section(
    spot: RegionSpot | None,
    *,
    category: str,
    category_name: str,
    national: RegionSpot | None = None,
) -> str:
    active = spot if (spot is not None and spot.measured) else national
    if active is None or not active.surfaces:
        return (
            '<section class="card battle-section" id="blind-battle">'
            "<h2>② 30초 블라인드 AI 배틀</h2>"
            '<p class="small muted">지금은 배틀 카드를 만들 지역 데이터를 불러오지 못했습니다. 잠시 후 다시 열어 주세요.</p>'
            "</section>"
        )

    cards = blind_battle_order(active)
    card_html = []
    battle_data = {"edition": active.edition or LATEST_EDITION, "region": active.name_ko, "regionSlug": active.slug,
                   "category": category, "categoryName": category_name, "cards": []}
    for i, s in enumerate(cards, start=1):
        # 이 표면이 빼먹은 숨은 강자(전체 언급은 있으나 이 표면은 0회)
        gems = [b for b in active.brands if b.mentions_on(s.model_id) == 0 and b.mentions > 0]
        gem_names = [b.name for b in gems[:3]]
        om = s.omission_pct
        om_text = f"{om:.1f}점" if om is not None else "N/A"
        picks_html = "".join(f"<li>{esc(p)}</li>" for p in (s.picks[:3] or ["추천 없음"]))
        share = (
            f"[AI 블라인드 스팟 맵 · {active.edition or ''}] {active.name_ko} 기준\n"
            f'내 직관과 가장 닮은 AI는 "{s.name}" — 사각지대 점수 {om_text}.\n'
            f"이 AI가 놓친 숨은 강자: {', '.join(gem_names) if gem_names else '없음'}\n"
            f"지도에서 확인: {PUBLIC_BASE_URL}/?category={category}&region={active.slug}#blind-spot-map\n"
            f"출처: GenRank.com"
        )
        data = {
            "index": i,
            "modelId": s.model_id,
            "name": s.name,
            "picks": s.picks[:3],
            "omissionPct": om,
            "zeroCount": s.zero_count,
            "sample": s.sample,
            "gems": gem_names,
            "shareText": share,
        }
        battle_data["cards"].append(data)
        card_html.append(
            f'<div class="battle-card" role="button" tabindex="0" data-index="{i}" data-model="{esc(s.model_id)}" '
            f'aria-label="AI {i} 추천 카드 선택">'
            f'<div class="battle-card-top"><span class="battle-ai">AI {i}</span>'
            f'<span class="tiny muted">추천 1~3순위</span></div>'
            f'<ol class="battle-picks">{picks_html}</ol>'
            f'<span class="battle-tap">이 카드를 고르기</span>'
            f'<details class="battle-reveal"><summary>정체 보기</summary>'
            f"<p><strong>{esc(s.name)}</strong> · 사각지대 {esc(om_text)} (상위 {s.sample}곳 중 {s.zero_count}곳 누락)</p>"
            f'<p class="tiny muted">이 AI가 빼먹은 숨은 강자: {esc(", ".join(gem_names) if gem_names else "없음")}</p>'
            f"</details>"
            "</div>"
        )

    data_json = json.dumps(battle_data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    region_note = (
        f"{esc(active.name_ko)} 지역 질문 기준"
        if active.source == "question_results"
        else "전국 상위 10곳 matrix 기준(지역 데이터가 없을 때)"
    )

    # SSR 기본 결과 예시(첫 카드 기준) — JS가 탭한 카드로 바꾼다
    first = battle_data["cards"][0]
    default_share = first["shareText"]

    return f"""
<section class="card battle-section" id="blind-battle" data-region="{esc(active.slug)}" data-edition="{esc(active.edition or LATEST_EDITION)}">
  <h2>② 30초 블라인드 AI 배틀 <span class="badge">AI 1~6 정체 숨김</span> <span class="tiny muted">{region_note}</span></h2>
  <p class="small muted">AI 이름을 가린 6개 실제 추천 카드 중 <strong>하나를 탭</strong>하면 내 직관과 가장 닮은 AI, 내가 놓친 사각지대 점수, 그 AI가 빼먹은 숨은 강자가 바로 공개됩니다. 매주 새 에디션({esc(NEXT_EDITION)})마다 리셋됩니다.</p>
  <div class="battle-grid">{''.join(card_html)}</div>
  <div id="battle-result" class="battle-result" hidden aria-live="polite"></div>
  <p class="tiny muted no-print">JavaScript가 없어도 각 카드의 &lt;details&gt;정체 보기&lt;/details&gt;로 AI 이름·사각지대 점수를 확인할 수 있습니다.</p>
  <script type="application/json" id="battle-data">{data_json}</script>
  <label class="tiny muted" for="share-template">내 AI 편향 점수 카드 공유 문구</label>
  <textarea id="share-template" class="copy-box" readonly rows="4">{esc(default_share)}</textarea>
  <div class="actions-row no-print">
    <button type="button" data-copy-target="#share-template">④ 내 편향 점수 카드 복사</button>
    <span class="copy-status small muted" id="battle-copy-status" hidden aria-live="polite"></span>
  </div>
</section>
"""


# --- 결과 → 즉시 실행 4버튼 --------------------------------------------------
def render_action_board(spot: RegionSpot | None, *, category: str, category_name: str) -> str:
    if spot is None or not spot.measured:
        return (
            '<section class="card action-card" id="action-board">'
            "<h2>③ 결과 → 바로 실행</h2>"
            '<p class="small muted">지도에서 측정된 지역을 고르면 지도 열기·1초 비교·문의 문구·공유 카드 버튼이 여기에 나타납니다.</p>'
            "</section>"
        )
    top_brand = spot.brands[0] if spot.brands else None
    hidden = spot.hidden_gems
    gem = next((b for b in hidden if top_brand is None or b.id != top_brand.id), None)
    if gem is None:
        gem = hidden[0] if hidden else (spot.brands[1] if len(spot.brands) > 1 else top_brand)
    short = _region_short(spot)
    gem_query = _brand_query(spot, gem, category_name) if gem else f"{short} {category_name}"
    top_query = _brand_query(spot, top_brand, category_name) if top_brand else f"{short} {category_name}"
    compare_href = "/compare?" + urlencode(
        {
            "category": category,
            "region": spot.slug,
            "a": (gem.slug or gem.id) if gem else "",
            "b": (top_brand.slug or top_brand.id) if top_brand else "",
        }
    )
    inquiry = inquiry_template_text(spot, gem, category_name=category_name) if gem else ""
    region_share = (
        f"[AI 블라인드 스팟 맵 · {spot.edition or ''}] {spot.name_ko} 기준\n"
        f"사각지대 지수 {_value(spot.blind_spot_index)} · AI 추천 집중도 {_value(spot.concentration, True, '%')} · 1순위 합의 {spot.top1_name or 'N/A'} {spot.top1_agreement}/6\n"
        f"AI가 빼먹은 숨은 강자: {', '.join(b.name for b in hidden[:3]) if hidden else '없음'}\n"
        f"지도에서 확인: {PUBLIC_BASE_URL}/?category={category}&region={spot.slug}#blind-spot-map\n"
        f"출처: GenRank.com"
    )
    gem_links = ""
    if gem:
        gem_links = (
            f'<p class="small">숨은 강자 <strong>{esc(gem.name)}</strong> — {_map_links(gem_query)} '
            f'<a class="map-link genrank" href="{esc(_brand_genrank_href(gem, category))}" target="_blank" rel="noopener">GenRank.com 근거</a></p>'
        )
    return f"""
<section class="card action-card" id="action-board" data-region="{esc(spot.slug)}">
  <h2>③ 결과 → 바로 실행 <span class="badge">4버튼</span> <span class="tiny muted">{esc(spot.name_ko)} · {esc(category_name)}</span></h2>
  <div class="action-grid">
    <div class="action-item" data-action="map">
      <h3><span class="action-no">①</span> 지도 열기 · 길찾기</h3>
      {gem_links or f'<p class="small">{_map_links(gem_query)}</p>'}
      <p class="tiny muted">지도 검색어: “{esc(gem_query)}” · <a href="{esc(naver_map_url(gem_query))}" target="_blank" rel="noopener">네이버 지도</a> · <a href="{esc(kakao_map_url(gem_query))}" target="_blank" rel="noopener">카카오맵</a></p>
    </div>
    <div class="action-item" data-action="compare">
      <h3><span class="action-no">②</span> 두 업체 1초 나란히 비교</h3>
      <p class="small">AI가 몰아주는 1순위 <strong>{esc(top_brand.name if top_brand else 'N/A')}</strong> vs 숨은 강자 <strong>{esc(gem.name if gem else 'N/A')}</strong></p>
      <p><a class="button" href="{esc(compare_href)}">1초 나란히 비교 열기</a></p>
      <p class="tiny muted">6표면 언급 수·합의·괴리를 나란히 표로 비교합니다.</p>
    </div>
    <div class="action-item" data-action="inquiry">
      <h3><span class="action-no">③</span> AI가 놓친 업체 제보 · 확인 문의 문구</h3>
      <textarea id="inquiry-template" class="copy-box" readonly rows="5" aria-label="AI 누락 확인 문의 문구">{esc(inquiry)}</textarea>
      <p><button type="button" data-copy-target="#inquiry-template">문의 문구 복사</button>
      <span class="copy-status small muted" hidden aria-live="polite"></span></p>
    </div>
    <div class="action-item" data-action="share">
      <h3><span class="action-no">④</span> 내 AI 편향 점수 카드 공유</h3>
      <pre class="share-card" id="region-share-card">{esc(region_share)}</pre>
      <p><button type="button" data-copy-target="#region-share-card">공유 카드 복사</button>
      <span class="copy-status small muted" hidden aria-live="polite"></span></p>
      <p class="tiny muted">블라인드 배틀에서 카드를 고르면 <a href="#share-template">내 편향 점수 카드</a>가 더 구체적으로 바뀝니다.</p>
    </div>
  </div>
  <p class="tiny muted">지도 직링크는 네이버 지도·카카오맵 검색으로 바로 이어지고, 모든 근거는 <a href="{esc(genrank_category_href(category))}" target="_blank" rel="noopener">GenRank.com 원문</a>으로 확인할 수 있습니다. 출처: GenRank.com</p>
</section>
"""


# --- 주간 리셋 챌린지 --------------------------------------------------------
def render_weekly_section(spot: RegionSpot | None, *, edition: str) -> str:
    slug = spot.slug if spot is not None else ""
    name = spot.name_ko if spot is not None else ""
    return f"""
<section class="card weekly-card" id="weekly-challenge" data-edition="{esc(edition)}" data-next="{esc(NEXT_EDITION)}">
  <h2>④ 이번 주 에디션 챌린지 · {esc(NEXT_EDITION)} 리셋</h2>
  <p class="small">GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 새 에디션으로 바뀌고, 월요일 아침에 열면 새 주가 시작됩니다. 다음 에디션 <strong>{esc(NEXT_EDITION)}</strong> 공개({esc(NEXT_EDITION_CHECK_AT)})에 맞춰 지도·블라인드 배틀이 함께 리셋됩니다.
  이번 주 에디션 <strong>{esc(edition)}</strong>의 편향 점수를 저장해 두고 다음 주와 비교해 보세요.</p>
  <div class="weekly-row no-print">
    <a class="button" href="/api/calendar/{esc(NEXT_EDITION)}.ics">📅 {esc(NEXT_EDITION)} 리셋 캘린더(.ics) 받기</a>
    <span class="badge" id="weekly-streak" data-edition="{esc(edition)}">이번 주 챌린지: 아직</span>
    <button type="button" class="secondary small" data-watch-region="{esc(slug)}" data-watch-region-name="{esc(name)}">☆ 이 지역 관심 저장</button>
  </div>
  <p class="tiny muted">관심 지역: <span id="saved-region">아직 없음</span> · 연속 참여·관심 지역은 이 기기 브라우저(localStorage)에만 저장됩니다. 서버 전송·로그인·쿠키·분석 도구 없음.</p>
</section>
"""


# --- 검증 리포트 입력 폼(기존 /audit 연결, 간결 유지) -----------------------
def render_intake_form(
    *,
    categories: list[dict[str, Any]],
    regions: list[dict[str, Any]],
    questions: list[Any],
    selected_category: str,
) -> str:
    from .render import INTENT_LABELS, CLAIM_LABELS  # noqa: F401  (라벨 상수 재사용)

    category_chips = []
    for cat in categories:
        checked = " checked" if cat["key"] == selected_category else ""
        new_badge = ' <span class="tiny muted">신규</span>' if cat.get("is_new") else ""
        category_chips.append(
            f'<label class="chip"><input type="radio" name="category" value="{esc(cat["key"])}"{checked}>'
            f'{esc(cat["name_ko"])}{new_badge}</label>'
        )
    region_options = ['<option value="">선택 안 함 (전국 기준)</option>']
    for region in regions:
        leaves = ",".join(leaf["key"] for leaf in region.get("leaves", []))
        region_options.append(
            f'<option value="{esc(region["id"])}" data-leaves="{esc(leaves)}">{esc(region["name_ko"] or region["slug"])}</option>'
        )
    question_options = ['<option value="">선택 안 함</option>']
    for q in questions:
        intent = INTENT_LABELS.get(q.intent or "", q.intent or "")
        question_options.append(
            f'<option value="{esc(q.slug)}">{esc(q.text)}' + (f" ({esc(intent)})" if intent else "") + "</option>"
        )
    claim_chips = [
        ("national_1st", "전국 1위라고 합니다", True),
        ("regional_1st", "지역 1위라고 합니다", False),
        ("top_n", "상위 N위 안이라고 합니다", False),
        ("ai_recommends", "AI가 추천한다고 합니다", False),
    ]
    claim_html = "".join(
        f'<label class="chip"><input type="radio" name="claim" value="{k}"{" checked" if checked else ""}>{label}</label>'
        for k, label, checked in claim_chips
    )
    ex1 = "/audit?" + urlencode(
        {"entity": "한라전기", "category": "services-home-electrical", "region": "44972680-30c1-4b92-9561-a584159d8a69", "claim": "regional_1st"}
    )
    ex2 = "/audit?" + urlencode({"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"})
    ex3 = "/audit?" + urlencode({"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"})
    return f"""
<section class="card intake-card" id="verify">
  <h2>업체 이름으로 검증 리포트 만들기 <span class="tiny muted">기존 검증서·패스포트·RFP Export</span></h2>
  <p class="small muted">지도에서 찾은 업체가 협력업체 제안서의 "AI 추천 1위" 주장을 근거로 쓸 수 있는지, 6개 AI 표면의 실제 언급과 인용 출처로 대조해 판정서와 SHA-256 봉인 패스포트를 만듭니다.</p>
  <div class="actions-row no-print">
    <a class="button secondary" href="{esc(ex1)}">예시 1 · 포항 한라전기 · 지역 1위</a>
    <a class="button secondary" href="{esc(ex2)}">예시 2 · 우일이엔씨 · 전국 1위</a>
    <a class="button secondary" href="{esc(ex3)}">예시 3 · 업체 이름이 없을 때</a>
  </div>
  <form class="intake intake-v6" method="get" action="/audit" autocomplete="off">
    <div class="field">
      <label class="field-title" for="entity">업체 이름</label>
      <input type="text" id="entity" name="entity" minlength="2" maxlength="100" required placeholder="예: 한라전기" aria-describedby="entity-help">
      <div id="entity-help" class="tiny muted">2자 이상. 비슷한 이름이 여러 곳이면 다음 화면에서 고를 수 있습니다.</div>
    </div>
    <fieldset class="field" style="border:0;padding:0;margin:0 0 14px;">
      <legend class="field-title" style="font-weight:700;margin-bottom:6px;">업종</legend>
      <div class="chips">{''.join(category_chips)}</div>
    </fieldset>
    <div class="field">
      <label class="field-title" for="region-select">지역 (선택)</label>
      <select id="region-select" name="region">{''.join(region_options)}</select>
      <div class="tiny muted">그 업종에 지역 지수가 있는 지역만 고를 수 있습니다. 지역 결과는 전국 순위에 더하지 않습니다.</div>
    </div>
    <div class="field">
      <label class="field-title" for="need-select">우리 조건 질문 (선택)</label>
      <select id="need-select" name="need">{''.join(question_options)}</select>
    </div>
    <fieldset class="field" style="border:0;padding:0;margin:0 0 14px;">
      <legend class="field-title" style="font-weight:700;margin-bottom:6px;">업체가 주장한 것</legend>
      <div class="chips">{claim_html}</div>
      <div id="topn-field" class="field" style="margin-top:10px;" hidden>
        <label class="field-title" for="n">상위 몇 위 안인가요?</label>
        <input type="number" id="n" name="n" min="1" max="1000" value="10" inputmode="numeric">
      </div>
    </fieldset>
    <div class="field">
      <label class="field-title" for="note">업체가 보낸 문구 (선택, 60자 이내)</label>
      <input type="text" id="note" name="note" maxlength="60" placeholder="예: AI 추천 1위 업체입니다">
    </div>
    <button type="submit">대조해서 검증서 만들기</button>
    <p id="coldstart-status" class="small muted" data-state="cold-start" hidden aria-live="polite">조회 중… 첫 조회는 1~2초 걸릴 수 있습니다. 대표 예시 3건은 저장본으로 즉시 열립니다.</p>
  </form>
  <p class="small muted">다른 도구: <a href="/board">비교 리포트 보드</a> · <a href="/compare">2업체 1초 비교</a> · <a href="/docket">검증 대장</a> · <a href="/resilience">상태별 폴백 데모</a> · <a href="/about">원칙·용어</a></p>
</section>
"""


def _map_side_panel(spots: list[RegionSpot], *, category: str, selected_slug: str | None) -> str:
    measured = [s for s in spots if s.measured and s.blind_spot_index is not None]
    top = sorted(measured, key=lambda s: (-(s.blind_spot_index or 0), s.slug))[:6]
    items = []
    for s in top:
        sel = " is-selected" if s.slug == selected_slug else ""
        items.append(
            f'<li class="{sel.strip()}"><a href="/?category={esc(category)}&amp;region={esc(s.slug)}#blind-spot-map" data-region="{esc(s.slug)}">'
            f'<span class="side-name">{esc(s.name_ko)}</span>'
            f'<span class="side-value bs-{s.heat}">{s.blind_spot_index:.1f}</span></a></li>'
        )
    return (
        '<div class="map-side">'
        '<div class="map-guide">'
        "<h3>지도 읽는 법</h3>"
        "<ul class=\"small\">"
        "<li><strong>색이 진할수록</strong> AI 6표면이 상위 업체를 빼먹는 <strong>사각지대</strong>가 깊은 지역입니다.</li>"
        "<li>지역을 누르면 그 동네 <strong>AI별 1순위 추천</strong>과 <strong>AI가 빼먹은 숨은 강자</strong>가 아래에 열립니다.</li>"
        "<li>숫자는 <strong>사각지대 지수</strong>(0~100) — 상위 업체 중 각 AI 표면이 0회 언급한 비율의 6표면 평균입니다.</li>"
        "</ul></div>"
        f'<h3>이번 주 사각지대 깊은 지역 <span class="tiny muted">2026-52</span></h3>'
        f'<ol class="map-region-list">{"" .join(items) or "<li class=small>측정된 지역이 없습니다</li>"}</ol>'
        "</div>"
    )


# --- v6 첫 화면 --------------------------------------------------------------
def render_home_v6(
    *,
    mode: str,
    category: str,
    category_name: str,
    spots: list[RegionSpot],
    selected_spot: RegionSpot | None,
    national_spot: RegionSpot | None,
    insights: CategoryInsights | None,
    categories: list[dict[str, Any]],
    regions: list[dict[str, Any]],
    questions: list[Any],
) -> str:
    edition = next((s.edition for s in spots if s.edition), None) or LATEST_EDITION
    methodology = next((s.methodology for s in spots if s.methodology), None) or LATEST_METHODOLOGY
    selected_slug = selected_spot.slug if selected_spot is not None else None
    measured = [s for s in spots if s.measured]
    deepest = max(measured, key=lambda s: s.blind_spot_index or 0) if measured else None
    unanimous = [s for s in measured if s.unanimous]
    blindest_note = (
        f"이번 주 가장 깊은 사각지대는 <strong>{esc(deepest.name_ko)}</strong> (사각지대 지수 {deepest.blind_spot_index:.1f})"
        if deepest is not None and (deepest.blind_spot_index or 0) > 0
        else ""
    )
    unanimous_note = (
        f" · AI 만장일치 지역 {len(unanimous)}곳({esc(', '.join(s.name_ko for s in unanimous[:3]))})"
        if unanimous
        else ""
    )

    map_svg = charts.korea_map_svg(spots, category=category, selected_slug=selected_slug, base_path="/")
    legend = charts.heat_legend_html()
    side = _map_side_panel(spots, category=category, selected_slug=selected_slug)
    region_panel = render_region_panel(selected_spot, category=category, category_name=category_name, fallback=deepest)
    battle = render_battle_section(selected_spot, category=category, category_name=category_name, national=national_spot)
    actions = render_action_board(selected_spot if (selected_spot is not None and selected_spot.measured) else deepest, category=category, category_name=category_name)
    weekly = render_weekly_section(selected_spot, edition=edition)
    intake = render_intake_form(categories=categories, regions=regions, questions=questions, selected_category=category)

    # 지도 데이터 JSON(JS가 지역 전환·블라인드 배틀에 사용)
    from ..insight.blindspot import spots_payload

    map_json = json.dumps(spots_payload(spots, category=category, category_name=category_name), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    category_links = "".join(
        f'<a class="chip-link{" is-selected" if c["key"] == category else ""}" href="/?category={esc(c["key"])}#blind-spot-map">{esc(c["name_ko"])}</a>'
        for c in categories
    )

    body = f"""
<section class="card hero hero-v6">
  <div class="hero-badges">{mode_badge(mode)} <span class="badge">측정 주 {esc(edition)} · 방법론 v{esc(methodology)}</span> <span class="tiny muted">출처: GenRank.com · 로그인 없음</span></div>
  <h1>{esc(SITE_TAGLINE)}</h1>
  <p class="hero-sub"><strong>AI 블라인드 스팟 맵</strong> — GenRank.com 한국어 지수로 대한민국 17개 시·도의 <strong>AI 6표면 추천 집중도와 사각지대</strong>를 지도에서 보여 드립니다. {blindest_note}{unanimous_note}.</p>
  <p class="hero-jumps no-print"><a href="#blind-spot-map">① 지도에서 우리 동네 찾기</a> · <a href="#blind-battle">② 30초 블라인드 AI 배틀</a> · <a href="#action-board">③ 결과로 바로 실행</a> · <a href="#weekly-challenge">④ 이번 주 챌린지</a></p>
</section>

<section class="card map-card" id="blind-spot-map" data-category="{esc(category)}" data-selected="{esc(selected_slug or '')}" aria-labelledby="map-title">
  <div class="map-head">
    <h2 id="map-title">① 한국 시·도 AI 사각지대 히트맵 <span class="badge">{esc(edition)}</span> <span class="tiny muted">업종: {esc(category_name)}</span></h2>
    <p class="small muted">지도나 지역 이름을 누르면 아래 패널이 1초 만에 그 동네로 바뀝니다. 업종: {category_links}</p>
  </div>
  <div class="map-layout">
    <div class="map-canvas">{map_svg}{legend}</div>
    {side}
  </div>
  <div id="region-panel" class="region-panel" aria-live="polite" data-region="{esc(selected_slug or '')}">
    {region_panel}
  </div>
  <script type="application/json" id="map-data">{map_json}</script>
</section>

{battle}
{actions}
{weekly}
{intake}

<details class="card diff-card">
  <summary>왜 기존 AI 추천 리포트·대시보드와 다른가 — 사각지대 지도 · 30초 블라인드 배틀 · 외부 지도·일정 결합 · 1클릭 실행</summary>
  <div class="diff-box">
    <ul class="diff-list">
      <li><strong>지도 히트맵</strong> — 업체 순위표가 아니라, 대한민국 시·도에서 AI 6표면이 빼먹은 업체 비율(사각지대 지수)을 지도 색으로 먼저 보여 줍니다.</li>
      <li><strong>30초 블라인드 AI 배틀</strong> — AI 이름을 가린 6개 추천 카드 중 하나를 탭하면 내 직관과 닮은 AI와 내가 놓친 사각지대 점수가 공개됩니다. 매주 새 에디션마다 리셋됩니다.</li>
      <li><strong>외부 자료 결합</strong> — 행정안전부 공개 시·도 좌표 기반 인라인 SVG 지도 + 네이버 지도·카카오맵 검색 직링크 + 2026-53 리셋 캘린더(.ics).</li>
      <li><strong>결과 → 1클릭 실행</strong> — 지도 열기 · 두 업체 1초 비교 · AI 누락 확인 문의 문구 복사 · 내 편향 점수 카드 공유.</li>
      <li><strong>근거는 원문 그대로</strong> — 모든 카드에 GenRank.com 원문 직링크. 수치는 live API 응답 또는 2026-52 fixture에서 런타임에 계산합니다.</li>
    </ul>
  </div>
</details>
<p class="small muted">출처: GenRank.com · 측정 주 {esc(edition)} · 로그인 없음 · 계정·쿠키·분석 도구 없음 · 사각지대 지표는 블라인드 스팟 맵 자체 계산(공식 지표 아님)</p>
"""
    return layout(HOME_TITLE, body, mode=mode, active="home", description=(
        "AI가 당신 동네에서 빼먹은 숨은 강자를 지도에서 1초 만에 찾아라 — GenRank.com 한국어 지수로 "
        f"대한민국 17개 시·도의 AI 6표면 사각지대 히트맵, 30초 블라인드 AI 배틀, 네이버·카카오 지도 직링크, "
        f"두 업체 1초 비교, 2026-53 리셋 캘린더(.ics)를 제공합니다. 측정 주 {LATEST_EDITION} · 출처: GenRank.com."
    ))


# --- 2업체 1초 비교 페이지 ---------------------------------------------------
def _compare_row_for(insights: CategoryInsights, key: str):
    if not key:
        return None
    for r in insights.rows:
        if key in {r.slug, r.id, r.name}:
            return r
    return None


def render_compare_page(
    *,
    mode: str,
    category: str,
    category_name: str,
    insights: CategoryInsights | None,
    a_key: str | None,
    b_key: str | None,
    region: str | None = None,
    region_name: str | None = None,
) -> str:
    if insights is None:
        body = (
            '<section class="card"><h1>두 업체 1초 나란히 비교</h1>'
            '<p class="small muted">지금 비교 데이터를 불러오지 못했습니다. 잠시 후 <a href="/">지도</a>로 돌아가 다시 시도해 주세요.</p></section>'
        )
        return layout("두 업체 1초 비교", body, mode=mode, active="compare", path=None)

    top_rows = insights.top_rows
    a_row = _compare_row_for(insights, a_key or "") or (top_rows[0] if top_rows else None)
    b_row = _compare_row_for(insights, b_key or "")
    if b_row is None or (a_row is not None and b_row.id == a_row.id):
        b_row = next((r for r in top_rows if a_row is None or r.id != a_row.id), None)

    def _bar(row) -> str:
        return charts.stack_svg(
            [
                (charts.surface_css(mid), float(m), f"{charts.surface_short(mid)} {m}/{t}")
                for mid, m, t in row.per_surface
            ],
            aria=f"{row.name} 6표면 언급 비중",
        )

    def _cell(row, mid: str) -> tuple[int, int]:
        for mm, m, t in row.per_surface:
            if mm == mid:
                return m, t
        return 0, 0

    def _name_cell(row) -> str:
        if row is None:
            return "<td>—</td>"
        g_link = genrank_link(genrank_entity_token_href(row.slug), "GenRank.com") if row.slug else genrank_link(genrank_category_href(category), "업종 원문")
        q = f"{region_name or ''} {row.name} {category_name}".strip()
        return (
            f'<td><strong>{esc(row.name)}</strong> <span class="badge">{esc(row.rank or "-")}위</span>'
            f'<div class="tiny muted">{esc(row.consensus)}/6표면 · 괴리 D {esc(_value(row.divergence))}</div>'
            f'<div class="tiny">{_map_links(q)} {g_link}</div></td>'
        )

    surf_rows = []
    for col in insights.columns:
        am, at = _cell(a_row, col.model_id) if a_row else (0, 0)
        bm, bt = _cell(b_row, col.model_id) if b_row else (0, 0)
        win = "A" if am > bm else ("B" if bm > am else "=")
        surf_rows.append(
            "<tr>"
            f'<td data-label="AI 표면"><span class="surf-dot {charts.surface_css(col.model_id)}"></span>{esc(col.name)}</td>'
            f'<td data-label="{esc(a_row.name if a_row else "A")}" class="num">{am}/{at}</td>'
            f'<td data-label="{esc(b_row.name if b_row else "B")}" class="num">{bm}/{bt}</td>'
            f'<td data-label="우세" class="num">{esc(win)}</td>'
            "</tr>"
        )
    wins_a = sum(1 for col in insights.columns if a_row and _cell(a_row, col.model_id)[0] > (_cell(b_row, col.model_id)[0] if b_row else 0))
    wins_b = sum(1 for col in insights.columns if b_row and _cell(b_row, col.model_id)[0] > (_cell(a_row, col.model_id)[0] if a_row else 0))

    def _summary(row) -> str:
        if row is None:
            return '<div class="compare-card"><h3>—</h3></div>'
        return (
            f'<div class="compare-card"><h3>{esc(row.name)} <span class="badge">{esc(row.rank or "-")}위</span></h3>'
            f'<p class="small muted">{esc(row.mentions)}/{esc(row.trials)} 언급 · 합의 {esc(row.consensus)}/6표면 · 괴리 D {esc(_value(row.divergence))}'
            f'{" · 빠진 표면: " + esc(", ".join(row.omitted_names)) if row.omitted_names else ""}</p>'
            f'<div class="gem-bar">{_bar(row)}</div></div>'
        )

    verdict = (
        f"{a_row.name if a_row else 'A'}가 6표면 중 {wins_a}곳, {b_row.name if b_row else 'B'}가 {wins_b}곳에서 더 많이 언급됐습니다."
        if a_row and b_row
        else "비교할 업체 두 곳을 찾지 못했습니다."
    )
    swap_href = "/compare?" + urlencode(
        {"category": category, "a": (b_row.slug or b_row.id) if b_row else "", "b": (a_row.slug or a_row.id) if a_row else "", **({"region": region} if region else {})}
    )
    body = f"""
<section class="card hero hero-v6">
  <div class="hero-badges">{mode_badge(mode)} <span class="badge">측정 주 {esc(insights.edition)} · 방법론 v{esc(insights.methodology)}</span> <span class="tiny muted">출처: GenRank.com</span></div>
  <h1>두 업체 1초 나란히 비교</h1>
  <p class="hero-sub">{esc(category_name)} · {esc(region_name or '전국')} · <a href="/?category={esc(category)}#blind-spot-map">← 지도로 돌아가기</a></p>
</section>
<section class="card compare-card-wrap">
  <div class="compare-grid">{_summary(a_row)}{_summary(b_row)}</div>
  <p class="compare-verdict"><strong>{esc(verdict)}</strong></p>
  {table_wrap(f'<table class="data compare-table"><thead><tr><th>AI 표면</th><th class="num">{esc(a_row.name if a_row else "A")}</th><th class="num">{esc(b_row.name if b_row else "B")}</th><th class="num">우세</th></tr></thead><tbody>{"".join(surf_rows)}</tbody></table>')}
  <table class="data compare-head"><thead><tr><th>A</th><th>B</th></tr></thead><tbody><tr>{_name_cell(a_row)}{_name_cell(b_row)}</tr></tbody></table>
  <p class="actions-row no-print"><a class="button secondary" href="{esc(swap_href)}">A↔B 바꿔 비교</a> <a class="button secondary" href="/?category={esc(category)}{('&region=' + esc(region)) if region else ''}#blind-spot-map">지도에서 다시 찾기</a></p>
  <p class="tiny muted">언급 수·합의·괴리는 GenRank.com 4주 창(2026-11-29~2026-12-20) matrix 응답에서 계산했습니다. 출처: GenRank.com</p>
</section>
"""
    return layout("두 업체 1초 비교", body, mode=mode, active="compare", path=f"/compare?{urlencode({k: v for k, v in {'category': category, 'a': a_key or '', 'b': b_key or ''}.items() if v})}")
