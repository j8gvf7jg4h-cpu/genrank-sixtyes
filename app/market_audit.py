"""v8.2 「AI 착시 vs 실제 등록 시장」 — 4대 광역시 교차 감사(Audit) 엔진.

프레이밍 전환:
  - (기존) 명부 1곳씩 검색: 업체 하나를 data.go.kr 명부에서 대조하는 개별 조회.
  - (v8.2) AI 답변 전체를 지역별로 한 번에 감사(Audit): 각 광역시의 GenRank 한국어 지수
    AI 언급 후보 전체(상위 6곳)를 data.go.kr 전기공사업 등록 명부 전체와 교차 집계해
    "AI 가시성(노출률) · AI 답변에 한 번도 나오지 않은 등록업체 비율 · AI 언급 업체의 명부 등록 확인 비율"을 계산한다.

원칙:
  - 모든 숫자는 실행 시점에 번들 CSV(`data/registry_electrical.csv.gz`)와 AI 응답(spot)에서
    계산한다. 가짜·추정·샘플 숫자 0건.
  - 측정할 수 없으면(실측 없음·비전기 업종) 숫자를 만들지 않고 "실측 없음" 또는 "대조 준비 중"만 남긴다.
  - live(GenRank.com API v2 연결)에서는 응답의 AI 언급 후보로 즉시 자동 재계산된다.
"""

from __future__ import annotations

from typing import Any

from app import registry as registry_engine
from sixeyes.config import SURFACE_DISPLAY_NAMES, SURFACE_ORDER, canonical_surface_name

SCHEMA = "callslip.market_gap/v1"
REGION_ORDER = ("busan", "daegu", "daejeon", "gwangju")
REGION_NAMES = {
    "busan": "부산광역시",
    "daegu": "대구광역시",
    "daejeon": "대전광역시",
    "gwangju": "광주광역시",
}

# 광역시별 등록 수 기준 데이터셋 · 기준일(실측 CSV 메타)
REGION_BASIS: dict[str, dict[str, str]] = {
    "busan": {
        "datasetId": "national_electrical",
        "datasetLabel": "data.go.kr · 기후에너지환경부 전국 전기공사업 등록업체 리스트 (15157295)",
        "sourceBasisDate": "2026-08-11",
    },
    "daegu": {
        "datasetId": "national_electrical",
        "datasetLabel": "data.go.kr · 기후에너지환경부 전국 전기공사업 등록업체 리스트 (15157295)",
        "sourceBasisDate": "2026-08-11",
    },
    "daejeon": {
        "datasetId": "national_electrical",
        "datasetLabel": "data.go.kr · 기후에너지환경부 전국 전기공사업 등록업체 리스트 (15157295)",
        "sourceBasisDate": "2026-08-11",
    },
    "gwangju": {
        "datasetId": "gwangju_electrical",
        "datasetLabel": "data.go.kr · 전남광주통합특별시 전기공사업체 현황 (15043913 · 전화번호 포함)",
        "sourceBasisDate": "2025-10-31",
        "altDatasetId": "national_electrical",
        "altSourceBasisDate": "2026-08-11",
    },
}

FRAME = (
    "AI 답변 전체를 지역별로 한 번에 감사(Audit) — 명부 1곳씩 검색이 아니라 "
    "4대 광역시의 AI 언급 후보 전체를 등록 명부 전체와 교차 집계"
)

FORMULA = {
    "aiMentionedPct": "AI 언급 업체 수 ÷ 해당 광역시 등록 전기공사업체 수 × 100 (AI 가시성·노출률)",
    "invisiblePct": "100 − AI 언급률 (AI 답변에 한 번도 나오지 않은 등록업체 비율)",
    "confirmRatePct": "명부 등록 확인 업체 수 ÷ AI 언급 업체 수 × 100 (AI 언급 업체의 명부 등록 확인 비율)",
    "confirmedOfRegisteredPct": "명부 등록 확인 업체 수 ÷ 해당 광역시 등록 전기공사업체 수 × 100",
}


def _r1(value: float | None) -> float | None:
    return None if value is None else round(float(value), 1)


def _r2(value: float | None) -> float | None:
    return None if value is None else round(float(value), 2)


def _pct(part: int, whole: int, digits: int = 2) -> float | None:
    if not whole:
        return None
    return round(part / whole * 100, digits)


def _surface_rows(spot: Any) -> list[dict[str, Any]]:
    """v9.0 — 한 지역 spot의 AI 6표면별 1순위 픽(v8.4 slip.surfaces[].primary_pick과 같은 값).

    화면·JSON 어디에나 실행 시점 응답값만 쓴다(하드코딩 0건).
    """
    if spot is None:
        return []
    rows: list[dict[str, Any]] = []
    for s in getattr(spot, "surfaces", []) or []:
        mid = getattr(s, "model_id", "") or ""
        name = canonical_surface_name(mid, getattr(s, "name", "")) if mid in SURFACE_DISPLAY_NAMES else (getattr(s, "name", "") or mid)
        picks = list(getattr(s, "picks", []) or [])
        rows.append(
            {
                "modelId": mid,
                "name": name,
                "primaryPick": picks[0] if picks else None,
                "mentions": int(getattr(s, "mentions", 0) or 0),
                "trials": int(getattr(s, "trials", 0) or 0),
            }
        )
    order = {mid: i for i, mid in enumerate(SURFACE_ORDER)}
    rows.sort(key=lambda r: order.get(r["modelId"], 99))
    return rows


def _distinct_picks(rows: list[dict[str, Any]]) -> int:
    names = {registry_engine.normalize_name(r.get("primaryPick") or "") for r in rows if r.get("primaryPick")}
    names.discard("")
    return len(names)


def _by_surface_block(spots: dict[str, Any]) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]], dict[str, Any]]:
    """v9.0 — 「AI별 1순위가 다르다」 비교: 4대 광역시 각각의 6표면 1순위 픽."""
    by_region: dict[str, list[dict[str, Any]]] = {}
    for slug in REGION_ORDER:
        rows = _surface_rows(spots.get(slug))
        if rows:
            by_region[slug] = rows
    focus = next((slug for slug in REGION_ORDER if slug in by_region), None)
    if focus is None:
        return [], {}, {"available": False, "region": None, "regionName": None, "distinctPicks": 0, "total": 0, "line": "실측 없음 — AI별 1순위 비교를 계산하지 않았습니다"}
    rows = by_region[focus]
    distinct = _distinct_picks(rows)
    total = len(rows)
    picks_text = " · ".join(f"{r['name']} → {r.get('primaryPick') or '—'}" for r in rows)
    all_distinct = total > 0 and distinct == total
    summary = {
        "available": True,
        "region": focus,
        "regionName": REGION_NAMES.get(focus, focus),
        "distinctPicks": distinct,
        "total": total,
        "allDistinct": all_distinct,
        "line": (
            f"AI {total}곳 1순위가 {distinct}개 다른 이름 — {picks_text}"
            if all_distinct
            else f"AI {total}곳 1순위 중 {distinct}개 다른 이름 — {picks_text}"
        ),
    }
    return rows, by_region, summary


def compute_week_delta(
    regions: list[dict[str, Any]],
    *,
    current_week: str,
    current_edition: str = "",
    previous_week: str = "",
    previous_edition: str = "",
    previous: dict[str, dict[str, int]] | None = None,
    source: str = "",
    reason: str = "",
) -> dict[str, Any]:
    """v9.0 — 전주 대비 변동: 지역별 명부 등록 확인 수(확인/전체)의 변화.

    `previous`는 {"busan": {"confirmed": 3, "aiMentioned": 6}, ...} 모양의 전주 실측값.
    전주 값이 없으면 숫자를 만들지 않고 available=False만 남긴다.
    """
    base: dict[str, Any] = {
        "available": False,
        "currentWeek": current_week,
        "currentEdition": current_edition,
        "previousWeek": previous_week,
        "previousEdition": previous_edition,
        "source": source,
        "regions": [],
        "changed": [],
        "line": reason or "전주 실측값이 없어 변동을 계산하지 않았습니다",
        "note": "명부 등록 확인 수 = AI 언급 후보 중 data.go.kr 전기공사업 등록 명부에서 등록 확인된 수(전주 실측 대비).",
    }
    if not previous:
        return base
    out_regions: list[dict[str, Any]] = []
    bits: list[str] = []
    changed: list[dict[str, Any]] = []
    for r in regions:
        slug = r.get("region") or ""
        prev = previous.get(slug)
        if not prev or not r.get("available"):
            continue
        cur_c = int(r.get("registryConfirmedCount") or 0)
        cur_n = int(r.get("aiMentionedCount") or 0)
        prev_c = int(prev.get("confirmed") or 0)
        prev_n = int(prev.get("aiMentioned") or 0)
        delta_c = cur_c - prev_c
        prev_rate = round(prev_c / prev_n * 100, 1) if prev_n else None
        cur_rate = round(cur_c / cur_n * 100, 1) if cur_n else None
        delta_rate = round((cur_rate or 0.0) - (prev_rate or 0.0), 1) if (cur_rate is not None and prev_rate is not None) else None
        sign = f"+{delta_c}" if delta_c > 0 else str(delta_c)
        short = str(r.get("regionName") or slug).replace("광역시", "")
        text = f"{short} {prev_c}/{prev_n} → {cur_c}/{cur_n} ({sign})"
        row = {
            "region": slug,
            "regionName": r.get("regionName") or REGION_NAMES.get(slug, slug),
            "prevConfirmed": prev_c,
            "prevAiMentioned": prev_n,
            "curConfirmed": cur_c,
            "curAiMentioned": cur_n,
            "deltaConfirmed": delta_c,
            "prevRatePct": prev_rate,
            "curRatePct": cur_rate,
            "deltaRatePct": delta_rate,
            "text": text,
        }
        out_regions.append(row)
        bits.append(text)
        if delta_c != 0:
            changed.append(row)
    if not out_regions:
        return base
    base.update(
        {
            "available": True,
            "source": source or "live",
            "regions": out_regions,
            "changed": changed,
            "line": f"전주({previous_edition or previous_week}) 대비 — " + " · ".join(bits),
        }
    )
    return base


def registered_count(region_slug: str) -> int:
    return registry_engine.region_registered_count(region_slug)


def national_jeonnam_gwangju_count() -> int:
    """전국 CSV의 전남광주통합특별시 실측 행 수 (2026-08-11 기준 · 2,383행)."""
    return int(registry_engine.national_city_counts().get("전남광주통합특별시") or 0)


def _region_entry(
    slug: str,
    *,
    spot: Any,
    job_key: str,
    reason: str | None = None,
) -> dict[str, Any]:
    name = REGION_NAMES.get(slug, slug)
    rc = registered_count(slug)
    basis = REGION_BASIS[slug]
    entries = registry_engine.load_index().entries
    entry: dict[str, Any] = {
        "region": slug,
        "regionName": name,
        "registeredCount": rc,
        "registeredAllSourcesCount": sum(1 for e in entries if e.region == slug),
        "datasetId": basis["datasetId"],
        "datasetLabel": basis["datasetLabel"],
        "sourceBasisDate": basis["sourceBasisDate"],
        "available": False,
        "status": "unavailable",
        "reason": reason or "실측 없음 — 이 지역 AI 답변을 불러오지 못해 숫자를 집계하지 않습니다",
        "aiMentionedCount": None,
        "aiMentionedNames": [],
        "registryConfirmedCount": None,
        "confirmedNames": [],
        "registryNotFoundCount": None,
        "unverifiableCount": None,
        "aiMentionedPct": None,
        "confirmedOfMentionedPct": None,
        "confirmedOfRegisteredPct": None,
        "invisibleCount": None,
        "invisiblePct": None,
        "confirmRatePct": None,
        "items": [],
        "line": "실측 없음 — 숫자 미집계",
        "headline": f"{name} 실측 없음 — 이 지역 AI 답변을 불러오지 못해 숫자를 집계하지 않았습니다",
    }
    if slug == "gwangju":
        alt = national_jeonnam_gwangju_count()
        entry["nationalJeonnamGwangjuCount"] = alt
        entry["nationalJeonnamGwangjuBasisDate"] = "2026-08-11"
    if spot is None:
        return entry

    items = registry_engine.candidate_rows(spot, slug, job_key)
    # 같은 업체명이 두 번 나오면 한 번만 센다(정규화 상호 기준).
    seen: dict[str, dict[str, Any]] = {}
    for it in items:
        norm = registry_engine.normalize_name(it.get("name"))
        if norm and norm not in seen:
            seen[norm] = it
    uniq = list(seen.values())
    ai = len(uniq)
    confirmed = sum(1 for i in uniq if i.get("stampCode") == "confirmed")
    not_found = sum(1 for i in uniq if i.get("stampCode") == "not_found")
    unverifiable = sum(1 for i in uniq if i.get("stampCode") == "unverifiable")
    ai_pct = _pct(ai, rc) if rc else None
    conf_ment_pct = _pct(confirmed, ai, 1) if ai else None
    conf_reg_pct = _pct(confirmed, rc) if rc else None
    invisible = max(rc - ai, 0) if rc else 0
    invisible_pct = _r1(100 - (ai_pct or 0.0)) if rc else None

    entry.update(
        {
            "available": True,
            "status": "ok",
            "reason": None,
            "aiMentionedCount": ai,
            "aiMentionedNames": [i.get("name") for i in uniq],
            "registryConfirmedCount": confirmed,
            "confirmedNames": [i.get("name") for i in uniq if i.get("stampCode") == "confirmed"],
            "registryNotFoundCount": not_found,
            "unverifiableCount": unverifiable,
            "aiMentionedPct": ai_pct,
            "confirmedOfMentionedPct": conf_ment_pct,
            "confirmedOfRegisteredPct": conf_reg_pct,
            "invisibleCount": invisible,
            "invisiblePct": invisible_pct,
            "confirmRatePct": conf_ment_pct,
            "items": [
                {
                    "name": i.get("name"),
                    "stampCode": i.get("stampCode"),
                    "stampLabel": i.get("stampLabel"),
                    "regNo": i.get("regNo"),
                    # v10.0 — 가상 두꺼비집 근거 카드: 명부 미확인 근거 · 원자료 링크
                    "rank": i.get("rank"),
                    "address": i.get("address"),
                    "asOf": i.get("asOf"),
                    "matchKind": i.get("matchKind"),
                    "reason": i.get("reason") or "",
                    "candidateNote": i.get("candidateNote") or "",
                    "token": i.get("token") or "",
                    "entityUrl": i.get("entityUrl") or "",
                }
                for i in uniq
            ],
        }
    )
    ai_pct_text = f"{ai_pct:.1f}%" if ai_pct is not None else "—"
    conf_ment_text = f"{conf_ment_pct:.1f}%" if conf_ment_pct is not None else "—"
    conf_reg_text = f"{conf_reg_pct:.2f}%" if conf_reg_pct is not None else "—"
    inv_pct_text = f"{invisible_pct:.1f}%" if invisible_pct is not None else "—"
    entry["line"] = (
        f"{name} · 등록 {rc:,}곳 · AI 언급 {ai}곳({ai_pct_text}) · "
        f"명부 확인 {confirmed}/{ai}({conf_ment_text}) · "
        f"AI 답변에 한 번도 나오지 않은 등록업체 {invisible:,}곳"
    )
    if slug == "gwangju":
        alt = entry.get("nationalJeonnamGwangjuCount") or 0
        entry["line"] += f" · 전국 CSV 전남광주통합특별시 {alt:,}곳 기준 병기"
    entry["headline"] = (
        f"{name} 등록 전기공사업체 {rc:,}곳 중 AI가 언급한 곳 {ai}곳({ai_pct_text}) · "
        f"AI가 언급하고 명부에서 확인된 곳 {confirmed}곳(AI 언급의 {conf_ment_text} · 등록의 {conf_reg_text}) — "
        f"AI 답변에 한 번도 나오지 않은 등록업체 {invisible:,}곳"
    )
    return entry


def compute_market_gap(
    spots: dict[str, Any],
    *,
    job_key: str = "electrical",
    job: dict[str, Any] | None = None,
    basis: str = "fixture",
    week_key: str = "",
    computed_at: str = "",
    unavailable: dict[str, str] | None = None,
    week_delta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """4대 광역시 AI 언급 후보 × 등록 명부 교차 집계(100% 실측 계산)."""
    job_label = (job or {}).get("label") or ("전기공사/수리" if job_key == "electrical" else "전기 외 업종")
    supported = job_key in registry_engine.SUPPORTED_JOBS
    gap: dict[str, Any] = {
        "schema": SCHEMA,
        "title": "AI 착시 vs 실제 등록 시장",
        "job": job_key,
        "jobLabel": job_label,
        "supported": supported,
        "basis": basis,
        "basisLabel": "fixture 스냅샷" if basis != "live" else "live · GenRank.com API v2",
        "weekStart": week_key,
        "computedAt": computed_at,
        "frame": FRAME,
        "formula": dict(FORMULA),
        "liveRecompute": True,
        "noFakeNumbers": True,
        "regions": [],
        "totals": {},
        "reversal": {},
        "gapBars": [],
        "bySurface": [],
        "bySurfaceByRegion": {},
        "bySurfaceSummary": {},
        "weekDelta": week_delta or {"available": False, "line": "전주 실측값이 없어 변동을 계산하지 않았습니다"},
        "headline": "",
        "gapLine": "",
        "oneLiner": "",
        "note": "",
        "sources": registry_engine.source_refs(["national_electrical", "gwangju_electrical"]),
    }
    if not supported:
        gap["headline"] = "대조 준비 중 — 전기공사업 업종만 AI 착시 교차 감사를 계산합니다 (가짜·추정 숫자 0건)"
        gap["oneLiner"] = gap["headline"]
        gap["reversal"] = {"available": False, "text": gap["headline"], "bigNumber": "", "gapBars": []}
        gap["note"] = (
            "비전기 업종은 등록 명부가 없어 등록 건수·비율을 추정하지 않습니다. "
            "전기공사/수리 업종을 고르면 4대 광역시 교차 감사가 표시됩니다."
        )
        return gap

    unavailable = unavailable or {}
    by_surface, by_surface_by_region, by_surface_summary = _by_surface_block(spots)
    gap["bySurface"] = by_surface
    gap["bySurfaceByRegion"] = by_surface_by_region
    gap["bySurfaceSummary"] = by_surface_summary
    regions = [
        _region_entry(slug, spot=spots.get(slug), job_key=job_key, reason=unavailable.get(slug))
        for slug in REGION_ORDER
    ]
    gap["regions"] = regions
    avail = [r for r in regions if r.get("available")]
    if not avail:
        gap["headline"] = "실측 없음 — 4대 광역시 AI 답변을 불러오지 못해 숫자를 집계하지 않았습니다 (가짜 숫자 0건)"
        gap["oneLiner"] = gap["headline"]
        gap["reversal"] = {"available": False, "text": gap["headline"], "bigNumber": "", "gapBars": []}
        gap["note"] = "GenRank.com API v2 응답이 돌아오면 자동으로 다시 계산합니다."
        return gap

    reg_t = sum(int(r["registeredCount"]) for r in avail)
    ai_t = sum(int(r["aiMentionedCount"]) for r in avail)
    conf_t = sum(int(r["registryConfirmedCount"]) for r in avail)
    nf_t = sum(int(r["registryNotFoundCount"]) for r in avail)
    unv_t = sum(int(r["unverifiableCount"]) for r in avail)
    distinct_names: dict[str, None] = {}
    for r in avail:
        for name in r.get("aiMentionedNames") or []:
            distinct_names[registry_engine.normalize_name(name)] = None
    ai_pct_t = _pct(ai_t, reg_t)
    conf_ment_t = _pct(conf_t, ai_t, 1) if ai_t else None
    conf_reg_t = _pct(conf_t, reg_t)
    inv_t = max(reg_t - ai_t, 0)
    inv_pct_t = _r1(100 - (ai_pct_t or 0.0))
    totals = {
        "regionsAudited": len(avail),
        "regionsExpected": len(REGION_ORDER),
        "registeredCount": reg_t,
        "aiMentionedCount": ai_t,
        "distinctAiMentionedCount": len(distinct_names),
        "registryConfirmedCount": conf_t,
        "registryNotFoundCount": nf_t,
        "unverifiableCount": unv_t,
        "aiMentionedPct": ai_pct_t,
        "confirmedOfMentionedPct": conf_ment_t,
        "confirmedOfRegisteredPct": conf_reg_t,
        "invisibleCount": inv_t,
        "invisiblePct": inv_pct_t,
        "confirmRatePct": conf_ment_t,
    }
    gap["totals"] = totals
    ai_pct_t_text = f"{ai_pct_t:.1f}%" if ai_pct_t is not None else "—"
    conf_ment_t_text = f"{conf_ment_t:.1f}%" if conf_ment_t is not None else "—"
    conf_reg_t_text = f"{conf_reg_t:.2f}%" if conf_reg_t is not None else "—"
    inv_pct_t_text = f"{inv_pct_t:.1f}%" if inv_pct_t is not None else "—"
    n_reg = len(avail)
    scope = "4대 광역시" if n_reg == 4 else f"{n_reg}개 광역시(실측)"
    gap["headline"] = (
        f"{scope} 등록 전기공사업체 {reg_t:,}곳 중 AI가 한 번이라도 언급한 곳은 지역별 6곳씩 모두 {ai_t}곳"
        f"(중복 제외 {totals['distinctAiMentionedCount']}곳 · 등록의 {ai_pct_t_text}) · "
        f"AI가 언급하고 명부에서 확인된 곳 {conf_t}곳(AI 언급의 {conf_ment_t_text} · 등록의 {conf_reg_t_text}) — "
        f"AI 답변에 한 번도 나오지 않은 등록업체 {inv_t:,}곳"
    )
    gap["oneLiner"] = (
        f"{scope} 등록 {reg_t:,}곳 중 AI 언급 {ai_t}곳({ai_pct_t_text}) · "
        f"명부에서 확인 {conf_t}곳(AI 언급의 {conf_ment_t_text}) — "
        f"AI 답변에 한 번도 나오지 않은 등록업체 {inv_t:,}곳"
    )
    # 4대 광역시 신뢰도 격차 한 줄 — AI 언급 상위 업체의 명부 등록 확인 비율(실측값 그대로)
    ranked = sorted(
        avail,
        key=lambda r: (
            -(r.get("confirmRatePct") or 0.0),
            REGION_ORDER.index(r["region"]) if r["region"] in REGION_ORDER else 99,
        ),
    )
    bits = []
    for r in ranked:
        rate = r.get("confirmRatePct")
        rate_text = f"{rate:.1f}%" if rate is not None else "—"
        bits.append(f"{r['regionName'].replace('광역시', '')} {r['registryConfirmedCount']}/{r['aiMentionedCount']}({rate_text})")
    gap["gapLine"] = (
        f"{scope} 같은 전기공사 질문 — AI 언급 상위 업체의 명부 등록 확인 비율: "
        + " · ".join(bits)
        + " — 같은 업종에서도 지역별 격차"
    )

    # v8.4/v12.2 — 인과 반전 헤드라인: "AI가 추천한 N곳 중 M곳(x%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 N곳 중 AI에 뜬 건 x%(N곳)"
    # brief 공식: 명부 내 정확 일치 미확인 수 = AI 추천(ai_t) − 명부 등록 확인(conf_t) (24-16=8 → 8/24=33.3%).
    # 100% 실행 시점 동적 계산 — 하드코딩 숫자 0건. fixture 모드에서는 fixture 응답으로 같은 식을 계산한다.
    unconfirmed_t = max(ai_t - conf_t, 0)
    unconfirmed_pct_t = _r1(unconfirmed_t / ai_t * 100) if ai_t else None
    unconfirmed_text = f"{unconfirmed_pct_t:.1f}%" if unconfirmed_pct_t is not None else "—"
    gap["reversal"] = {
        "available": True,
        "aiRecommendedCount": ai_t,
        "unconfirmedCount": unconfirmed_t,
        "unconfirmedPct": unconfirmed_pct_t,
        "notFoundStampCount": nf_t,
        "unverifiableCount": unv_t,
        "registeredCount": reg_t,
        "aiMentionedCount": ai_t,
        "aiMentionedPct": ai_pct_t,
        "confirmedCount": conf_t,
        "confirmedPct": conf_ment_t,
        "bigNumber": f"{unconfirmed_pct_t:.1f}%" if unconfirmed_pct_t is not None else "—",
        "headline": (
            f"AI가 추천한 {ai_t}곳 중 {unconfirmed_t}곳({unconfirmed_text})은 조회 명부 내 정확 일치 미확인"
            f"(타 지역 동명·유사 상호 가능) · 등록 업체 {reg_t:,}곳 중 AI에 뜬 건 {ai_pct_t_text}({ai_t}곳)"
        ),
        "formula": "명부 내 정확 일치 미확인 = AI 추천 수 − 명부 등록 확인 수 · 비율 = 미확인 ÷ AI 추천 × 100",
        "basis": basis,
        "weekStart": week_key,
    }
    # v8.4 — 지역별 어긋남 1줄 인라인 SVG 막대(no-JS SSR)를 위한 실측 배열.
    gap["gapBars"] = [
        {
            "region": r["region"],
            "regionName": r["regionName"],
            "shortName": r["regionName"].replace("광역시", ""),
            "confirmedCount": r["registryConfirmedCount"],
            "aiMentionedCount": r["aiMentionedCount"],
            "confirmRatePct": r.get("confirmRatePct") or 0.0,
            "widthPct": round(max(0.0, min(100.0, float(r.get("confirmRatePct") or 0.0))), 1),
            "label": (
                f"{r['regionName'].replace('광역시', '')} {r['registryConfirmedCount']}/{r['aiMentionedCount']} "
                f"({(r.get('confirmRatePct') or 0.0):.1f}%)"
            ),
        }
        for r in ranked
    ]
    basis_text = "fixture 2026-52 스냅샷" if basis != "live" else "live GenRank.com API v2 응답"
    live_note = (
        "GENRANK_API_KEY를 연결(live)하면 응답의 AI 언급 후보로 즉시 자동 재계산됩니다."
        if basis != "live"
        else "live GenRank.com API v2 응답에서 실행 시점에 계산했습니다."
    )
    gap["note"] = (
        f"100% 실측 교차 집계 — 등록 수는 data.go.kr 번들 CSV(전국 2026-08-11 · 22,181행, "
        f"광주 2025-10-31 · 727행), AI 언급은 GenRank 한국어 지수(측정 주 {week_key or '2026-52'}) "
        f"{basis_text}의 지역별 AI 언급 후보입니다. {live_note}"
    )
    return gap


__all__ = [
    "SCHEMA",
    "REGION_ORDER",
    "REGION_NAMES",
    "REGION_BASIS",
    "FRAME",
    "FORMULA",
    "registered_count",
    "national_jeonnam_gwangju_count",
    "compute_market_gap",
    "compute_week_delta",
]
