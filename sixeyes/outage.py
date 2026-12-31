"""v12.0 「AI 추천 정전: 출처 플러그를 뽑아보세요」 — 순수 계산 모듈.

무엇을 계산하나
  - 답변 24개(부산·대구·대전·광주 질문 1개 × AI 표면 6곳) 각각이 인용한 출처(도메인) 목록
  - 업체 전구 24곳 각각을 부른 답변 목록 (`responses[].entities[].id` 연결)
  - 플러그(도메인)를 뽑았을 때: 그 도메인을 인용한 답을 빼고 → 남는 답이 0개인 전구가 꺼진다
  - 처음부터 꺼진 전구(이번 주 답변 0회)는 뽑기 전 상태로 분리해서 센다

원칙
  - 값은 하드코딩하지 않는다. `data/outage_<edition>.json`(실측 스냅샷)에서 실행 시점에 계산한다.
  - 인용은 **답변 전체**에 붙는다(업체별 인용 연결 필드는 API가 아직 주지 않는다: `cells_4w.cells[].cited = null`).
    그래서 문구는 항상 「이 출처를 인용한 답」이지 「이 출처가 이 업체를 추천한 근거」가 아니다.
  - 금지어 0건, 단정 표현 0건. 문구는 `RESULT_NOTICE`·`CITATION_NOTICE`·`SAFE_NOTICE` 세 줄만 쓴다.
"""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

PKG_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PKG_ROOT / "data"

SCHEMA = "callslip.outage/v1"
SAFE_NOTICE = "AI 언급 횟수이며 품질·시공 순위가 아닙니다"
CITATION_NOTICE = "출처는 개별 업체가 아니라 답변 전체에 연결됩니다"
RESULT_NOTICE = (
    "{week} 측정 답변에서 선택한 출처를 인용한 답을 빼고 다시 센 결과이며, "
    "출처가 추천의 원인이라는 뜻도 업체의 자격·품질에 대한 평가도 아닙니다"
)
SNAPSHOT_NOTICE = "GenRank.com API 장애 시에도 이 저장 스냅샷 값으로 표시합니다"
# 효과 큰 순 노출 8개(플러그). 나머지 27개는 「더 보기」로 전부 펼친다.
PLUG_ORDER = (
    "sankun.com",
    "soomgo.com",
    "data.go.kr",
    "genrank.com",
    "lampman.co.kr",
    "kjs-elec.kr",
    "blog.naver.com",
    "map.naver.com",
)
# 묶음 3버튼 — 한 번에 여러 플러그를 뽑는다.
BUNDLES: tuple[dict[str, Any], ...] = (
    {"key": "life", "label": "생활플랫폼", "domains": ("soomgo.com", "daangn.com")},
    {"key": "naver", "label": "네이버", "domains": ("map.naver.com", "m.place.naver.com", "blog.naver.com")},
    {"key": "public", "label": "공공", "domains": ("data.go.kr", "genrank.com")},
)
REGION_LABEL = {"busan": "부산", "daegu": "대구", "daejeon": "대전", "gwangju": "광주"}

Snapshot = dict[str, Any]


def snapshot_path(path: str | Path | None = None, *, edition: str | None = None) -> Path:
    if path:
        return Path(path)
    if edition:
        return DATA_DIR / f"outage_{edition}.json"
    candidates = sorted(DATA_DIR.glob("outage_*.json"))
    if not candidates:
        raise FileNotFoundError("outage 스냅샷이 없습니다 — scripts/build_outage_snapshot.py 를 실행하세요")
    return candidates[-1]


@lru_cache(maxsize=4)
def _load(path_str: str) -> Snapshot:
    return json.loads(Path(path_str).read_text(encoding="utf-8"))


def load_snapshot(path: str | Path | None = None) -> Snapshot:
    return _load(str(snapshot_path(path)))


def _domains_of(answer: dict[str, Any]) -> frozenset[str]:
    return frozenset(str(c.get("domain") or "").lower() for c in answer.get("citations") or [] if c.get("domain"))


def _entities_of(answer: dict[str, Any]) -> frozenset[str]:
    return frozenset(str(e.get("id") or "") for e in answer.get("entities") or [] if e.get("id"))


@dataclass(frozen=True)
class OutageModel:
    """스냅샷 하나로 만든 계산 인덱스(불변)."""

    snapshot: Snapshot
    answers: tuple[dict[str, Any], ...]
    bulbs: tuple[dict[str, Any], ...]
    answer_domains: tuple[frozenset[str], ...]
    answer_entities: tuple[frozenset[str], ...]
    bulb_citing: dict[int, tuple[int, ...]]
    answer_bulbs: tuple[tuple[int, ...], ...]
    generated_at: str

    # --- 기준값 -------------------------------------------------------------
    @property
    def edition(self) -> str:
        return str(self.snapshot.get("edition") or "")

    @property
    def week_start(self) -> str:
        return str(self.snapshot.get("weekStart") or "")

    @property
    def methodology(self) -> str:
        return str(self.snapshot.get("methodologyVersion") or "")

    @property
    def measured_at(self) -> str:
        return str(self.snapshot.get("measuredAt") or "")

    @property
    def domains(self) -> tuple[dict[str, Any], ...]:
        return tuple(self.snapshot.get("domains") or ())

    @property
    def citation_total(self) -> int:
        return sum(len(a.get("citations") or ()) for a in self.answers)

    def initially_lit(self) -> tuple[int, ...]:
        return tuple(b["idx"] for b in self.bulbs if self.bulb_citing.get(b["idx"]))

    def initially_dark(self) -> tuple[int, ...]:
        return tuple(b["idx"] for b in self.bulbs if not self.bulb_citing.get(b["idx"]))

    def bulb(self, idx: int) -> dict[str, Any]:
        return self.bulbs[idx]

    def domain_type(self, domain: str) -> str:
        for d in self.domains:
            if d["domain"] == domain:
                return str(d.get("type") or "other")
        return "other"

    def answers_citing(self, domain: str) -> tuple[int, ...]:
        dom = domain.lower()
        return tuple(i for i, ds in enumerate(self.answer_domains) if dom in ds)


def build_model(snapshot: Snapshot) -> OutageModel:
    answers = tuple(snapshot.get("answers") or ())
    bulbs = tuple(sorted(snapshot.get("bulbs") or (), key=lambda b: int(b["idx"])))
    if not answers or not bulbs:
        raise ValueError("outage 스냅샷에 answers/bulbs 가 없습니다")
    answer_domains = tuple(_domains_of(a) for a in answers)
    answer_entities = tuple(_entities_of(a) for a in answers)
    bulb_citing: dict[int, tuple[int, ...]] = {}
    answer_bulbs_acc: list[list[int]] = [[] for _ in answers]
    for b in bulbs:
        eid = str(b.get("entityId") or "")
        idx = int(b["idx"])
        citing: list[int] = []
        if eid:
            for i, ids in enumerate(answer_entities):
                if eid in ids:
                    citing.append(i)
                    answer_bulbs_acc[i].append(idx)
        bulb_citing[idx] = tuple(citing)
    return OutageModel(
        snapshot=snapshot,
        answers=answers,
        bulbs=bulbs,
        answer_domains=answer_domains,
        answer_entities=answer_entities,
        bulb_citing=bulb_citing,
        answer_bulbs=tuple(tuple(x) for x in answer_bulbs_acc),
        generated_at=str(snapshot.get("generatedAt") or ""),
    )


@lru_cache(maxsize=4)
def _cached_model(path_str: str) -> OutageModel:
    return build_model(_load(path_str))


def get_model(path: str | Path | None = None) -> OutageModel:
    return _cached_model(str(snapshot_path(path)))


# --- 핵심 계산 ---------------------------------------------------------------
def compute(model: OutageModel, removed: Iterable[str] = ()) -> dict[str, Any]:
    """플러그를 뽑은 상태를 다시 센다 — 전구 상태 · 뺀 답 · 켜진/꺼진 수.

    - 전구가 꺼진다 = 그 전구를 부른 답이 있었는데, 그 답이 모두 뽑힌 출처를 인용했다.
    - 처음부터 꺼진 전구(이번 주 답변 0회)는 `empty` 로 따로 센다(뽑기 효과와 섞지 않는다).
    """
    removed_set = {str(d).lower().strip() for d in removed if str(d).strip()}
    removed_answers: list[int] = []
    kept_answers: list[int] = []
    for i, doms in enumerate(model.answer_domains):
        (removed_answers if doms & removed_set else kept_answers).append(i)
    kept = set(kept_answers)

    bulbs: list[dict[str, Any]] = []
    for b in model.bulbs:
        idx = int(b["idx"])
        citing = model.bulb_citing.get(idx, ())
        kept_citing = [i for i in citing if i in kept]
        if not citing:
            state = "empty"
        elif not kept_citing:
            state = "off"
        else:
            state = "on"
        bulbs.append(
            {
                "idx": idx,
                "region": b["region"],
                "name": b["name"],
                "state": state,
                "citing": list(citing),
                "keptCiting": kept_citing,
                "citedDomains": sorted({d for i in citing for d in model.answer_domains[i]}),
            }
        )

    regions: list[dict[str, Any]] = []
    for slug in [r for r in dict.fromkeys(b["region"] for b in model.bulbs)]:
        mine = [x for x in bulbs if x["region"] == slug]
        regions.append(
            {
                "slug": slug,
                "shortName": REGION_LABEL.get(slug, slug),
                "total": len(mine),
                "lit": sum(1 for x in mine if x["state"] == "on"),
                "off": sum(1 for x in mine if x["state"] == "off"),
                "empty": sum(1 for x in mine if x["state"] == "empty"),
            }
        )

    counts = {
        "answers": len(model.answers),
        "bulbs": len(model.bulbs),
        "removedAnswers": len(removed_answers),
        "keptAnswers": len(kept_answers),
        "lit": sum(1 for x in bulbs if x["state"] == "on"),
        "off": sum(1 for x in bulbs if x["state"] == "off"),
        "empty": sum(1 for x in bulbs if x["state"] == "empty"),
        "initiallyLit": len(model.initially_lit()),
        "initiallyDark": len(model.initially_dark()),
    }
    counts["darkPctOfLit"] = round(counts["off"] / counts["initiallyLit"] * 100, 1) if counts["initiallyLit"] else 0.0
    return {
        "schema": SCHEMA,
        "removed": sorted(removed_set),
        "counts": counts,
        "bulbs": bulbs,
        "regions": regions,
        "removedAnswerIds": [model.answers[i]["id"] for i in removed_answers],
        "keptAnswerIds": [model.answers[i]["id"] for i in kept_answers],
    }


def effects(model: OutageModel) -> list[dict[str, Any]]:
    """도메인별 단독 효과 — 플러그 라벨(「뽑으면 N곳 꺼짐」)과 순서의 근거."""
    out: list[dict[str, Any]] = []
    for d in model.domains:
        dom = d["domain"]
        st = compute(model, {dom})
        out.append(
            {
                "domain": dom,
                "type": d.get("type") or "other",
                "answers": len(model.answers_citing(dom)),
                "dark": st["counts"]["off"],
                "lit": st["counts"]["lit"],
                "removedAnswers": st["counts"]["removedAnswers"],
                "urls": len(d.get("urls") or ()),
            }
        )
    out.sort(key=lambda x: (-x["dark"], -x["answers"], x["domain"]))
    return out


def plug_list(model: OutageModel) -> list[str]:
    """노출 8개(효과 큰 순) — 스냅샷에 없는 도메인은 건너뛰고, 나머지 도메인으로 채운다."""
    ranked = [e["domain"] for e in effects(model)]
    chosen = [d for d in PLUG_ORDER if d in ranked]
    for dom in ranked:
        if len(chosen) >= 8:
            break
        if dom not in chosen:
            chosen.append(dom)
    return chosen[:8]


def bundle_effects(model: OutageModel) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for b in BUNDLES:
        doms = [d for d in b["domains"] if any(x["domain"] == d for x in model.domains)]
        st = compute(model, set(doms))
        out.append(
            {
                "key": b["key"],
                "label": b["label"],
                "domains": doms,
                "dark": st["counts"]["off"],
                "removedAnswers": st["counts"]["removedAnswers"],
            }
        )
    return out


# --- 직렬화(화면 인라인 JSON · /api/outage.json) ----------------------------
def state_payload(model: OutageModel) -> dict[str, Any]:
    """첫 화면 인라인 JSON + 내려받기 JSON. 답변 원문·인용 링크까지 그대로 담는다."""
    eff = {e["domain"]: e for e in effects(model)}
    initial = compute(model)
    bulbs = []
    for b in model.bulbs:
        idx = int(b["idx"])
        bulbs.append(
            {
                "idx": idx,
                "region": b["region"],
                "shortName": REGION_LABEL.get(b["region"], b["region"]),
                "rank": int(b.get("rank") or 0),
                "name": b["name"],
                "token": b.get("token") or "",
                "localUrl": b.get("localUrl") or "",
                "entityUrl": b.get("entityUrl") or "",
                "mentions4w": int(b.get("mentions4w") or 0),
                "trials4w": int(b.get("trials4w") or 0),
                "citing": list(model.bulb_citing.get(idx, ())),
                "initiallyLit": bool(model.bulb_citing.get(idx)),
            }
        )
    answers = []
    for i, a in enumerate(model.answers):
        answers.append(
            {
                "i": i,
                "region": a["region"],
                "shortName": REGION_LABEL.get(a["region"], a["region"]),
                "questionSlug": a.get("questionSlug") or "",
                "modelId": a.get("modelId") or "",
                "modelName": a.get("modelName") or a.get("modelId") or "",
                "status": a.get("status") or "ok",
                "route": a.get("route") or "",
                "text": a.get("text") or "",
                "domains": sorted(model.answer_domains[i]),
                "bulbs": list(model.answer_bulbs[i]),
                "citations": [
                    {
                        "domain": str(c.get("domain") or ""),
                        "type": str(c.get("type") or "other"),
                        "url": str(c.get("url") or ""),
                        "title": str(c.get("title") or ""),
                    }
                    for c in (a.get("citations") or ())
                ],
            }
        )
    domains = [
        {
            "domain": d["domain"],
            "type": d.get("type") or "other",
            "answers": int(d.get("answers") or 0),
            "urls": d.get("urls") or [],
            "regions": d.get("regions") or {},
            "dark": eff[d["domain"]]["dark"] if d["domain"] in eff else 0,
            "firstSeen": ((d.get("urls") or [{}])[0].get("title") or "")[:80],
        }
        for d in model.domains
    ]
    return {
        "schema": SCHEMA,
        "edition": model.edition,
        "weekStart": model.week_start,
        "measuredAt": model.measured_at,
        "methodologyVersion": model.methodology,
        "generatedAt": model.generated_at,
        "basis": str(model.snapshot.get("basis") or "live"),
        "sourceNote": "GenRank.com 한국어 지수 API v2 `/questions/{slug}/results` · responses[].citations[]",
        "counts": {
            "answers": len(model.answers),
            "bulbs": len(model.bulbs),
            "domains": len(model.domains),
            "citations": model.citation_total,
            "initiallyLit": initial["counts"]["initiallyLit"],
            "initiallyDark": initial["counts"]["initiallyDark"],
            "regions": len({b["region"] for b in model.bulbs}),
        },
        "regions": [
            {"slug": slug, "shortName": REGION_LABEL.get(slug, slug), "bulbs": [b["idx"] for b in bulbs if b["region"] == slug]}
            for slug in dict.fromkeys(b["region"] for b in bulbs)
        ],
        "bulbs": bulbs,
        "answers": answers,
        "domains": domains,
        "plugs": plug_list(model),
        "bundles": bundle_effects(model),
        "copy": {
            "result": RESULT_NOTICE.format(week=model.week_start),
            "citation": CITATION_NOTICE,
            "safe": SAFE_NOTICE,
            "snapshot": SNAPSHOT_NOTICE,
            "emptyBulb": "이번 주 {answers}개 답변에서 언급 0회 — 4주 합산 {mentions}회로 4주 명단에는 남아 있습니다",
            "plugZero": "이 플러그 하나로는 꺼지는 전구가 없습니다 — 다른 플러그와 함께 뽑아 보세요",
        },
    }


def payload_json(model: OutageModel) -> str:
    text = json.dumps(state_payload(model), ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/")


def api_payload(model: OutageModel) -> dict[str, Any]:
    """`/api/outage.json` — 화면과 같은 계산 + 도메인 35개·묶음 3개 표(재현용)."""
    base = state_payload(model)
    base["initial"] = compute(model)
    base["effects"] = effects(model)
    base["formula"] = {
        "bulbDark": "그 전구를 부른 답이 모두, 뽑힌 출처를 인용했다 (남는 답 0개)",
        "answersRemoved": "뽑힌 출처를 citations[].domain 에 가진 답의 수",
        "denominator": "답 24 = 도시 질문 4 × AI 표면 6 · 전구 24 = 도시별 4주 언급 Top-6",
        "emptyBulb": "이번 주 답변에 한 번도 나오지 않은 전구는 뽑기와 무관하게 처음부터 꺼짐(empty)",
    }
    return base


def csv_text(model: OutageModel) -> str:
    """`/api/outage.csv` — 도메인 35행(단독 효과) + 전구 24행. 헤더에 계산식·출처·측정 주."""
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([f"# CallSlip v12.0 AI 추천 정전 — GenRank.com {model.edition} (측정 주 {model.week_start})"])
    w.writerow([f"# 전구 {len(model.bulbs)}곳 = 4개 도시 × 4주(cells_4w) 언급 Top-6 · 답변 {len(model.answers)}개 = 도시 질문 4 × AI 표면 6"])
    w.writerow(["# 꺼진 전구 = 그 전구를 부른 답이 모두 뽑힌 출처를 인용(남는 답 0) · 인용은 답변 전체에 연결(업체별 인용 연결 필드 없음)"])
    w.writerow([f"# 측정일 {model.measured_at} · 방법론 v{model.methodology} · 출처 GenRank.com API v2 /questions/{{slug}}/results"])
    w.writerow([])
    w.writerow(["# 표 1 — 출처(플러그)별 단독 효과"])
    w.writerow(["domain", "type", "answers_citing", "answers_removed", "dark_bulbs", "lit_bulbs", "urls"])
    for e in effects(model):
        w.writerow([e["domain"], e["type"], e["answers"], e["removedAnswers"], e["dark"], e["lit"], e["urls"]])
    w.writerow([])
    w.writerow(["# 표 2 — 전구(업체) 24곳 초기 상태"])
    w.writerow(["idx", "region", "rank", "name", "token", "citing_answers", "initially_lit", "mentions_4w", "trials_4w"])
    for b in model.bulbs:
        idx = int(b["idx"])
        w.writerow(
            [
                idx,
                b["region"],
                int(b.get("rank") or 0),
                b["name"],
                b.get("token") or "",
                len(model.bulb_citing.get(idx, ())),
                "1" if model.bulb_citing.get(idx) else "0",
                int(b.get("mentions4w") or 0),
                int(b.get("trials4w") or 0),
            ]
        )
    w.writerow([])
    w.writerow(["# 표 3 — 묶음 3개"])
    w.writerow(["bundle", "domains", "answers_removed", "dark_bulbs"])
    for b in bundle_effects(model):
        w.writerow([b["label"], "+".join(b["domains"]), b["removedAnswers"], b["dark"]])
    return buf.getvalue()
