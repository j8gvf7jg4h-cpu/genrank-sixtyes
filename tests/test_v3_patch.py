"""v3 패치 회귀 테스트 — 429 분기, 예시 프리워밍, 검색 노출, 렌더 버그, 디자인, README."""

from __future__ import annotations

import re
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import Settings
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.genrank.quota import (
    INTERNAL_MINUTE_CAP_SUNDAY,
    INTERNAL_MINUTE_CAP_WEEKDAY,
    QuotaTracker,
)
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, POHANG_REGION_ID, kst

NOW = kst(2026, 12, 21, 20, 53)
POHANG = POHANG_REGION_ID
EX1 = {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}
EX2 = {"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"}
EX3 = {"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"}


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


class FatalClient:
    """모든 호출이 지정한 GenRankError를 내는 가짜 클라이언트."""

    source = "live"
    cache = None

    def __init__(self, code: str, status: int = 429):
        self.code = code
        self.status = status
        self.quota = QuotaTracker(clock=lambda: NOW)

    def _raise(self, *args, **kwargs):
        raise GenRankError(self.code, status=self.status)

    runs = entity_search = entity_overview = rankings = history = matrix = _raise
    questions = question_results = citations = regions = models = methodology = categories_search = _raise


class BlockableFixtureClient(FixtureClient):
    """기동(프리워밍) 뒤에는 모든 응답을 MINUTE_CAP으로 막는 fixture 클라이언트."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.blocked = False

    def _ok(self, data):
        if self.blocked:
            raise GenRankError("MINUTE_CAP", status=429)
        return super()._ok(data)


# --- 1. 429 / 분당 상한 ---------------------------------------------------
def test_분당_상한_28과_MINUTE_CAP_전용_429_안내(web):
    assert INTERNAL_MINUTE_CAP_WEEKDAY == 28
    assert INTERNAL_MINUTE_CAP_SUNDAY == 8
    assert web.get("/api/health").json()["internalMinuteCap"] == {"weekday": 28, "sunday": 8}

    client = TestClient(
        create_app(
            Settings(api_key="grk_test_v3_minute_1234567890", mode="live"),
            client=FatalClient("MINUTE_CAP", 429),
            clock=lambda: NOW,
        )
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 429
    assert resp.headers.get("retry-after") == "60"
    assert "잠시 요청이 몰렸습니다" in resp.text
    assert "잠시 후 1분 뒤 다시 시도해 주세요" in resp.text
    # 기존 '오늘 한도 소진' 문구와 명확히 분리
    assert "오늘 API 한도를 다 썼습니다" not in resp.text
    assert "내일 00:00" not in resp.text
    assert '<meta name="robots" content="noindex">' in resp.text


def test_오늘_한도_소진은_기존_문구를_유지한다():
    client = TestClient(
        create_app(
            Settings(api_key="grk_test_v3_quota_1234567890", mode="live"),
            client=FatalClient("QUOTA_EXCEEDED", 429),
            clock=lambda: NOW,
        )
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 429
    assert "오늘 API 한도를 다 썼습니다" in resp.text
    assert "내일 00:00(KST)" in resp.text
    assert "잠시 후 1분 뒤 다시 시도해 주세요" not in resp.text
    assert resp.headers.get("retry-after") != "60"


def test_일요일_새_호출_상한은_별도_안내다():
    client = TestClient(
        create_app(
            Settings(api_key="grk_test_v3_sunday_1234567890", mode="live"),
            client=FatalClient("SUNDAY_NEW_CALL_CAP", 429),
            clock=lambda: NOW,
        )
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 429
    assert resp.headers.get("retry-after") == "60"
    assert "일요일은 주간 측정일이라 새 호출을 줄입니다" in resp.text
    assert "오늘 API 한도를 다 썼습니다" not in resp.text


def test_프리워밍된_예시_3건은_분당_상한과_무관하게_열린다():
    from sixeyes.web.app import EXAMPLE_INPUTS

    client = BlockableFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    with TestClient(app) as web:
        health = web.get("/api/health").json()
        assert health["prewarmedExamples"] == 3

        # 기동이 끝난 뒤에는 모든 새 API 호출이 분당 상한(MINUTE_CAP)으로 막힌 상황
        client.blocked = True
        r1 = web.get("/audit", params=EXAMPLE_INPUTS[0])
        r2 = web.get("/audit", params=EXAMPLE_INPUTS[1])
        r3 = web.get("/audit", params=EXAMPLE_INPUTS[2])
        assert (r1.status_code, r2.status_code, r3.status_code) == (200, 200, 200)
        assert "뒷받침되지 않음" in r1.text
        assert "확인됨" in r2.text
        assert "확인 불가" in r3.text

        blocked = web.get(
            "/audit", params={"entity": "이카운트 ERP", "category": "software-industry", "claim": "top_n", "n": "10"}
        )
        assert blocked.status_code == 429
        assert blocked.headers.get("retry-after") == "60"
        assert "잠시 후 1분 뒤 다시 시도해 주세요" in blocked.text


def test_예시_캐시는_주가_바뀌면_버리고_다시_계산한다():
    now = [kst(2026, 12, 21, 20, 53)]  # 월요일 · 주 시작 2026-12-20
    client = BlockableFixtureClient(clock=lambda: now[0])
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: now[0])
    with TestClient(app) as web:
        assert web.get("/api/health").json()["prewarmedExamples"] == 3
        client.blocked = True
        now[0] = kst(2026, 12, 27, 0, 5)  # 다음 주 일요일(새 에디션 주)
        resp = web.get("/audit", params=EX1)
        assert resp.status_code == 429
        assert resp.headers.get("retry-after") == "60"


def test_프리워밍은_오류_또는_한도_여유가_없으면_멈춘다():
    # 인증 오류: 예시를 못 채워도 앱은 정상 기동하고 요청 시 일반 경로로 처리한다.
    app = create_app(
        Settings(api_key="grk_test_v3_fatal_1234567890", mode="live"),
        client=FatalClient("UNAUTHORIZED", 401),
        clock=lambda: NOW,
    )
    with TestClient(app) as web:
        assert web.get("/api/health").status_code == 200
        assert web.get("/api/health").json()["prewarmedExamples"] == 0

    # 분당 사용량이 이미 상한에 가까우면 프리워밍을 건너뛴다(외부 API 폭주 방지).
    client = BlockableFixtureClient(clock=lambda: NOW)
    client.quota = QuotaTracker(clock=lambda: NOW)
    client.quota.minute_calls = 25
    app2 = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    with TestClient(app2) as web2:
        assert web2.get("/api/health").json()["prewarmedExamples"] == 0


def test_프리워밍_비활성화_설정():
    app = create_app(Settings(api_key=None, mode="fixture", prewarm=False), clock=lambda: NOW)
    with TestClient(app) as web:
        assert web.get("/api/health").json()["prewarmedExamples"] == 0


# --- 2. 검색 노출 ---------------------------------------------------------
def test_og_png_root_200_and_meta_consistent(web):
    resp = web.get("/og.png")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("image/png")
    assert len(resp.content) > 1000
    assert web.get("/static/og.png").status_code == 200
    home = web.get("/").text
    # v9.0 — 홈은 페이지별 og:image(/og/slip/{region}-{job}.png)를 쓰고, 기본 /og.png도 그대로 200.
    assert 'property="og:image" content="https://genrank-sixtyes.onrender.com/og/slip/busan-electrical.png"' in home
    og_page = web.get("/og/slip/busan-electrical.png")
    assert og_page.status_code == 200 and og_page.headers["content-type"] == "image/png"
    assert og_page.content.startswith(b"\x89PNG") and len(og_page.content) > 5000
    assert 'name="twitter:card" content="summary_large_image"' in home


def test_브랜드_페이지는_200_SSR_고유_canonical과_JSONLD(web):
    resp = web.get("/b/services-home-electrical/" + quote("한라전기"))
    assert resp.status_code == 200
    html = resp.text
    assert "한라전기" in html
    assert "이 업체로 검증서 만들기" in html
    assert "4주 추이" in html
    assert "AI 서비스 6곳 언급/측정" in html
    assert "https://www.genrank.com/ko-kr/e/hanra-electric" in html
    assert 'rel="canonical" href="https://genrank-sixtyes.onrender.com/b/services-home-electrical/hanra-electric"' in html
    assert 'type="application/ld+json"' in html
    assert '"@type":"Article"' in html
    assert "noindex" not in html
    assert "/audit?" in html and "entity=hanra-electric" in html

    by_slug = web.get("/b/services-home-electrical/hanra-electric")
    assert by_slug.status_code == 200
    assert "한라전기" in by_slug.text

    wool = web.get("/b/services-home-electrical/wool-enc").text
    assert "우일이엔씨" in wool
    assert "3위 / 188곳" in wool
    assert "68.6598" in wool
    assert "함께 언급된 업체" in wool
    assert "https://www.genrank.com/ko-kr/e/wool-enc" in wool


def test_브랜드_페이지_없는_업체와_없는_업종은_404_noindex(web):
    resp = web.get("/b/services-home-electrical/" + quote("없는업체xyz"))
    assert resp.status_code == 404
    assert "업체를 찾을 수 없습니다" in resp.text
    assert '<meta name="robots" content="noindex">' in resp.text
    assert '<link rel="canonical"' not in resp.text
    assert " · CallSlip</title>" in resp.text

    bad_cat = web.get("/b/no-such-category-xyz/hanra-electric")
    assert bad_cat.status_code == 404
    assert '<meta name="robots" content="noindex">' in bad_cat.text


def test_sitemap에_대표_브랜드_URL과_lastmod가_있다(web):
    sm = web.get("/sitemap.xml")
    assert sm.status_code == 200
    text = sm.text
    assert text.count("<url>") == text.count("</url>")
    assert text.count("<lastmod>") == text.count("<url>")
    assert text.count("<url>") > 100
    assert "<lastmod>2026-12-20</lastmod>" in text
    assert "/b/services-home-electrical/%EB%A7%88%EB%A6%B0%EC%A0%84%EA%B8%B0-busan" in text  # v12.1 — 전구 24곳 실업체
    assert "/b/services-home-plumbing/" not in text and "soomgo" not in text and "bosch-" not in text  # 브랜드·플랫폼·placeholder 제외
    # 업종·질문 URL에도 lastmod가 붙는다
    assert f"<loc>https://genrank-sixtyes.onrender.com/c/services-home-electrical</loc>" in text
    assert "/q/home-electrical-best-commercial-electrical-2</loc>" in text


def test_about_docket_메타설명이_홈과_다르고_서로_다르다(web):
    def desc(html: str) -> str:
        match = re.search(r'<meta name="description" content="([^"]*)"', html)
        assert match, "meta description 없음"
        return match.group(1)

    home = desc(web.get("/").text)
    about = desc(web.get("/about").text)
    docket = desc(web.get("/docket").text)
    assert len({home, about, docket}) == 3
    assert "원칙" in about and "근거 5칸" in about and "출처: GenRank.com" in about
    assert "대장" in docket and "출처: GenRank.com" in docket


def test_JSONLD와_오류페이지_noindex_제목_일관성(web):
    home = web.get("/").text
    assert '<script type="application/ld+json">' in home
    assert '"@context":"https://schema.org"' in home
    assert '"@type":"WebApplication"' in home

    report = web.get("/audit", params=EX2).text
    assert '<script type="application/ld+json">' in report
    assert '"@type":"Article"' in report

    err = web.get("/audit", params={"category": "없는값"})
    assert err.status_code == 404
    assert '<meta name="robots" content="noindex">' in err.text
    assert '<link rel="canonical"' not in err.text
    assert '<meta property="og:url"' not in err.text
    assert 'type="application/ld+json"' not in err.text
    assert "<title>업종을 찾을 수 없습니다 · CallSlip</title>" in err.text


# --- 3. 렌더 버그 ---------------------------------------------------------
def test_없는_업체_보고서_질문수_0과_업종_한글명(web):
    resp = web.get("/audit", params=EX3)
    assert resp.status_code == 200
    html = resp.text
    assert "이 업체가 점수를 받은 질문 수: 0개" in html
    assert "점수를 받은 질문 수: 개" not in html
    assert "전기 공사업체 <span" in html
    assert "services-home-electrical (services-home-electrical)" not in html


def test_보고서에_GenRank_브랜드_질문_딥링크가_있다(web):
    html = web.get(
        "/audit",
        params={**EX2, "need": "home-electrical-best-commercial-electrical-2"},
    ).text
    assert "https://www.genrank.com/ko-kr/e/wool-enc" in html
    assert "https://www.genrank.com/ko-kr/q/home-electrical-best-commercial-electrical-2" in html
    assert "GenRank.com 질문 결과 보기" in html
    assert 'href="/q/home-electrical-best-commercial-electrical-2"' in html


# --- 5. 디자인·독창성 -----------------------------------------------------
def test_디자인_금지패턴_제거와_근거표_레이아웃(web):
    css = (PROJECT_ROOT / "sixeyes/web/static/style.css").read_text(encoding="utf-8")
    assert "border-left" not in css
    assert ".evidence-grid" not in css
    assert "linear-gradient" not in css and "radial-gradient" not in css

    html = web.get("/audit", params=EX1).text
    assert "evidence-grid" not in html
    assert '<table class="data evidence-table">' in html
    assert 'data-label="근거 칸"' in html
    assert "접수한 주장" in html


def test_첫화면과_about에_독창성_차별점이_드러난다(web):
    home = web.get("/").text
    about = web.get("/about").text
    for phrase in ("전화 전 10초 확인증", "AI 6표면", "전화로 꼭 물어볼 3가지", "다음 분기 점검", "전화 걸기 10초 전"):
        assert phrase in home, ("home", phrase)
    for phrase in ("결정적 규칙 기반 판정서", "빈칸 근거", "업체 확인 체크리스트", "발급번호", "이미 많이 나온"):
        assert phrase in about, ("about", phrase)


def test_README가_배포URL_경로_API목록_차별점을_담는다():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    for needle in [
        "https://genrank-sixtyes.onrender.com",
        "/about",
        "/docket",
        "/c/{category}",
        "/q/{slug}",
        "/b/{category}/{entity}",
        "/robots.txt",
        "/sitemap.xml",
        "/og.png",
        "/api/v2/regions",
        "/runs",
        "/categories/{key}/rankings",
        "/questions/{slug}/results",
        "전화 전 10초 확인증",
        "AI 6표면",
        "전화로 꼭 물어볼 3가지",
        "다음 분기 점검",
        "분당 28",
    ]:
        assert needle in readme, needle
    assert "구현·테스트 빌드" not in readme
    assert "인수 측에서" not in readme
