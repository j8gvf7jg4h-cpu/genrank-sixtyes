"""근거 출처 해석 — 자사 도메인 판별, 제3자 도메인 수, API 유형 유지.

- v2.12.0 `entity.site`는 null일 수 있다 → website/site 둘 다에서 null 안전하게 host를 모은다
- `citations[].type`의 blog.naver.com은 API가 "portal"이라고 준다 (quirk #6) → 그대로 두고 표시만 덧붙인다
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from ..genrank.types import Citation, CitationsResponse, Entity, OverviewResponse, SourceRow
from .rules import SHARED_BLOG_HOSTS, SOURCE_TYPE_LABELS


def normalize_host(value: str | None) -> str | None:
    if not value:
        return None
    text = value.strip().lower()
    if not text:
        return None
    if "://" not in text:
        text = "//" + text
    parsed = urlparse(text, scheme="https")
    host = parsed.hostname or ""
    host = host.lower().strip(".")
    if host.startswith("www."):
        host = host[4:]
    return host or None


def self_domain_hosts(entity: Entity | None) -> set[str]:
    """자사 도메인 후보: entity.website와 entity.site.host(v2.12.0, null 가능)."""
    hosts: set[str] = set()
    if entity is None:
        return hosts
    website_host = normalize_host(entity.website)
    if website_host:
        hosts.add(website_host)
    site = entity.site
    if site is not None:
        site_host = normalize_host(site.host)
        if site_host:
            hosts.add(site_host)
    return hosts


def is_self_domain(domain: str | None, self_hosts: set[str]) -> bool:
    host = normalize_host(domain)
    if not host or not self_hosts:
        return False
    return any(host == candidate or host.endswith("." + candidate) for candidate in self_hosts)


def is_shared_blog(domain: str | None) -> bool:
    host = normalize_host(domain)
    return bool(host and host in SHARED_BLOG_HOSTS)


def type_label(type_value: str | None) -> str:
    if not type_value:
        return "기타"
    return SOURCE_TYPE_LABELS.get(type_value, "기타")


@dataclass
class SourceItem:
    domain: str
    type: str  # API가 준 값을 그대로 둔다
    type_label: str
    answers: int
    questions: int | None = None
    surfaces: int | None = None
    self_domain: bool = False
    is_blog: bool = False


@dataclass
class SourcesSummary:
    available: bool = False
    items: list[SourceItem] = field(default_factory=list)
    third_party_count: int = 0
    self_domain_count: int = 0
    fallback_category_level: bool = False


def build_sources(
    overview: OverviewResponse | None,
    citations: CitationsResponse | None = None,
) -> SourcesSummary:
    """본경로: overview.sources[] → 비었을 때만 citations(업종 전체, 업체 한정 아님)."""
    if overview is not None and overview.sources:
        self_hosts = self_domain_hosts(overview.entity)
        items: list[SourceItem] = []
        for row in overview.sources:
            domain = row.domain
            items.append(
                SourceItem(
                    domain=domain,
                    type=row.type or "other",
                    type_label=type_label(row.type),
                    answers=row.answers or 0,
                    questions=row.questions,
                    surfaces=row.surfaces,
                    self_domain=is_self_domain(domain, self_hosts),
                    is_blog=is_shared_blog(domain),
                )
            )
        self_count = sum(1 for item in items if item.self_domain and item.answers > 0)
        third_party = sum(1 for item in items if not item.self_domain and item.answers > 0)
        return SourcesSummary(
            available=True,
            items=items,
            third_party_count=third_party,
            self_domain_count=self_count,
            fallback_category_level=False,
        )

    if citations is not None and citations.domains:
        items = []
        for row in citations.domains[:5]:
            raw_type = row.get("type")
            domain = str(row.get("domain") or "")
            items.append(
                SourceItem(
                    domain=domain,
                    type=raw_type or "other",
                    type_label=type_label(raw_type),
                    answers=int(row.get("responses") or 0),
                    questions=row.get("questions"),
                    surfaces=row.get("models"),
                    self_domain=False,
                    is_blog=is_shared_blog(domain),
                )
            )
        third_party = sum(1 for item in items if item.answers > 0)
        return SourcesSummary(
            available=True,
            items=items,
            third_party_count=third_party,
            self_domain_count=0,
            fallback_category_level=True,
        )

    return SourcesSummary(available=False)


def citations_for_question(results_citations: list[Citation], self_hosts: set[str] | None = None) -> list[SourceItem]:
    """질문별 원문 답변 citations[]를 도메인 집계로 묶는다(type은 API 값 유지)."""
    hosts = self_hosts or set()
    counts: dict[str, dict[str, Any]] = {}
    for citation in results_citations:
        domain = citation.domain or normalize_host(citation.url) or "unknown"
        bucket = counts.setdefault(domain, {"domain": domain, "type": citation.type or "other", "count": 0})
        bucket["count"] += 1
    return [
        SourceItem(
            domain=b["domain"],
            type=b["type"],
            type_label=type_label(b["type"]),
            answers=b["count"],
            self_domain=is_self_domain(b["domain"], hosts),
            is_blog=is_shared_blog(b["domain"]),
        )
        for b in sorted(counts.values(), key=lambda x: -x["count"])
    ]
