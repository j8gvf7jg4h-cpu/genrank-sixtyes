"""CallSlip v8 — 「여기서만 알 수 있는 사실 3가지」 발견 엔진.

GenRank 지역 질문 결과(`RegionSpot`)와 외부 공개 기준(`app.domain_data`)을 교차해
단순 '몇 곳이 언급했나' 카운트를 넘어선 사실을 계산한다.

1. 계절·도시 기후 리스크: 기상청 1991~2020 평년값 × 업종 × 이번 달(KST)
2. 공공 분쟁 체크: 공정위 소비자분쟁해결기준 · 약관법 · 건설산업기본법 · 전기공사업법 ·
   부가가치세법 · 한국소비자원 피해주의보
3. GenRank 데이터 내부의 숨은 사실:
   - 중개 플랫폼 편중률(Platform Skew) vs 지역 직영 후보(Hidden Direct Contractor)
   - 질문 의도 사각지대(Intent Gap: 긴급수리 vs 잘하는 업체 질문의 1순위 격차)
   - 중앙값 대비 이상치·단독 1순위 주장(Outlier) — 의도 비교 데이터가 없을 때

모든 계산은 응답 값에서 실행 시점에 수행하며, 플랫폼 분류는 CallSlip 자체 분류다.
"""

from __future__ import annotations

import statistics
from typing import Any

from app import domain_data as dd

GENRANK_BASE = "https://www.genrank.com/ko-kr"


def _pct(value: float) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return f"{text}%"


def _entity_url(brand_slug: str | None, question_slug: str, category: str, region_slug: str) -> str:
    if brand_slug:
        return f"{GENRANK_BASE}/e/{brand_slug}"
    if question_slug:
        return f"{GENRANK_BASE}/q/{question_slug}"
    return f"{GENRANK_BASE}/c/{category}/r/{region_slug}"


def _surface_names(spot: Any) -> dict[str, str]:
    names: dict[str, str] = {}
    for s in getattr(spot, "surfaces", []) or []:
        mid = getattr(s, "model_id", "") or ""
        names[mid] = getattr(s, "name", "") or mid
    return names


def _first_picks(spot: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for s in getattr(spot, "surfaces", []) or []:
        picks = list(getattr(s, "picks", []) or [])
        out.append({"model_id": getattr(s, "model_id", "") or "", "surface": getattr(s, "name", "") or "", "pick": picks[0] if picks else ""})
    return out


def _brand_by_name(spot: Any, name: str) -> Any | None:
    for b in getattr(spot, "brands", []) or []:
        if (b.name or "").strip() == (name or "").strip():
            return b
    return None


# --- ③-a 중개 플랫폼 편중률 + 숨은 직영 후보 ------------------------------------
def platform_skew(spot: Any, *, selected_brand: Any | None = None) -> dict[str, Any]:
    """상위 6곳·1순위 픽·언급량에서 중개·매칭 플랫폼이 차지하는 비중과 직영 후보."""
    brands = [b for b in (getattr(spot, "brands", []) or []) if (b.mentions or 0) > 0]
    top = brands[:6]
    top_n = len(top)
    plat_top = [b for b in top if dd.platform_of(b.name)]
    slot_share = round(100.0 * len(plat_top) / top_n, 1) if top_n else 0.0
    top_mentions = sum(b.mentions for b in top)
    plat_mentions = sum(b.mentions for b in plat_top)
    mention_share = round(100.0 * plat_mentions / top_mentions, 1) if top_mentions else 0.0
    plat_names = [b.name for b in plat_top]

    first = _first_picks(spot)
    first_plat = [p for p in first if dd.platform_of(p["pick"])]
    first_total = len(first)
    first_share = round(100.0 * len(first_plat) / first_total, 1) if first_total else 0.0

    if slot_share >= 20.0:
        warning = (
            f"[플랫폼 편중 경고: AI 추천 상위 {top_n}곳 중 {_pct(slot_share)}"
            f"({len(plat_top)}곳: {', '.join(plat_names)})가 중개앱 — 직영 전화번호는 별도 확인 필요]"
        )
        tone = "warn"
    else:
        warning = (
            f"[플랫폼 편중 낮음: AI 추천 상위 {top_n}곳 중 중개앱 {_pct(slot_share)}"
            f"{'(' + ', '.join(plat_names) + ')' if plat_names else ''} — 이름 기준 자동 분류]"
        )
        tone = "calm"

    # Hidden Direct Contractor — 중개앱이 아닌 후보 중 '언급은 많은데 일부 AI가 빼먹은' 업체
    direct_pool = [b for b in brands if dd.platform_of(b.name) is None]
    chosen = None
    if direct_pool:
        sel_slug = getattr(selected_brand, "slug", None) if selected_brand is not None else None
        sel_id = getattr(selected_brand, "id", None) if selected_brand is not None else None
        preferred = [b for b in direct_pool if (b.slug or b.id) not in {sel_slug, sel_id}] or direct_pool

        def _score(b: Any) -> tuple[int, int, int]:
            return (
                int(b.mentions or 0) * (len(b.omitted_ids or []) + 1),
                -int(b.rank or 99),
                int(b.mentions or 0),
            )

        chosen = max(preferred, key=_score)

    hidden: dict[str, Any] | None = None
    if chosen is not None:
        names = _surface_names(spot)
        omitted = [names.get(mid, mid) for mid in (chosen.omitted_ids or [])]
        misses = len(omitted)
        # UUID 형태의 id는 링크에 노출하지 않는다(v7.2) — slug가 없으면 빈 값 → 질문 원문 링크로 대체
        import re as _re
        _uuid = _re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
        slug_ok = (chosen.slug or "") if chosen.slug and not _uuid.match(chosen.slug) else ""
        hidden = {
            "name": chosen.name,
            "slug": slug_ok or f"cand-{int(chosen.rank or 0)}",
            "rank": int(chosen.rank or 0),
            "mentions": int(chosen.mentions or 0),
            "consensus": int(chosen.consensus or 0),
            "omitted": omitted,
            "label": "Hidden Direct Contractor · 중개앱 아닌 직영 후보(이름 분류)",
            "statement": (
                f"AI가 덜 비춘 직영 후보: {chosen.name} — 4주 언급 {int(chosen.mentions)}회(후보 {len(brands)}곳 중 {int(chosen.rank)}위), "
                f"AI 6곳 중 {int(chosen.consensus)}곳만 언급"
                + (f"(누락 {misses}곳: {', '.join(omitted[:3])})" if omitted else "(6곳 모두 언급)")
                + "."
            ),
            "action": (
                f"전화 전 행동: {chosen.name}{'은(는)' if not chosen.name.endswith('씨') else '은'} 중개앱 목록에 없는 직영 후보 — "
                "GenRank 원문에서 업체 정보를 확인하고, 전화하면 '중개 수수료 없이 직영 번호가 맞는지'를 먼저 물으세요."
            ),
            "genrank_url": _entity_url(slug_ok, "", "", ""),
        }

    return {
        "topN": top_n,
        "slotShare": slot_share,
        "platformCount": len(plat_top),
        "platformNames": plat_names,
        "mentionShare": mention_share,
        "firstPickShare": first_share,
        "firstPickPlatformCount": len(first_plat),
        "firstPickTotal": first_total,
        "firstPickPlatformNames": sorted({p["pick"] for p in first_plat}),
        "warning": warning,
        "tone": tone,
        "hidden": hidden,
        "classification": "중개·매칭 플랫폼 분류는 CallSlip 자체 분류(숨고·미소·크몽·당근·오늘의집·집닥 이름 정확 일치)",
        "rules": dd.platform_rules_payload(),
    }


# --- ③-b 질문 의도 사각지대(Intent Gap) ----------------------------------------
def intent_gap(spot: Any, contrast: dict[str, Any] | None, *, question_text: str = "") -> dict[str, Any] | None:
    """같은 업종의 다른 의도 질문(예: 긴급·저렴 출장수리)과 1순위 중개앱 비중을 비교한다."""
    if not contrast:
        return None
    first = _first_picks(spot)
    cur_total = len(first)
    if cur_total == 0:
        return None
    cur_plat = [p for p in first if dd.platform_of(p["pick"])]
    cur_share = round(100.0 * len(cur_plat) / cur_total, 1)
    contrast_first = contrast.get("first_picks") or []
    c_total = len(contrast_first)
    if c_total == 0:
        return None
    c_plat = [p for p in contrast_first if dd.platform_of(p.get("pick"))]
    c_share = round(100.0 * len(c_plat) / c_total, 1)
    gap = round(c_share - cur_share, 1)
    c_names = sorted({p.get("pick") for p in c_plat if p.get("pick")})
    c_text = contrast.get("text") or contrast.get("slug") or "다른 의도 질문"
    c_slug = contrast.get("slug") or ""
    c_intent = contrast.get("intent") or "transactional"
    statement = (
        f"질문 의도 사각지대: '{c_text}'({_intent_ko(c_intent)} 질문)에서는 AI {c_total}곳 중 {len(c_plat)}곳({_pct(c_share)})이 "
        f"1순위로 중개앱({', '.join(c_names[:3])})을 꼽았는데, 여기 '{question_text or '이 지역'}' 질문에서는 "
        f"1순위 중개앱이 {len(cur_plat)}곳({_pct(cur_share)})입니다."
    )
    if gap >= 20:
        headline = f"질문 의도만 바꾸면 중개앱 1순위가 {_pct(cur_share)} → {_pct(c_share)} (+{gap:.1f}%p)"
        action = "급할수록 중개앱 1순위가 됩니다 — 전화 전에 이 지역 직영 후보의 직영 번호를 먼저 확보하세요."
    else:
        headline = f"질문 의도별 1순위 중개앱 비중 {_pct(cur_share)} ↔ {_pct(c_share)} ({gap:+.1f}%p)"
        action = "의도가 바뀌어도 1순위가 중개앱이면, 지역 직영 후보를 하나 이상 후보에 남겨 두고 전화하세요."
    return {
        "label": "Intent Gap · 질문 의도 사각지대",
        "question": c_text,
        "questionSlug": c_slug,
        "intent": c_intent,
        "contrastPlatformFirst": len(c_plat),
        "contrastTotal": c_total,
        "contrastShare": c_share,
        "currentPlatformFirst": len(cur_plat),
        "currentTotal": cur_total,
        "currentShare": cur_share,
        "gapPp": gap,
        "headline": headline,
        "statement": statement,
        "action": action,
        "genrank_url": f"{GENRANK_BASE}/q/{c_slug}" if c_slug else "",
    }


def _intent_ko(intent: str) -> str:
    return {
        "transactional": "거래·긴급",
        "best": "추천",
        "choose": "선택",
        "compare": "비교",
    }.get(str(intent or "").lower(), str(intent or "기타"))


# --- ③-c 중앙값 대비 이상치·단독 주장(Outlier) ----------------------------------
def outlier_fact(spot: Any) -> dict[str, Any] | None:
    brands = [b for b in (getattr(spot, "brands", []) or []) if (b.mentions or 0) > 0]
    if not brands:
        return None
    med = float(statistics.median([int(b.mentions or 0) for b in brands]))
    top1 = brands[0]

    # 단독 1순위 주장: 한 AI 표면만 1순위로 꼽은 업체 중 합의가 가장 약한 후보
    first = _first_picks(spot)
    counts: dict[str, int] = {}
    for p in first:
        if p["pick"]:
            counts[p["pick"]] = counts.get(p["pick"], 0) + 1
    lone: list[dict[str, Any]] = []
    for p in first:
        if p["pick"] and counts.get(p["pick"]) == 1:
            b = _brand_by_name(spot, p["pick"])
            if b is not None:
                lone.append({"surface": p["surface"], "name": p["pick"], "brand": b})
    lone.sort(key=lambda x: (int(x["brand"].consensus or 0), -int(x["brand"].mentions or 0)))

    if lone:
        pick = lone[0]
        b = pick["brand"]
        headline = f"단독 1순위 주장: {pick['surface']}만 1순위로 {pick['name']} — 4주 합의 {int(b.consensus)}/6"
        statement = (
            f"단독 주장 이상치: AI {len(first)}곳 중 1곳({pick['surface']})만 1순위로 '{pick['name']}'을 꼽았습니다 — "
            f"4주 합의는 {int(b.consensus)}/6곳·언급 {int(b.mentions)}회"
            + (f", 누락 {len(b.omitted_ids or [])}곳." if b.omitted_ids else ".")
        )
        action = "한 AI의 1순위만 보고 전화하지 말고, GenRank 원문에서 그 업체의 4주 언급과 미언급 AI 표면을 대조하세요."
        kind = "lone_first"
        extra = {"surface": pick["surface"], "name": pick["name"], "consensus": int(b.consensus), "mentions": int(b.mentions)}
    else:
        ratio = (int(top1.mentions) / med) if med > 0 else 0.0
        headline = f"중앙값 대비 이상치: 1위 {top1.name} 언급 {int(top1.mentions)}회 = 후보 중앙값 {med:g}회의 {ratio:.2f}배"
        statement = (
            f"이상치: 1위 {top1.name}의 4주 언급 {int(top1.mentions)}회는 후보 {len(brands)}곳 중앙값 {med:g}회의 "
            f"{ratio:.2f}배 — 상위 1곳에 AI 추천이 쏠려 있습니다."
        )
        action = "1위만 후보로 두지 말고, 중앙값 이상 직영 후보 1곳을 함께 적어 전화 비교하세요."
        kind = "median_outlier"
        extra = {"name": top1.name, "mentions": int(top1.mentions), "median": med, "ratio": round(ratio, 2)}
    return {
        "label": "Outlier · 단독 주장·이상치 발견",
        "kind": kind,
        "headline": headline,
        "statement": statement,
        "action": action,
        **extra,
    }


# --- 3가지 발견 조립 ------------------------------------------------------------
def build_discoveries(
    spot: Any | None,
    *,
    region: dict[str, str],
    job: dict[str, str],
    selected_brand: Any | None = None,
    question_slug: str = "",
    question_text: str = "",
    month: int | None = None,
    contrast: dict[str, Any] | None = None,
    genrank_category_url: str = "",
) -> dict[str, Any]:
    """영수증 최상단 「여기서만 알 수 있는 사실 3가지」 + 플랫폼·의도·이상치 상세."""
    climate = dd.climate_risk(region.get("slug", "busan"), job.get("key", "electrical"), month)
    dispute = dd.dispute_fact(job.get("key", "electrical"), region.get("name_ko", ""))
    category = job.get("category", "services-home-electrical")
    q_slug = question_slug or (getattr(spot, "question_slug", None) if spot is not None else "") or ""
    q_text = question_text or (getattr(spot, "question_text", None) if spot is not None else "") or ""
    region_slug = region.get("slug", "busan")
    genrank_question = f"{GENRANK_BASE}/q/{q_slug}" if q_slug else f"{GENRANK_BASE}/c/{category}/r/{region_slug}"
    genrank_region = f"{GENRANK_BASE}/c/{category}/r/{region_slug}"
    if not genrank_category_url:
        genrank_category_url = f"{GENRANK_BASE}/c/{category}"

    skew = platform_skew(spot, selected_brand=selected_brand) if spot is not None and getattr(spot, "brands", None) else {
        "topN": 0, "slotShare": 0.0, "platformCount": 0, "platformNames": [], "mentionShare": 0.0,
        "firstPickShare": 0.0, "firstPickPlatformCount": 0, "firstPickTotal": 0, "firstPickPlatformNames": [],
        "warning": "[플랫폼 편중 확인 불가: 이 지역·항목은 실측 후보가 없습니다]",
        "tone": "calm", "hidden": None,
        "classification": "중개·매칭 플랫폼 분류는 CallSlip 자체 분류",
        "rules": dd.platform_rules_payload(),
    }
    gap = intent_gap(spot, contrast, question_text=q_text) if spot is not None else None
    outlier = outlier_fact(spot) if spot is not None and gap is None else None

    # ③ 플랫폼 편중 카드 — 플랫폼 비중 + 숨은 직영 + 의도 사각지대/이상치 + GenRank 링크
    platform_links: list[dict[str, str]] = []
    if q_slug:
        platform_links.append({"label": "GenRank 원문 ↗", "url": genrank_question})
    platform_links.append({"label": "GenRank 지역 지수 ↗", "url": genrank_region})

    subtitle_bits = [
        f"상위 {skew['topN']}곳 중 중개앱 {_pct(skew['slotShare'])}",
        f"1순위 중개앱 {_pct(skew['firstPickShare'])}",
    ]
    platform_fact: dict[str, Any] = {
        "kind": "platform",
        "label": "발견 ③ · GenRank 데이터 내부 교차 — 중개 플랫폼 편중 vs 직영 후보",
        "title": skew["warning"],
        "tone": skew["tone"],
        "summary": " · ".join(subtitle_bits),
        "skew": skew,
        "hidden": skew.get("hidden"),
        "intentGap": gap,
        "outlier": outlier,
        "links": platform_links,
        "sources": [],
        "sourceLine": "데이터: GenRank.com API v2 지역 질문 결과(4주) · 플랫폼 분류는 CallSlip 자체 분류",
        "genrankUrl": genrank_question,
        "discoveryLine": (
            f"여기서만 보이는 발견: {skew['warning']} → 전화 전 행동: "
            + (skew["hidden"]["action"].replace("전화 전 행동: ", "") if skew.get("hidden") else "직영 번호를 별도 확인하세요.")
        ),
    }

    if platform_fact.get("hidden") and not platform_fact["hidden"].get("genrank_url"):
        platform_fact["hidden"]["genrank_url"] = genrank_question

    # ① 기후 카드
    climate_fact: dict[str, Any] = {
        "kind": "climate",
        "label": "발견 ① · 기상청 평년값 × 도시 × 업종 × 이번 달",
        "title": f"{climate['levelBadge']} {climate['title']}",
        "badge": climate["levelBadge"],
        "level": climate["level"],
        "statement": climate["judgment"],
        "numbers": climate["numbers"],
        "action": climate["actions"][0],
        "sources": climate["sources"],
        "sourceLine": climate["sourceLine"],
        "genrankUrl": genrank_region,
        "genrankLabel": "GenRank 지역 지수 ↗",
        "monthLine": climate["monthLine"],
        "discoveryLine": f"여기서만 보이는 발견: {climate['monthLine']} → {climate['actions'][0]}",
    }

    # ② 분쟁 카드
    pts = dispute["points"]
    dispute_fact: dict[str, Any] = {
        "kind": "dispute",
        "label": "발견 ② · 공정위·소비자원·법령 공공 기준 × 업종",
        "title": "공공 분쟁 체크 3종 — " + " · ".join(p["title"] for p in pts),
        "badge": "[분쟁 체크 3]",
        "points": pts,
        "statement": dispute["statLine"],
        "stat": dispute["stat"],
        "action": "발주 전 행동: " + " / ".join(p["action"] for p in pts),
        "sources": dispute["sources"],
        "sourceLine": dispute["sourceLine"],
        "genrankUrl": genrank_category_url,
        "genrankLabel": "GenRank 업종 지수 ↗",
        "discoveryLine": (
            f"여기서만 보이는 발견: {dispute['statLine']} → 전화 첫 문장으로 출장비·점검료 사전 고지와 추가비 항목을 문자로 확인."
        ),
    }

    facts = [climate_fact, dispute_fact, platform_fact]
    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    for f in facts:
        for ref in f.get("sources", []) or []:
            sid = ref.get("id", "")
            if sid and sid not in seen:
                seen.add(sid)
                sources.append(ref)

    headline_bits = [climate["levelBadge"], climate["title"].split("—")[-1].strip()]
    headline_bits.append(
        f"중개앱 편중 {_pct(skew['slotShare'])}" if skew.get("topN") else "중개앱 편중 확인 불가"
    )
    headline_bits.append("출장비 사전고지·하자보증 체크")
    return {
        "schema": "callslip.discovery/v1",
        "facts": facts,
        "climate": climate,
        "dispute": dispute,
        "skew": skew,
        "intentGap": gap,
        "outlier": outlier,
        "sources": sources,
        "headline": " · ".join(headline_bits),
        "genrank": {
            "question": genrank_question,
            "category": genrank_category_url,
            "region": genrank_region,
        },
        "reuse": reuse_reason(""),
    }


def reuse_reason(next_check_date: str) -> dict[str, str]:
    """바로 쓰고 다시 찾아올 이유(영수증 첫 화면 상단·하단 공용)."""
    date_text = next_check_date or "다음 분기"
    return {
        "line": (
            f"전화 후 1초 견적 기록 → 다음 고장·다음 분기({date_text}) 점검 때 가격·AI 추천 변화 자동 비교 "
            "+ .ics 캘린더 저장"
        ),
        "short": "전화 후 1초 견적 기록 → 다음 분기 자동 비교 + .ics",
        "nextCheck": date_text,
    }


__all__ = [
    "GENRANK_BASE",
    "platform_skew",
    "intent_gap",
    "outlier_fact",
    "build_discoveries",
    "reuse_reason",
]
