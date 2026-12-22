"""v3.1 핫픽스 회귀 테스트 — 라이브 한글 slug(예: 한라전기-pohang, 우일이엔씨-주식회사) 해석.

라이브 GenRank 업체 slug는 한글+하이픈을 섞는다. 예전에는 ASCII 토큰만 overview 경로로
조회해서 한글 slug 브랜드 페이지가 이름 검색으로 빠지고 404가 났다.
"""

from __future__ import annotations

from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from sixeyes.audit.input import looks_like_entity_token, parse_audit_input
from sixeyes.audit.bundle import load_audit
from sixeyes.config import Settings
from sixeyes.genrank import endpoints
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.web.app import create_app
from tests.conftest import kst

NOW = kst(2026, 12, 21, 20, 53)


def test_한글_slug를_엔티티_토큰으로_허용한다():
    assert endpoints.validate_entity_token("한라전기-pohang") == "한라전기-pohang"
    assert endpoints.validate_entity_token("우일이엔씨-주식회사") == "우일이엔씨-주식회사"
    assert endpoints.validate_entity_token("hanra-electric") == "hanra-electric"
    for bad in ["한라/전기", "한라 전기", "한라?전기", "한라%2F전기", "../한라", "", "-한라", "한라\n전기"]:
        with pytest.raises(ValueError):
            endpoints.validate_entity_token(bad)


def test_한글_slug_overview_경로는_퍼센트_인코딩한다():
    path, params = endpoints.entity_overview("한라전기-pohang")
    assert path == "/entities/" + quote("한라전기-pohang", safe="") + "/overview"
    assert "/" not in path.split("/entities/")[1].rstrip("/overview")
    assert params["language"] == "ko"
    # ASCII 토큰은 예전과 같은 경로(캐시 키 불변)
    ascii_path, _ = endpoints.entity_overview("hanra-electric")
    assert ascii_path == "/entities/hanra-electric/overview"


def test_looks_like_entity_token은_한글_slug만_토큰으로_본다():
    assert looks_like_entity_token("한라전기-pohang") is True
    assert looks_like_entity_token("우일이엔씨-주식회사") is True
    assert looks_like_entity_token("hanra-electric") is True
    # 이름(하이픈 없음)은 예전처럼 이름 검색 경로로 남긴다
    assert looks_like_entity_token("한라전기") is False
    assert looks_like_entity_token("없는업체xyz") is False
    assert looks_like_entity_token("20261220") is False


class KoreanSlugFixtureClient(FixtureClient):
    """라이브처럼 한글 slug → overview 조회를 흉내 내는 fixture 클라이언트."""

    # 라이브 slug: 한글+하이픈(한라전기-pohang), 한글만(세이클), 영문+한글(lg전자)
    SLUG_MAP = {
        "한라전기-pohang": "hanra-electric",
        "숨고": "soomgo",
        "lg전자": "soomgo",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.overview_tokens: list[str] = []
        self.search_queries: list[str] = []

    def _entity_slug_from_token(self, token: str) -> str | None:
        if token in self.SLUG_MAP:
            return self.SLUG_MAP[token]
        return super()._entity_slug_from_token(token)

    def entity_overview(self, entity_id: str, region_id: str | None = None, **kwargs):
        self.overview_tokens.append(entity_id)
        return super().entity_overview(entity_id, region_id, **kwargs)

    def entity_search(self, q: str, region_id: str | None = None, limit: int = 10):
        self.search_queries.append(q)
        return super().entity_search(q, region_id, limit)


def test_한글_slug_감사는_이름검색_없이_overview로_해석한다():
    client = KoreanSlugFixtureClient(clock=lambda: NOW)
    audit_input = parse_audit_input({"entity": "한라전기-pohang", "category": "services-home-electrical", "claim": "national_1st"})
    bundle = load_audit(client, audit_input, now=NOW)
    assert bundle.entity is not None
    assert bundle.entity.slug == "hanra-electric"
    assert "한라전기-pohang" in client.overview_tokens
    assert "한라전기-pohang" not in client.search_queries


def test_한글_slug_브랜드_페이지는_200_SSR():
    client = KoreanSlugFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/b/services-home-electrical/" + quote("한라전기-pohang"))
    assert resp.status_code == 200
    html = resp.text
    assert "한라전기" in html
    assert "이 업체로 검증서 만들기" in html
    assert "noindex" not in html
    assert "한라전기-pohang" in client.overview_tokens
    assert "한라전기-pohang" not in client.search_queries


@pytest.mark.parametrize("slug", ["숨고", "lg전자"])
def test_브랜드_경로는_slug를_먼저_overview로_조회한다(slug):
    """경로 파라미터는 이름처럼 생겨도 slug다(한글만·영문섞인 라이브 slug 404 방지)."""
    client = KoreanSlugFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/b/services-home-electrical/" + quote(slug))
    assert resp.status_code == 200
    assert slug in client.overview_tokens
    assert slug not in client.search_queries


def test_브랜드_경로에_slug가_아닌_이름이_오면_이름검색으로_떨어진다():
    client = KoreanSlugFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    # fixture에서는 '한라전기'가 slug가 아니므로 overview 404 뒤 이름 검색(exact)으로 해석된다
    resp = web.get("/b/services-home-electrical/" + quote("한라전기"))
    assert resp.status_code == 200
    assert "한라전기" in client.overview_tokens
    assert "한라전기" in client.search_queries


def test_브랜드_경로_이름검색_사운드_후보만_있으면_다른_업체를_보여주지_않고_404():
    """라이브 '한라전기' 이름 검색은 sound 후보 한일전기 1건만 준다 — 이때 200으로 한일전기를 보여 주면 안 된다."""

    class SoundOnlyFixtureClient(KoreanSlugFixtureClient):
        SOUND = {
            "id": "fx-ent-hanil",
            "slug": "한일전기",
            "name": "한일전기",
            "type": "business",
            "match": {"kind": "sound", "score": 0.4},
        }

        def entity_search(self, q, region_id=None, limit=10):
            if q == "한라전기":
                self.search_queries.append(q)
                return self._ok({"meta": {"count": 1}, "entities": [dict(self.SOUND)]})
            return super().entity_search(q, region_id, limit)

    client = SoundOnlyFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/b/services-home-electrical/" + quote("한라전기"))
    assert resp.status_code == 404
    assert "업체를 찾을 수 없습니다" in resp.text
    assert "한일전기" not in resp.text
    assert 'content="noindex"' in resp.text
