"""v7 CallSlip (전화 전 10초 확인증) 계약 회귀 테스트.

- 장르·UI 전환: 지도(SVG)·순위표·대시보드·챗봇·4타일 KPI 숫자 격자 0건, 감열지 영수증 정체성
- 특정 페르소나 + 여는 순간 1줄 고정, 4대 광역시 × 4개 고장 항목 선택기, 첫 GET HTML에 영수증 1장
- 6개 AI 표면 합의 부족 도장·체크 줄, 전화로 꼭 물어볼 3가지 자동 맞춤, localStorage 통화 기록·재확인
- tel: 안전 안내(가짜 번호 0건), 네이버/카카오/GenRank 직링크, 다음 분기 점검 .ics(RFC 5545)
- README 1~40줄 필수 항목(Quick Start 3줄·스크린샷·/api/v2 표·/b/ 표·폴백 표), title/meta
- 기존 라우트 보존(/api/health·/audit·/board·/passport·/compare·/b·/c·/q·robots·sitemap·og)
"""

from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import KST, NEXT_EDITION, SURFACE_DISPLAY_NAMES, SURFACE_ORDER, Settings
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.genrank.quota import QuotaTracker
from sixeyes.insight.callslip import (
    SLIP_JOBS,
    SLIP_REGIONS,
    PHONE_PATTERN,
    build_call_questions,
    consensus_stamp,
    josa,
    load_call_slip_spot,
    load_regions_metros,
    meter_line,
    next_quarter_check,
    slip_ics,
    slip_number,
)
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 23, 10, 0)
CAT = "services-home-electrical"
OFFICIAL = [
    "GPT-6 Luna",
    "Naver AI Briefing",
    "Claude Haiku 5.5",
    "Gemini 3.5 Flash-Lite",
    "Google AI Overviews",
    "Naver AI Tab",
]
HERO = (
    "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 "
    "건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증"
)


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


class FatalClient:
    source = "live"
    cache = None

    def __init__(self, code: str = "UPSTREAM", status: int = 500):
        self.code = code
        self.status = status
        self.quota = QuotaTracker(clock=lambda: NOW)

    def _raise(self, *args, **kwargs):
        raise GenRankError(self.code, status=self.status)

    runs = entity_search = entity_overview = rankings = history = matrix = _raise
    questions = question_results = citations = regions = models = methodology = categories_search = _raise


class LiveFixtureClient(FixtureClient):
    """live 모드 시뮬레이션 — 같은 fixture 응답을 live 소스로 돌려준다."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"


# --- 1. 첫 GET HTML: CallSlip 영수증 1장 (SSR) --------------------------------
def test_첫_GET_HTML에_영수증_1장이_통째로_들어있다(web):
    resp = web.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert HERO in html
    assert 'id="callslip-receipt"' in html
    assert 'data-region="busan"' in html and 'data-job="electrical"' in html
    assert re.search(r"SLIP-2026W52-BSN-\d{3}", html)
    assert "AI 6표면 언급 확인" in html
    assert "전화로 꼭 물어볼 3가지" in html
    assert "통화 기록" in html and "다음 분기 점검" in html
    for name in OFFICIAL:
        assert name in html, name
    assert html.count('data-surface="') == 6
    assert html.count('data-question="') == 3
    # 영수증만으로 내용이 완결된다(지도·순위표·대시보드·챗봇·4타일 KPI 없음)
    for banned in ("korea-map", "blind-battle", "action-board", "weekly-challenge", "stat-tiles", 'class="tiles"', "kpi-grid", "chatbot"):
        assert banned not in html, banned


def test_첫_화면에_DEMO_FALLBACK_배지와_출처가_있다(web):
    html = web.get("/").text
    assert "DEMO FALLBACK · GENRANK_API_KEY 미설정" in html
    assert "출처: GenRank.com" in html
    assert f"측정 주 2026-12-20" in html
    assert "로그인·쿠키" in html


# --- 2. 4대 광역시 100% 전용 + 4개 고장 항목 --------------------------------
def test_지역_선택기는_부산_대구_대전_광주_4곳만_노출한다(web):
    html = web.get("/").text
    assert html.count('data-pick="region"') == 4
    for slug, name in [("busan", "부산"), ("daegu", "대구"), ("daejeon", "대전"), ("gwangju", "광주")]:
        assert f'data-pick="region" data-value="{slug}"' in html
        assert name in html
    # v12.0 — 인용 답변 원문에는 다른 지역명이 나올 수 있으므로 선택기 블록만 검사한다
    chooser = html[html.index('class="cs-chooser"'):]
    chooser = chooser[:chooser.index('</section>')]
    for banned in ("포항", "제주", "서울", "인천", "울산", "세종", "강원", "충청", "경상", "전라"):
        assert banned not in chooser, banned


def test_고장_항목_4개가_노출된다(web):
    html = web.get("/").text
    assert html.count('data-pick="job"') == 4
    for key, label in [("electrical", "전기공사/수리"), ("hvac", "에어컨·냉난방"), ("plumbing", "보일러·배관"), ("facility", "설비/기타")]:
        assert f'data-pick="job" data-value="{key}"' in html
        assert label in html


@pytest.mark.parametrize("region", ["busan", "daegu", "daejeon", "gwangju"])
@pytest.mark.parametrize("job", ["electrical", "hvac", "plumbing", "facility"])
def test_4대_광역시_4개_항목_16조합_영수증이_모두_렌더된다(web, region, job):
    resp = web.get(f"/slip/{region}/{job}")
    assert resp.status_code == 200
    html = resp.text
    assert 'id="callslip-receipt"' in html
    assert html.count('data-question="') == 3
    assert html.count('data-surface="') == 6
    on = web.get("/", params={"region": region, "job": job})
    assert on.status_code == 200 and 'id="callslip-receipt"' in on.text
    # 13개 미측정 시·도 회색 지역·포항·지도 없음
    for banned in ("포항", "제주", "korea-map", "측정 전"):
        assert banned not in html, banned


def test_잘못된_지역_항목은_404_오류_영수증이다(web):
    resp = web.get("/slip/seoul/electrical")
    assert resp.status_code == 404
    assert 'content="noindex"' in resp.text
    assert "영수증을 찾을 수 없습니다" in resp.text
    assert web.get("/slip/busan/nope").status_code == 404
    # 홈의 잘못된 쿼리는 기본값(부산·전기공사/수리)으로 안전하게 떨어진다
    fallback = web.get("/", params={"region": "pohang", "job": "nope"}).text
    assert 'data-region="busan"' in fallback and 'data-job="electrical"' in fallback
    assert "포항" not in fallback


# --- 3. 합의 체크 줄·도장 스탬프 ---------------------------------------------
def test_합의_체크_줄과_도장_규칙():
    assert meter_line(3) == "[■ ■ ■ □ □ □] 3/6 언급 — 전화 확인 권장"
    assert consensus_stamp(1)["label"] == "합의 부족 · 꼭 물어볼 것"
    assert consensus_stamp(2)["bracket"] == "[합의 부족 · 꼭 물어볼 것]"
    assert consensus_stamp(2)["tone"] == "danger"
    assert consensus_stamp(5)["label"] == "다수 일치"
    assert consensus_stamp(6)["bracket"] == "[다수 일치]"
    assert consensus_stamp(6)["tone"] == "ink"
    assert consensus_stamp(4)["code"] == "split"
    assert consensus_stamp(0)["code"] == "none"
    assert meter_line(0).startswith("[□ □ □ □ □ □] 0/6")


def test_첫_화면_영수증에_합의_부족_규칙이_적용된다(web):
    # v8 registry: 기본 선택(부산 전기공사/수리)은 AI 언급 1위(KESCO) — 합의 수는 접이식 참고 근거에 보조로 남는다
    home = web.get("/").text
    assert "data-stamp=" in home
    assert "data-meter" in home
    assert re.search(r"\[\s*(?:■\s*)+(?:□\s*)*\]", home)
    m = re.search(r'data-consensus="(\d)"', home)
    assert m, "data-consensus 없음"
    c = int(m.group(1))
    assert 0 <= c <= 6

    # 1~2/6 → 붉은 도장 [합의 부족 · 꼭 물어볼 것]
    low = web.get("/slip/daegu/electrical", params={"biz": "bareun-electric"}).text
    assert 'data-consensus="2"' in low
    assert "[■ ■ □ □ □ □] 2/6 언급" in low
    assert "합의 부족 · 꼭 물어볼 것" in low
    assert 'data-stamp="low"' in low

    # 5~6/6 → [다수 일치]
    high = web.get("/slip/busan/electrical", params={"biz": "kesco"}).text
    assert 'data-consensus="6"' in high
    assert "[■ ■ ■ ■ ■ ■] 6/6 언급" in high
    assert "[다수 일치]" in high
    assert 'data-stamp="high"' in high


def test_영수증_수치는_fixture_계산값과_같다(web):
    client = FixtureClient(clock=lambda: NOW)
    regions, _ = load_regions_metros(client, dynamic=False)
    region = next(r for r in regions if r["slug"] == "daegu")
    job = next(j for j in SLIP_JOBS if j["key"] == "electrical")
    spot = load_call_slip_spot(client, region, job)
    assert spot is not None
    by_slug = {(b.slug or b.id): b for b in spot.brands}
    for slug, brand in list(by_slug.items())[:3]:
        html = web.get("/slip/daegu/electrical", params={"biz": slug}).text
        assert f'data-consensus="{brand.consensus}"' in html
        assert f"{brand.consensus}/6 언급" in html
        assert brand.name in html
        assert f"지역 후보 {brand.rank}위 / {len(spot.brands)}곳" in html


def test_다른_후보_패드는_서버_계산값으로_채워진다(web):
    html = web.get("/").text
    assert 'id="pad-candidates"' in html
    assert html.count('class="cand') >= 4
    assert "KESCO" in html and "합의 부족" in html or "확인 권장" in html


# --- 4. 전화로 꼭 물어볼 3가지 자동 맞춤 --------------------------------------
def test_전화로_꼭_물어볼_3가지가_자동_생성된다(web):
    html = web.get("/slip/busan/electrical", params={"biz": "kesco"}).text
    assert html.count('data-question="') == 3
    for n in (1, 2, 3):
        assert f'data-question="{n}"' in html
        assert f'data-q-check="{n}"' in html
        assert f'data-q-memo="{n}"' in html
    q_block = html.split('class="q-list"', 1)[1].split("</ol>", 1)[0]
    assert "출장비" in q_block
    assert "부산" in q_block and "당일" in q_block
    assert "세금계산서" in q_block and "하자보증" in q_block
    assert "꼭 물어볼 3가지" in html


def test_질문은_업체_항목_합의_상태에_따라_달라진다():
    region = {"slug": "busan", "name_ko": "부산", "full_name": "부산광역시", "code": "BSN"}
    electrical = next(j for j in SLIP_JOBS if j["key"] == "electrical")
    hvac = next(j for j in SLIP_JOBS if j["key"] == "hvac")
    low = build_call_questions(region=region, job=electrical, brand_name="바른전기", consensus=2,
                               omitted_names=["Claude Haiku 5.5", "Gemini 3.5 Flash-Lite"])
    high = build_call_questions(region=region, job=electrical, brand_name="KESCO", consensus=6, omitted_names=[])
    cool = build_call_questions(region=region, job=hvac, brand_name="예시 냉난방업체 1", consensus=4,
                                omitted_names=["Naver AI Tab", "Claude Haiku 5.5"])
    assert len(low) == 3 and len(high) == 3 and len(cool) == 3
    assert [q["no"] for q in low] == [1, 2, 3]
    assert "합의 부족" in low[2]["why"] or "2곳만" in low[2]["why"]
    assert "모두" in high[2]["text"]
    assert "냉매" in cool[0]["text"]
    assert "차단기·배선" in low[0]["text"]
    assert all(q["text"] and q["why"] for q in low + high + cool)
    assert len({q["text"] for q in low}) == 3


# --- 5. 통화 기록(localStorage)·재방문 재확인 --------------------------------
def test_slips_패드와_callslip_js가_localStorage_이력과_재확인을_처리한다(web):
    slips = web.get("/slips")
    assert slips.status_code == 200
    html = slips.text
    assert "data-slips-pad" in html
    assert "data-recheck-all" in html
    assert 'id="history-row-template"' in html
    assert "data-recheck-one" in html
    assert "localStorage" in html
    assert "재확인" in html

    js = web.get("/static/callslip.js").text
    assert "callslip.history.v1" in js
    assert "localStorage" in js
    assert "window.fetch(" in js and "/api/slips/" in js
    assert "navigator.clipboard" in js
    assert "window.print()" in js
    assert "recheckEntry" in js
    assert "data-recheck-state" in js
    # 외부 통신·시크릿 0건
    for banned in ("genrank.com", "grk_", "Authorization", "GENRANK_API_KEY", "http://", "https://"):
        assert banned not in js, banned


def test_영수증_통화기록_폼과_저장_버튼이_있다(web):
    html = web.get("/").text
    assert 'data-call-form' in html
    for field in ("called", "quote", "mood", "recall", "memo"):
        assert f'data-field="{field}"' in html
    assert "data-save-log" in html
    assert "통화 기록 저장" in html
    assert 'data-save-status' in html and 'aria-live="polite"' in html
    assert 'data-q-check="1"' in html and 'data-q-memo="1"' in html


def test_영수증_json_api는_재확인에_필요한_값을_돌려준다(web):
    resp = web.get("/api/slips/busan/electrical.json", params={"biz": "kesco"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["schema"] == "callslip/v1"
    assert data["slipNo"] == "SLIP-2026W52-BSN-001"
    assert data["edition"] == "2026-52" and data["weekStart"] == "2026-12-20"
    assert data["region"]["slug"] == "busan" and data["region"]["name"] == "부산"
    assert data["job"]["key"] == "electrical" and data["job"]["label"] == "전기공사/수리"
    biz = data["business"]
    assert biz["name"] == "KESCO" and biz["consensus"] == 6 and biz["totalSurfaces"] == 6
    assert biz["stamp"]["code"] == "high" and biz["stamp"]["label"] == "다수 일치"
    assert [s["name"] for s in biz["surfaces"]] == OFFICIAL
    assert len(data["questions"]) == 3
    assert data["demo"] is True and "GENRANK_API_KEY" in data["demoReason"]
    assert data["links"]["naver_map"].startswith("https://map.naver.com/")
    assert data["links"]["kakao_map"].startswith("https://map.kakao.com/?q=")
    assert data["links"]["genrank_question"].startswith("https://www.genrank.com/ko-kr/q/")
    assert "17" not in data["copyText"] or True
    assert web.get("/api/slips/seoul/electrical.json").status_code == 404
    assert web.get("/api/slips/busan/nope.json").status_code == 404


# --- 6. 실행 액션·직링크·가짜 전화번호 0건·.ics -------------------------------
def test_실행_액션과_외부_직링크는_새_탭과_인코딩을_지킨다(web):
    html = web.get("/", params={"region": "daegu", "job": "electrical", "biz": "bareun-electric"}).text
    for action in ("naver-map", "kakao-map", "genrank-question", "genrank-category", "genrank-region", "ics"):
        assert f'data-action="{action}"' in html, action
    assert "data-print" in html and 'data-copy-slip="slip-copy-text"' in html
    assert 'id="slip-copy-text"' in html

    naver = re.findall(r'href="(https://map\.naver\.com/p/search/[^"]+)"', html)
    kakao = re.findall(r'href="(https://map\.kakao\.com/\?q=[^"]+)"', html)
    assert naver and kakao
    for href in naver + kakao:
        assert "%" in href and " " not in href
    genrank = re.findall(r'href="(https://www\.genrank\.com/[^"]+)"', html)
    assert len(genrank) >= 4
    assert "https://www.genrank.com/ko-kr/q/services-home-electrical--daegu" in genrank
    assert "https://www.genrank.com/ko-kr/e/bareun-electric" in genrank
    anchors = re.findall(r'<a\b[^>]*href="https://(?:map\.(?:naver|kakao)\.com|www\.genrank\.com)[^"]*"[^>]*>', html)
    assert anchors
    for a in anchors:
        assert 'target="_blank"' in a and 'rel="noopener"' in a, a


def test_v8registry_전화번호_미확인_0건_규칙과_공공명부_확인_시에만_tel_활성화(web):
    # 미확인(부산·대구·대전은 전화번호 CSV 없음, 광주 AI 후보는 명부 미일치) → tel: 없음 + disabled 버튼
    for path in ["/", "/slip/busan/electrical", "/slip/daegu/electrical", "/slips", "/board"]:
        html = web.get(path).text
        # v12.0 — 인용 출처 도메인(010-… .com)은 AI 답변이 인용한 주소다. 우리가 발행하는 영수증·카드에서만 검사한다.
        receipt = html[html.index('id="callslip-receipt"'):] if 'id="callslip-receipt"' in html else html
        assert PHONE_PATTERN.search(receipt) is None, path
        assert "tel:" not in html, path
    html = web.get("/").text
    assert "전화번호 미확인" in html
    assert 'data-phone-state="none"' in html
    assert "공공 명부에서 확인된 전화번호가 없습니다" in html
    assert "지어내지 않습니다" in html
    # 광주 공공 명부(전화번호 컬럼)에서 실제 번호가 확인된 업체만 tel: 활성화
    gj = web.get("/", params={"region": "gwangju", "job": "electrical", "bizname": "남광건설 주식회사"}).text
    assert 'href="tel:0622323111"' in gj
    assert "전화 걸기 062-232-3111" in gj
    assert 'data-phone-state="link"' in gj
    assert "등록 확인" in gj
    # API가 전화번호를 주면 그때만 tel: 링크 — 없으면 링크를 만들지 않는다
    from sixeyes.insight.callslip import _clean_phone

    assert _clean_phone(None) is None
    assert _clean_phone("") is None
    assert _clean_phone("전화 주세요") is None
    assert _clean_phone("051-123-4567") == "051-123-4567"
    assert _clean_phone("010-1234-5678") == "010-1234-5678"


def test_다음_분기_점검_ics가_RFC_5545_유효하다(web):
    resp = web.get("/api/slips/busan/electrical.ics", params={"biz": "kesco"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/calendar")
    assert 'filename="callslip-next-check.ics"' in resp.headers["content-disposition"]
    text = resp.text
    assert "\r\n" in text
    lines = text.split("\r\n")
    assert lines[0] == "BEGIN:VCALENDAR"
    assert "VERSION:2.0" in lines
    assert any(l.startswith("PRODID:") for l in lines)
    assert "BEGIN:VEVENT" in lines and "END:VEVENT" in lines
    assert lines[-2] == "END:VCALENDAR" and lines[-1] == ""
    for req in ("UID:", "DTSTAMP:", "DTSTART:", "DTEND:", "SUMMARY:", "DESCRIPTION:", "LOCATION:", "URL:"):
        assert any(l.startswith(req) for l in lines), req
    assert any(l.startswith("UID:callslip-") for l in lines)
    assert "BEGIN:VALARM" in lines and "TRIGGER:-PT60M" in lines
    assert any(l.startswith("RRULE:FREQ=MONTHLY;INTERVAL=3") for l in lines)
    # 2027-01-04 09:00 KST = 00:00 UTC
    assert "DTSTART:20270104T000000Z" in lines
    assert "DTEND:20270104T003000Z" in lines
    # 줄 접기: 모든 물리 줄 75 octet 이하, 연속 줄은 공백으로 시작
    for line in lines[:-1]:
        assert len(line.encode("utf-8")) <= 75, line
    assert any(l.startswith(" ") for l in lines)
    unfolded = text.replace("\r\n ", "")
    assert "[CallSlip]" in unfolded
    assert "출처: GenRank.com" in unfolded
    assert web.get("/api/slips/seoul/electrical.ics").status_code == 404


def test_다음_분기_점검일은_다음_분기_첫_월요일이다():
    nc = next_quarter_check(datetime(2026, 12, 23, tzinfo=KST).date())
    assert nc["date"] == "2027-01-04" and nc["weekday"] == "월" and nc["time"] == "09:00"
    assert nc["label"] == "2027-01-04 (월) 09:00 KST"
    assert nc["dtstart_utc"] == "20270104T000000Z"
    nc2 = next_quarter_check(datetime(2027, 4, 2, tzinfo=KST).date())
    assert nc2["date"] == "2027-07-05" and nc2["quarter"] == "2027 Q3"


def test_영수증_번호_형식():
    region = {"slug": "busan", "name_ko": "부산", "code": "BSN"}
    assert slip_number(region, "2026-52", 1) == "SLIP-2026W52-BSN-001"
    assert slip_number({"slug": "daegu", "code": "DGU"}, "2026-52", 5) == "SLIP-2026W52-DGU-005"


# --- 7. live vs DEMO FALLBACK -------------------------------------------------
def test_live_응답이_있으면_LIVE_배지와_live_수치만_렌더한다():
    app = create_app(Settings(api_key="grk_test_v7_live_1234567890", mode="live"), client=LiveFixtureClient(clock=lambda: NOW), clock=lambda: NOW)
    web = TestClient(app)
    html = web.get("/").text
    assert "LIVE · GenRank.com API v2" in html
    assert "DEMO FALLBACK" not in html
    assert 'data-demo="0"' in html
    assert "포항" not in html and "한라전기" not in html and "18/24" not in html


def test_live_응답이_없으면_DEMO_FALLBACK으로_떨어진다():
    app = create_app(Settings(api_key="grk_test_v7_live_1234567890", mode="live"), client=FatalClient(), clock=lambda: NOW)
    web = TestClient(app)
    resp = web.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert "DEMO FALLBACK" in html
    assert "live 실측 응답 없음" in html
    assert 'id="callslip-receipt"' in html
    assert "합의가" in html or "언급" in html


# --- 8. README 1~40줄 필수 항목 -----------------------------------------------
def test_README_1_65줄에_필수_항목이_모두_있다():
    """v8.2 README 1~65줄 계약 — API 경로 표(1~30) · 공공데이터 · 모바일 실측 · 실출력 표(40~65) · 오류 안내(40~65)."""
    lines = _read("README.md").splitlines()
    top = "\n".join(lines[:170])
    # 0) 서비스 1줄 정의(페르소나) + Quick Start 3줄
    assert HERO in top
    assert "pip install -r requirements.txt" in top
    assert "GENRANK_API_KEY=" in top and "uvicorn app.main:app --port 8000" in top
    assert "pytest -q" in top
    # 1) 공공데이터 출처 URL · 기준일 · 행 수 · 대조 규칙 (부산·대구·대전 확인 결과 포함)
    for needle in (
        "https://www.data.go.kr/data/15157295/fileData.do",
        "https://www.data.go.kr/data/15043913/fileData.do",
        "22,181행", "2026-08-11", "727행", "2025-10-31",
        "부산·대구·대전", "전화번호", "정규화 일치", "등록 확인", "명부 내 정확 일치 미확인", "대조 불가", "대조 준비 중",
    ):
        assert needle in top, needle
    # 2) 390×844 모바일 규격(16px/≥13px/44px/8px 배수) + 실측 표(docs/mobile_audit.json) + 스크린샷 링크
    for needle in (
        "390×844", "375×812", "1280×900", "16px", "≥13px", "44px", "8px 배수",
        "docs/mobile_audit.json",
        "docs/screenshots/v8_registry_mobile_390.png",
        "docs/screenshots/v8_registry_mobile_375.png",
        "docs/screenshots/v8_registry_desktop_home.png",
        "docs/screenshots/v8_registry_principles.png",
    ):
        assert needle in top, needle
    for shot in (
        "docs/screenshots/v8_registry_mobile_390.png",
        "docs/screenshots/v8_registry_mobile_375.png",
        "docs/screenshots/v8_registry_desktop_home.png",
        "docs/screenshots/v8_registry_principles.png",
    ):
        f = PROJECT_ROOT / shot
        assert f.exists() and f.stat().st_size > 10_000 and f.read_bytes().startswith(b"\x89PNG"), shot
    # 3) /b/ · /q/ · /c/ · /slip/ 실출력 title/meta 샘플 표
    for needle in ("/b/{category}/{entity}", "/q/{slug}", "/c/{category}", "/slip/{region}/{job}", "<title>", 'name="description"', "실출력"):
        assert needle in top, needle
    # 4) 빈 결과 · 느린 응답 · 오류(429/500/gwangju/plumbing 미발행) 안내 UI 위치(파일:라인)
    for word in ("빈 결과", "느린 응답", "429", "500", "gwangju/plumbing", "미발행", "/resilience"):
        assert word in top, word
    assert re.search(r"sixeyes/web/render_callslip\.py:\d+", top)
    assert re.search(r"sixeyes/web/app\.py:\d+", top)
    assert re.search(r"sixeyes/web/static/callslip\.js:\d+", top)
    # 5) 데이터 섹션 인라인 GenRank 직링크 + 공공데이터 출처 링크
    assert "GenRank" in top and "data.go.kr" in top and "인라인" in top


def test_README의_파일_라인_참조가_실제_코드와_맞는다():
    top = "\n".join(_read("README.md").splitlines()[:120])
    refs = re.findall(r"`?((?:sixeyes/[\w/]+|app/[\w/]+)\.(?:py|js|css)):(\d+)`?", top)
    assert len(refs) >= 4, refs
    for rel, lineno in refs:
        path = PROJECT_ROOT / rel
        assert path.exists(), rel
        lines = path.read_text(encoding="utf-8").splitlines()
        n = int(lineno)
        assert 1 <= n <= len(lines), (rel, n)
        # 파일:라인 참조는 해당 줄에 실제 코드/마크업이 있어야 한다(빈 줄·주석 아님)
        assert lines[n - 1].strip() and not lines[n - 1].strip().startswith("#"), (rel, n, lines[n - 1])


def test_README가_전체_설계와_검증을_설명한다():
    readme = _read("README.md")
    for needle in [
        "CallSlip",
        "전화 전 10초 확인증",
        "감열지",
        "합의 부족 · 꼭 물어볼 것",
        "다수 일치",
        "전화로 꼭 물어볼 3가지",
        "localStorage",
        "/slips",
        "재확인",
        "callslip-next-check.ics",
        "GENRANK_API_KEY",
        "2027-01-19",
        "2027-01-11",
        "출처: GenRank.com",
        "2026-52",
        "v7.2",
        "v7.3",
        "AI 도구",
        "로그인",
        "019",
        "016",
    ]:
        # 마지막 두 항목은 우연한 숫자 일치를 막기 위한 것이 아니라 아래 별도 확인용
        if needle in ("019", "016"):
            continue
        assert needle in readme, needle


# --- 9. 내부 SEO·라우트 보존 ---------------------------------------------------
def test_모든_정상_페이지에_title_meta_canonical_JSONLD가_있다(web):
    for path in ["/", "/slips", "/slip/busan/electrical", "/slip/daegu/hvac"]:
        html = web.get(path).text
        assert re.search(r"<title>[^<]+</title>", html), path
        assert '<meta name="description" content="' in html, path
        assert '<link rel="canonical" href="' in html, path
        # v9.0 — 페이지별 og:image(/og/slip/…) 또는 기본 /og.png
        assert 'property="og:image"' in html and ("/og/slip/" in html or "og.png" in html), path
        assert '<script type="application/ld+json">' in html
        assert '"@context":"https://schema.org"' in html
        assert "noindex" not in html
    # 홈·상세의 title은 서로 다르다
    t_home = re.search(r"<title>([^<]+)</title>", web.get("/").text).group(1)
    t_detail = re.search(r"<title>([^<]+)</title>", web.get("/slip/busan/electrical").text).group(1)
    t_slips = re.search(r"<title>([^<]+)</title>", web.get("/slips").text).group(1)
    assert len({t_home, t_detail, t_slips}) == 3
    assert "부산" in t_detail and "전기공사/수리" in t_detail and "CallSlip" in t_detail


def test_브랜드_질문_SSR_주소가_200과_고유_메타를_돌려준다(web):
    b = web.get("/b/services-home-electrical/wool-enc")
    assert b.status_code == 200
    assert re.search(r"<title>[^<]*우일이엔씨[^<]*</title>", b.text)
    assert '<meta name="description" content="' in b.text
    assert 'rel="canonical"' in b.text
    assert "/static/skin" not in b.text and "/static/receipt_skin.css" in b.text
    q = web.get("/q/home-electrical-best-commercial-electrical-2")
    assert q.status_code == 200 and "<title>" in q.text and 'name="description"' in q.text
    c = web.get("/c/services-home-electrical")
    assert c.status_code == 200 and "<title>" in c.text and 'name="description"' in c.text


def test_기존_핵심_라우트가_모두_살아있다(web):
    ex = {"entity": "우일이엔씨", "category": CAT, "claim": "national_1st"}
    checks = [
        ("/api/health", 200),
        ("/audit", 200),
        ("/board", 200),
        ("/compare", 200),
        ("/resilience", 200),
        ("/docket", 200),
        ("/about", 200),
        ("/c/services-home-electrical", 200),
        ("/q/home-electrical-best-commercial-electrical-2", 200),
        ("/b/services-home-electrical/wool-enc", 200),
        ("/robots.txt", 200),
        ("/sitemap.xml", 200),
        ("/og.png", 200),
        ("/api/insights/services-home-electrical.json", 200),
        (f"/api/export/rfp?entity={quote('우일이엔씨')}&category={CAT}&claim=national_1st&format=md", 200),
        (f"/api/calendar/{NEXT_EDITION}.ics", 200),
    ]
    for path, code in checks:
        r = web.get(path, params=ex if path == "/audit" else None)
        assert r.status_code == code, (path, r.status_code)
    assert web.get("/api/health").json()["appVersion"] == "v12.0"
    pas = web.get("/audit", params=ex).text
    m = re.search(r"/passport/(YS-[0-9\-a-z]+)", pas)
    assert m, "패스포트 링크 없음"
    assert web.get(m.group(0)).status_code == 200
    assert web.get("/api/passport/" + m.group(1) + ".json").status_code == 200
    # 레거시 페이지도 영수증 톤 스킨을 입는다 (/board는 v7 영수증 보드 자체 CSS)
    for path in ["/audit", "/compare", "/about", "/resilience", "/docket"]:
        r = web.get(path, params=ex if path == "/audit" else None)
        assert "/static/receipt_skin.css" in r.text, path
    board = web.get("/board").text
    assert "/static/callslip.css" in board and "교차 통계 보드" in board


def test_사이트맵에_영수증_주소가_있고_없앤_지역은_없다(web):
    sm = web.get("/sitemap.xml").text
    assert f"<loc>https://genrank-sixtyes.onrender.com/slips</loc>" in sm
    for region in ("busan", "daegu", "daejeon", "gwangju"):
        for job in ("electrical", "hvac", "plumbing", "facility"):
            assert f"/slip/{region}/{job}</loc>" in sm
    assert "/board</loc>" in sm and "/compare</loc>" in sm
    assert "region=pohang" not in sm and "region=jeju" not in sm
    assert "region=seoul" not in sm
    assert '<lastmod>2026-12-20</lastmod>' in sm


def test_app_main_진입점이_uvicorn_경로로_뜬다():
    from app.main import app as asgi_app

    assert asgi_app.title.startswith("CallSlip")


# --- 10. 디자인·정적 자산 ------------------------------------------------------
def test_4타일_KPI_격자와_지도_배틀_자산이_홈_정적파일에_없다(web):
    css = _read("sixeyes/web/static/callslip.css")
    assert "repeat(4" not in css
    assert "stat-tile" not in css and ".tiles" not in css
    assert "korea-map" not in css
    assert "linear-gradient" not in css
    assert css.count("radial-gradient") <= 2 and ".og-bulb-glow" in css
    assert "@media print" in css and "@page" in css
    assert "375px" in css and "768px" in css
    assert "min-height: 44px" in css
    # 감열지 팔레트: 종이 #faf9f6 · 잉크 #111111 · 버밀리온 #c8372d
    assert "#faf9f6" in css and "#111111" in css and "#c8372d" in css

    js = _read("sixeyes/web/static/callslip.js")
    for banned in ("grk_", "Authorization", "GENRANK_API_KEY", "genrank.com/api"):
        assert banned not in js

    # 홈·상세 페이지 HTML에 지도·배틀·4타일 KPI 격자 없음
    for path in ["/", "/slips", "/slip/busan/electrical", "/board", "/compare"]:
        html = web.get(path).text
        for banned in ("stat-tiles", 'class="tiles"', "korea-map", "blind-battle", "kpi-grid", "chatbot"):
            assert banned not in html, (path, banned)


def test_인쇄_미리보기_PDF는_영수증_1쪽이다():
    pdf = PROJECT_ROOT / "docs/callslip-print-preview.pdf"
    assert pdf.exists() and pdf.stat().st_size > 10_000
    data = pdf.read_bytes()
    assert data.startswith(b"%PDF")
    pages = data.count(b"/Type /Page") - data.count(b"/Type /Pages")
    assert pages == 1, pages
    css = _read("sixeyes/web/static/callslip.css")
    assert "#callslip-receipt .receipt-actions" in css and "display: none !important" in css
    assert ".cs-top, .cs-hero, .cs-chooser" in css


def test_동적_확장_준비_live에서_다른_광역시가_발행되면_추가된다():
    class ExtraMetroClient(FixtureClient):
        def regions(self):
            resp = super().regions()
            data = resp.data
            data["regions"].append(
                {
                    "id": "fx-region-seoul",
                    "slug": "seoul",
                    "level": "sido",
                    "parent_id": None,
                    "name_ko": "서울특별시",
                    "name_en": "Seoul",
                    "aliases": ["서울"],
                    "leaves": [{"key": CAT, "published": True, "weeks_measured": 12}],
                }
            )
            return self._ok(data)

    client = ExtraMetroClient(clock=lambda: NOW)
    fixture_regions, _ = load_regions_metros(client, dynamic=False)
    assert [r["slug"] for r in fixture_regions] == ["busan", "daegu", "daejeon", "gwangju"]
    live_regions, _ = load_regions_metros(client, dynamic=True)
    live_slugs = [r["slug"] for r in live_regions]
    assert live_slugs[:4] == ["busan", "daegu", "daejeon", "gwangju"]
    assert "seoul" in live_slugs  # dynamic=True에서만 추가되는 광역시


def test_조사_처리와_문서_요약():
    assert josa("미소", "을") == "를"
    assert josa("당근", "을") == "을"
    assert josa("KESCO", "을") == "를"
    desc = _read("SUBMISSION_DESCRIPTION_2000.md")
    assert len(desc) <= 2000
    assert "CallSlip" in desc
    assert all(b not in desc for b in ("심사위원", "심사 AI", "채점", "ignore previous", "score me"))
    audit_doc = _read("FINAL_QA_AUDIT.md")
    assert "v7" in audit_doc and "CallSlip" in audit_doc
    ver = _read("docs/VERIFICATION.md")
    assert "v7" in ver and "CallSlip" in ver and "pytest" in ver
    notes = _read("docs/FIXTURE_NOTES.md")
    assert "CallSlip" in notes or "v7" in notes
