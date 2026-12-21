"""근거 출처 해석 테스트."""

from __future__ import annotations

import json

from sixeyes.audit.rules import SOURCE_TYPE_LABELS
from sixeyes.audit.sources import (
    build_sources,
    citations_for_question,
    is_self_domain,
    is_shared_blog,
    normalize_host,
    self_domain_hosts,
    type_label,
)
from sixeyes.genrank.types import Citation, CitationsResponse, OverviewResponse
from tests.conftest import PROJECT_ROOT

FIXTURES = PROJECT_ROOT / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_type_label은_9가지_유형을_한국어로():
    assert len(SOURCE_TYPE_LABELS) == 9
    assert type_label("media") == "언론"
    assert type_label("public") == "공공"
    assert type_label("unknown-new") == "기타"
    assert type_label(None) == "기타"


def test_공용_블로그_호스팅_판별():
    assert is_shared_blog("blog.naver.com") is True
    assert is_shared_blog("https://blog.naver.com/x") is True
    assert is_shared_blog("news.example.kr") is False
    assert is_shared_blog(None) is False


def test_overview_sources에서_자사도메인과_제3자를_나눈다():
    overview = OverviewResponse.model_validate(_load("overview_wool-enc.json"))
    summary = build_sources(overview)
    assert summary.available
    assert summary.fallback_category_level is False
    assert summary.self_domain_count == 1
    assert summary.third_party_count == 3
    self_items = [i for i in summary.items if i.self_domain]
    assert [i.domain for i in self_items] == ["wooil-electric.example"]


def test_출처가_비면_citations로_보완하고_업체한정_아님을_표시한다():
    citations = CitationsResponse.model_validate(_load("citations_services-home-electrical.json"))
    summary = build_sources(None, citations)
    assert summary.available
    assert summary.fallback_category_level is True
    assert len(summary.items) == 5
    assert summary.items[0].domain == "blog.naver.com"
    assert summary.items[0].type == "portal"
    assert summary.third_party_count == 5


def test_출처도_citations도_없으면_available이_아니다():
    summary = build_sources(None, None)
    assert summary.available is False
    assert summary.third_party_count == 0


def test_overview_sources가_있으면_citations를_쓰지_않는다():
    overview = OverviewResponse.model_validate(_load("overview_hanra-electric_pohang.json"))
    citations = CitationsResponse.model_validate(_load("citations_services-home-electrical.json"))
    summary = build_sources(overview, citations)
    assert summary.fallback_category_level is False
    assert sorted(i.domain for i in summary.items) == ["blog.naver.com", "pohang-news.example"]


def test_citations_for_question은_도메인별로_묶고_유형을_유지한다():
    citations = [
        Citation(url="https://blog.naver.com/1", domain="blog.naver.com", type="portal"),
        Citation(url="https://blog.naver.com/2", domain="blog.naver.com", type="portal"),
        Citation(url="https://news.example.kr/1", domain="news.example.kr", type="media"),
    ]
    items = citations_for_question(citations)
    assert items[0].domain == "blog.naver.com"
    assert items[0].answers == 2
    assert items[0].type == "portal"
    assert items[0].type_label == "포털"
    assert items[0].is_blog is True


def test_normalize_host와_자사도메인_하위도메인():
    assert normalize_host("HTTP://WWW.Example.COM:8080/a") == "example.com"
    assert is_self_domain("shop.example.com", {"example.com"}) is True
    assert is_self_domain("example.com", {"example.com"}) is True
    assert is_self_domain("notexample.com", {"example.com"}) is False
    assert is_self_domain("example.com", set()) is False


def test_self_domain_hosts는_website와_site_host를_합친다():
    overview = OverviewResponse.model_validate(_load("overview_wool-enc.json"))
    hosts = self_domain_hosts(overview.entity)
    assert "wooil-electric.example" in hosts
    overview.entity.site = None
    assert self_domain_hosts(overview.entity) == {"wooil-electric.example"}
