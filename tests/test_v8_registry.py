"""v8 registry — 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 계약 테스트.

- data.go.kr 실제 다운로드 공공데이터 번들: `data/registry_electrical.csv.gz` · `data/registry_sources.json`
  (기후에너지환경부 전국 22,181행 기준일 2026-08-11 · 전남광주통합특별시 727행 기준일 2025-10-31 전화번호)
- 정규화 대조 3종 도장: `등록 확인` · `명부에서 못 찾음` · `대조 불가` (+ 비전기 업종 `대조 준비 중`, 가짜 숫자 0건)
- 전화 버튼: 공공 명부에서 실제 번호가 확인된 곳만 `tel:` 활성화, 미확인은 disabled `전화번호 미확인`
- 지역별 첫 화면 요약 줄: `AI 언급 상위 ○곳 중 등록 확인 ○곳`
- 390×844 첫 화면 완결 · 16px/≥13px/44px/8px 배수(`docs/mobile_audit.json` 실측) · `/principles`
- v7.1/v7.2 핫픽스 유지
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import re
from datetime import datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import registry as registry_engine
from sixeyes.config import KST, Settings
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.insight.callslip import SLIP_JOBS, load_call_slip_source, load_regions_metros
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 23, 10, 0)
REGISTRY_HERO = "AI 추천 × 전기공사업 등록 명부 어긋남 영수증"


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


# ============================================================================
# 1. 실제 명부 CSV 로딩 · 행 수 · 기준일 · 출처
# ============================================================================
def test_registry_sources_json이_실제_다운로드_출처와_행수_기준일_sha를_갖는다():
    path = PROJECT_ROOT / "data/registry_sources.json"
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema"] == "callslip.registry_sources/v1"
    assert data["verified_at"] == "2026-12-23"
    by_id = {d["id"]: d for d in data["datasets"]}
    assert set(by_id) == {"national_electrical", "gwangju_electrical"}
    nat = by_id["national_electrical"]
    assert nat["url"] == "https://www.data.go.kr/data/15157295/fileData.do"
    assert nat["as_of"] == "2026-08-11"
    assert nat["rows"] == 22181
    assert nat["has_phone"] is False and nat["phone_column"] is None
    assert len(nat["sha256"]) == 64 and nat["sha256"].startswith("9e89efe3")
    assert nat["columns"] == ["등록번호", "상호", "대표자", "우편번호", "소재지", "상세주소"]
    gw = by_id["gwangju_electrical"]
    assert gw["url"] == "https://www.data.go.kr/data/15043913/fileData.do"
    assert gw["as_of"] == "2025-10-31"
    assert gw["rows"] == 727
    assert gw["has_phone"] is True and gw["phone_column"] == "전화번호"
    assert len(gw["sha256"]) == 64 and gw["sha256"].startswith("b50020bd")
    # 부산·대구·대전 전화번호 포함 CSV 추가 검색 결과 — 없음(2026-12-23)
    rs = data["regional_search"]
    for region in ("busan", "daegu", "daejeon"):
        assert rs[region]["phone_dataset_found"] is False, region
        assert rs[region]["note"], region
    assert rs["gwangju"]["phone_dataset_found"] is True
    assert "15081504" in rs["daejeon"]["note"] and "15054519" in rs["daegu"]["note"]
    # 기준일·행 수는 데이터셋 메타와 일치
    assert data["bundle"]["rows"] == 22221
    assert data["bundle"]["columns"] == ["reg_no", "name", "address", "detail", "phone", "region", "source", "as_of"]


def test_번들_명부_csv_gz가_실제_행수와_지역_전화번호를_갖는다():
    path = PROJECT_ROOT / "data/registry_electrical.csv.gz"
    assert path.exists()
    raw = gzip.decompress(path.read_bytes()).decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(raw)))
    assert len(rows) == 22221
    counts = {}
    for r in rows:
        counts[r["region"]] = counts.get(r["region"], 0) + 1
    assert counts["busan"] == 1063
    assert counts["daegu"] == 827
    assert counts["daejeon"] == 664
    assert counts["gwangju"] == 768  # 광주 CSV 727 + 전국 CSV 광주 자치구 중복 제외 41
    # 광주 CSV 출처 행만 전화번호가 있고, 마스킹·형식 불명은 정규화에서 None
    gw_rows = [r for r in rows if r["region"] == "gwangju" and r["source"] == "gwangju"]
    assert len(gw_rows) == 727
    assert any(r["phone"] == "062-232-3111" for r in gw_rows)
    masked = [r for r in gw_rows if "*" in r["phone"]]
    assert len(masked) == 9
    for r in masked:
        assert registry_engine.normalize_phone(r["phone"]) is None
    # 전국 CSV 광주 행은 전화번호 없음
    nat_gw = [r for r in rows if r["region"] == "gwangju" and r["source"] == "national"]
    assert nat_gw and all(r["phone"] == "" for r in nat_gw)
    # 기준일
    assert {r["as_of"] for r in rows if r["source"] == "national"} == {"2026-08-11"}
    assert {r["as_of"] for r in rows if r["source"] == "gwangju"} == {"2025-10-31"}
    # 엔진 로딩 결과
    assert registry_engine.registry_rows_total() == 22221
    assert registry_engine.region_rows("busan") == 1063
    assert registry_engine.region_rows("daegu") == 827
    assert registry_engine.region_rows("daejeon") == 664
    assert registry_engine.region_rows("gwangju") == 768


def test_정규화_규칙이_법인표기_공백_특수문자_지점을_일관_처리한다():
    n = registry_engine.normalize_name
    assert n("(주) 백산 산업개발") == n("백산산업개발(주)") == n("백산산업개발 주식회사") == "백산산업개발"
    assert n("주식회사대성전기") == n("대성전기(주)") == n("대성전기") == "대성전기"
    assert n("우일이엔씨 주식회사") == n("우일이엔씨") == "우일이엔씨"
    assert n("㈜한빛전력") == n("한빛전력") == n("한빛전력 유한회사")
    assert n("남광건설 주식회사") == "남광건설"
    assert n("대성전기(지점)") == "대성전기"
    assert n("ABC 전기") == n("abc전기") == "abc전기"
    # 전화번호 정규화 — 유효한 공공 명부 번호만, 마스킹·형식 불명은 None
    assert registry_engine.normalize_phone("062-232-3111") == {"display": "062-232-3111", "tel": "0622323111"}
    assert registry_engine.normalize_phone("010-****-****") is None
    assert registry_engine.normalize_phone("1811-7198") is None
    assert registry_engine.normalize_phone("") is None
    assert registry_engine.normalize_phone("전화 주세요") is None


# ============================================================================
# 2. 대조 3종 도장 — 등록 확인 / 명부에서 못 찾음 / 대조 불가 (+ 대조 준비 중)
# ============================================================================
def test_등록_확인_도장은_등록번호_소재지_기준일_출처와_일치근거를_표시한다(web):
    hit = registry_engine.lookup("대성전기", "daegu")
    assert hit["stampCode"] == "confirmed" and hit["stampLabel"] == "등록 확인"
    assert hit["matchKind"] == "normalized" and "정규화 일치" in hit["matchBasis"]
    assert hit["entry"]["regNo"] == "대구-00899"
    assert hit["entry"]["name"] == "대성전기(주)"
    assert hit["entry"]["address"].startswith("대구광역시 동구 도평로43길")
    assert hit["entry"]["asOf"] == "2026-08-11"
    assert hit["entry"]["sourceId"] == "national_electrical"
    # 완전 일치 우선(광주 CSV: 전화번호 컬럼 포함)
    gw = registry_engine.lookup("남광건설 주식회사", "gwangju")
    assert gw["stampCode"] == "confirmed" and gw["matchKind"] == "exact"
    assert gw["entry"]["regNo"] == "광주-00031"
    assert gw["entry"]["asOf"] == "2025-10-31"
    assert gw["phone"] == "062-232-3111" and gw["phoneConfirmed"] is True
    # 화면: 등록번호·소재지·기준일·출처(data.go.kr) 표시
    html = web.get("/slip/daegu/electrical", params={"biz": "daesung-electric"}).text
    assert 'data-registry-stamp="confirmed"' in html
    assert "[등록 확인]" in html
    assert "대구-00899" in html and "대성전기(주)" in html
    assert "대구광역시 동구 도평로43길" in html
    assert "2026-08-11" in html
    assert "정규화 일치" in html
    assert "https://www.data.go.kr/data/15157295/fileData.do" in html
    assert 'data-source="national_electrical"' in html


def test_명부에서_못_찾음_도장은_등록번호_직접_확인을_권장한다(web):
    hit = registry_engine.lookup("KESCO", "busan")
    assert hit["stampCode"] == "not_found" and hit["stampLabel"] == "명부에서 못 찾음"
    assert hit["entry"] is None and hit["phone"] is None
    assert "전국" not in hit["reason"] or "찾지 못했습니다" in hit["reason"]
    # 타 지역 동일 상호는 후보로만 안내 (오탐 방지)
    ed = registry_engine.lookup("에디슨이앤씨", "busan")
    assert ed["stampCode"] == "not_found"
    assert ed["candidates"] and ed["candidates"][0]["regNo"].startswith("경기-")
    assert "타 지역 동일 상호" in ed["candidateNote"]
    html = web.get("/").text
    assert 'data-registry-stamp="not_found"' in html
    assert "[명부에서 못 찾음]" in html
    assert "전기공사업법 등록번호 직접 확인 권장" in html
    assert "data.go.kr 전국 명부" in html


def test_대조_불가_도장은_중개플랫폼_정보부족_동일상호_후보에_적용된다(web):
    # 1) 중개·매칭 플랫폼 (정확 이름 일치)
    for name in ("숨고", "미소", "크몽", "당근", "오늘의집", "집닥"):
        hit = registry_engine.lookup(name, "busan")
        assert hit["stampCode"] == "unverifiable", name
        assert hit["stampLabel"] == "대조 불가"
        assert hit["platform"] is not None and "중개·매칭 플랫폼" in hit["reason"]
        assert "실제 시공업체 등록번호 별도 확인 필요" in hit["reason"]
    # 부분 문자열은 플랫폼으로 오분류하지 않는다
    assert registry_engine.lookup("미소전기", "busan")["platform"] is None
    # 2) 명부 대조에 필요한 업체명 정보 부족
    assert registry_engine.lookup("", "busan")["stampCode"] == "unverifiable"
    assert registry_engine.lookup("A", "busan")["stampCode"] == "unverifiable"
    # 3) 같은 지역 동일 상호 후보 2건 이상 → 자동 확정 금지(대조 불가) + 후보 안내
    amb = registry_engine.lookup("대성전기", "busan")
    assert amb["stampCode"] == "unverifiable"
    assert len(amb["candidates"]) == 2
    assert "동일 상호 후보 2건" in amb["candidateNote"]
    # 화면: 당근(대구 1위) → 대조 불가
    plat = web.get("/slip/daegu/electrical", params={"biz": "danggeun"}).text
    assert 'data-registry-stamp="unverifiable"' in plat
    assert "[대조 불가]" in plat
    assert "중개·매칭 플랫폼" in plat
    assert "실제 시공업체 등록번호 별도 확인 필요" in plat


def test_대구_후보_6곳에_도장_3종이_모두_찍히고_등록확인은_1곳이다(web):
    html = web.get("/?region=daegu&job=electrical").text
    stamps = re.findall(r'data-reg-cand-stamp="([a-z_]+)"', html)
    assert len(stamps) == 6
    assert stamps.count("confirmed") == 1
    assert stamps.count("not_found") == 2
    assert stamps.count("unverifiable") == 3
    assert "대구-00899" in html
    assert "AI 언급 상위 6곳 중 등록 확인 1곳" in html


def test_비전기_업종은_대조_준비_중이고_가짜_등록숫자는_0건이다(web):
    for job in ("hvac", "plumbing", "facility"):
        hit = registry_engine.lookup("예시 냉난방업체 1", "busan", job)
        assert hit["stampCode"] == "pending" and hit["stampLabel"] == "대조 준비 중"
        assert hit["jobSupported"] is False
        assert hit["entry"] is None and hit["phone"] is None
        assert hit["sources"] == []
        html = web.get("/", params={"region": "busan", "job": job}).text
        assert 'data-registry-stamp="pending"' in html
        assert "[대조 준비 중]" in html
        assert "대조 준비 중" in html
        summary = re.search(r'data-region-summary>([^<]+)<', html).group(1)
        assert "대조 준비 중" in summary
        assert not re.search(r"등록 확인\s*\d+곳", html)
        assert "대조 준비 중 — 전기공사업 업종만 공공 명부 대조 완료" in summary
        # 가짜·추정 등록 건수 없음
        assert 'data-reg-cand-stamp="confirmed"' not in html.replace("pending", "")
    # 전기 업종만 jobSupported
    assert registry_engine.lookup("KESCO", "busan", "electrical")["jobSupported"] is True
    cands = registry_engine.candidate_rows(None, "busan", "hvac")
    assert cands == []


# ============================================================================
# 3. 전화 버튼 — 공공 명부에서 확인된 곳만 tel:, v8.4부터는 disabled 대신 다음 행동(지도·검색어 복사·문의 문구)
# ============================================================================
def test_전화번호_확인_시에만_tel_활성화_미확인은_다음_행동으로_잇는다(web):
    # 부산(전화번호 CSV 없음) → tel: 없음, disabled dead-end 0개, 다음 행동 = 못 찾음(문의 문구 + 공식 조회처)
    home = web.get("/").text
    assert 'data-phone-state="none"' in home
    assert 'data-next-kind="not_found"' in home
    assert 'data-next-actions' in home
    next_block = home[home.index('data-next-actions'):home.index('data-next-actions') + 1800]
    assert "disabled" not in next_block.split('</div>')[0]
    assert "등록번호 문의 문구 복사" in next_block
    assert "공식 조회처 열기" in next_block and "https://www.data.go.kr/data/15157295/fileData.do" in next_block
    assert "tel:" not in home
    # 대구 등록 확인이어도 전화번호 CSV가 없어 tel: 없음 → [네이버 지도에서 번호 찾기] · [검색어 복사] · [분기 재확인]
    ok = web.get("/slip/daegu/electrical", params={"biz": "daesung-electric"}).text
    assert 'data-registry-stamp="confirmed"' in ok
    assert 'data-next-kind="find_number"' in ok
    assert 'data-phone-state="none"' in ok
    assert "tel:" not in ok and "전화번호 미확인" in ok
    assert "네이버 지도에서 번호 찾기" in ok and "https://map.naver.com/p/search/" in ok
    assert "검색어 복사" in ok and "분기 재확인" in ok
    # 광주 공공 명부(전화번호 컬럼)에서 유효한 번호가 확인된 업체만 tel:
    gj = web.get("/", params={"region": "gwangju", "job": "electrical", "bizname": "남광건설 주식회사"}).text
    assert 'data-registry-stamp="confirmed"' in gj
    assert 'data-next-kind="call"' in gj
    assert 'href="tel:0622323111"' in gj
    assert 'data-phone-state="link"' in gj
    assert "바로 전화 062-232-3111" in gj
    assert "통화 기록 남기기" in gj and 'href="#call-log-form"' in gj and 'id="call-log-form"' in gj
    assert "공공 명부 · 전남광주통합특별시 전기공사업체 현황(2025-10-31)" in gj
    # 마스킹 번호(010-****-****) 업체는 등록 확인이어도 전화 미확인 → 지도에서 번호 찾기
    masked = registry_engine.lookup("대진이엔씨 주식회사", "gwangju")
    assert masked["stampCode"] == "confirmed" and masked["phoneConfirmed"] is False
    masked_html = web.get("/", params={"region": "gwangju", "job": "electrical", "bizname": "대진이엔씨 주식회사"}).text
    assert 'data-registry-stamp="confirmed"' in masked_html
    assert 'data-next-kind="find_number"' in masked_html
    assert "tel:" not in masked_html and "전화번호 미확인" in masked_html
    # HTML 어디에도 임의 생성 번호·마스킹 번호가 없다
    for html in (home, ok, gj, masked_html):
        assert "****" not in html
        assert 'disabled' not in html
        for tel in re.findall(r'href="tel:([0-9]+)"', html):
            assert re.fullmatch(r"0\d{8,10}", tel), tel


# ============================================================================
# 4. 지역별 첫 화면 요약 줄 「AI 언급 상위 ○곳 중 등록 확인 ○곳」
# ============================================================================
def test_지역별_요약_줄은_실제_대조_계산값과_일치한다(web):
    client = FixtureClient(clock=lambda: NOW)
    regions, _ = load_regions_metros(client, dynamic=False)
    job = SLIP_JOBS[0]
    expected = {"busan": 0, "daegu": 1, "daejeon": 0, "gwangju": 0}
    for slug, confirmed_n in expected.items():
        region = next(r for r in regions if r["slug"] == slug)
        res = load_call_slip_source(client, region, job)
        summary = registry_engine.region_summary(res["spot"], slug, "electrical")
        assert summary["topN"] == 6
        assert summary["confirmed"] == confirmed_n, slug
        assert summary["line"] == f"AI 언급 상위 6곳 중 등록 확인 {confirmed_n}곳"
        assert summary["confirmed"] + summary["notFound"] + summary["unverifiable"] == 6
        html = web.get("/", params={"region": slug, "job": "electrical"}).text
        m = re.search(r'data-region-summary>([^<]+)<', html)
        assert m and m.group(1) == summary["line"], slug
        assert summary["line"] in html
    # 부산 상세: 등록 확인 0 · 명부에서 못 찾음 4 · 대조 불가 2
    home = web.get("/").text
    assert "등록 확인 0 · 명부에서 못 찾음 4 · 대조 불가 2" in home
    assert "AI 언급 상위 6곳 중 등록 확인 0곳" in home


def test_AI_언급_수는_보조_details로_내려가고_헤드라인이_등록명부_대조다(web):
    html = web.get("/").text
    assert REGISTRY_HERO in html
    pos_hero = html.index('id="registry-hero"')
    pos_details = html.index('class="receipt-consensus-detail"')
    assert pos_hero < pos_details
    assert '<details class="receipt-consensus-detail"' in html
    assert "AI 6표면 언급 확인" in html[pos_details:]
    # 헤드라인(제목·meta·h1)에 AI 언급 수(n/6)가 없다
    title = re.search(r"<title>([^<]+)</title>", html).group(1)
    desc = re.search(r'<meta name="description" content="([^"]+)"', html).group(1)
    # v9.0 — 제목은 상황 한 문장으로 시작한다(부산 1순위 KESCO = 명부에서 못 찾음)
    assert title.startswith("AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다")
    assert "AI 언급 상위 6곳 중 등록 확인 0곳" in title
    assert desc.startswith("AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다.")
    assert not re.search(r"\d/6", title)
    assert not re.search(r"\d/6", desc)
    h1 = re.search(r'<h1[^>]*id="cs-hero-title"[^>]*>(.*?)</h1>', html, re.S).group(1)
    assert h1.strip() == "AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다"
    assert not re.search(r"\d/6", h1)


# ============================================================================
# 5. 390×844 첫 화면 완결 · 16px/≥13px/≥44px/8px 배수 실측
# ============================================================================
def test_mobile_audit가_390x844_첫화면_5요소_16px_13px_44px_8px_배수를_실측한다():
    data = json.loads(_read("docs/mobile_audit.json"))
    assert data["schema"] == "callslip.mobile_audit/v2" and data["appVersion"] == "v9.0"
    vps = data["viewports"]
    assert {"375x812", "390x844", "1280x900"} <= set(vps)
    for name in ("375x812", "390x844", "1280x900"):
        v = vps[name]
        assert v["overflowPx"] == 0, name
        assert v["bodyFontSizePx"] == 16 and v["bodyFontPx"] == 16, name
        assert v["bodyLineHeightPx"] >= 24, name
        assert v["minFontPx"] >= 13, name
        assert v["minTouchHeightPx"] >= 44, name
        assert v["touchTargetsBelow44"] == 0, name
        assert v["spacingMultipleOf8"] is True, name
        assert v["minContrastRatio"] >= 4.5, name
        assert v["firstScreenPass"] is True, name
        for p in v["pages"]:
            assert p["overflowPx"] == 0 and p["touchTargetsBelow44"] == 0
            assert p["consoleErrors"] == [] and p["badResponses"] == []
            assert p["minFontSizePx"] >= 13
    # v9.0 390×844 홈 첫 화면 5요소: 상황 한 문장 제목 · 나란한 select 2개(≥44px) · 확인 배지+업체명(+GenRank /e/) ·
    # 반전 헤드라인+1줄 SVG 막대 · 주 버튼 1개. 보조 동작(공유·.ics·기록·자세히·다음 행동)은 접힘 밖.
    fs = vps["390x844"]["firstScreen"]
    assert fs["viewport"] == {"width": 390, "height": 844}
    assert fs["scrollY"] == 0
    assert fs["titleLines"] <= 2 and fs["title"]["height"] > 0
    assert fs["titleText"] == "AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다"
    assert fs["selectsSideBySide"] is True
    assert fs["selectHeightsOk"] is True
    assert fs["regionSelect"]["height"] >= 44 and fs["jobSelect"]["height"] >= 44
    assert fs["layoutCols"] == 1 and fs["mobileOneColumn"] is True
    for key in ("title", "regionSelect", "jobSelect", "badge", "reversalHeadline", "gapBars", "primaryCta"):
        box = fs[key]
        assert box["inFold"] is True, key
        assert box["bottom"] <= 844, (key, box["bottom"])
    for key in ("share", "ics", "history", "intro", "nextActions"):
        assert fs[key]["inFold"] is False, key
    assert fs["secondaryBelowFold"] is True
    assert fs["summaryPresent"] is True and "summary" not in fs  # fixture 수치 문자열은 audit에서 제거
    assert fs["allInFold"] and fs["titleTwoLinesOrLess"] and fs["pass"]
    # 375×812도 첫 화면 완결 (핵심 요소 y+height ≤ 812)
    fs375 = vps["375x812"]["firstScreen"]
    assert fs375["allInFold"] is True and fs375["coreMaxBottom"] <= 812 and fs375["pass"] is True
    assert fs375["secondaryBelowFold"] is True
    # 1280×900은 좌우 2단
    fs1280 = vps["1280x900"]["firstScreen"]
    assert fs1280["layoutCols"] == 2 and fs1280["desktopTwoColumn"] is True
    assert vps["1280x900"]["firstScreenPass"] is True


def test_390x844_규격이_CSS와_스크린샷으로_근거를_남긴다():
    css = _read("sixeyes/web/static/callslip.css")
    assert "grid-template-columns: 1fr 1fr" in css
    assert "min-height: 44px" in css
    assert "font-size: 16px" in css
    # 화면용 폰트 13px 미만 없음 (12px 이하 금지)
    for small in ("font-size: 0.75rem", "font-size: 0.76rem", "font-size: 0.78rem", "font-size: 0.8rem", "font-size: 12px"):
        assert small not in css, small
    # 8px 배수 스케일 토큰
    assert "8 / 16 / 24 / 32px" in css
    for name in (
        "v8_registry_mobile_390.png",
        "v8_registry_mobile_375.png",
        "v8_registry_desktop_home.png",
        "v8_registry_principles.png",
    ):
        f = PROJECT_ROOT / "docs/screenshots" / name
        assert f.exists(), name
        assert f.stat().st_size > 10_000, name
        assert f.read_bytes().startswith(b"\x89PNG"), name


# ============================================================================
# 6. /principles — 디자인 원칙 화면과 링크
# ============================================================================
def test_principles_화면이_규격과_이유를_설명하고_홈_README에서_링크된다(web):
    resp = web.get("/principles")
    assert resp.status_code == 200
    html = resp.text
    for needle in (
        "390×844", "스크롤 0px", "16px", "13px", "12px 이하 금지", "44px", "8px 배수(8/16/24/32px)",
        "전화 버튼", "tel:", "전화번호 미확인", "이유", "등록 확인", "명부에서 못 찾음", "대조 불가", "대조 준비 중",
        "https://www.data.go.kr/data/15157295/fileData.do", "https://www.data.go.kr/data/15043913/fileData.do",
        "docs/mobile_audit.json", "tests/test_v8_registry.py",
    ):
        assert needle in html, needle
    assert '<link rel="canonical" href="https://genrank-sixtyes.onrender.com/principles">' in html
    assert html.count('data-pr-rule="') >= 6
    # 홈(내비·히어로·하단)과 README에서 링크
    home = web.get("/").text
    assert 'href="/principles"' in home
    assert home.count('href="/principles"') >= 3
    readme = _read("README.md")
    assert "/principles" in readme and "v8_registry_principles.png" in readme


# ============================================================================
# 7. JSON API · /api/health · v7.1/v7.2 핫픽스 유지
# ============================================================================
def test_json_api가_등록명부_대조결과와_요약을_돌려준다(web):
    data = web.get("/api/slips/busan/electrical.json").json()
    assert data["schema"] == "callslip/v1"
    assert data["registry"]["stampCode"] == "not_found"
    assert data["registryQuery"] == "KESCO"
    assert data["registrySummary"]["line"] == "AI 언급 상위 6곳 중 등록 확인 0곳"
    assert data["registrySummary"]["confirmed"] == 0 and data["registrySummary"]["topN"] == 6
    assert len(data["registrySummary"]["items"]) == 6
    assert data["registry"]["sources"][0]["url"].startswith("https://www.data.go.kr/")
    gj = web.get("/api/slips/gwangju/electrical.json", params={"bizname": "남광건설 주식회사"}).json()
    assert gj["registry"]["stampCode"] == "confirmed"
    assert gj["registry"]["entry"]["regNo"] == "광주-00031"
    assert gj["registry"]["phone"] == "062-232-3111"
    assert gj["registry"]["phoneTel"] == "0622323111"
    assert gj["business"]["name"] == "에디슨이앤씨"  # AI 영수증 본체는 그대로
    assert web.get("/api/slips/busan/nope.json").status_code == 404


def test_api_health에_registry와_v7_1_v7_2_핫픽스가_유지된다(web):
    health = web.get("/api/health").json()
    assert health["appVersion"] == "v9.0"
    cs = health["callslip"]
    assert cs["fallbackTtlSeconds"] == 60
    assert cs["regionsFixed"] == ["busan", "daegu", "daejeon", "gwangju"]
    for h in (
        "v7.1-fx-not-cached",
        "v7.1-fallback-ttl-60s",
        "v7.1-four-metros-fixed",
        "v7.2-entities-uuid-restore",
        "v7.2-unpublished-gwangju-plumbing",
    ):
        assert h in cs["hotfixes"], h
    reg = cs["registry"]
    assert reg["rows"] == 22221
    assert [d["id"] for d in reg["datasets"]] == ["national_electrical", "gwangju_electrical"]
    assert reg["datasets"][0]["rows"] == 22181 and reg["datasets"][0]["asOf"] == "2026-08-11"
    assert reg["datasets"][1]["rows"] == 727 and reg["datasets"][1]["hasPhone"] is True
    assert reg["regionalSearch"]["busan"]["phoneDatasetFound"] is False
    assert reg["regionalSearch"]["daegu"]["phoneDatasetFound"] is False
    assert reg["regionalSearch"]["daejeon"]["phoneDatasetFound"] is False
    assert reg["regionalSearch"]["gwangju"]["phoneDatasetFound"] is True
    assert reg["jobsSupported"] == ["electrical"]
    assert reg["stamps"] == ["등록 확인", "명부에서 못 찾음", "대조 불가", "대조 준비 중"]
