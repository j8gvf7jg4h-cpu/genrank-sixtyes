"""발급번호 — 같은 입력·같은 주면 같은 번호(재현 가능)."""

from __future__ import annotations

import re

_SAFE = re.compile(r"[^a-z0-9-]+")


def make_doc_id(week_start: str, category_key: str, entity_slug: str) -> str:
    """`YS-{week_start}-{categoryKey}-{entitySlug}` 형식."""
    slug = _SAFE.sub("-", (entity_slug or "entity").lower()).strip("-") or "entity"
    return f"YS-{week_start}-{category_key}-{slug}"
