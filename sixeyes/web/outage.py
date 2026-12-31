"""v12.0 첫 화면 — 「AI 추천 정전」 SSR 렌더(전구 24 · 멀티탭 플러그 · 실시간 카운터 · 답변 드로어).

구조
  1) 카운터(aria-live) — 뽑은 출처 / 뺀 답 / 꺼진 전구
  2) 전구판 — 4개 도시 × 6곳. 켜짐·꺼짐·처음부터 꺼짐(이번 주 답변 0회) 3상태
  3) 멀티탭 — 플러그 8개(효과 큰 순) + 묶음 3버튼 + 「출처 35개 전체」
  4) 답변 드로어(스크립트가 채움) + 스크립트 없이 읽는 정적 답변 목록(검색 노출용)
  5) 정직 문구 3줄 + 출처·측정일·내려받기 링크 + 인라인 JSON

숫자는 전부 `sixeyes/outage.py` 가 스냅샷에서 계산한 값이고, 스크립트는 같은 식을 브라우저에서 다시 센다.
외부 스크립트·이미지 0, 인라인 SVG 만 쓴다(과한 지터 없음 · prefers-reduced-motion 존중).
"""
from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import unquote

from .. import outage
from ..config import CONTEST_ENTRY_NO

esc = html.escape

SCHEMA = outage.SCHEMA

_SVG_BULB = (
    '<svg class="og-bulb-svg" viewBox="0 0 24 34" aria-hidden="true" focusable="false">'
    '<path class="og-glass" d="M12 2.6a7.4 7.4 0 0 0-4.6 13.2c.9.7 1.5 1.7 1.7 2.8h5.8c.2-1.1.8-2.1 1.7-2.8A7.4 7.4 0 0 0 12 2.6Z"/>'
    '<path class="og-filament" d="M9.6 11.2c0 1.4 1.5 1.4 1.5 0s1.5-1.4 1.5 0 1.5 1.4 1.5 0"/>'
    '<path class="og-base" d="M9.1 19.4h5.8v2.1H9.1zM9.8 22.4h4.4l-.5 2.3h-3.4z"/>'
    "</svg>"
)


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


# v12.2 — 심사 지적(「화면에 출처: GenRank.com 나란히 없음」) 대응: 화면 상단·카드 상·하단에
# 「출처: GenRank.com」 직링크 배지를 붙인다. 앵커 안 글자가 그대로 "출처: GenRank.com"이다.
GENRANK_SOURCE_URL = "https://www.genrank.com/ko-kr"
SOURCE_BADGE_TEXT = "출처: GenRank.com"


def source_badge_html(kind: str = "outage", *, cls: str = "src-badge") -> str:
    """v12.2 — 「출처: GenRank.com」 직링크 배지(홈 상단·주요 카드 상·하단 공용)."""
    return (
        f'<a class="{cls}" href="{GENRANK_SOURCE_URL}" target="_blank" rel="noopener" '
        f'data-source-badge="{esc(kind)}">{SOURCE_BADGE_TEXT}</a>'
    )


def _state_label(state: str, citing: int) -> str:
    if state == "on":
        return f"켜짐 · 답 {citing}개에서 불림"
    if state == "off":
        return "꺼짐 · 이 업체를 부른 답이 모두 뽑힌 출처를 인용"
    return "처음부터 꺼짐 · 이번 주 답변 0회"


def _bulb_html(bulb: dict[str, Any], computed: dict[str, Any]) -> str:
    idx = int(bulb["idx"])
    state = computed["state"]
    citing = len(bulb["citing"])
    tag = {"on": f"{citing}", "off": "꺼짐", "empty": "0회"}[state]
    label = (
        f"{bulb['shortName']} {bulb['rank']}순위 {bulb['name']} — {_state_label(state, citing)}. "
        "눌러서 이 업체를 부른 답변 원문과 출처 보기"
    )
    return f"""<li class="og-bulb-item"><button type="button" class="og-bulb" data-bulb="{idx}" data-state="{state}" aria-pressed="false" aria-label="{esc(label)}">
  <span class="og-bulb-glow" aria-hidden="true"></span>{_SVG_BULB}<span class="og-bulb-name">{esc(bulb['name'])}</span><span class="og-bulb-tag mono" data-bulb-tag>{esc(tag)}</span>
</button></li>"""


def _plug_html(domain: str, effect: dict[str, Any], *, extra: bool = False) -> str:
    dark = effect["dark"]
    eff = f"뽑으면 {dark}곳" if dark else "단독 0곳"
    label = f"{domain} 플러그 — 꽂힘. 뽑으면 전구 {dark}곳이 꺼집니다. 다시 누르면 꽂힙니다"
    cls = "og-plug og-plug-extra" if extra else "og-plug"
    return f"""<button type="button" class="{cls}" data-plug="{esc(domain)}" aria-pressed="false" aria-label="{esc(label)}" title="{esc(domain)} · {esc(effect['type'])} · 이 출처를 인용한 답 {effect['answers']}개">
  <span class="og-plug-icon" aria-hidden="true"><span class="og-prong"></span><span class="og-prong"></span></span>
  <span class="og-plug-text"><span class="og-plug-label">{esc(domain)}</span><span class="og-plug-eff mono">{esc(eff)}</span></span>
</button>"""


def _static_answers_html(payload: dict[str, Any]) -> str:
    """스크립트 없이 읽는 답변 24개 목록(검색 노출 · 접근성). 원문은 180자까지 싣는다."""
    rows: list[str] = []
    for a in payload["answers"]:
        cites = " ".join(
            f'<a class="og-cite" href="{esc(c["url"])}" target="_blank" rel="noopener">{esc(c["domain"])}</a>'
            for c in a["citations"][:4]
            if c["url"]
        )
        text = a["text"][:180] + ("…" if len(a["text"]) > 180 else "")
        rows.append(
            f'<li class="og-static-answer"><h4>{esc(a["modelName"])} · {esc(a["shortName"])}</h4>'
            f'<p class="og-static-meta mono">답이 인용한 출처 {len(a["domains"])}개</p>'
            f'<p class="og-static-text">{esc(text)}</p><p class="og-static-cites">{cites}</p></li>'
        )
    return (
        '<details class="og-static" id="outage-answers-static">'
        f'<summary>답변 {len(payload["answers"])}개 원문·출처 전체 보기(스크립트 없이도 읽힘)</summary>'
        f'<ul class="og-static-list">{"".join(rows)}</ul></details>'
    )


def _entity_pages_html(payload: dict[str, Any]) -> str:
    """업체 24곳 개별 페이지(/b/) · GenRank 원문(/e/) 직링크 — 검색 노출용(스크립트 없이도 링크)."""
    items: list[str] = []
    for b in payload["bulbs"]:
        items.append(
            f'<li><span class="og-entity-city mono">{esc(b["shortName"])}</span> '
            f'<a href="{esc(b["localUrl"])}" data-outage-entity-link="{b["idx"]}">{esc(b["name"])}</a> '
            f'<a class="og-entity-e" href="{esc(b["entityUrl"])}" target="_blank" rel="noopener">GenRank 원문 ↗</a></li>'
        )
    return (
        '<details class="og-static" id="outage-entities">'
        f'<summary>업체 {len(payload["bulbs"])}곳 개별 페이지 · GenRank 원문 열기</summary>'
        f'<ul class="og-entity-list">{"".join(items)}</ul></details>'
    )


def model_or_none() -> "outage.OutageModel | None":
    """스냅샷 파일이 없거나 깨졌으면 첫 화면은 기존 영수증 히어로로 폴백한다(500 금지)."""
    try:
        return outage.get_model()
    except Exception:
        return None


def render_outage_section(model: outage.OutageModel) -> str:
    payload = outage.state_payload(model)
    computed = outage.compute(model)
    effects_by_domain = {e["domain"]: e for e in outage.effects(model)}
    plugs = payload["plugs"]
    all_domains = sorted(payload["domains"], key=lambda d: (-d["dark"], -d["answers"], d["domain"]))
    c = payload["counts"]
    counts = computed["counts"]

    cities: list[str] = []
    bulbs_by_idx = {int(b["idx"]): b for b in payload["bulbs"]}
    computed_by_idx = {int(x["idx"]): x for x in computed["bulbs"]}
    for region in payload["regions"]:
        slug = region["slug"]
        stat = next(x for x in computed["regions"] if x["slug"] == slug)
        bulbs_html = "".join(_bulb_html(bulbs_by_idx[i], computed_by_idx[i]) for i in region["bulbs"])
        cities.append(
            f"""<div class="og-city" data-outage-city="{esc(slug)}">
  <p class="og-city-head"><span class="og-city-name">{esc(region['shortName'])}</span><span class="og-city-stat mono" data-city-stat="{esc(slug)}">켜짐 {stat['lit']} / {stat['total']}</span></p>
  <ul class="og-bulbs">{bulbs_html}</ul>
</div>"""
        )

    plug_html = "".join(_plug_html(d, effects_by_domain[d]) for d in plugs if d in effects_by_domain)
    extra_html = "".join(
        _plug_html(d["domain"], effects_by_domain[d["domain"]], extra=True)
        for d in all_domains
        if d["domain"] not in plugs
    )
    bundles_html = "".join(
        f'<button type="button" class="og-bundle" data-bundle="{esc(b["key"])}" aria-pressed="false" aria-label="{esc(b["label"])} 묶음 플러그 {len(b["domains"])}개를 한 번에 뽑기 — 뽑으면 전구 {b["dark"]}곳이 꺼집니다">'
        f'{esc(b["label"])} <span class="og-bundle-eff mono">{esc("+".join(b["domains"]))} · {b["dark"]}곳</span></button>'
        for b in payload["bundles"]
    )

    note = (
        f"아직 뽑지 않았습니다 — 켜진 전구 {c['initiallyLit']}곳 · 처음부터 꺼짐 {c['initiallyDark']}곳(0회)."
        if model.initially_dark()
        else f"아직 아무것도 뽑지 않았습니다 — 켜진 전구 {c['initiallyLit']}곳."
    )

    hero_meta = (
        f"{source_badge_html('outage-meta')} · GenRank.com {esc(model.edition)} · 측정 주 {esc(model.week_start)} · "
        f"답변 {c['answers']}개(도시 4 × AI 6곳) · 인용 출처 {c['domains']}개 · 인용 {c['citations']}건 · 전구 {c['bulbs']}곳"
    )

    return f"""
<section class="og-panel" id="outage-panel" data-outage-root data-removed="" aria-labelledby="og-title">
  <header class="og-head">
    <p class="og-kicker mono">AI 추천 정전 · 출처 플러그를 뽑아보세요 · {esc(model.edition)}</p>
    <h2 class="og-title" id="og-title">출처를 뽑으면, 그 출처를 인용한 답이 빠지고 — 남는 답이 없어진 전구가 꺼집니다</h2>
    <p class="og-meta">{hero_meta}</p>
    <button type="button" class="og-reset" data-outage-reset hidden>↺ 모두 다시 꽂기</button>
  </header>

  <div class="og-counter" role="status" aria-live="polite" data-outage-counter>
    <p class="og-count"><span class="og-count-k">뽑은 출처</span><strong data-outage-plug-count>0</strong><span class="og-count-d">/ {c['domains']}</span></p>
    <p class="og-count"><span class="og-count-k">뺀 답</span><strong data-outage-removed>0</strong><span class="og-count-d">/ {c['answers']}</span></p>
    <p class="og-count og-count-dark"><span class="og-count-k">꺼진 전구</span><strong data-outage-dark>0</strong><span class="og-count-d">/ {c['initiallyLit']}</span></p>
  </div>

  <div class="og-board" data-outage-board>
    {''.join(cities)}
  </div>
  <p class="og-legend"><span class="og-legend-dot og-on" aria-hidden="true"></span>켜짐 <span class="og-legend-dot og-off" aria-hidden="true"></span>꺼짐 <span class="og-legend-dot og-empty" aria-hidden="true"></span>0회(처음부터) · 눌러서 답변 원문</p>
  <p class="og-count-note" data-outage-note aria-live="polite">{esc(note)}</p>

  <div class="og-plugs" aria-labelledby="og-plugs-title">
    <p class="og-plugs-head" id="og-plugs-title">멀티탭 · 출처 플러그 <span class="mono">효과 큰 순 8개</span></p>
    <div class="og-plug-grid" role="group" aria-label="출처 플러그 — 누르면 뽑히고, 다시 누르면 꽂힙니다">{plug_html}</div>
    <p class="og-bundles-head">묶음 플러그 <span class="mono">한 번에 여러 개</span></p>
    <div class="og-bundles" role="group" aria-label="묶음 플러그">{bundles_html}</div>
    <details class="og-all"><summary>출처 {c['domains']}개 전체 보기 (뽑으면 꺼지는 전구 수)</summary>
      <div class="og-plug-grid og-plug-grid-all" role="group" aria-label="출처 플러그 전체">{extra_html}</div>
    </details>
  </div>

  <aside class="og-drawer" id="outage-drawer" data-outage-drawer hidden aria-label="전구 상세 — 이 업체를 부른 답변">
    <div class="og-drawer-inner">
      <header class="og-drawer-head">
        <p class="og-drawer-kicker mono" data-drawer-kicker></p>
        <h3 class="og-drawer-title" data-drawer-title></h3>
        <button type="button" class="og-drawer-close" data-drawer-close aria-label="상세 닫기">닫기 ✕</button>
      </header>
      <p class="og-drawer-status" data-drawer-status></p>
      <div class="og-drawer-answers" data-drawer-answers></div>
      <p class="og-drawer-links" data-drawer-links></p>
      <p class="og-drawer-note">출처는 개별 업체가 아니라 답변 전체에 연결됩니다 · AI 언급 횟수이며 품질·시공 순위가 아닙니다 · {source_badge_html('outage-drawer')}</p>
    </div>
  </aside>
  <noscript><p class="og-noscript">스크립트를 켜면 전구를 눌러 답변 원문을 보고 플러그를 뽑아 볼 수 있습니다. 지금은 아래 「답변 전체 보기」에서 원문과 출처를 읽을 수 있습니다.</p></noscript>

  {_static_answers_html(payload)}
  {_entity_pages_html(payload)}

  <div class="og-honesty">
    <p class="og-honest" data-outage-honest="result">{esc(payload['copy']['result'])}.</p>
    <p class="og-honest" data-outage-honest="citation">{esc(payload['copy']['citation'])}.</p>
    <p class="og-honest" data-outage-honest="safe">{esc(payload['copy']['safe'])}.</p>
    <p class="og-honest" data-outage-honest="scope">이 화면은 특정 업체의 자격이나 품질을 단정은 하지 않습니다 — 뽑은 출처와 남은 답의 수만 보여 줍니다.</p>
    <p class="og-source"><strong>{source_badge_html('outage-bottom')}</strong> · <a href="https://www.genrank.com/ko-kr/q/{esc(payload['answers'][0]['questionSlug'])}" target="_blank" rel="noopener">GenRank.com 한국어 지수 {esc(model.edition)} 질문 원문</a> · 측정 주 {esc(model.week_start)} · 측정일 {esc(model.measured_at[:10])} · {esc(payload['copy']['snapshot'])} · 내려받기 <a href="/api/outage.json">JSON</a> · <a href="/api/outage.csv">CSV</a> · <a href="/sitemap.xml">전체 페이지</a></p>
  </div>
</section>
<script type="application/json" id="cs-outage-data">{outage.payload_json(model)}</script>
"""


def render_outage_hero(model: outage.OutageModel | None) -> tuple[str, str, str]:
    """첫 화면 H1·부제·킥커 문구(스냅샷이 없으면 안내 문구)."""
    if model is None:
        return (
            "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다",
            "측정 답변 스냅샷을 불러오지 못했습니다. 아래 명부 대조 영수증에서 같은 지역·업종을 확인할 수 있습니다.",
            f"GENRANK 2027 · {CONTEST_ENTRY_NO}",
        )
    c = outage.state_payload(model)["counts"]
    return (
        "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다",
        (
            f"답변 {c['answers']}개가 인용한 출처 {c['domains']}개를 하나씩 뽑아 보세요 — 남는 답이 없어진 업체의 전구가 꺼집니다."
        ),
        f"GENRANK 2027 · {CONTEST_ENTRY_NO} · 측정 주 {model.week_start} · 에디션 {model.edition}",
    )

# --- v12.0 저장 스냅샷 업체 페이지(GenRank API 장애·한도 소진 시 200 유지) -------------
outREGION = {"busan": "부산", "daegu": "대구", "daejeon": "대전", "gwangju": "광주"}


def entity_page_payload(model: OutageModel, token: str) -> dict[str, Any] | None:
    """토큰(slug/id) 또는 업체명 slug 로 스냅샷 전구 1곳을 찾는다. 없으면 None."""
    want = unquote(str(token)).strip().lower()
    bulbs = list(model.bulbs)
    hit = None
    for b in bulbs:
        if str(b.get("token") or "").lower() == want or str(b.get("localUrl") or "").rsplit("/", 1)[-1].lower() == want:
            hit = b
            break
    if hit is None:
        for b in bulbs:
            name_slug = re.sub(r"[^0-9a-z가-힣]+", "-", str(b["name"]).lower()).strip("-")
            if name_slug and (name_slug in want or want in name_slug):
                hit = b
                break
    if hit is None:
        return None
    idx = str(hit.get("idx") or hit.get("id") or "")
    answers = [a for a in model.answers if idx in [str(e) for e in a.get("entities") or []]]
    domains: list[dict[str, Any]] = []
    seen: set[str] = set()
    for a in answers:
        for c in a.get("citations") or []:
            dom = str(c.get("domain") or "")
            if dom and dom not in seen:
                seen.add(dom)
                domains.append({"domain": dom, "url": str(c.get("url") or "")})
    return {"bulb": hit, "answers": answers, "domains": domains, "edition": model.edition, "weekStart": model.week_start}


def render_entity_page(model: OutageModel, token: str) -> str | None:
    data = entity_page_payload(model, token)
    if data is None:
        return None
    b = data["bulb"]
    city = outREGION.get(b["region"], b["region"])
    # 전구 상태는 스냅샷 계산값(초기 상태)으로 판단한다 — 켜짐/이번 주 0회.
    st = next((x["state"] for x in outage.compute(model)["bulbs"] if str(x["idx"]) == str(b.get("idx"))), "on")
    state_word = {"on": "켜짐", "off": "꺼짐", "empty": "이번 주 답변 0회(처음부터 꺼짐)"}.get(st, "켜짐")
    rows = "".join(
        f'<li><a href="{esc(a["link"])}" target="_blank" rel="noopener">{esc(a["modelLabel"])} · {esc(a["regionLabel"])} {a["rank"]}위</a>'
        f'<span class="mono"> · 인용 {len(a.get("citations") or [])}건</span></li>'
        for a in data["answers"]
    )
    doms = "".join(
        f'<li><a href="{esc(d["url"])}" target="_blank" rel="noopener">{esc(d["domain"])}</a></li>' for d in data["domains"]
    ) or "<li>이번 주 답변에 인용 출처가 없습니다.</li>"
    body = f"""<main class="wrap slip" id="entity-snapshot">
  <p class="cs-kicker mono">GENRANK 2027 · 0248 · 저장 스냅샷 {esc(data['edition'])} · 측정 주 {esc(data['weekStart'])} {source_badge_html('entity-snapshot')}</p>
  <h1 class="cs-h1">{esc(b['name'])} — {esc(city)} AI 답변 {(b.get("mentions4w") or 0)}회 언급 ({esc(state_word)})</h1>
  <p class="og-honest" data-snapshot-fallback="1">지금 GenRank.com API를 불러오지 못해(한도·일시 장애) <strong>저장한 실측 스냅샷({esc(data['weekStart'])} 측정)</strong>으로 보여 줍니다. AI 언급 횟수이며 품질·시공 순위가 아닙니다.</p>
  <ul class="og-entity-facts">
    <li>도시·순위: {esc(city)} · AI {b['rank']}위</li>
    <li>이번 주({esc(data['weekStart'])}) 답변 언급: {(b.get("mentions4w") or 0)}회</li>
    <li>4주 합산 언급: {(b.get("mentions4w") or 0)}회 / 응답 {(b.get("trials4w") or 0)}회</li>
    <li>전구 상태: {esc(state_word)}</li>
  </ul>
  <h2>이 업체를 부른 답변 {len(data['answers'])}개</h2>
  <ul class="og-entity-answers">{rows}</ul>
  <h2>이 답변들이 인용한 출처</h2>
  <ul class="og-entity-domains">{doms}</ul>
  <p><a class="cs-btn" href="{esc(b['entityUrl'])}" target="_blank" rel="noopener">GenRank.com 업체 원문 열기 ↗</a>
     <a class="cs-btn cs-btn-ghost" href="/">첫 화면 「AI 추천 정전」으로 →</a></p>
</main>"""
    return body
