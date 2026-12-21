"""fixture/mock 클라이언트 — API 키 없이 2026-52 실측 요약 수치로 전 흐름을 돌린다.

`GenRankClient`와 같은 메서드 이름·같은 응답 모양을 돌려준다. 모든 응답의
`source`는 "fixture"이며 화면은 이를 "예시 데이터" 배지로 표시한다.
"""

from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any, Callable

from ..config import KST, now_kst
from .client import ApiResponse
from .errors import GenRankError

DEFAULT_FIXTURES_DIR = Path(__file__).resolve().parents[2] / "fixtures"


def _norm(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


class FixtureClient:
    """JSON fixture를 API 응답처럼 돌려주는 오프라인 클라이언트."""

    def __init__(
        self,
        fixtures_dir: str | Path | None = None,
        clock: Callable[[], Any] = now_kst,
    ) -> None:
        self.dir = Path(fixtures_dir) if fixtures_dir else DEFAULT_FIXTURES_DIR
        self.clock = clock
        self.source = "fixture"
        self._files: dict[str, Any] = {}

    # --- 파일 읽기 ---------------------------------------------------------
    def has_fixture(self, name: str) -> bool:
        return (self.dir / name).exists()

    def _load(self, name: str) -> Any:
        if name not in self._files:
            path = self.dir / name
            if not path.exists():
                raise GenRankError("NOT_FOUND", status=404, message=f"fixture 없음: {name}")
            with path.open("r", encoding="utf-8") as fh:
                self._files[name] = json.load(fh)
        return copy.deepcopy(self._files[name])

    def _ok(self, data: Any) -> ApiResponse:
        return ApiResponse(
            data=data,
            status=200,
            from_cache=False,
            stale_at=None,
            fetched_at=self.clock().astimezone(KST),
            source="fixture",
        )

    # --- 보조 -------------------------------------------------------------
    def _regions_raw(self) -> list[dict]:
        return self._load("regions.json").get("regions", [])

    def _region_slug(self, region_id: str) -> str | None:
        for region in self._regions_raw():
            if region.get("id") == region_id:
                return region.get("slug")
        return None

    def _category_slug_check(self, key: str) -> None:
        for cat in self._load("categories.json").get("categories", []):
            if cat.get("key") == key:
                return
        raise GenRankError("NOT_FOUND", status=404)

    def _search_entries(self) -> list[dict]:
        return self._load("search.json").get("entities", [])

    def _entity_slug_from_token(self, token: str) -> str | None:
        for entry in self._search_entries():
            if token in {entry.get("id"), entry.get("slug")}:
                return entry.get("slug")
        return token if self.has_fixture(f"overview_{token}.json") else None

    def _current_week(self) -> str:
        runs = self._load("runs.json").get("runs", [])
        completed = [r["week_start"] for r in runs if r.get("scope", "national") == "national" and r.get("status") == "completed"]
        return max(completed) if completed else "2026-12-20"

    # --- API 메서드 --------------------------------------------------------
    def runs(self, scope: str = "national", weeks: int = 4, *, week_key: str | None = None) -> ApiResponse:
        data = self._load("runs.json")
        runs = [r for r in data.get("runs", []) if not scope or r.get("scope", "national") == scope]
        runs = sorted(runs, key=lambda r: r["week_start"], reverse=True)[:weeks]
        return self._ok({"meta": data.get("meta", {}), "runs": runs})

    def categories_search(self, q: str | None = None, limit: int = 50) -> ApiResponse:
        data = self._load("categories.json")
        categories = data.get("categories", [])
        needle = _norm(q)
        matched = []
        for cat in categories:
            hay = " ".join([_norm(cat.get("key")), _norm(cat.get("name_ko")), _norm(cat.get("name_en"))])
            if not needle or needle in hay:
                kind = "exact" if needle and needle in {_norm(cat.get("key")), _norm(cat.get("name_ko"))} else "name"
                item = dict(cat)
                item["match"] = {"kind": kind, "score": 1.0 if kind == "exact" else 0.7}
                matched.append(item)
        matched.sort(key=lambda c: 0 if c["match"]["kind"] == "exact" else 1)
        return self._ok({"meta": data.get("meta", {}), "total": len(matched), "categories": matched[:limit]})

    def category_detail(self, key: str, *, week_key: str | None = None) -> ApiResponse:
        data = self._load("categories.json")
        for cat in data.get("categories", []):
            if cat.get("key") == key:
                return self._ok(
                    {
                        "meta": data.get("meta", {}),
                        "category": cat,
                        "ancestors": [],
                        "children": [],
                        "rollup": {"weeks_measured": 27, "latest_week": self._current_week()},
                        "methodology_version": "7.2",
                    }
                )
        raise GenRankError("NOT_FOUND", status=404)

    def rankings(self, key: str, week: str | None = None, limit: int = 100, offset: int = 0, *, week_key: str | None = None) -> ApiResponse:
        data = self._load(f"rankings_{key}.json")
        if week and week != data.get("week_start"):
            raise GenRankError("WEEK_NOT_MEASURED", status=404)
        rows = data.get("rankings", [])[offset : offset + limit]
        result = dict(data)
        result["rankings"] = rows
        result["offset"] = offset
        return self._ok(result)

    def history(
        self,
        key: str,
        weeks: int = 8,
        top: int = 10,
        entity: str | None = None,
        *,
        week_key: str | None = None,
    ) -> ApiResponse:
        name = f"history_{key}.json"
        if self.has_fixture(name):
            data = self._load(name)
        else:
            rankings = self._load(f"rankings_{key}.json")
            entities = [
                {"id": r["id"], "slug": r.get("slug"), "name": r.get("name"), "current_rank": r.get("rank")}
                for r in rankings.get("rankings", [])[:top]
            ]
            week_start = rankings.get("week_start", self._current_week())
            points = [
                {"week_start": week_start, "entity_id": r["id"], "rank": r.get("rank"), "score": r.get("score")}
                for r in rankings.get("rankings", [])[:top]
            ]
            data = {
                "meta": rankings.get("meta", {}),
                "category": rankings.get("category"),
                "weeks": [{"week_start": week_start, "methodology_version": rankings.get("methodology_version", "7.2")}],
                "entities": entities,
                "points": points,
            }
        data["weeks"] = data.get("weeks", [])[-weeks:]
        valid_weeks = {w["week_start"] for w in data["weeks"]}
        all_points = [p for p in data.get("points", []) if p.get("week_start") in valid_weeks]
        if entity:
            target = self._match_entity_ref(entity, data.get("entities", []))
            if target is not None:
                all_points = [p for p in all_points if p.get("entity_id") in {target.get("id"), target.get("slug")}]
                if not any(e.get("id") == target.get("id") for e in data.get("entities", [])):
                    data["entities"] = list(data.get("entities", [])) + [target]
            else:
                all_points = []
        data["points"] = all_points
        data["entities"] = data.get("entities", [])[: max(top, len(data.get("entities", [])))]
        return self._ok(data)

    def _match_entity_ref(self, ref: str, entities: list[dict]) -> dict | None:
        for ent in entities:
            if ref in {ent.get("id"), ent.get("slug")}:
                return ent
        for entry in self._search_entries():
            if ref in {entry.get("id"), entry.get("slug")}:
                return {"id": entry.get("id"), "slug": entry.get("slug"), "name": entry.get("name"), "current_rank": None}
        return None

    def matrix(self, key: str, limit: int = 15, pin: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        name = f"matrix_{key}.json"
        if self.has_fixture(name):
            data = self._load(name)
        else:
            rankings = self._load(f"rankings_{key}.json")
            surfaces = self._load("models.json").get("models", [])
            rows = []
            for r in rankings.get("rankings", [])[:limit]:
                rows.append(
                    {
                        "id": r["id"],
                        "slug": r.get("slug"),
                        "name": r.get("name"),
                        "rank": r.get("rank"),
                        "pinned": False,
                        "cells": [{"model_id": s["model_id"], "trials": 32, "mentions": 0} for s in surfaces],
                        "total": {"trials": 32 * len(surfaces), "mentions": 0},
                    }
                )
            data = {
                "meta": rankings.get("meta", {}),
                "category": rankings.get("category"),
                "window": {"from_week": "2026-11-29", "to_week": rankings.get("week_start", self._current_week())},
                "surfaces": [
                    {
                        "model_id": s["model_id"],
                        "name": s.get("name"),
                        "role": "scored",
                        "weight": int(round((s.get("weight") or 0) * 100)),
                    }
                    for s in surfaces
                ],
                "rows": rows,
            }
        rows = [r for r in data.get("rows", []) if r.get("rank") is not None or r.get("pinned")]
        pinned_extra = data.get("pinned_rows", [])
        if pin:
            match = None
            for row in rows + pinned_extra:
                if pin in {row.get("id"), row.get("slug")}:
                    match = dict(row)
                    break
            if match is None:
                # API 2.6.0: 순위 밖 업체를 pin하면 rank null 행으로 내려온다.
                trials = rows[0]["cells"][0]["trials"] if rows and rows[0].get("cells") else 32
                match = {
                    "id": pin,
                    "slug": pin,
                    "name": pin,
                    "rank": None,
                    "pinned": True,
                    "cells": [{"model_id": s["model_id"], "trials": trials, "mentions": 0} for s in data.get("surfaces", [])],
                    "total": {"trials": trials * len(data.get("surfaces", [])), "mentions": 0},
                }
            match["pinned"] = True
            rows = [r for r in rows if not r.get("pinned")]
            rows = rows[:limit] + [match]
        result = dict(data)
        result["rows"] = rows
        result.pop("pinned_rows", None)
        return self._ok(result)

    def questions(self, key: str, region_id: str | None = None, limit: int = 200, *, week_key: str | None = None) -> ApiResponse:
        if region_id:
            slug = self._region_slug(region_id)
            if not slug:
                raise GenRankError("UNKNOWN_REGION", status=400)
            name = f"questions_{key}--{slug}.json"
            if not self.has_fixture(name):
                raise GenRankError("NOT_FOUND", status=404, message="이 업종은 지역 질문이 측정되지 않습니다.")
            data = self._load(name)
        else:
            data = self._load(f"questions_{key}.json")
        data["questions"] = data.get("questions", [])[:limit]
        data["total"] = data.get("total", len(data["questions"]))
        return self._ok(data)

    def question_results(self, slug: str, region_id: str | None = None, week: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        name = f"question_results_{slug}.json"
        if not self.has_fixture(name):
            raise GenRankError("NOT_FOUND", status=404)
        data = self._load(name)
        if week and data.get("week_start") != week:
            raise GenRankError("WEEK_NOT_MEASURED", status=404)
        return self._ok(data)

    def entity_search(self, q: str, region_id: str | None = None, limit: int = 10) -> ApiResponse:
        needle = _norm(q)
        entries = self._search_entries()
        matches = []
        for entry in entries:
            names = [_norm(entry.get("name"))] + [_norm(a) for a in entry.get("aliases", [])]
            website = _norm(entry.get("website"))
            if not needle:
                continue
            if needle in names:
                matches.append((0, entry, "exact", 1.0))
            elif any(needle in n for n in names if n):
                matches.append((1, entry, "name", 0.6))
            elif website and needle in website:
                matches.append((2, entry, "website", 0.5))
            elif entry.get("semantic_hint") and needle in _norm(entry.get("semantic_hint")):
                matches.append((3, entry, "semantic", 0.3))
        matches.sort(key=lambda x: x[0])
        out = []
        for _, entry, kind, score in matches[:limit]:
            item = copy.deepcopy(entry)
            item.pop("semantic_hint", None)
            item["match"] = {"kind": kind, "score": score}
            out.append(item)
        return self._ok({"meta": {"count": len(out)}, "entities": out})

    def entity_overview(self, entity_id: str, region_id: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        slug = self._entity_slug_from_token(entity_id)
        if not slug:
            raise GenRankError("NOT_FOUND", status=404)
        if not self.has_fixture(f"overview_{slug}.json"):
            raise GenRankError("NOT_FOUND", status=404)
        data = self._load(f"overview_{slug}.json")
        if not region_id:
            return self._ok(data)
        region_slug = self._region_slug(region_id)
        if not region_slug:
            raise GenRankError("UNKNOWN_REGION", status=400)
        regional_name = f"overview_{slug}_{region_slug}.json"
        if self.has_fixture(regional_name):
            return self._ok(self._load(regional_name))
        raise GenRankError("NOT_FOUND", status=404, message="지역 지수에 이 업체가 없습니다.")

    def citations(self, key: str, week: str | None = None, limit: int = 20, urls: int = 3, *, week_key: str | None = None) -> ApiResponse:
        name = f"citations_{key}.json"
        if self.has_fixture(name):
            data = self._load(name)
        else:
            data = {
                "meta": {},
                "week_start": self._current_week(),
                "weeks": [self._current_week()],
                "answers": [],
                "types": [],
                "domains": [],
            }
        data["domains"] = data.get("domains", [])[:limit]
        for domain in data["domains"]:
            if "urls" in domain:
                domain["urls"] = domain["urls"][:urls]
        return self._ok(data)

    def regions(self) -> ApiResponse:
        return self._ok(self._load("regions.json"))

    def models(self, scope: str | None = None) -> ApiResponse:
        return self._ok(self._load("models.json"))

    def methodology(self) -> ApiResponse:
        return self._ok(self._load("methodology.json"))
