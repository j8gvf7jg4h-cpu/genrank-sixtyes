"""위변조 탐지 공개 검증 패스포트 — 결정적 SHA-256 봉인.

- 봉인 대상(payload)은 에디션·입력·판정·근거 5칸·AI 6표면 수치·순위만 담는다.
  조회 시각(fetched_at)처럼 요청마다 달라지는 값은 제외하므로,
  같은 주·같은 입력이면 언제 다시 계산해도 같은 해시가 나온다.
- 직렬화는 `json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` 로 고정한다.
- 재검증: `/passport/{doc_id}` 또는 `/api/passport/{doc_id}.json`.
  링크에 `h=<해시 앞 12자>`를 붙이면 다시 계산한 봉인과 대조해 불일치를 표시한다.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from ..config import LATEST_METHODOLOGY, REPRESENTATIVE_CATEGORIES
from .bundle import AuditBundle
from .verdict import VerdictResult

PASSPORT_SCHEMA = "sixeyes-passport/v1"
ALGORITHM = "SHA-256"
SEAL_PREFIX_LEN = 12
_SAFE_DOC_ID = re.compile(r"^YS-(\d{4}-\d{2}-\d{2})-[a-z0-9-]+$")


def _round(value: float | None, digits: int = 4) -> float | None:
    return round(float(value), digits) if value is not None else None


def passport_payload(bundle: AuditBundle, verdict: VerdictResult) -> dict[str, Any]:
    """봉인 대상 정규 payload(조회 시각 제외)."""
    entity = bundle.entity
    surfaces = bundle.surfaces
    return {
        "schema": PASSPORT_SCHEMA,
        "doc_id": verdict.doc_id or bundle.doc_id,
        "edition": {
            "number": bundle.meta.edition,
            "week_start": bundle.meta.week_start,
            "methodology": bundle.meta.methodology_version or LATEST_METHODOLOGY,
            "previous_week": bundle.meta.previous_week,
        },
        "input": {
            "category": bundle.input.category,
            "claim": bundle.input.claim,
            "claim_n": bundle.input.claim_n,
            "region_id": bundle.input.region_id,
            "need": bundle.input.need,
        },
        "entity": {
            "name": entity.name if entity else bundle.input.entity,
            "slug": entity.slug if entity else None,
        },
        "verdict": {
            "verdict": verdict.verdict,
            "label": verdict.verdict_label,
            "headline": verdict.headline,
        },
        "panels": [
            {"key": p.key, "status": p.status, "value": p.value} for p in verdict.panels
        ],
        "surfaces": {
            "available": bool(surfaces.available),
            "consensus": surfaces.consensus_count,
            "total_mentions": surfaces.total_mentions,
            "total_trials": surfaces.total_trials,
            "items": [[i.model_id, i.mentions, i.trials] for i in surfaces.items],
        },
        "national": {
            "rank": bundle.national.rank,
            "total": bundle.national.total,
            "score": _round(bundle.national.score),
        },
        "regional": {
            "requested": bool(bundle.regional.requested),
            "region_id": bundle.regional.region_id,
            "region_slug": bundle.regional.region_slug,
            "rank": bundle.regional.rank,
            "total": bundle.regional.total,
            "score": _round(bundle.regional.score),
        },
    }


def canonical_json(payload: dict[str, Any]) -> str:
    """정렬 키·공백 없는 고정 직렬화(재계산용 문자열)."""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def seal_of(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def seal_short(seal: str) -> str:
    return f"{seal[:16]}…{seal[-4:]}"


def seal_prefix(seal: str) -> str:
    return seal[:SEAL_PREFIX_LEN]


def passport_epoch(bundle: AuditBundle, verdict: VerdictResult) -> dict[str, Any]:
    """payload·정규 JSON·전체 해시·짧은 표기를 함께 돌려준다."""
    payload = passport_payload(bundle, verdict)
    canonical = canonical_json(payload)
    seal = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return {
        "schema": PASSPORT_SCHEMA,
        "algorithm": ALGORITHM,
        "doc_id": payload["doc_id"],
        "seal": seal,
        "seal_short": seal_short(seal),
        "seal_prefix": seal_prefix(seal),
        "canonical_json": canonical,
        "payload": payload,
    }


def parse_doc_id(doc_id: str) -> tuple[str, str, str] | None:
    """`YS-{week_start}-{categoryKey}-{entitySlug}` → (week, category, slug). 없으면 None."""
    if not doc_id or not doc_id.startswith("YS-"):
        return None
    rest = doc_id[3:]
    if len(rest) < 12:
        return None
    week = rest[:10]
    if rest[10:11] != "-":
        return None
    remainder = rest[11:]
    if not remainder:
        return None
    keys = sorted({c["key"] for c in REPRESENTATIVE_CATEGORIES}, key=len, reverse=True)
    for key in keys:
        if remainder.startswith(key + "-"):
            slug = remainder[len(key) + 1 :]
            if slug:
                return week, key, slug
    # 알 수 없는 업종 key라면 마지막 구간을 slug로 보고 나머지를 key로 본다
    if "-" in remainder:
        key, slug = remainder.rsplit("-", 1)
        if key and slug:
            return week, key, slug
    return None


def valid_doc_id(doc_id: str) -> bool:
    return bool(_SAFE_DOC_ID.match(doc_id or "")) and parse_doc_id(doc_id) is not None


def verify_prefix(seal: str, h: str | None) -> str:
    """링크의 h 값과 재계산한 봉인을 대조: match | mismatch | none."""
    if not h:
        return "none"
    return "match" if seal.startswith(h.strip().lower()) else "mismatch"
