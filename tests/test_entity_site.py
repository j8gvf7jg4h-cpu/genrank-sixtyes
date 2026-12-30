"""v2.12.0 entity.site null 안전 처리 테스트."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from sixeyes.audit.sources import build_sources, normalize_host, self_domain_hosts
from sixeyes.genrank.types import Entity, EntitySite, OverviewResponse
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT

FIXTURES = PROJECT_ROOT / "fixtures"


def _load(name: str):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_한라전기_fixture의_entity_site는_null이다():
    raw = _load("overview_hanra-electric_pohang.json")
    assert raw["entity"]["site"] is None
    overview = OverviewResponse.model_validate(raw)
    assert overview.entity.site is None
    assert self_domain_hosts(overview.entity) == set()
    summary = build_sources(overview)
    assert summary.self_domain_count == 0
    assert summary.third_party_count == 2


def test_site가_없어도_website로_자사도메인을_판별한다():
    entity = _load("overview_wool-enc.json")["entity"]
    entity_without_site = dict(entity)
    entity_without_site["site"] = None
    parsed = Entity.model_validate(entity_without_site)
    assert self_domain_hosts(parsed) == {"wooil-electric.example"}


def test_site_host가_있으면_website가_없어도_판별한다():
    entity = Entity.model_validate({"id": "e1", "slug": "e1", "name": "업체", "website": None, "site": {"host": "shop.example.com"}})
    assert self_domain_hosts(entity) == {"shop.example.com"}


def test_site와_website가_모두_없으면_빈_집합이다():
    entity = Entity.model_validate({"id": "e1", "slug": "e1", "name": "업체", "website": None, "site": None})
    assert self_domain_hosts(entity) == set()


def test_site_키가_아예_없어도_null로_받아들인다():
    entity = Entity.model_validate({"id": "e1", "slug": "e1", "name": "업체"})
    assert entity.site is None


def test_site_reading_links_cited_pages가_null이어도_파싱된다():
    site = EntitySite.model_validate({"host": "example.com", "cited_answers": 3, "reading": None, "links": None, "cited_pages": None})
    assert site.host == "example.com"
    assert site.reading is None and site.links is None and site.cited_pages is None


def test_www와_경로가_붙은_host를_정규화한다():
    assert normalize_host("https://www.Wooil-Electric.example/about") == "wooil-electric.example"
    assert normalize_host("www.example.com") == "example.com"
    assert normalize_host(None) is None
    assert normalize_host("") is None


def test_하위도메인은_자사도메인으로_본다():
    entity = Entity.model_validate({"id": "e1", "slug": "e1", "name": "업체", "website": "https://example.com", "site": None})
    overview = OverviewResponse.model_validate(
        {
            "entity": entity.model_dump(),
            "sources": [
                {"domain": "blog.example.com", "type": "other", "answers": 2, "questions": 1, "surfaces": 1},
                {"domain": "news.example.kr", "type": "media", "answers": 1, "questions": 1, "surfaces": 1},
            ],
        }
    )
    summary = build_sources(overview)
    self_item = next(i for i in summary.items if i.domain == "blog.example.com")
    assert self_item.self_domain is True
    assert summary.self_domain_count == 1
    assert summary.third_party_count == 1


def test_wool기준_site_host와_self_domain이_표시된다():
    overview = OverviewResponse.model_validate(_load("overview_wool-enc.json"))
    summary = build_sources(overview)
    self_items = [i for i in summary.items if i.self_domain]
    assert [i.domain for i in self_items] == ["wooil-electric.example"]
    assert summary.self_domain_count == 1
    assert summary.third_party_count == 3


def test_한라전기_검증서_화면이_site_null을_안내하고_깨지지_않는다(make_audit):
    bundle, verdict = make_audit(entity="한라전기", claim="regional_1st", region="44972680-30c1-4b92-9561-a584159d8a69")
    assert bundle.entity.site is None
    # v11.0 — live GenRank API가 방법론 v7.3으로 넘어가며 '한라전기'가 검색에서 빠졌다(2026-12-31 확인).
    # 이 테스트는 entity.site가 null일 때의 '검증서 화면'을 보는 것이므로 fixture 앱으로 고정해 외부 응답 변동과 분리한다.
    from sixeyes.config import Settings
    client = TestClient(create_app(Settings(api_key=None, mode="fixture")))
    resp = client.get(
        "/audit",
        params={
            "entity": "한라전기",
            "category": "services-home-electrical",
            "region": "44972680-30c1-4b92-9561-a584159d8a69",
            "claim": "regional_1st",
        },
    )
    assert resp.status_code == 200
    assert "entity.site가 null" in resp.text
    assert "자사 0곳" in resp.text
