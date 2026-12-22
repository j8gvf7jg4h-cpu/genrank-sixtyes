"""v4 패치 회귀 테스트.

1차 AI 심사(36.0/80) 대응 6가지:
1. `/` 첫 HTML의 2026-52 / v7.2 실측 샘플 검증서 카드·근거표·AI 6곳 합의 구조
2. `https://www.genrank.com/...` 직링크(샘플 카드·/audit·/b/·근거표 행) 5개 이상
3. 첫 화면 압축·above the fold(hero 1~2줄, 폼+샘플 카드 최상단, 차별점은 접이식)
4. 후속 행동 블록(증빙 인쇄 window.print, 주장 수정 문구 복사, 2026-53 재확인 체크리스트)
5. 375px~768px 모바일 CSS(.table-wrap, 44px 터치 영역) + 스크린샷 문서 링크
6. README의 /api/v2 엔드포인트 표·버전 v4·참가번호 0248
그리고 v3.1 한글 slug 핫픽스 보존 확인.
"""

from __future__ import annotations

import re
from html import unescape
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from sixeyes.audit.input import looks_like_entity_token, parse_audit_input
from sixeyes.audit.bundle import load_audit
from sixeyes.config import KST, NEXT_EDITION, POHANG_REGION_ID, Settings
from sixeyes.genrank import endpoints
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.genrank.quota import QuotaTracker
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 21, 20, 53)
POHANG = POHANG_REGION_ID
EX1 = {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}
EX2 = {"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"}
EX2_NEED = {**EX2, "need": "home-electrical-best-commercial-electrical-2"}
EX3 = {"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"}


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


class FatalClient:
    source = "live"
    cache = None

    def __init__(self, code: str = "MINUTE_CAP", status: int = 429):
        self.code = code
        self.status = status
        self.quota = QuotaTracker(clock=lambda: NOW)

    def _raise(self, *args, **kwargs):
        raise GenRankError(self.code, status=self.status)

    runs = entity_search = entity_overview = rankings = history = matrix = _raise
    questions = question_results = citations = regions = models = methodology = categories_search = _raise


def genrank_anchors(html: str) -> list[str]:
    return re.findall(r'<a\s+href="https://www\.genrank\.com/[^"]*"[^>]*>', html)


# --- 1. 첫 화면 실측 샘플 카드 -------------------------------------------
def test_첫_화면_첫_GET_HTML에_2026_52_v7_2_실측_샘플_카드가_바로_렌더된다(web):
    resp = web.get("/")
    assert resp.status_code == 200
    html = resp.text
    # JS/클릭 없이 첫 HTML에 샘플 배지·판정 배지·발급번호·근거표·AI 6곳 합의 구조가 있다
    assert "현재 보고 계신 화면은 2026-52 / v7.2 실측 샘플입니다" in html
    assert "2026-52 / v7.2 실측 샘플 검증서" in html
    assert 'id="sample-report"' in html
    assert "주장 vs 실측 근거표" in html
    assert '<table class="data evidence-table claim-vs-table">' in html
    assert "YS-2026-12-20-services-home-electrical-hanra-electric" in html
    assert "조건부" in html
    assert "포항시 지역 53곳 중 1위" in html
    assert "18/24" in html
    assert "합의 6/6곳" in html
    # AI 6곳 합의 구조 요약(6개 점수 표면 이름 + 언급/측정)
    assert "AI 6곳 합의 구조" in html
    assert '<table class="data sample-surfaces">' in html
    for name in ["ChatGPT", "네이버 AI 브리핑", "네이버 AI탭", "Claude", "Gemini", "구글 AI 개요"]:
        assert name in html
    assert "점수 표면 6곳 중 합의 6/6곳 · 합계 18/24" in html
    # 예시 3건 클릭 버튼은 그대로
    for label in ["예시 1", "예시 2", "예시 3"]:
        assert label in html
    # 근거 5칸 각 행에 주장/실측/상태/원문 열이 모두 있다
    for header in ["<th>근거 칸</th>", "<th>주장</th>", "<th>실측 (GenRank.com 원값)</th>", "<th>상태</th>", "<th>원문</th>"]:
        assert header in html


def test_프리워밍을_켜지_않아도_첫_화면_샘플을_그_자리에서_계산한다():
    app = create_app(Settings(api_key=None, mode="fixture", prewarm=False), clock=lambda: NOW)
    web = TestClient(app)  # with 문 없이(lifespan 미실행) 요청
    html = web.get("/").text
    assert "2026-52 / v7.2 실측 샘플 검증서" in html
    assert "18/24" in html
    assert "YS-2026-12-20-services-home-electrical-hanra-electric" in html


def test_live_호출이_실패해도_첫_화면은_500을_내지_않는다():
    app = create_app(Settings(api_key="grk_test_v4_fatal_1234567890", mode="live"), client=FatalClient(), clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/")
    assert resp.status_code == 200
    assert "협력업체가 보낸" in resp.text
    assert "샘플을 지금 불러오지 못했습니다" in resp.text


def test_프리워밍된_예시_캐시로_첫_화면을_열면_추가_API_호출이_없다():
    class CountingFixtureClient(FixtureClient):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.calls = 0

        def _ok(self, data):
            self.calls += 1
            return super()._ok(data)

    client = CountingFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    with TestClient(app) as web:
        health = web.get("/api/health").json()
        assert health["prewarmedExamples"] == 3
        before = client.calls
        home = web.get("/")
        assert home.status_code == 200
        # 홈에서 대표 업종/질문 목록 조회(캐시 있음) 외에 샘플 재계산 호출이 늘지 않는다
        assert client.calls - before <= 2
        assert "2026-52 / v7.2 실측 샘플 검증서" in home.text


# --- 2. GenRank.com 직링크 ------------------------------------------------
def test_첫_화면에_genrank_com_직링크가_5개_이상이고_새_탭으로_연다(web):
    html = web.get("/").text
    assert html.count("https://www.genrank.com/") >= 5
    anchors = genrank_anchors(html)
    assert len(anchors) >= 5
    for anchor in anchors:
        assert 'target="_blank"' in anchor
        assert 'rel="noopener"' in anchor
    assert "https://www.genrank.com/ko-kr/e/hanra-electric" in html
    assert "https://www.genrank.com/ko-kr/c/services-home-electrical" in html
    assert "https://www.genrank.com/ko-kr/c/services-home-electrical/r/pohang" in html
    assert "https://www.genrank.com/ko-kr/q/services-home-electrical--pohang" in html


def test_검증서_근거표_각_행과_전_섹션에_genrank_직링크가_있다(web):
    html = web.get("/audit", params=EX1).text
    assert html.count("https://www.genrank.com/") >= 10
    anchors = genrank_anchors(html)
    assert len(anchors) >= 10
    assert all('target="_blank"' in a and 'rel="noopener"' in a for a in anchors)
    assert "https://www.genrank.com/ko-kr/e/hanra-electric" in html
    assert "https://www.genrank.com/ko-kr/c/services-home-electrical" in html
    assert "https://www.genrank.com/ko-kr/c/services-home-electrical/r/pohang" in html
    # 근거 5칸 표의 원문 열 각 행에 직링크
    evidence_part = html.split('<table class="data evidence-table">', 1)[1].split("</table>", 1)[0]
    assert evidence_part.count("https://www.genrank.com/") >= 5
    # AI 서비스 표·근거 출처 표의 원문 열
    assert html.count('<th>원문</th>') >= 3

    html2 = web.get("/audit", params=EX2_NEED).text
    assert html2.count("https://www.genrank.com/") >= 10
    assert "https://www.genrank.com/ko-kr/e/wool-enc" in html2
    assert "https://www.genrank.com/ko-kr/q/home-electrical-best-commercial-electrical-2" in html2


def test_브랜드_페이지와_업종_질문_페이지에도_genrank_직링크가_5개_이상이다(web):
    brand = web.get("/b/services-home-electrical/한라전기").text
    assert brand.count("https://www.genrank.com/") >= 5
    anchors = genrank_anchors(brand)
    assert all('target="_blank"' in a and 'rel="noopener"' in a for a in anchors)

    cat = web.get("/c/services-home-electrical").text
    assert cat.count("https://www.genrank.com/") >= 5
    q = web.get("/q/home-electrical-best-commercial-electrical-2").text
    assert "https://www.genrank.com/ko-kr/q/home-electrical-best-commercial-electrical-2" in q


# --- 3. 첫 화면 압축·above the fold --------------------------------------
def test_첫_화면은_히어로가_짧고_폼과_샘플이_최상단_2단에_있다(web):
    html = web.get("/").text
    assert 'class="card hero hero-compact"' in html
    assert '<div class="top-grid">' in html
    # 히어로 → (폼+샘플 2단) → 접이식 차별점 순서
    hero_pos = html.index('class="card hero hero-compact"')
    grid_pos = html.index('<div class="top-grid">')
    diff_pos = html.index('<details class="card diff-card">')
    assert hero_pos < grid_pos < diff_pos
    grid_block = html[grid_pos:diff_pos]
    assert '<form class="card intake"' in grid_block
    assert 'id="sample-report"' in grid_block
    # 히어로 안에는 1~2줄 설명만 있고 차별점 4줄 목록은 접이식으로 이동
    hero_block = html[hero_pos:grid_pos]
    assert "결정적 규칙 기반 판정서" not in hero_block
    assert "이미 많이 나온" not in hero_block
    assert "결정적 규칙 기반 판정서" in html[diff_pos:]
    # 독창성 문구 자체는 접이식 안에 그대로 유지
    for phrase in ("결정적 규칙 기반 판정서", "빈칸 근거", "업체 확인 체크리스트", "발급번호", "이미 많이 나온"):
        assert phrase in html


# --- 4. 후속 행동 블록 ----------------------------------------------------
def test_검증서_하단에_후속_조치_블록이_있다(web):
    html = web.get("/audit", params=EX1).text
    assert 'class="followup"' in html
    assert "후속 조치" in html
    assert "증빙 인쇄 / 캡처 저장" in html
    assert "window.print()" in html
    assert "주장 수정 문구 복사" in html
    assert "data-copy-text=" in html
    # 판정에 맞는 실제 대체 문구
    assert "포항시 지역 1위/53곳(점수 62.8999)입니다" in html
    assert "전국 기준 1위는 아닙니다" in html
    # 다음 에디션 재확인 체크리스트
    assert "다음 에디션 2026-53 재확인 체크리스트" in html
    assert "2026-12-27 00:30 KST" in html
    assert html.count('data-recheck-item') == 5
    assert 'type="checkbox"' in html
    # 버튼 옆 복사 결과 안내 영역
    assert 'class="copy-status small" hidden aria-live="polite"' in html


def test_뒷받침되지_않는_주장과_확인_불가_주장에도_맞는_수정_문구가_나온다(web):
    html2 = web.get("/audit", params=EX2_NEED).text
    assert "전국 3위/188곳(점수 68.6598)입니다. 전국 1위는 아닙니다." in html2
    assert "조건 질문 4주 셀 합계는 7/24·합의 4/6곳입니다." in html2
    assert "다음 에디션 2026-53 재확인 체크리스트" in html2

    html3 = web.get("/audit", params=EX3).text
    assert "확인할 수 없습니다" in html3
    assert "2026-53" in html3
    assert html3.count('data-recheck-item') == 5


def test_첫_화면_샘플_카드에도_후속_조치_블록이_있다(web):
    html = web.get("/").text
    sample = html.split('id="sample-report"', 1)[1]
    assert "후속 조치" in sample
    assert "증빙 인쇄 / 캡처 저장" in sample
    assert "주장 수정 문구 복사" in sample
    assert "다음 에디션 2026-53 재확인 체크리스트" in sample
    assert "2026-12-27 00:30 KST" in sample
    assert sample.count('data-recheck-item') == 5


def test_app_js는_복사와_재확인_저장을_처리하고_외부_통신이_없다(web):
    js = web.get("/static/app.js").text
    assert "data-copy-text" in js
    assert "navigator.clipboard" in js
    assert "sixeyes.recheck.v1" in js
    assert "fetch(" not in js
    assert "genrank.com" not in js
    assert "grk_" not in js
    assert "Authorization" not in js


# --- 5. 모바일 CSS·스크린샷 ------------------------------------------------
def test_모바일_375_768_미디어쿼리와_표_스크롤래퍼_44px_터치영역(web):
    css = (PROJECT_ROOT / "sixeyes/web/static/style.css").read_text(encoding="utf-8")
    assert "375px" in css and "768px" in css
    assert "@media (min-width: 375px) and (max-width: 768px)" in css
    assert ".table-wrap" in css
    assert "overflow-x: auto" in css
    assert "min-height: 44px" in css
    assert "@media print" in css
    assert "max-width: 480px" in css
    assert ".followup-grid" in css

    home = web.get("/").text
    assert 'class="table-wrap"' in home
    audit = web.get("/audit", params=EX1).text
    assert audit.count('class="table-wrap"') >= 5


def test_375x812_모바일과_1280x800_데스크톱_스크린샷이_있고_문서에_안내된다():
    shots = PROJECT_ROOT / "docs/screenshots"
    mobile = shots / "home_375x812_mobile.png"
    desktop = shots / "home_1280x800_desktop.png"
    assert mobile.exists() and mobile.stat().st_size > 10_000
    assert desktop.exists() and desktop.stat().st_size > 10_000
    assert mobile.read_bytes().startswith(b"\x89PNG")
    assert desktop.read_bytes().startswith(b"\x89PNG")

    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    verification = (PROJECT_ROOT / "docs/VERIFICATION.md").read_text(encoding="utf-8")
    for doc in (readme, verification):
        assert "docs/screenshots/" in doc
        assert "home_375x812_mobile.png" in doc
        assert "home_1280x800_desktop.png" in doc


# --- 6. README·문서 -------------------------------------------------------
def test_README가_v4_참가번호_0248_API_v2_경로표_스크린샷을_담는다():
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    for needle in [
        "v4",
        "0248",
        "37f5824",
        "/api/v2/",
        "GET /api/v2/runs",
        "GET /api/v2/categories/{key}/rankings",
        "GET /api/v2/questions/{slug}/results",
        "GET /api/v2/entities/{id}/overview",
        "docs/screenshots/home_375x812_mobile.png",
        "docs/screenshots/home_1280x800_desktop.png",
        "2026-53",
        "주장 수정 문구",
        "window.print()",
        "375px",
        "768px",
        "https://genrank-sixtyes.onrender.com",
        "https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes",
    ]:
        assert needle in readme, needle


def test_VERIFICATION문서에_v4_검증결과가_있다():
    doc = (PROJECT_ROOT / "docs/VERIFICATION.md").read_text(encoding="utf-8")
    for needle in ["v4", "375×812", "1280×800", "docs/screenshots/", "2026-53", "pytest"]:
        assert needle in doc, needle


# --- 7. v3.1 한글 slug 핫픽스 보존 --------------------------------------
def test_v3_1_한글_엔티티_토큰과_퍼센트_인코딩이_보존된다():
    assert endpoints.validate_entity_token("한라전기-pohang") == "한라전기-pohang"
    assert endpoints.validate_entity_token("우일이엔씨-주식회사") == "우일이엔씨-주식회사"
    assert endpoints.validate_entity_token("hanra-electric") == "hanra-electric"
    for bad in ["한라/전기", "한라 전기", "한라?전기", "한라%2F전기", "../한라", "", "-한라", "한라\n전기"]:
        with pytest.raises(ValueError):
            endpoints.validate_entity_token(bad)
    path, params = endpoints.entity_overview("한라전기-pohang")
    assert path == "/entities/" + quote("한라전기-pohang", safe="") + "/overview"
    assert params["language"] == "ko"
    assert endpoints.entity_overview("hanra-electric")[0] == "/entities/hanra-electric/overview"


def test_v3_1_looks_like_entity_token은_한글_slug만_토큰으로_본다():
    assert looks_like_entity_token("한라전기-pohang") is True
    assert looks_like_entity_token("우일이엔씨-주식회사") is True
    assert looks_like_entity_token("hanra-electric") is True
    assert looks_like_entity_token("한라전기") is False
    assert looks_like_entity_token("없는업체xyz") is False
    assert looks_like_entity_token("20261220") is False


class KoreanSlugFixtureClient(FixtureClient):
    SLUG_MAP = {"한라전기-pohang": "hanra-electric", "숨고": "soomgo"}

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


def test_v3_1_b_라우트는_한글_slug를_overview로_먼저_조회한다():
    client = KoreanSlugFixtureClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/b/services-home-electrical/" + quote("한라전기-pohang"))
    assert resp.status_code == 200
    assert "한라전기" in resp.text
    assert "한라전기-pohang" in client.overview_tokens
    assert "한라전기-pohang" not in client.search_queries


def test_v3_1_사운드_단일_후보는_다른_업체를_보여주지_않는다():
    class SoundOnlyClient(KoreanSlugFixtureClient):
        def entity_search(self, q, region_id=None, limit=10):
            if q == "한라전기":
                self.search_queries.append(q)
                return self._ok(
                    {
                        "meta": {"count": 1},
                        "entities": [
                            {
                                "id": "fx-ent-hanil",
                                "slug": "한일전기",
                                "name": "한일전기",
                                "type": "business",
                                "match": {"kind": "sound", "score": 0.4},
                            }
                        ],
                    }
                )
            return super().entity_search(q, region_id, limit)

    client = SoundOnlyClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=None, mode="fixture"), client=client, clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/b/services-home-electrical/" + quote("한라전기"))
    assert resp.status_code == 404
    assert "한일전기" not in resp.text
    assert 'content="noindex"' in resp.text


def test_env_분리_원칙_키_리터럴_0건과_환경변수_주입(web):
    config = (PROJECT_ROOT / "sixeyes/config.py").read_text(encoding="utf-8")
    assert 'os.environ.get("GENRANK_API_KEY"' in config
    env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"grk_[A-Za-z0-9_]{20,}", env_example) is None
    for page in (web.get("/").text, web.get("/audit", params=EX1).text):
        assert re.search(r"grk_[A-Za-z0-9_]{20,}", page) is None
        assert "api_key" not in page.lower()


def test_다음_에디션_상수는_2026_53이다():
    assert NEXT_EDITION == "2026-53"
