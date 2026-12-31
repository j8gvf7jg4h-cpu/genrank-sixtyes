#!/usr/bin/env python3
"""v12.0 「AI 추천 정전」 스냅샷 빌더 — 저장소에 커밋하는 실측 1주 데이터.

입력(둘 중 하나)
  1) `--raw-dir` : `/questions/{slug}/results` 실제 응답 JSON 4개(`reg_busan.json` … `reg_gwangju.json`)
  2) `--fetch`   : GenRank API v2 에서 4콜(도시 질문 4개)을 지금 받아 같은 파일을 만든다.
     (`GENRANK_API_KEY` 필요 · 주 1회 · 4콜)

전구 24곳은 v11.0 `#cs-breaker-data`(4개 도시 × `cells_4w` 4주 언급 Top-6)에서 그대로 가져온다
(`--bulbs-from docs/index.html`). 전구와 업체 id 는 업체 slug → 없으면 상호로 연결한다.

출력: `data/outage_<edition>.json` — 답변 24개 원문 · 인용 134건 · 도메인 35개 · 전구 24곳.
숫자는 전부 이 스냅샷에서 실행 시점에 계산한다(`sixeyes/outage.py`). 스크립트는 값만 모은다.

실행:
  python3 scripts/build_outage_snapshot.py --raw-dir /workspace/scratch/genrank_outage_step1
  python3 scripts/build_outage_snapshot.py --fetch            # 주 1회 갱신(4콜)
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
from pathlib import Path
from typing import Any
from urllib.parse import quote

PKG = Path(__file__).resolve().parent.parent
REGIONS = [
    ("busan", "부산광역시", "부산"),
    ("daegu", "대구광역시", "대구"),
    ("daejeon", "대전광역시", "대전"),
    ("gwangju", "광주광역시", "광주"),
]
ENTITY_CATEGORY = "services-home-electrical"


def _load_region_file(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict) and "responses" in data["data"]:
        # API 래퍼({data: ...})로 저장된 경우
        return data["data"]
    return data


def _bulbs_from_docs(path: Path) -> list[dict[str, Any]]:
    text = path.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="cs-breaker-data">(.*?)</script>', text, re.S)
    if not m:
        raise SystemExit(f"전구 목록을 찾지 못했습니다: {path}")
    data = json.loads(m.group(1))
    out: list[dict[str, Any]] = []
    for reg in data.get("regions") or []:
        for it in reg.get("items") or []:
            token = str(it.get("token") or "").strip()
            out.append(
                {
                    "idx": int(it.get("idx") or len(out)),
                    "region": reg["slug"],
                    "regionName": reg.get("name") or "",
                    "shortName": reg.get("shortName") or "",
                    "rank": int(it.get("rank") or 0),
                    "name": str(it.get("name") or "").strip(),
                    "token": token,
                    "entityUrl": str(it.get("entityUrl") or ""),
                    "localUrl": str(it.get("localUrl") or (f"/b/{ENTITY_CATEGORY}/{quote(token, safe='')}" if token else "")),
                }
            )
    return out


def _entity_index(region_payload: dict[str, Any]) -> tuple[dict[str, dict], dict[str, dict]]:
    by_slug: dict[str, dict] = {}
    by_name: dict[str, dict] = {}
    for e in region_payload.get("entities") or []:
        if not isinstance(e, dict):
            continue
        if e.get("slug"):
            by_slug[str(e["slug"])] = e
        if e.get("name"):
            by_name[str(e["name"])] = e
    return by_slug, by_name


def _mentions_4w(region_payload: dict[str, Any]) -> dict[str, dict[str, int]]:
    """`cells_4w` 4주 합산 — 업체 id별 mentions/trials (전구의 '4주 합산 N회' 라벨용)."""
    out: dict[str, dict[str, int]] = {}
    cells = ((region_payload.get("cells_4w") or {}).get("cells") or [])
    for c in cells:
        if not isinstance(c, dict):
            continue
        eid = str(c.get("entity_id") or "")
        if not eid:
            continue
        slot = out.setdefault(eid, {"mentions": 0, "trials": 0})
        slot["mentions"] += int(c.get("mentions") or 0)
        slot["trials"] += int(c.get("trials") or 0)
    return out


def build(payloads: dict[str, dict[str, Any]], bulbs: list[dict[str, Any]], *, edition: str) -> dict[str, Any]:
    answers: list[dict[str, Any]] = []
    questions: list[dict[str, Any]] = []
    for slug, region_name, short in REGIONS:
        payload = payloads[slug]
        q = payload.get("question") or {}
        models = {m.get("model_id"): m.get("name") for m in (payload.get("models") or []) if isinstance(m, dict)}
        questions.append(
            {
                "region": slug,
                "regionName": region_name,
                "shortName": short,
                "slug": q.get("slug") or f"services-home-electrical--{slug}",
                "text": q.get("text") or "",
                "weekStart": payload.get("week_start") or "",
                "measuredAt": (payload.get("meta") or {}).get("measured_at") or "",
            }
        )
        for resp in payload.get("responses") or []:
            if not isinstance(resp, dict):
                continue
            model_id = str(resp.get("model_id") or "")
            ents = []
            for e in resp.get("entities") or []:
                if not isinstance(e, dict):
                    continue
                ents.append({"id": str(e.get("id") or ""), "name": str(e.get("name") or ""), "rank": e.get("rank")})
            cites = []
            for c in resp.get("citations") or []:
                if not isinstance(c, dict):
                    continue
                cites.append(
                    {
                        "domain": str(c.get("domain") or "").strip().lower(),
                        "type": str(c.get("type") or "other"),
                        "url": str(c.get("url") or ""),
                        "title": str(c.get("title") or ""),
                    }
                )
            answers.append(
                {
                    "id": f"{slug}:{model_id}",
                    "region": slug,
                    "regionName": region_name,
                    "shortName": short,
                    "questionSlug": q.get("slug") or f"services-home-electrical--{slug}",
                    "modelId": model_id,
                    "modelName": str(models.get(model_id) or model_id),
                    "status": str(resp.get("status") or "ok"),
                    "route": str(resp.get("route") or ""),
                    "text": str(resp.get("response_text") or "").strip(),
                    "entities": ents,
                    "citations": cites,
                }
            )

    # 전구 ↔ 업체 id 연결 + 4주 합산
    connected: list[dict[str, Any]] = []
    for b in bulbs:
        payload = payloads[b["region"]]
        by_slug, by_name = _entity_index(payload)
        ent = by_slug.get(b["token"]) or by_name.get(b["name"])
        m4 = _mentions_4w(payload).get(str((ent or {}).get("id") or ""), {})
        connected.append(
            {
                **b,
                "entityId": str((ent or {}).get("id") or ""),
                "entityName": str((ent or {}).get("name") or b["name"]),
                "mentions4w": int(m4.get("mentions") or 0),
                "trials4w": int(m4.get("trials") or 0),
            }
        )

    # 도메인 집계(비고: 개별 업체가 아니라 답변 전체에 붙는다)
    domains: dict[str, dict[str, Any]] = {}
    for a in answers:
        seen: set[str] = set()
        for c in a["citations"]:
            d = c["domain"]
            if not d:
                continue
            slot = domains.setdefault(d, {"domain": d, "type": c["type"], "answers": 0, "urls": [], "regions": {}})
            if d not in seen:
                slot["answers"] += 1
                seen.add(d)
                slot["regions"][a["region"]] = slot["regions"].get(a["region"], 0) + 1
            if c["url"] and c["url"] not in [u["url"] for u in slot["urls"]]:
                slot["urls"].append({"url": c["url"], "title": c["title"]})

    weeks = [q["weekStart"] for q in questions if q["weekStart"]]
    measured = [q["measuredAt"] for q in questions if q["measuredAt"]]
    domain_list = sorted(domains.values(), key=lambda d: (-d["answers"], d["domain"]))
    return {
        "schema": "callslip.outage/v1",
        "edition": edition,
        "weekStart": sorted(weeks)[-1] if weeks else "",
        "measuredAt": sorted(measured)[-1] if measured else "",
        "methodologyVersion": str(((payloads["busan"].get("meta") or {}).get("methodology_version")) or ""),
        "basis": "live",
        "generatedAt": "",
        "bulbBasis": "v11.0 #cs-breaker-data — 4개 도시 × cells_4w(2026-12-06~2026-12-27) 4주 언급 합계 Top-6",
        "answerBasis": "questions/{slug}/results responses[] — 표면별 이번 주 답변 1개(도시 4 × 표면 6 = 24)",
        "citationBasis": "responses[].citations[] — 인용은 개별 업체가 아니라 답변 전체에 연결(cells_4w.cells[].cited 는 전부 null)",
        "questions": questions,
        "answers": answers,
        "bulbs": connected,
        "domains": domain_list,
    }


def _fetch_live() -> dict[str, dict[str, Any]]:
    sys.path.insert(0, str(PKG))
    from sixeyes.config import Settings
    from sixeyes.genrank.client import GenRankClient

    settings = Settings.from_env()
    if not settings.api_key:
        raise SystemExit("GENRANK_API_KEY 가 없습니다 — --raw-dir 로 저장된 응답을 쓰세요.")
    client = GenRankClient(settings)
    out: dict[str, dict[str, Any]] = {}
    try:
        for slug, _name, _short in REGIONS:
            resp = client.question_results(f"services-home-electrical--{slug}")
            data = resp.data
            if hasattr(data, "model_dump"):
                data = data.model_dump(by_alias=True)
            out[slug] = data if isinstance(data, dict) else json.loads(json.dumps(data, default=str))
    finally:
        close = getattr(client, "close", None)
        if callable(close):
            close()
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", default="/workspace/scratch/genrank_outage_step1")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--bulbs-from", default=str(PKG / "docs" / "index.html"))
    ap.add_argument("--edition", default="")
    ap.add_argument("--out", default="")
    args = ap.parse_args(argv)

    bulbs = _bulbs_from_docs(Path(args.bulbs_from))
    if args.fetch:
        payloads = _fetch_live()
    else:
        raw = Path(args.raw_dir)
        payloads = {slug: _load_region_file(raw / f"reg_{slug}.json") for slug, _n, _s in REGIONS}
    week = ""
    for slug, _n, _s in REGIONS:
        week = week or str(payloads[slug].get("week_start") or "")
    edition = args.edition or _edition_of(week)
    snapshot = build(payloads, bulbs, edition=edition)
    import datetime as _dt

    snapshot["generatedAt"] = _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=9))).strftime("%Y-%m-%dT%H:%M:%S%z")
    out = Path(args.out) if args.out else (PKG / "data" / f"outage_{edition}.json")
    out.write_text(json.dumps(snapshot, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {out} — answers {len(snapshot['answers'])} · bulbs {len(snapshot['bulbs'])} · domains {len(snapshot['domains'])}")
    return 0


def _edition_of(week_start: str) -> str:
    """측정 주(일요일 시작) → GenRank 에디션 번호. 2026-12-27 → 2026-53 (설정의 단일 계산식)."""
    sys.path.insert(0, str(PKG))
    from sixeyes.config import edition_number

    try:
        return edition_number(week_start)
    except ValueError:
        return "2026-53"


if __name__ == "__main__":
    raise SystemExit(main())
