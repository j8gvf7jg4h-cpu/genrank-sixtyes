"""v11.0 — 가상 두꺼비집(분전함) 차단기 체험 + 업체별 개별 페이지 직링크 + 다음 행동 3가지.

「AI가 추천한 전기공사업체 24곳을 가상 두꺼비집(분전함)에 올려, 명부에서 확인되지 않은 8곳(33.3%)이
그 자리에서 '틱!' 하고 차단기가 떨어지는 체험」 — 첫 화면용 SSR 렌더 + 정적 JSON.

v11.0 추가(비파괴):
  - 업체별 개별 HTML 페이지 직링크: 24곳 목록·근거 카드 최상단에 `/b/services-home-electrical/{slug}`(자체 상세 페이지)와
    `https://www.genrank.com/ko-kr/e/{slug}`(GenRank 원문) `<a>`를 직접 노출한다 → 검색 노출(브랜드·카테고리·질문별 주소).
  - 결과 확인 뒤 「다음 행동 3가지」: ① 업체 비교함(localStorage · 최대 4곳) ② 전화 확인 체크리스트(localStorage)
    ③ 다음 주 변화 알림(측정 주 스냅샷 localStorage · `/api/recheck.ics` · `/api/changes.xml` RSS · `/api/market-gap.csv`·`.json`).
  - 도시별 `/slip/{city}/electrical` · 업종 `/c/services-home-electrical` · 질문 `/q/{slug}` 링크를 한 줄 내비게이션으로 노출.

원칙
  - 모든 숫자는 실행 시점에 `slip.market_gap`(live 2026-53 실측 · fixture 스냅샷)에서 계산한다. 하드코딩 0건.
  - 단정 표현(금지어)을 쓰지 않는다(목록·검증은 tests/test_v10_breaker.py).
    오직 「명부 내 정확 일치 미확인」 · 「전화로 등록번호 확인」 · 「AI 언급 횟수이며 품질·시공 순위가 아닙니다」.
  - 출처 고정: `GenRank.com (2026-53) · data.go.kr (2026-08-11)` (에디션은 응답의 측정 주에서 읽는다).
  - 외부 오디오 파일 0 — Web Audio 합성음은 `callslip.js`의 `initBreaker`가 사용자 클릭 뒤 재생한다.
"""
from __future__ import annotations

import html
import json
from fractions import Fraction
from typing import Any
from urllib.parse import quote

from app import registry as registry_engine
from .outage import source_badge_html

SCHEMA = "callslip.breaker/v1"

# 법적 안전 표현(고정 문구) — 이 문구들만 쓴다.
UNCONFIRMED_LABEL = "명부 내 정확 일치 미확인"
# v12.0 — 단정 완화 문구(조회 범위 + 타 지역 동명·유사 상호 가능성). 화면·카드·정적 JSON에 함께 싣는다.
UNCONFIRMED_SCOPE = (
    "조회된 4개 광역시 명부(data.go.kr 전기공사업 등록 명부) 내 정확 일치 미확인 — "
    "타 지역 동명·유사 상호는 별도로 있을 수 있습니다"
)
CONFIRMED_LABEL = "등록 확인"
SAFE_NOTICE = "AI 언급 횟수이며 품질·시공 순위가 아닙니다"
PHONE_FIRST_LINE = "안녕하세요, 전기공사업 등록번호 확인 부탁드립니다."
CHECK_BASIS = (
    "상호 정규화(공백·(주)·주식회사·유한회사·특수문자·지점 표기 제거) + 광역시 일치 · "
    "완전 일치 우선 · 부분 일치와 동일 상호 2건 이상은 자동 확정하지 않음"
)
REGISTRY_BASIS_DATE = "2026-08-11"
# 고정 출처 표기(Codex) — 화면 어디에나 같은 문장을 쓴다.
SOURCE_FIXED = "GenRank.com (2026-53) · data.go.kr (2026-08-11)"
REGION_ORDER = ("busan", "daegu", "daejeon", "gwangju")
SHORT_NAMES = {"busan": "부산", "daegu": "대구", "daejeon": "대전", "gwangju": "광주"}
DATASET_URLS = {
    "national": "https://www.data.go.kr/data/15157295/fileData.do",
    "gwangju": "https://www.data.go.kr/data/15043913/fileData.do",
}
OFFICIAL_LABEL = "data.go.kr 전기공사업 등록 명부 ↗"

# v11.0 — 개별 페이지 주소(검색 노출): 업체 /b/{category}/{token} · 도시 /slip/{city}/electrical · 업종 /c/ · 질문 /q/
ENTITY_CATEGORY = "services-home-electrical"
ENTITY_PAGE_BASE = f"/b/{ENTITY_CATEGORY}/"
CATEGORY_PAGE_PATH = f"/c/{ENTITY_CATEGORY}"
SLIP_PAGE_LINKS = (
    ("busan", "부산"),
    ("daegu", "대구"),
    ("daejeon", "대전"),
    ("gwangju", "광주"),
)
QUESTION_PAGE_LINKS = (
    ("home-electrical-best-commercial-electrical-2", "공장·창고 전기공사"),
    ("electrical-callout-repair-cheap", "출장 전기 수리"),
    ("home-outlet-switch-repair", "콘센트·스위치 수리"),
    ("electrician-emergency-night", "야간 전기 기사"),
)
# v11.0 — 전화 확인 체크리스트(5항목 · 이 기기 localStorage에만 저장)
CHECKLIST_ITEMS = (
    ("regno", "① 명부에서 확인한 등록번호와 업체가 말한 등록번호가 같은지 확인한다"),
    ("name", "② 상호·대표자·소재지가 명부(또는 사업자등록증)와 같은지 확인한다"),
    ("price", "③ 출장비·기본 점검료·부가세·자재비를 전화로 먼저 듣고 메모한다"),
    ("scope", "④ 작업 범위와 하자보증 기간을 견적서·계약서로 서면 확인한다"),
    ("receipt", "⑤ 계약서·세금계산서·영수증을 받고 통화 결과를 이 기기에 기록한다"),
)


def _entity_token(it: dict[str, Any]) -> str:
    """v11.0 — 업체 공개 slug 토큰(없으면 entityUrl 의 /e/ 뒤 토큰). UUID entity_id는 노출하지 않는다."""
    tok = str(it.get("token") or "").strip()
    if tok:
        return tok
    eu = str(it.get("entityUrl") or "").strip()
    if "/e/" in eu:
        return eu.rsplit("/e/", 1)[-1].strip("/")
    return ""


def local_entity_path(token: str) -> str:
    """v11.0 — 자체 업체 상세 페이지 URL(`/b/services-home-electrical/{token}`)."""
    token = (token or "").strip()
    return f"{ENTITY_PAGE_BASE}{quote(token, safe='')}" if token else ""


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _ratio_text(part: int, whole: int) -> str:
    """기약분수 비율 문장 — 8/24 → 「3곳 중 1곳」."""
    if whole <= 0:
        return "—"
    if part <= 0:
        return f"{whole}곳 중 0곳"
    if part >= whole:
        return f"{whole}곳 중 {whole}곳"
    frac = Fraction(part, whole)
    return f"{frac.denominator}곳 중 {frac.numerator}곳"


def _pct(part: int, whole: int) -> float | None:
    if whole <= 0:
        return None
    return round(part / whole * 100, 1)


def _official_url(region_slug: str) -> str:
    return DATASET_URLS["gwangju"] if region_slug == "gwangju" else DATASET_URLS["national"]


def _clean_candidates(raw: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for c in (raw or [])[:3]:
        if not isinstance(c, dict):
            continue
        out.append(
            {
                "name": str(c.get("name") or ""),
                "regNo": str(c.get("regNo") or ""),
                "address": str(c.get("address") or ""),
                "asOf": str(c.get("asOf") or ""),
            }
        )
    return out


def _source_line(edition: str) -> str:
    return SOURCE_FIXED


def build_breaker_data(slip: Any) -> dict[str, Any]:
    """`slip.market_gap` → 가상 두꺼비집 데이터(24칸 + 도시별 비율). 전부 실행 시점 계산."""
    gap = getattr(slip, "market_gap", None) or {}
    edition = str(getattr(slip, "edition", "") or "2026-53")
    base: dict[str, Any] = {
        "schema": SCHEMA,
        "available": False,
        "edition": edition,
        "weekStart": str(gap.get("weekStart") or ""),
        "basis": str(gap.get("basis") or ""),
        "sourceLine": _source_line(edition),
        "safeNotice": SAFE_NOTICE,
        "checkBasis": CHECK_BASIS,
        "unconfirmedLabel": UNCONFIRMED_LABEL,
        "unconfirmedScope": UNCONFIRMED_SCOPE,
        "confirmedLabel": CONFIRMED_LABEL,
        "phoneFirstLine": PHONE_FIRST_LINE,
        "regions": [],
    }
    if not gap.get("supported", False):
        return base
    regions_out: list[dict[str, Any]] = []
    idx = 0
    for slug in REGION_ORDER:
        r = next((x for x in (gap.get("regions") or []) if x.get("region") == slug), None)
        if not r or not r.get("available"):
            continue
        short = SHORT_NAMES.get(slug, str(r.get("regionName") or slug).replace("광역시", ""))
        items: list[dict[str, Any]] = []
        for local_i, it in enumerate(r.get("items") or []):
            name = str(it.get("name") or "").strip()
            if not name:
                continue
            stamp_code = str(it.get("stampCode") or "unverifiable")
            confirmed = stamp_code == "confirmed"
            entity_url = str(it.get("entityUrl") or "")
            token = _entity_token(it)
            if not entity_url and token:
                entity_url = registry_engine.GENRANK_ENTITY_BASE + token
            reason = str(it.get("reason") or "")
            if not reason:
                reason = (
                    f"{r.get('regionName') or short} 전기공사업 등록 명부에서 '{name}'와 일치하는 등록업체를 찾지 못했습니다."
                    if not confirmed
                    else f"명부에서 상호·지역이 일치했습니다 ({it.get('regNo') or ''})."
                )
            item = {
                "idx": idx,
                "region": slug,
                "regionName": str(r.get("regionName") or short),
                "shortName": short,
                "rank": int(it.get("rank") or (local_i + 1)),
                "name": name,
                "stampCode": stamp_code,
                "rawStampLabel": str(it.get("stampLabel") or ""),
                "stampLabel": CONFIRMED_LABEL if confirmed else UNCONFIRMED_LABEL,
                "confirmed": confirmed,
                "tripped": not confirmed,
                "regNo": it.get("regNo") or "",
                "address": it.get("address") or "",
                "asOf": it.get("asOf") or REGISTRY_BASIS_DATE,
                "matchKind": it.get("matchKind") or "",
                "matchBasis": (
                    "완전 일치 (상호 원문 동일)"
                    if it.get("matchKind") == "exact"
                    else ("정규화 일치 (법인 표기·공백·특수문자 제거 후 동일)" if it.get("matchKind") == "normalized" else "")
                ),
                "reason": reason,
                "candidateNote": str(it.get("candidateNote") or ""),
                "token": token,
                "entityUrl": entity_url,
                "localUrl": local_entity_path(token),
                "officialUrl": _official_url(slug),
                "officialLabel": OFFICIAL_LABEL,
                "inquiryText": f"{PHONE_FIRST_LINE} ({short} {name})",
            }
            items.append(item)
            idx += 1
        ai_n = len(items)
        conf_n = sum(1 for x in items if x["confirmed"])
        unc_n = ai_n - conf_n
        pct = _pct(unc_n, ai_n)
        pct_text = f"{pct:.1f}%" if pct is not None else "—"
        ratio = _ratio_text(unc_n, ai_n)
        regions_out.append(
            {
                "slug": slug,
                "name": str(r.get("regionName") or short),
                "shortName": short,
                "registeredCount": int(r.get("registeredCount") or 0),
                "sourceBasisDate": str(r.get("sourceBasisDate") or REGISTRY_BASIS_DATE),
                "datasetUrl": _official_url(slug),
                "aiCount": ai_n,
                "confirmedCount": conf_n,
                "unconfirmedCount": unc_n,
                "unconfirmedPct": pct,
                "ratioText": ratio,
                "ratioLabel": f"{ratio} ({unc_n}/{ai_n} · {pct_text}) 명부 미확인",
                "cityLabel": f"{short} · {ratio} ({unc_n}/{ai_n} · {pct_text}) 명부 미확인",
                "items": items,
            }
        )
    if not regions_out:
        return base
    total_n = sum(x["aiCount"] for x in regions_out)
    conf_t = sum(x["confirmedCount"] for x in regions_out)
    unc_t = total_n - conf_t
    pct_t = _pct(unc_t, total_n)
    pct_text_t = f"{pct_t:.1f}%" if pct_t is not None else "—"
    ratio_t = _ratio_text(unc_t, total_n)
    reg_t = sum(x["registeredCount"] for x in regions_out)
    registered_text = " · ".join(
        f"{x['shortName']} {x['registeredCount']:,}곳" for x in regions_out
    )
    base.update(
        {
            "available": True,
            "totalCount": total_n,
            "confirmedCount": conf_t,
            "unconfirmedCount": unc_t,
            "unconfirmedPct": pct_t,
            "ratioText": ratio_t,
            "ratioLabel": f"{ratio_t} ({unc_t}/{total_n} · {pct_text_t}) 명부 미확인",
            "registeredTotal": reg_t,
            "registeredText": f"등록 명부 {reg_t:,}곳 ({registered_text})",
            "factsLine": f"등록 명부 {reg_t:,}곳 ({registered_text}) · AI 추천 {total_n}곳 · {SAFE_NOTICE}",
            "regions": regions_out,
        }
    )
    return base


def render_breaker_section(slip: Any) -> str:
    """첫 화면 v10.0 가상 두꺼비집 HTML(+ 정적 JSON 인라인). 실측이 없으면 빈 문자열."""
    data = build_breaker_data(slip)
    if not data.get("available"):
        return ""
    total = data["totalCount"]
    unc = data["unconfirmedCount"]
    pct_text = f"{data['unconfirmedPct']:.1f}%" if data["unconfirmedPct"] is not None else "—"

    tabs = [
        f'<button type="button" role="tab" class="brk-tab is-active" aria-selected="true" data-breaker-city="all" aria-label="전체 {total}칸 보기">{esc("전체")}</button>'
    ]
    rows_html: list[str] = []
    for reg in data["regions"]:
        slug = reg["slug"]
        short = reg["shortName"]
        stats = f"명부 확인 {reg['confirmedCount']}/{reg['aiCount']}"
        tabs.append(
            f'<button type="button" role="tab" class="brk-tab" aria-selected="false" data-breaker-city="{esc(slug)}" '
            f'aria-label="{esc(short)} {reg["aiCount"]}칸 보기">{esc(short)}</button>'
        )
        slots: list[str] = []
        for it in reg["items"]:
            tripped = "1" if it["tripped"] else "0"
            if it["confirmed"]:
                aria = f"{short} {it['rank']}번 칸 {it['name']} — 등록 확인"
            else:
                aria = f"{short} {it['rank']}번 칸 {it['name']} — {UNCONFIRMED_LABEL}"
            slots.append(
                f'<button type="button" class="brk-slot" data-breaker-item data-brk-idx="{it["idx"]}" '
                f'data-brk-region="{esc(slug)}" data-brk-tripped="{tripped}" data-state="off" '
                f'aria-label="{esc(aria)} · 메인 스위치를 올리면 결과가 표시됩니다">'
                f'<svg class="brk-svg" viewBox="0 0 40 46" aria-hidden="true" focusable="false">'
                f'<rect class="brk-body" x="4" y="2" width="32" height="42" rx="3"/>'
                f'<rect class="brk-well" x="9" y="6" width="22" height="24" rx="2"/>'
                f'<rect class="brk-lever" x="11" y="8" width="18" height="11" rx="1.5"/>'
                f'<rect class="brk-line" x="13" y="35" width="14" height="3" rx="1.5"/>'
                f"</svg>"
                f'<span class="brk-tag mono" data-breaker-tag>{it["rank"]}</span>'
                f'<span class="brk-name" data-breaker-name>{esc(it["name"])}</span>'
                f"</button>"
            )
        rows_html.append(
            f'<div class="brk-row" data-breaker-row="{esc(slug)}">'
            f'<p class="brk-row-head"><span class="brk-city"><strong>{esc(short)}</strong> 등록 {reg["registeredCount"]:,}곳</span>'
            f'<span class="brk-row-stat mono" data-breaker-row-stat>{esc(stats)}</span></p>'
            f'<div class="brk-slots" data-breaker-slots>{"".join(slots)}</div>'
            f"</div>"
        )

    card = (
        '<section class="brk-card" id="breaker-card" data-breaker-card hidden tabindex="-1" aria-label="차단기 근거 카드" aria-live="polite">'
        '<div class="brk-card-head">'
        '<span class="brk-card-stamp" data-card-stamp></span>'
        '<button type="button" class="brk-card-close" data-breaker-card-close aria-label="근거 카드 닫기">닫기</button>'
        "</div>"
        # v11.0 — 근거 카드 최상단: 업체별 개별 페이지(/b/) · GenRank(/e/) 직링크
        '<p class="brk-card-toplinks" data-card-toplinks>'
        '<a class="brk-card-open" data-card-local-link href="/b/services-home-electrical/" hidden>업체 상세 페이지 · AI 추천 확인증 →</a>'
        '<a class="brk-card-e" data-card-e-link href="https://www.genrank.com/ko-kr/e/" target="_blank" rel="noopener" hidden>GenRank /e/ 원문 ↗</a>'
        f'{source_badge_html("breaker-card")}'
        "</p>"
        '<h3 class="brk-card-name" data-card-name></h3>'
        '<p class="brk-card-meta mono" data-card-meta></p>'
        '<p class="brk-card-actions"><button type="button" class="brk-card-add" data-card-compare-add aria-pressed="false">비교함 담기</button></p>'
        '<dl class="brk-card-dl">'
        '<div class="brk-card-row"><dt data-card-reason-label>명부 미확인 근거</dt><dd data-card-reason></dd></div>'
        f'<div class="brk-card-row"><dt>확인 기준</dt><dd data-card-basis>{esc(CHECK_BASIS)}</dd></div>'
        '<div class="brk-card-row"><dt>원자료</dt><dd class="brk-card-links" data-card-links></dd></div>'
        '<div class="brk-card-row"><dt>전화 첫 질문</dt><dd class="brk-card-q" data-card-question></dd></div>'
        "</dl>"
        f'<p class="brk-card-foot">{esc(SAFE_NOTICE)} · 출처 {esc(data["sourceLine"])} · {source_badge_html("breaker-card-foot")}</p>'
        "</section>"
    )

    # v11.0 — 업체별 개별 페이지 목록(24곳) + 비교함 담기 버튼 (SSR: 첫 HTML에 /b/ 24개 · /e/ 24개 직링크)
    idx_rows: list[str] = []
    for reg in data["regions"]:
        for it in reg["items"]:
            loc = it.get("localUrl") or ""
            eu = it.get("entityUrl") or ""
            conf = bool(it["confirmed"])
            stamp_cls = "brk-idx-stamp" if conf else "brk-idx-stamp is-red"
            links: list[str] = []
            if loc:
                links.append(
                    f'<a class="brk-idx-link brk-idx-local" href="{esc(loc)}" data-entity-local="{it["idx"]}">'
                    f'{esc(it["shortName"])} {it["rank"]}위 {esc(it["name"])} 상세 페이지 →</a>'
                )
            if eu:
                links.append(
                    f'<a class="brk-idx-link brk-idx-e" href="{esc(eu)}" target="_blank" rel="noopener" data-entity-genrank="{it["idx"]}">'
                    f'GenRank /e/ 원문 ↗</a>'
                )
            idx_rows.append(
                f'<li class="brk-idx-row" data-brk-index="{it["idx"]}" data-brk-region="{esc(it["region"])}" data-confirmed="{"1" if conf else "0"}">'
                f'<span class="brk-idx-meta mono">{esc(it["shortName"])} {it["rank"]}위</span>'
                f'<span class="brk-idx-name">{esc(it["name"])}</span>'
                f'<span class="{stamp_cls}">{esc(it["stampLabel"])}</span>'
                f'<span class="brk-idx-links">{"".join(links)}</span>'
                f'<button type="button" class="brk-idx-add" data-compare-add="{it["idx"]}" aria-pressed="false" '
                f'aria-label="{esc(it["name"])} 비교함에 담기">비교함 담기</button>'
                f"</li>"
            )

    slip_links = " ".join(
        f'<a class="brk-page-link" href="/slip/{slug}/electrical">{short} 전기공사/수리 확인증</a>'
        for slug, short in SLIP_PAGE_LINKS
    )
    q_links = " ".join(
        f'<a class="brk-page-link" href="/q/{slug}">{esc(label)}</a>' for slug, label in QUESTION_PAGE_LINKS
    )
    pages_nav = (
        '<nav class="brk-pages" aria-label="개별 페이지 주소">'
        '<p class="brk-pages-title mono">개별 페이지 주소 — 도시·업종·질문마다 따로 열립니다</p>'
        f'<p class="brk-pages-row"><a class="brk-page-link" href="{CATEGORY_PAGE_PATH}">전기 공사업체 업종 페이지</a> {slip_links}</p>'
        f'<p class="brk-pages-row">{q_links} <a class="brk-page-link" href="/sitemap.xml">sitemap.xml</a></p>'
        "</nav>"
    )

    check_items_html = "".join(
        f'<li class="brk-check-item"><label class="brk-check-label">'
        f'<input type="checkbox" class="brk-check-box" data-callcheck="{key}">'
        f"<span>{esc(text)}</span></label></li>"
        for key, text in CHECKLIST_ITEMS
    )
    next_html = (
        '<section class="brk-next" id="breaker-next" data-v11-next aria-labelledby="brk-next-title">'
        '<h2 class="brk-next-title" id="brk-next-title">결과 확인 뒤 — 이어서 할 3가지</h2>'
        '<div class="brk-next-grid">'
        '<article class="brk-next-card" data-next-card="compare">'
        '<h3 class="brk-next-h">① 업체 비교함 <span class="mono" data-compare-count>0</span>/4</h3>'
        '<p class="brk-next-lead">목록의 「비교함 담기」로 업체를 고르면 명부 상태·등록번호·기준일을 나란히 비교합니다. 이 기기(localStorage)에만 저장됩니다.</p>'
        '<ul class="brk-compare-chips" data-compare-chips>'
        '<li class="brk-compare-empty" data-compare-empty>아직 담은 업체가 없습니다 — 아래 24곳 목록에서 「비교함 담기」를 누르세요.</li>'
        "</ul>"
        '<p class="brk-next-actions">'
        '<button type="button" class="brk-btn" data-compare-open aria-expanded="false">비교표 열기</button>'
        '<button type="button" class="brk-btn brk-btn-ghost" data-compare-copy>비교 결과 복사</button>'
        '<button type="button" class="brk-btn brk-btn-ghost" data-compare-clear>비우기</button>'
        "</p>"
        '<p class="brk-next-status" data-compare-status aria-live="polite"></p>'
        '<div class="brk-compare-panel" data-compare-panel hidden></div>'
        "</article>"
        '<article class="brk-next-card" data-next-card="checklist">'
        '<h3 class="brk-next-h">② 전화 확인 체크리스트 <span class="mono" data-callcheck-state>0/5</span></h3>'
        '<p class="brk-next-lead">전화를 걸기 전에 하나씩 확인하고 체크하세요. 체크 상태는 이 기기에만 저장됩니다.</p>'
        f'<ul class="brk-check-list">{check_items_html}</ul>'
        '<p class="brk-next-actions">'
        '<button type="button" class="brk-btn" data-callcheck-copy>체크리스트 복사</button>'
        '<button type="button" class="brk-btn brk-btn-ghost" data-callcheck-print>인쇄</button>'
        '<button type="button" class="brk-btn brk-btn-ghost" data-callcheck-reset>초기화</button>'
        "</p>"
        '<p class="brk-next-status" data-callcheck-msg aria-live="polite"></p>'
        "</article>"
        '<article class="brk-next-card" data-next-card="revisit">'
        '<h3 class="brk-next-h">③ 다음 주 변화 알림</h3>'
        f'<p class="brk-next-lead">측정 주 <strong>{esc(data["edition"])}</strong>의 24곳 상태를 이 기기에 저장해 두면 다음 방문 때 바뀐 곳을 바로 보여 줍니다. 측정 주가 바뀌면 다시 받습니다.</p>'
        '<p class="brk-next-actions">'
        '<button type="button" class="brk-btn" data-snapshot-save>이번 측정 주 상태 저장</button>'
        '<a class="brk-btn brk-btn-link" href="/api/recheck.ics" data-recheck-ics>다음 측정 주 재확인 .ics</a>'
        '<a class="brk-btn brk-btn-link" href="/api/changes.xml" data-changes-rss>변화 알림 RSS</a>'
        "</p>"
        '<p class="brk-next-actions">'
        '<a class="brk-btn brk-btn-ghost brk-btn-link" href="/api/market-gap.csv" download data-export-csv>대조 24행 CSV 내려받기</a>'
        '<a class="brk-btn brk-btn-ghost brk-btn-link" href="/api/market-gap.json" data-export-json>JSON</a>'
        "</p>"
        '<p class="brk-next-status" data-snapshot-state aria-live="polite" hidden></p>'
        "</article>"
        "</div>"
        "</section>"
    )

    data_json = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    noscript = (
        f'<noscript><p class="brk-noscript">JavaScript를 켜면 {total}칸 차단기 체험이 동작합니다. '
        f'AI 추천 {total}곳 중 {unc}곳({pct_text})이 {UNCONFIRMED_LABEL} — 아래 확인증 영수증에서도 같은 결과를 봅니다.</p></noscript>'
    )
    return f"""<section class="brk-panel" id="breaker-panel" data-breaker-root data-state="idle" data-view="all"
  data-total="{total}" data-confirmed="{data['confirmedCount']}" data-unconfirmed="{unc}" data-unconfirmed-pct="{pct_text}"
  data-ratio-label="{esc(data['ratioLabel'])}" aria-labelledby="brk-title">
  <header class="brk-head">
    <div class="brk-head-text">
      <p class="brk-kicker mono">가상 두꺼비집 · 분전함</p>
      <h2 class="brk-title" id="brk-title">AI 추천 전기업체 {total}곳, 메인 스위치를 올려 확인</h2>
    </div>
    <button type="button" class="brk-mute" data-breaker-mute aria-pressed="false" aria-label="틱 효과음 소리 켜짐 — 누르면 음소거">소리 켜짐</button>
  </header>
  <div class="brk-top">
    <button type="button" class="brk-main" data-breaker-main aria-pressed="false" aria-label="메인 차단기 스위치 올리기">
      <svg class="brk-main-svg" viewBox="0 0 64 96" aria-hidden="true" focusable="false">
        <rect x="4" y="4" width="56" height="88" rx="4" class="brk-main-body"/>
        <rect x="14" y="12" width="36" height="40" rx="3" class="brk-main-well"/>
        <rect x="18" y="16" width="28" height="20" rx="2" class="brk-main-lever"/>
        <rect x="18" y="58" width="28" height="4" rx="2" class="brk-main-line"/>
        <rect x="18" y="68" width="28" height="4" rx="2" class="brk-main-line"/>
      </svg>
      <span class="brk-main-cap mono">MAIN</span>
      <span class="brk-main-state mono" data-breaker-main-state>OFF</span>
    </button>
    <div class="brk-big" data-breaker-big aria-live="polite">
      <p class="brk-hint" data-breaker-hint>메인 스위치를 올리면 {total}칸이 차례로 켜지고, {UNCONFIRMED_LABEL} 칸이 떨어집니다.</p>
      <p class="brk-result" data-breaker-result data-breaker-label="{esc(data['ratioLabel'])}" hidden><span class="brk-ratio" data-breaker-ratio>{esc(data['ratioText'])}</span> <span class="brk-sub" data-breaker-sub>({unc}/{total} · {pct_text})</span> <span class="brk-word">명부 미확인</span></p>
      <p class="brk-subline" data-breaker-subline hidden></p>
    </div>
  </div>
  <div class="brk-tabs" role="tablist" aria-label="4도시 전환 (부산·대구·대전·광주)">{"".join(tabs)}</div>
  <div class="brk-grid" data-breaker-grid>{"".join(rows_html)}</div>
  <p class="brk-legend"><span class="brk-red"><strong>틱!</strong></span> 빨간 칸 = <strong>{UNCONFIRMED_LABEL}</strong> — 눌러서 근거 보기 · 검은 칸 = {CONFIRMED_LABEL} · <strong>전화로 등록번호 확인</strong></p>
  {card}
  <div class="brk-index-wrap" id="breaker-index" data-breaker-index>
    <h2 class="brk-index-title">업체별 개별 페이지 {total}곳 — 업체 상세(/b/) · GenRank(/e/) 직링크</h2>
    <ol class="brk-index-list">{"".join(idx_rows)}</ol>
  </div>
  {pages_nav}
  {next_html}
  <p class="brk-scope" data-breaker-scope>{esc(data['unconfirmedScope'])}</p>
  <p class="brk-facts" data-breaker-facts>{esc(data['factsLine'])}</p>
  <p class="brk-source mono">출처 {esc(data['sourceLine'])} · {source_badge_html('breaker-source')}</p>
  {noscript}
</section>
<script type="application/json" id="cs-breaker-data">{data_json}</script>"""


__all__ = [
    "SCHEMA",
    "UNCONFIRMED_LABEL",
    "CONFIRMED_LABEL",
    "SAFE_NOTICE",
    "PHONE_FIRST_LINE",
    "CHECK_BASIS",
    "ENTITY_CATEGORY",
    "ENTITY_PAGE_BASE",
    "CHECKLIST_ITEMS",
    "build_breaker_data",
    "local_entity_path",
    "render_breaker_section",
]
