"""FastAPI 웹 앱 통합 테스트 — 화면 문구·상태·보안·health·정적 파일."""

from __future__ import annotations

import json
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import KST, Settings
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.quota import QuotaTracker
from sixeyes.web.app import create_app
from tests.conftest import POHANG_REGION_ID, kst

POHANG = POHANG_REGION_ID


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: kst(2026, 12, 21, 20, 53)))


class FatalClient:
    """모든 호출이 지정한 GenRankError를 내는 가짜 클라이언트(설정·한도 화면 시험용)."""

    source = "live"
    cache = None

    def __init__(self, code: str, status: int = 401):
        self.code = code
        self.status = status
        self.quota = QuotaTracker(clock=lambda: kst(2026, 12, 21, 20, 53))

    def _raise(self, *args, **kwargs):
        raise GenRankError(self.code, status=self.status)

    runs = entity_search = entity_overview = rankings = history = matrix = _raise
    questions = question_results = citations = regions = models = methodology = categories_search = _raise


def test_첫_화면에_핵심_문구와_예시_3개와_출처가_있다(web):
    resp = web.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert "AI가 당신 동네에서 빼먹은 숨은 강자를 지도에서 1초 만에 찾아라" in html
    assert "AI 블라인드 스팟 맵" in html
    assert "예시 1" in html and "예시 2" in html and "예시 3" in html
    assert "출처: GenRank.com" in html
    assert "측정 주 2026-52" in html
    assert "로그인 없음" in html
    assert "예시 데이터 모드" in html
    assert "전국 1위라고 합니다" in html and "지역 1위라고 합니다" in html
    assert "AI가 추천한다고 합니다" in html and "상위 N위 안이라고 합니다" in html
    assert 'name="entity"' in html and 'name="category"' in html and 'name="region"' in html and 'name="need"' in html
    # v6 첫 화면 3대 요소(지도·배틀·실행)가 JS 없이 바로 있다
    assert 'class="chart korea-map"' in html and 'id="blind-battle"' in html and 'id="action-board"' in html


def test_첫_화면에_대표_업종_6개가_있고_신규_표시가_있다(web):
    html = web.get("/").text
    for key in [
        "services-home-electrical",
        "services-home-plumbing",
        "services-home-roofing",
        "services-home-hvac",
        "products-home-tools",
        "software-industry",
    ]:
        assert f'value="{key}"' in html
    assert "신규" in html


def test_접수_화면은_지역_leaves에_따라_data_leaves를_붙인다(web):
    html = web.get("/").text
    assert f'value="{POHANG}"' in html
    assert 'data-leaves="services-home-electrical"' in html


def test_예시1_한라전기_포항_지역1위_검증서(web):
    resp = web.get("/audit", params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"})
    assert resp.status_code == 200
    html = resp.text
    assert "블라인드 스팟 맵 · AI 추천 주장 검증서" in html
    assert "조건부" in html
    assert "포항시 지역 1위는 사실입니다" in html
    assert "전국 기준으로는 1위가 아닙니다" in html
    assert "YS-2026-12-20-services-home-electrical-hanra-electric" in html
    assert "측정 주 2026-52 (2026-12-20 에디션)" in html
    assert "방법론 v7.2" in html
    assert "출처: GenRank.com" in html
    assert "지역 결과는 전국 랭킹에 더하지 않습니다" in html
    assert "포항시" in html
    assert "62.8999" in html
    assert "53곳" in html
    assert "18/24" in html
    assert "합의 6/6곳" in html
    assert "20/26" in html
    assert "blog.naver.com" in html and "포털" in html and "블로그" in html
    assert "entity.site가 null" in html
    assert 'href="/static/style.css"' in html
    assert "인쇄 / PDF" in html
    assert "data-docket-save" in html
    assert "예시 데이터(fixture)" in html
    assert "AI 2곳 이상 합의 업체 8곳" in html


def test_예시2_우일이엔씨_전국1위_검증서(web):
    resp = web.get("/audit", params={"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 200
    html = resp.text
    assert "뒷받침되지 않음" in html
    assert "전국 3위/188곳" in html
    assert "1위가 아닙니다" in html
    assert "68.6598" in html
    assert "weight_scale" not in html  # 내부 필드명은 화면에 나오지 않는다
    assert "0~100 정수 스케일" in html
    assert "0~1 스케일" in html


def test_예시3_없는_업체는_확인_불가_검증서(web):
    resp = web.get("/audit", params={"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 200
    html = resp.text
    assert "확인 불가" in html
    assert "찾을 수 없었습니다" in html
    assert "ENTITY_NOT_FOUND" in html


def test_동명_후보가_있으면_선택_화면을_보여준다(web):
    resp = web.get("/audit", params={"entity": "한라", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 200
    html = resp.text
    assert "어느 업체인가요?" in html
    assert "한라전기공사" in html
    assert "이 업체로 대조하기" in html
    assert "claim=national_1st" in html


def test_조건질문을_선택하면_질문_원문과_순위가_보인다(web):
    html = web.get(
        "/audit",
        params={"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st", "need": "home-electrical-best-commercial-electrical-2"},
    ).text
    assert "공장이나 창고 전기 공사 잘하는 업체 추천해 줘" in html
    assert "home-electrical-best-commercial-electrical-2" in html
    assert "답변 내 언급 순서 2위" in html
    assert "우일이엔씨 (2위)" in html
    assert "응답한 AI 6곳" in html
    assert "7/24" in html
    assert "합의 4/6곳" in html
    assert "은퇴 표면 2곳(0/2)" in html
    assert "종합순위" in html
    assert "조건 질문 내 순위" not in html
    assert "questions_models" not in html


def test_조건질문에서_안_불리면_빈칸으로_보인다(web):
    html = web.get(
        "/audit",
        params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st", "need": "home-electrical-best-commercial-electrical-2"},
    ).text
    assert "조건 질문 답변에 없음" in html
    assert "답변에 없음" in html
    assert "은퇴 표면 2곳" in html


def test_지역_질문을_조건질문으로_고르면_가중치_차이를_보여준다(web):
    html = web.get(
        "/audit",
        params={"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st", "need": "services-home-electrical--pohang"},
    ).text
    assert "지역 질문의 표면 가중치가 전국 설정과 다릅니다" in html
    assert "naver_ai_briefing" not in html  # 내부 id 노출 대신 이름 표시
    assert "Naver AI Briefing 0.33" in html
    assert 'collection은 검색 표면도 "api"' in html
    assert "빈 응답 1곳" in html


def test_은퇴_질문은_후속_질문으로_안내한다(web):
    html = web.get(
        "/audit",
        params={"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st", "need": "old-factory-electrical"},
    ).text
    assert "은퇴한 질문(old-factory-electrical)을 후속 질문" in html
    assert "공장이나 창고 전기 공사 잘하는 업체 추천해 줘" in html


def test_산업별_전문_소프트웨어_이카운트_검증서(web):
    html = web.get(
        "/audit",
        params={"entity": "이카운트 ERP", "category": "software-industry", "claim": "top_n", "n": "10"},
    ).text
    assert "확인됨" in html
    assert "98.5691" in html
    assert "859곳" in html
    assert "이 업종 전체 질문 23개" in html
    assert "산업별 전문 소프트웨어" in html


def test_잘못된_업종은_404_안내다(web):
    resp = web.get("/audit", params={"category": "없는값"})
    assert resp.status_code == 404
    assert "업종을 찾을 수 없습니다" in resp.text
    assert "처음으로 돌아가기" in resp.text

    resp2 = web.get("/audit", params={"entity": "숨고", "category": "no-such-category"})
    assert resp2.status_code == 404


def test_입력_부족은_400_안내다(web):
    resp = web.get("/audit", params={"entity": "숨", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 400
    assert "2자 이상" in resp.text

    resp2 = web.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "regional_1st"})
    assert resp2.status_code == 400
    assert "지역을 골라야" in resp2.text

    resp3 = web.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "top_n"})
    assert resp3.status_code == 400
    assert "숫자로" in resp3.text

    resp4 = web.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "bogus"})
    assert resp4.status_code == 400


def test_사용자_입력은_HTML_이스케이프된다(web):
    payload = '<img src=x onerror=alert(1)>'
    resp = web.get(
        "/audit",
        params={
            "entity": "없는업체xyz",
            "category": "services-home-electrical",
            "claim": "national_1st",
            "note": payload,
        },
    )
    assert resp.status_code == 200
    html = resp.text
    assert payload not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html


def test_경로_주입_시도는_400이나_404로_막힌다(web):
    for params in [
        {"entity": "숨고", "category": "../etc/passwd", "claim": "national_1st"},
        {"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st", "week": "2026-99-99"},
        {"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st", "need": "../../etc"},
        {"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st", "region": "../x"},
    ]:
        resp = web.get("/audit", params=params)
        assert resp.status_code in {400, 404}
        assert "처음으로 돌아가기" in resp.text


def test_메모는_60자까지만_인용한다(web):
    long_note = "가" * 80
    html = web.get(
        "/audit",
        params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st", "note": long_note},
    ).text
    assert "가" * 60 in html
    assert "가" * 61 not in html


def test_health_JSON은_키없이도_fixture_모드로_뜬다(web):
    resp = web.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["configured"] is False
    assert data["mode"] == "fixture"
    assert data["fixtureMode"] is True
    assert data["week"] == "2026-12-20"
    assert data["edition"] == "2026-52"
    assert data["methodologyVersion"] == "7.2"
    assert data["nextMethodology"] == {"version": "7.3", "effectiveFrom": "2026-12-27"}
    assert data["devTrackUntil"] == "2027-01-19"
    assert data["contestDeadline"].startswith("2027-01-11T23:59")
    assert data["quota"]["limits"] == {"perMinute": 30, "perDay": 1000, "perMonth": 10000}
    assert data["sundayMode"] is False
    assert "cache" in data
    raw = resp.text
    assert "grk_" not in raw
    assert "api_key" not in raw.lower()


def test_일요일_health는_분10_일100_월10000을_보여준다():
    sunday = kst(2026, 12, 20, 10, 0)
    client = TestClient(create_app(Settings(api_key=None, mode="fixture"), clock=lambda: sunday))
    data = client.get("/api/health").json()
    assert data["sundayMode"] is True
    assert data["quota"]["limits"] == {"perMinute": 10, "perDay": 100, "perMonth": 10000}


def test_키_설정오류는_설정_안내_화면으로_보여주고_키를_노출하지_않는다():
    secret = "grk_test_secret_should_not_leak_9999"
    client = TestClient(create_app(Settings(api_key=secret, mode="live"), client=FatalClient("UNAUTHORIZED", 401), clock=lambda: kst(2026, 12, 21, 20, 53)))
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 503
    assert "GenRank 연결 설정을 확인해 주세요" in resp.text
    assert secret not in resp.text
    assert "grk_" not in resp.text


def test_한도초과는_429_안내_화면이다():
    client = TestClient(
        create_app(
            Settings(api_key="grk_test_live_1234567890", mode="live"),
            client=FatalClient("QUOTA_EXCEEDED", 429),
            clock=lambda: kst(2026, 12, 21, 20, 53),
        )
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 429
    assert "오늘 API 한도를 다 썼습니다" in resp.text


def test_대장_화면과_원칙_화면과_정적파일(web):
    docket = web.get("/docket")
    assert docket.status_code == 200
    assert "검증 대장" in docket.text
    assert 'data-current-week="2026-12-20"' in docket.text
    assert "/static/app.js" in docket.text

    about = web.get("/about")
    assert about.status_code == 200
    assert "원칙 · 용어" in about.text
    assert "지역 지수는 전국 지수와 별개" in about.text

    css = web.get("/static/style.css")
    assert css.status_code == 200
    assert "@media print" in css.text
    assert "max-width: 480px" in css.text
    assert "@page" in css.text

    js = web.get("/static/app.js")
    assert js.status_code == 200
    assert "sixeyes.docket.v1" in js.text
    assert "fetch(" not in js.text
    assert "genrank.com" not in js.text

    robots = web.get("/robots.txt")
    assert robots.status_code == 200
    assert "Disallow" not in robots.text
    assert "Allow: /" in robots.text
    assert "Sitemap:" in robots.text


def test_검색_노출용_메타와_업종_질문_주소가_있다(web):
    home = web.get("/").text
    assert '<meta name="description"' in home
    assert 'rel="canonical"' in home
    assert 'property="og:image"' in home and "og.png" in home
    assert "noindex" not in home.lower()

    cat = web.get("/c/services-home-electrical")
    assert cat.status_code == 200
    assert "전기 공사업체" in cat.text
    assert 'meta name="description"' in cat.text

    slug = "home-electrical-best-commercial-electrical-2"
    q = web.get(f"/q/{slug}")
    assert q.status_code == 200
    assert slug in q.text

    sm = web.get("/sitemap.xml")
    assert sm.status_code == 200
    assert f"/q/{slug}" in sm.text
    assert "/c/services-home-electrical" in sm.text

    b = web.get("/b/services-home-electrical/한라전기", follow_redirects=False)
    assert b.status_code == 200
    assert "한라전기" in b.text
    assert 'rel="canonical"' in b.text


def test_검증서의_공유파라미터가_같은_결과를_재현한다(web):
    params = {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st", "week": "2026-12-20"}
    first = web.get("/audit", params=params)
    second = web.get("/audit", params=params)
    assert first.status_code == 200
    assert "YS-2026-12-20-services-home-electrical-hanra-electric" in first.text
    # 발급번호·판정 핵심 문구는 같다(조회 시각만 다를 수 있음)
    assert "포항시 지역 1위는 사실입니다" in second.text
    assert "조건부" in second.text
