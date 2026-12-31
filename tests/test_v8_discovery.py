"""v8 CallSlip — 외부 데이터 결합 「여기서만 알 수 있는 사실 3가지」 + 모바일 + v7.1/v7.2 핫픽스 회귀 테스트.

- 외부 출처(기상청 평년값·공정위 소비자분쟁해결기준·한국소비자원 피해주의보·약관법·건설산업기본법·
  전기공사업법·부가가치세법)와 데이터 결합(`app/domain_data.py`, `app/discovery.py`, `data/external_sources.json`)
- 계절·도시 기후 리스크, 공공 분쟁 체크 3종(출처 근거·발주 전 행동·확인됨 도장), 중개 플랫폼 편중률,
  숨은 직영 후보(Hidden Direct Contractor), 질문 의도 사각지대(Intent Gap), 이상치(Outlier)
- AI 6표면 카운트를 헤드라인에서 내리고 접이식 「참고 근거」로 이동(제목·메타에 'N/6 언급' 금지)
- 데이터 섹션별 인라인 GenRank 원문 링크 + 외부 출처 링크, 바로 쓰고 다시 찾아올 이유(상단·하단)
- v7.1: fx- ID 미캐시(60초 TTL) · fallback 60초 TTL · 4대 광역시 고정
- v7.2: 최상위 entities[]로 UUID entity_id → 실제 업체명 복원 · live 미발행(gwangju/plumbing) UI
- 모바일 디자인 토큰·실측(docs/mobile_audit.json)·v8 스크린샷·README 실출력 title/meta 표
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import discovery as discovery_engine
from app import domain_data
from sixeyes.config import KST, Settings
from sixeyes.genrank.client import ApiResponse
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 23, 10, 0)
HERO = (
    "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 "
    "건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증"
)


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


# --- 합성 live 클라이언트 -----------------------------------------------------
UUID_BUSAN = "8f14e45f-ceea-467a-9c1a-1b3c4d5e6f70"
UUID_SOOMGO = "0f8e7d6c-5b4a-4321-8f0e-1a2b3c4d5e6f"
UUID_ORPHAN = "aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee"


class LiveFixtureClient(FixtureClient):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"


class UUIDLiveClient(FixtureClient):
    """live 응답: cells_4w.cells의 entity_id가 UUID이고 최상위 entities[]에만 이름이 있는 상황(v7.2)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"

    def question_results(self, slug, region_id=None, week=None, *, week_key=None):
        if slug == "services-home-electrical--busan":
            d = self._load("question_results_services-home-electrical--busan.json")
            models = d["models"][:6]
            entities = [
                {"id": UUID_BUSAN, "slug": "busan-jeil-giwa", "name": "부산제일기와"},
                {"id": UUID_SOOMGO, "slug": "soomgo", "name": "숨고"},
            ]
            cells = []
            for m in models:
                for e, mentions in ((entities[0], 3), (entities[1], 4)):
                    cells.append({"entity_id": e["id"], "model_id": m["model_id"], "trials": 4, "mentions": mentions})
                # 이름·slug가 어디에도 없는 고아 UUID — 화면에 UUID 문자열이 나오면 안 된다
                cells.append({"entity_id": UUID_ORPHAN, "model_id": m["model_id"], "trials": 4, "mentions": 1})
            d["cells_4w"] = {"from_week": "2026-11-29", "to_week": "2026-12-20", "cells": cells}
            d["entities"] = entities  # 최상위 entities[] (v7.2 복원 근거)
            for r in d["responses"]:
                r["entities"] = []  # responses[]에서는 이름을 얻을 수 없는 상황
            return ApiResponse(
                data=d, status=200, from_cache=False, stale_at=None,
                fetched_at=self.clock().astimezone(KST), source="fixture",
            )
        return super().question_results(slug, region_id=region_id, week=week, week_key=week_key)


class UnpublishedGwangjuElectricalClient(FixtureClient):
    """live: gwangju/electrical만 미발행(404 NOT_FOUND) — v7.2 미발행 UI 경로 재현용.

    v8.3(0feb157)부터 비전기 업종(plumbing 등)은 API를 부르기 전에 `대조 준비 중`(pending)으로
    단락되므로, v7.2 미발행 UI는 전기공사 조합의 미발행 응답(404·빈 questions)에 그대로 보존된다.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"

    def questions(self, key, region_id=None, limit=200, *, week_key=None):
        if key == "services-home-electrical" and str(region_id).endswith("gwangju"):
            raise GenRankError("NOT_FOUND", status=404)
        return super().questions(key, region_id=region_id, limit=limit, week_key=week_key)


class EmptyQuestionsClient(FixtureClient):
    """live: questions 목록이 빈 배열로 오는 미발행 변형(전기공사 gwangju)."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"

    def questions(self, key, region_id=None, limit=200, *, week_key=None):
        if key == "services-home-electrical" and str(region_id).endswith("gwangju"):
            data = self._load("questions_services-home-electrical--gwangju.json")
            data["questions"] = []
            data["total"] = 0
            return self._ok(data)
        return super().questions(key, region_id=region_id, limit=limit, week_key=week_key)


class RecoveringClient(FixtureClient):
    """처음엔 500 오류, 복구 후에는 정상 응답 — fallback 60초 TTL 검증용."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"
        self.fail = True
        self.question_calls = 0

    def questions(self, key, region_id=None, limit=200, *, week_key=None):
        self.question_calls += 1
        if self.fail:
            raise GenRankError("UPSTREAM", status=500)
        return super().questions(key, region_id=region_id, limit=limit, week_key=week_key)


class CountingLiveFixtureClient(LiveFixtureClient):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.question_calls = 0

    def questions(self, key, region_id=None, limit=200, *, week_key=None):
        self.question_calls += 1
        return super().questions(key, region_id=region_id, limit=limit, week_key=week_key)


class ExtraMetroClient(FixtureClient):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"

    def regions(self):
        resp = super().regions()
        resp.data["regions"].append(
            {
                "id": "fx-region-seoul",
                "slug": "seoul",
                "level": "sido",
                "parent_id": None,
                "name_ko": "서울특별시",
                "name_en": "Seoul",
                "aliases": ["서울"],
                "leaves": [{"key": "services-home-electrical", "published": True, "weeks_measured": 12}],
            }
        )
        return resp


# ============================================================================
# 1. 외부 출처 레지스트리 · 도메인 데이터
# ============================================================================
def test_external_sources_JSON이_실제_공개_출처와_기준일을_갖는다():
    path = PROJECT_ROOT / "data/external_sources.json"
    assert path.exists()
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["schema"] == "callslip.external_sources/v1"
    assert data["verified_at"] == "2026-12-23"
    sources = {s["id"]: s for s in data["sources"]}
    required = {
        "kma_normals_2020", "kma_normals_press", "ftc_dispute_standards", "kca_warning",
        "terms_act_art3", "construction_act9", "construction_act28", "construction_decree_haja",
        "electrical_act_art4", "electrical_act_art15_2", "electrical_decree_haja", "vat_act_art32",
    }
    assert required <= set(sources)
    assert len(sources) >= 12
    for sid, s in sources.items():
        assert s["url"].startswith("https://"), sid
        assert s.get("as_of") and s.get("checked_at") == "2026-12-23", sid
        assert s.get("org") and s.get("title"), sid
    # 기상청 평년값 12월 수치가 실제 공개값과 일치
    assert "5.8/10.4/2.0" in sources["kma_normals_2020"]["note"]
    assert "3.0/7.9/-1.2" in sources["kma_normals_2020"]["note"]
    assert "1.0/6.2/-3.4" in sources["kma_normals_2020"]["note"]
    assert "3.2/8.0/-0.8" in sources["kma_normals_2020"]["note"]
    # 공정위 고시·시행일
    assert "제2025-14호" in sources["ftc_dispute_standards"]["title"]
    # 소비자원 피해주의보 실측 비율
    assert "24.3" in sources["kca_warning"]["note"] and "1,204" in sources["kca_warning"]["note"]


def test_기후평년값_데이터가_기상청_공개값과_일치한다():
    n = domain_data.KMA_NORMALS
    assert (n["busan"]["dec_mean"], n["busan"]["dec_min"]) == (5.8, 2.0)
    assert (n["daegu"]["dec_mean"], n["daegu"]["dec_min"]) == (3.0, -1.2)
    assert (n["daejeon"]["dec_mean"], n["daejeon"]["dec_min"]) == (1.0, -3.4)
    assert (n["gwangju"]["dec_mean"], n["gwangju"]["dec_min"]) == (3.2, -0.8)
    assert n["daegu"]["aug_mean"] == 26.7 and n["busan"]["annual_precip"] == 1576.7


def test_계절_도시_기후_리스크가_평년값과_업종으로_갈린다():
    # 12월 동절기
    dg_plumb = domain_data.climate_risk("daegu", "plumbing", 12)
    assert dg_plumb["level"] == "높음" and dg_plumb["levelBadge"] == "[이번 달 긴급도: 높음]"
    assert "동파" in dg_plumb["judgment"] or "결빙" in dg_plumb["judgment"]
    assert any("최저 -1.2℃" in x for x in dg_plumb["numbers"])
    assert "부산" in dg_plumb["judgment"] and "3.2℃" in dg_plumb["judgment"]
    bs_elec = domain_data.climate_risk("busan", "electrical", 12)
    assert bs_elec["level"] == "보통" and bs_elec["levelBadge"] == "[이번 달 긴급도: 보통]"
    dj_elec = domain_data.climate_risk("daejeon", "electrical", 12)
    assert dj_elec["level"] == "높음" and "1.0℃" in dj_elec["judgment"]
    # 하절기
    dg_hvac = domain_data.climate_risk("daegu", "hvac", 8)
    assert dg_hvac["level"] == "높음" and "8월 평년 평균 26.7℃" in dg_hvac["judgment"]
    gwangju_facility = domain_data.climate_risk("gwangju", "facility", 7)
    assert gwangju_facility["level"] == "높음" and "1380.6mm" in gwangju_facility["judgment"]
    # 출처는 기상청 평년값 2건
    ids = [s["id"] for s in dg_plumb["sources"]]
    assert "kma_normals_2020" in ids and "kma_normals_press" in ids
    assert all(s["url"].startswith("https://") for s in dg_plumb["sources"])
    # 모든 4개 도시 × 4개 업종 × 12개월이 예외 없이 계산된다
    for city in ("busan", "daegu", "daejeon", "gwangju"):
        for job in ("electrical", "hvac", "plumbing", "facility"):
            for month in range(1, 13):
                r = domain_data.climate_risk(city, job, month)
                assert r["level"] in {"높음", "보통"}
                assert r["levelBadge"].startswith("[이번 달 긴급도:")
                assert r["judgment"] and r["numbers"] and r["actions"]


def test_업종별_공공_분쟁_체크_3종이_법령과_행동을_매핑한다():
    assert domain_data.dispute_points("electrical")[2]["basis"].find("전기공사업법 제4조") >= 0
    assert "전기설비공사 1년" in domain_data.dispute_points("electrical")[2]["fact"]
    assert "냉난방·환기·공기조화 설비공사 2년" in domain_data.dispute_points("hvac")[2]["fact"]
    assert "보일러 설치공사 1년" in domain_data.dispute_points("plumbing")[2]["fact"]
    assert "방수공사 3년" in domain_data.dispute_points("facility")[2]["fact"]
    for job in ("electrical", "hvac", "plumbing", "facility"):
        pts = domain_data.dispute_points(job)
        assert [p["key"] for p in pts] == ["visit_fee", "extra_charge", "license_warranty"]
        assert all(p["basis"] and p["action"] and p["fact"] for p in pts)
        assert all(p["sources"] and all(s["url"].startswith("https://") for s in p["sources"]) for p in pts)
        ids = {s["id"] for p in pts for s in p["sources"]}
        assert {"terms_act_art3", "ftc_dispute_standards", "kca_warning", "vat_act_art32"} <= ids
    # 소비자원 피해주의보 실측 수치는 그대로 인용
    assert domain_data.KCA_WARNING_STATS["extra_cost_all_pct"] == 24.3
    assert domain_data.KCA_WARNING_STATS["sewer_extra_cost_pct"] == 34.5


def test_중개_플랫폼_분류는_이름_정확_일치로만_판정한다():
    assert domain_data.platform_of("숨고")["name"] == "숨고"
    assert domain_data.platform_of("미소")["kind"] == "중개·매칭 플랫폼"
    assert domain_data.platform_of("당근")["name"] == "당근"
    assert domain_data.platform_of("오늘의집")["name"] == "오늘의집"
    assert domain_data.platform_of("크몽")["name"] == "크몽"
    # 부분 문자열 오분류 금지
    assert domain_data.platform_of("미소전기") is None
    assert domain_data.platform_of("당근마을전기") is None
    assert domain_data.platform_of("우일이엔씨") is None
    assert domain_data.platform_of(None) is None


# ============================================================================
# 2. 영수증 최상단 「여기서만 알 수 있는 사실 3가지」
# ============================================================================
def test_영수증_최상단에_등록명부_어긋남_영수증이_오고_합의_카운트는_접이식_참고_근거로_내려간다(web):
    """v8 registry 계약 — 헤드라인은 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」, AI 언급 수는 접이식 보조."""
    html = web.get("/").text
    assert "AI 추천 × 전기공사업 등록 명부" in html and "어긋남 영수증" in html
    pos_reg = html.index('id="registry-hero"')
    pos_cand = html.index('id="registry-candidates"')
    pos_q = html.index('class="receipt-questions"')
    pos_details = html.index('class="receipt-consensus-detail"')
    assert pos_reg < pos_cand < pos_q < pos_details
    assert 'class="reg-stamp ' in html and 'data-registry-stamp="not_found"' in html
    details_block = html[pos_details:]
    assert '<summary' in details_block and "AI 6표면 언급 확인" in details_block
    assert details_block.count('data-surface="') == 6
    # 헤드라인(제목·메타·h1)에 'N/6 언급' 카운트가 없다
    title = re.search(r"<title>([^<]+)</title>", html).group(1)
    desc = re.search(r'<meta name="description" content="([^"]+)"', html).group(1)
    assert not re.search(r"\d/6", title)
    assert not re.search(r"\d/6", desc)
    # v12.0 — 홈 <title> 첫 문장은 첫 화면(전구·플러그) 문장이고, 명부 대조는 접힘 영수증이 맡는다
    assert "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다" in title
    assert "명부" in html and "등록 확인" in html
    # 첫 화면 요약 줄 — 실제 대조 계산값
    m = re.search(r'data-region-summary>([^<]+)<', html)
    assert m and m.group(1) == "AI 언급 상위 6곳 중 등록 확인 0곳"
    # JSON-LD headline에도 카운트 없음
    ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
    assert "6표면 중" not in ld


def test_등록명부_도장_3종과_등록상세_전화버튼_규칙이_작동한다(web):
    # 1) 명부 내 정확 일치 미확인 — 부산 AI 1위 KESCO (전국 명부에 KESCO 없음)
    home = web.get("/").text
    assert 'data-registry-stamp="not_found"' in home
    assert "[명부 내 정확 일치 미확인]" in home
    assert "전기공사업법 등록번호 직접 확인 권장" in home
    assert 'data-source="national_electrical"' in home
    assert "https://www.data.go.kr/data/15157295/fileData.do" in home
    assert "data.go.kr 전국 명부" in home
    assert "AI 언급 상위 6곳 중 등록 확인 0곳" in home
    # v8.4 — disabled '전화번호 미확인' 버튼 대신 다음 행동(문의 문구 복사 · 공식 조회처 열기)
    assert 'data-phone-state="none"' in home
    assert 'data-next-kind="not_found"' in home
    assert "등록번호 문의 문구 복사" in home and "공식 조회처 열기" in home
    assert "tel:" not in home
    # 2) 등록 확인 — 대구 대성전기 = 대성전기(주) 대구-00899 (정규화 일치)
    ok = web.get("/slip/daegu/electrical", params={"biz": "daesung-electric"}).text
    assert 'data-registry-stamp="confirmed"' in ok
    assert "[등록 확인]" in ok
    assert "대구-00899" in ok and "대성전기(주)" in ok
    assert "대구광역시 동구 도평로43길" in ok
    assert "2026-08-11" in ok and "정규화 일치" in ok
    assert "AI 언급 상위 6곳 중 등록 확인 1곳" in ok
    assert 'data-source="national_electrical"' in ok
    # 전화번호 없는 대구는 등록 확인이어도 버튼 비활성화
    assert 'data-phone-state="none"' in ok and "tel:" not in ok
    # 3) 대조 불가 — 중개 플랫폼(당근)
    plat = web.get("/slip/daegu/electrical", params={"biz": "danggeun"}).text
    assert 'data-registry-stamp="unverifiable"' in plat
    assert "[대조 불가]" in plat
    assert "중개·매칭 플랫폼" in plat and "당근" in plat
    assert "실제 시공업체 등록번호 별도 확인 필요" in plat
    # 4) 비전기 업종 — 대조 준비 중, 가짜 숫자 없음
    hvac = web.get("/slip/busan/hvac").text
    assert 'data-registry-stamp="pending"' in hvac
    assert "[대조 준비 중]" in hvac
    assert "대조 준비 중" in hvac
    assert "AI 언급 상위" not in re.search(r'data-region-summary>([^<]+)<', hvac).group(1)
    assert not re.search(r"등록 확인 \d+곳", hvac)
    # 5) 광주 공공 명부(전화번호)에서 확인되면 tel: 활성화
    gj = web.get("/", params={"region": "gwangju", "job": "electrical", "bizname": "남광건설 주식회사"}).text
    assert 'data-registry-stamp="confirmed"' in gj
    assert "광주-00031" in gj and "062-232-3111" in gj
    assert 'href="tel:0622323111"' in gj
    assert 'data-phone-state="link"' in gj


def test_등록명부_데이터_섹션마다_data_go_kr_출처와_GenRank_직링크가_인라인으로_있다(web):
    html = web.get("/").text
    hero = html[html.index('id="registry-hero"'):html.index('id="registry-detail"')]
    assert "https://www.data.go.kr/" in hero and "https://www.genrank.com/" in hero
    assert 'target="_blank" rel="noopener"' in hero
    detail = html[html.index('id="registry-detail"'):html.index('id="registry-candidates"')]
    assert "https://www.data.go.kr/" in detail and "https://www.genrank.com/" in detail
    cands = html[html.index('id="registry-candidates"'):html.index('id="registry-search"')]
    assert "https://www.data.go.kr/" in cands and "https://www.genrank.com/" in cands
    # 전체 외부 도메인 링크는 모두 새 탭 + noopener
    for a in re.findall(r'<a\b[^>]*href="https?://[^"]+"[^>]*>', html):
        assert 'target="_blank"' in a and 'rel="noopener"' in a, a
    assert len(re.findall(r'href="https?://', html)) >= 8


def test_질문_카드마다_출처_근거와_발주_전_행동과_확인됨_도장이_있다(web):
    html = web.get("/slip/daegu/electrical?biz=bareun-electric").text
    assert html.count('data-question="') == 3
    for n in (1, 2, 3):
        assert f'data-q-basis="{n}"' in html
        assert f'data-q-action="{n}"' in html
        assert f'data-q-stamp="{n}"' in html
    q_block = html.split('class="q-list"', 1)[1].split("</ol>", 1)[0]
    assert q_block.count("출처 근거") == 3
    assert q_block.count("발주 전 필수 확인") == 3
    assert q_block.count("확인됨") == 3
    assert "약관법 제3조" in q_block or "약관의 규제에 관한 법률 제3조" in q_block
    assert "기상청 기후평년값" in q_block
    assert "전기공사업법" in q_block
    assert "data-source=" in q_block and "https://" in q_block
    # 질문 2번은 이 도시·계절 긴급도에 맞는 행동을 쓴다(대구 12월 = 동절기)
    assert "대구 당일 출장" in q_block


def test_바로_쓰고_다시_찾아올_이유가_영수증_상단과_하단에_있다(web):
    html = web.get("/").text
    assert html.count('data-reuse="top"') == 1 and html.count('data-reuse="bottom"') == 1
    blocks = re.findall(r'<p class="receipt-reuse[^"]*" data-reuse="(?:top|bottom)">(.*?)</p>', html, re.S)
    assert len(blocks) == 2
    for b in blocks:
        assert "전화 후 1초 견적 기록" in b
        assert "다음 고장·다음 분기(2027-01-04)" in b
        assert "가격·AI 추천 변화 자동 비교" in b
        assert ".ics" in b
    # 상단 스트립은 등록명부 hero보다 위, 하단 스트립은 참고 근거보다 아래
    assert html.index('data-reuse="top"') < html.index('id="registry-hero"')
    assert html.index('data-reuse="bottom"') > html.index("receipt-consensus-detail")
    # ICS API가 실제로 2027-01-04 일정을 준다
    ics = web.get("/api/slips/busan/electrical.ics", params={"biz": "kesco"}).text
    assert "DTSTART:20270104T000000Z" in ics


def test_플랫폼_편중률_계산이_응답값으로_검증된다(web):
    # busan/electrical fixture: 상위 6곳 = KESCO, 우일이엔씨, 에디슨이앤씨, 미소, 하은전기공사, 숨고 → 중개앱 2/6 = 33.3%
    client = FixtureClient(clock=lambda: NOW)
    from sixeyes.insight.callslip import SLIP_JOBS, load_regions_metros, load_call_slip_source

    regions, _ = load_regions_metros(client, dynamic=False)
    busan = next(r for r in regions if r["slug"] == "busan")
    job = SLIP_JOBS[0]
    res = load_call_slip_source(client, busan, job)
    skew = discovery_engine.platform_skew(res["spot"])
    assert skew["topN"] == 6 and skew["platformCount"] == 2
    assert skew["slotShare"] == 33.3
    assert skew["platformNames"] == ["미소", "숨고"]
    assert skew["firstPickPlatformCount"] == 2 and skew["firstPickShare"] == 33.3
    assert skew["hidden"]["name"] in {"에디슨이앤씨", "우일이엔씨"}
    assert "AI가 덜 비춘 직영 후보" in skew["hidden"]["statement"]
    # daegu/electrical: 상위 6곳 중 당근·미소·숨고 3곳 = 50%
    daegu = next(r for r in regions if r["slug"] == "daegu")
    skew_dg = discovery_engine.platform_skew(load_call_slip_source(client, daegu, job)["spot"])
    assert skew_dg["platformCount"] == 3 and skew_dg["slotShare"] == 50.0


# ============================================================================
# 3. v7.2 — UUID → entities[] 실명 복원 · 미발행(gwangju/plumbing) UI
# ============================================================================
def test_v7_2_최상위_entities로_UUID_entity_id를_실제_업체명으로_복원한다():
    app = create_app(
        Settings(api_key="grk_test_v8_uuid_1234567890", mode="live"),
        client=UUIDLiveClient(clock=lambda: NOW),
        clock=lambda: NOW,
    )
    web = TestClient(app)  # 프리워밍 없이(lifespan 미실행) 요청 시점 계산
    html = web.get("/slip/busan/electrical", params={"biz": "busan-jeil-giwa"}).text
    assert "부산제일기와" in html and "숨고" in html
    assert 'data-biz-name="부산제일기와"' in html
    # UUID raw 문자열은 HTML 어디에도 노출되지 않는다
    for uuid in (UUID_BUSAN, UUID_SOOMGO, UUID_ORPHAN):
        assert uuid not in html
    assert "aaaaaaaa-" not in html
    # 이름·slug가 없는 고아 UUID는 UUID 대신 안전 라벨
    assert "업체명 미확인" in html
    # 후보 패드에도 실명이 복원된다
    assert "부산제일기와" in html.split('id="pad-candidates"', 1)[1]

    payload = web.get("/api/slips/busan/electrical.json", params={"biz": "busan-jeil-giwa"}).json()
    assert payload["business"]["name"] == "부산제일기와"
    assert payload["business"]["slug"] == "busan-jeil-giwa"
    assert UUID_BUSAN not in json.dumps(payload, ensure_ascii=False)
    assert UUID_ORPHAN not in json.dumps(payload, ensure_ascii=False)
    # live 응답의 지역 ID가 fx-라서(v7.1) 영구 캐시는 되지 않지만 LIVE로 렌더된다
    assert "LIVE · GenRank.com API v2" in html
    assert "DEMO FALLBACK" not in html


def test_v7_2_live_미발행_전기공사_조합은_가짜_데이터_대신_미발행_안내_UI를_보여준다():
    """v7.2 미발행 UI 보존 — v8.3부터 비전기 업종은 pending으로 먼저 단락되므로 전기공사 조합으로 검증."""
    app = create_app(
        Settings(api_key="grk_test_v8_unpub_1234567890", mode="live"),
        client=UnpublishedGwangjuElectricalClient(clock=lambda: NOW),
        clock=lambda: NOW,
    )
    web = TestClient(app)
    resp = web.get("/slip/gwangju/electrical")
    assert resp.status_code == 200
    html = resp.text
    assert 'data-empty-kind="unpublished"' in html and 'data-state="unpublished"' in html
    assert "[미발행 · 실측 없음]" in html
    assert "광주 · 전기공사/수리는 아직 발행되지 않았습니다" in html
    assert "숫자가 없는 칸을 그럴듯한 값으로 채우지 않고" in html
    # 가짜 수치·업체명·합의 카운트 0건
    assert 'data-consensus="' not in html
    assert 'data-surface="' not in html
    # 대안 액션: 같은 도시 다른 항목 3개 + 다른 도시 같은 항목 3개 + 전체 확인증
    for job in ("hvac", "plumbing", "facility"):
        assert f'href="/?region=gwangju&job={job}"' in html
    for slug in ("busan", "daegu", "daejeon"):
        assert f'href="/?region={slug}&job=electrical"' in html
    assert 'data-alt="home"' in html
    # 첫 화면 쿼리로도 같은 미발행 안내
    home = web.get("/", params={"region": "gwangju", "job": "electrical"})
    assert home.status_code == 200 and 'data-empty-kind="unpublished"' in home.text
    assert "미발행" in re.search(r"<title>([^<]+)</title>", home.text).group(1)
    # JSON은 503 + 슬립 없음
    j = web.get("/api/slips/gwangju/electrical.json")
    assert j.status_code == 503 and j.json()["error"] == "slip_unavailable"
    # 다른 조합(busan/electrical)은 정상 LIVE 영수증
    ok = web.get("/slip/busan/electrical").text
    assert 'id="callslip-receipt"' in ok and 'data-empty-kind="unpublished"' not in ok
    assert "LIVE · GenRank.com API v2" in ok
    # v8.3: 비전기 업종 gwangju/plumbing은 API 호출 없이 `대조 준비 중`(pending)으로 단락
    pend = web.get("/slip/gwangju/plumbing").text
    assert 'data-empty-kind="pending"' in pend and "대조 준비 중" in pend
    assert "예시 배관업체" not in pend


def test_v7_2_빈_question_목록도_미발행으로_처리한다():
    app = create_app(
        Settings(api_key="grk_test_v8_empty_1234567890", mode="live"),
        client=EmptyQuestionsClient(clock=lambda: NOW),
        clock=lambda: NOW,
    )
    html = TestClient(app).get("/slip/gwangju/electrical").text
    assert 'data-empty-kind="unpublished"' in html and "[미발행 · 실측 없음]" in html


# ============================================================================
# 4. v7.1 — fx- 미캐시 · fallback 60초 TTL · 4대 광역시 고정
# ============================================================================
def test_v7_1_live_오류_fallback은_60초_TTL만_캐시하고_복구되면_즉시_live로_전환한다():
    now = [datetime(2026, 12, 23, 10, 0, tzinfo=KST)]
    client = RecoveringClient(clock=lambda: now[0])
    app = create_app(
        Settings(api_key="grk_test_v8_ttl_1234567890", mode="live"),
        client=client,
        clock=lambda: now[0],
    )
    web = TestClient(app)  # lifespan 미실행 → 프리워밍 없음
    r1 = web.get("/").text
    assert "DEMO FALLBACK" in r1 and "live 실측 응답 없음" in r1 and 'id="callslip-receipt"' in r1
    entry = next(iter(app.state.slip_cache.values()))
    assert entry["status"] == "fallback"
    assert entry["expires_at"] == now[0] + timedelta(seconds=60)
    calls_after_first = client.question_calls

    # 복구됐지만 60초 TTL 안이라 아직 fallback 캐시를 쓴다(추가 호출 없음)
    client.fail = False
    now[0] += timedelta(seconds=30)
    r2 = web.get("/").text
    assert "DEMO FALLBACK" in r2
    assert client.question_calls == calls_after_first

    # 61초 경과 → 캐시 만료 → 다시 조회해 LIVE로 전환
    now[0] += timedelta(seconds=31)
    r3 = web.get("/").text
    assert "LIVE · GenRank.com API v2" in r3
    assert "DEMO FALLBACK" not in r3
    assert client.question_calls > calls_after_first
    entry2 = next(iter(app.state.slip_cache.values()))
    assert entry2["status"] == "ok"


def test_v7_1_fx_접두사_ID는_live_캐시에_영구_저장하지_않는다():
    now = [datetime(2026, 12, 23, 10, 0, tzinfo=KST)]
    client = CountingLiveFixtureClient(clock=lambda: now[0])
    app = create_app(
        Settings(api_key="grk_test_v8_fx_1234567890", mode="live"),
        client=client,
        clock=lambda: now[0],
    )
    web = TestClient(app)
    html = web.get("/").text
    assert "LIVE · GenRank.com API v2" in html
    entry = next(iter(app.state.slip_cache.values()))
    # live 클라이언트가 fx- ID를 돌려줬다면: 영구 캐시 금지(expires_at 있음 · 60초) + fixtureIds 표시
    assert entry.get("fixtureIds") is True
    assert entry["expires_at"] == now[0] + timedelta(seconds=60)
    calls = client.question_calls
    # 60초 안에는 캐시 사용
    now[0] += timedelta(seconds=30)
    web.get("/")
    assert client.question_calls == calls
    # 61초 뒤에는 다시 조회
    now[0] += timedelta(seconds=31)
    web.get("/")
    assert client.question_calls > calls


def test_v7_1_지역_선택기는_live에서도_4대_광역시_고정이다():
    app = create_app(
        Settings(api_key="grk_test_v8_metro_1234567890", mode="live"),
        client=ExtraMetroClient(clock=lambda: NOW),
        clock=lambda: NOW,
    )
    web = TestClient(app)
    html = web.get("/").text
    assert html.count('data-pick="region"') == 4
    for slug in ("busan", "daegu", "daejeon", "gwangju"):
        assert f'data-pick="region" data-value="{slug}"' in html
    assert "서울" not in html
    health = web.get("/api/health").json()
    assert health["callslip"]["regionsFixed"] == ["busan", "daegu", "daejeon", "gwangju"]
    assert health["callslip"]["fallbackTtlSeconds"] == 60
    assert "v7.1-fallback-ttl-60s" in health["callslip"]["hotfixes"]
    assert "v7.2-entities-uuid-restore" in health["callslip"]["hotfixes"]
    assert "v7.2-unpublished-gwangju-plumbing" in health["callslip"]["hotfixes"]
    assert health["appVersion"] == "v12.0"


# ============================================================================
# 5. 모바일 완성도 근거 — CSS 토큰 · 실측 JSON · v8 스크린샷
# ============================================================================
def test_callslip_css_최상단에_디자인_토큰_명세가_있다():
    css = _read("sixeyes/web/static/callslip.css")
    top = "\n".join(css.splitlines()[:24])
    assert "DESIGN TOKENS" in top
    assert "WCAG AA" in top and "4.5:1" in top
    assert "8 / 16 / 24 / 32px" in top
    assert "13px" in top and "12px 이하 금지" in top
    assert "44" in top and "44×44" in top.replace(" ", "")
    assert "375×812" in top and "390×844" in top and "1280×900" in top
    assert "16px" in top and "1.55" in top
    # AA 미달 색 제거 확인
    assert "#77736a" not in css and "#9a9589" not in css
    assert "min-height: 44px" in css
    assert "grid-template-columns: 1fr 1fr" in css
    # 화면용 폰트 13px 미만 없음 (0.75/0.76/0.78/0.8rem = 12px 이하 금지)
    for small in ("font-size: 0.75rem", "font-size: 0.76rem", "font-size: 0.78rem", "font-size: 0.8rem"):
        assert small not in css, small
    # 4타일 KPI·지도·그라디언트 금지 유지
    assert "repeat(4" not in css
    assert "linear-gradient" not in css
    assert css.count("radial-gradient") <= 2 and ".og-bulb-glow" in css


def test_mobile_audit_실측_JSON이_세_뷰포트에서_기준을_통과한다():
    path = PROJECT_ROOT / "docs/mobile_audit.json"
    assert path.exists(), "docs/mobile_audit.json 필요(Playwright 실측)"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data.get("schema") == "callslip.mobile_audit/v2" and data.get("appVersion") == "v12.0"
    vps = data["viewports"]
    assert set(vps) >= {"375x812", "390x844", "1280x800"}
    for name in ("375x812", "390x844", "1280x800"):
        v = vps[name]
        assert v["overflowPx"] == 0, (name, v["overflowPx"])
        assert v["minTouchHeightPx"] >= 44, (name, v["minTouchHeightPx"])
        assert v["touchTargetsBelow44"] == 0, (name, v["touchTargetsBelow44"])
        assert v["bodyFontSizePx"] >= 16
        assert v["bodyLineHeightPx"] >= 24
        # 모든 텍스트 쌍이 WCAG AA ≥4.5:1
        assert v["minContrastRatio"] >= 4.5, (name, v["minContrastRatio"])
        assert v["contrastPairs"] and all(p["ratio"] >= 4.5 for p in v["contrastPairs"])
        assert v["pages"], name
        for page in v["pages"]:
            assert page["overflowPx"] == 0
            assert page["consoleErrors"] == []
            assert page["touchTargetsBelow44"] == 0


def test_v8_스크린샷_6장이_실제_PNG로_있다():
    for name in (
        "v8_mobile_375.png",
        "v8_mobile_390.png",
        "v8_desktop_home.png",
        "v8_desktop_slip.png",
        "v8_fallback_states.png",
        "v8_print_preview.png",
    ):
        f = PROJECT_ROOT / "docs/screenshots" / name
        assert f.exists(), name
        assert f.stat().st_size > 10_000, name
        assert f.read_bytes().startswith(b"\x89PNG"), name


# ============================================================================
# 6. 잔여 +3.5점 — README 실출력 title/meta · 주소 표 · 상태 안내 · 인라인 링크
# ============================================================================
def test_README에_실제_출력_title_meta_샘플과_주소_표가_있다(web):
    readme = _read("README.md")
    s3 = readme.index("## 실출력 `<title>`")
    top = readme[s3:readme.index("\n## ", s3 + 5)]
    routes = [
        "/",
        "/slip/daegu/electrical?biz=daesung-electric",
        "/b/services-home-electrical/wool-enc",
        "/q/home-electrical-best-commercial-electrical-2",
        "/c/services-home-electrical",
    ]
    titles = []
    for route in routes:
        html = web.get(route).text
        t = re.search(r"<title>([^<]+)</title>", html).group(1)
        titles.append(t)
        plain = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&#x27;", "'").replace("&quot;", '"')
        # v8.3 — README 표는 실행 시점 실측 요약 숫자(등록 확인 N곳)를 `…`로 생략한 앞부분을 싣는다
        headline = plain.split(" · AI 언급 상위")[0]
        assert headline in top, (route, headline)
    # <meta name="description"> 실출력(앞 40자)도 README 1~40줄 표에 있다
    for route in routes:
        html = web.get(route).text
        d = re.search(r'<meta name="description" content="([^"]+)"', html).group(1)
        d = d.replace("&amp;", "&").replace("&quot;", '"').replace("&#x27;", "'").replace("&lt;", "<").replace("&gt;", ">")
        assert d[:40] in top, route
    for needle in ("/b/{category}/{entity}", "/q/{slug}", "/c/{category}", "/slip/{region}/{job}", "<title>", 'name="description"', "실출력"):
        assert needle in top, needle


def test_README에_모바일_실측_표와_등록명부_대조_설명이_있다():
    readme = _read("README.md")
    for needle in (
        "AI 추천 × 전기공사업 등록 명부 어긋남 영수증",
        "data.go.kr", "15157295", "15043913", "22,181행", "727행", "2026-08-11", "2025-10-31",
        "부산·대구·대전", "전화번호", "정규화 일치", "등록 확인", "명부 내 정확 일치 미확인", "대조 불가", "대조 준비 중",
        "app/registry.py", "data/registry_electrical.csv.gz", "data/registry_sources.json",
        "docs/mobile_audit.json", "375×812", "390×844", "1280×900", "44px", "WCAG AA", "8px 배수",
        "v8_registry_mobile_390.png", "v8_registry_mobile_375.png", "v8_registry_desktop_home.png", "v8_registry_principles.png",
        "/principles", "gwangju/plumbing", "미발행", "/resilience",
        "v7.1", "v7.2", "fx-", "60초", "entities[]",
        "app/domain_data.py", "app/discovery.py", "data/external_sources.json",
        "기상청", "1991~2020", "공정거래위원회", "한국소비자원", "전기공사업법", "부가가치세법 제32조",
        "중개 플랫폼", "Hidden Direct Contractor", "Intent Gap",
    ):
        assert needle in readme, needle


def test_첫_화면_하단에_상태_안내_링크가_있고_resilience에_5개_상태가_있다(web):
    html = web.get("/").text
    assert 'data-status-links' in html
    for anchor in ("/resilience#empty", "/resilience#slow", "/resilience#rate-limit", "/resilience#server-error", "/resilience#unpublished"):
        assert anchor in html
    res = web.get("/resilience")
    assert res.status_code == 200
    r = res.text
    for needle in (
        'id="empty"', 'id="slow"', 'id="rate-limit"', 'id="server-error"', 'id="unpublished"',
        "미발행", "data-empty-kind=\"unpublished\"", "gwangju/plumbing", "현재 AI 답변을 다시 불러오는 중",
        "조회 중…", "Retry-After: 60", "FALLBACK_TTL_SECONDS = 60", "/static/callslip.css",
    ):
        assert needle in r, needle


def test_미리보기_문서와_제출설명이_v8_registry를_설명한다():
    desc = _read("SUBMISSION_DESCRIPTION_2000.md") + _read("README.md")
    assert len(_read("SUBMISSION_DESCRIPTION_2000.md")) <= 2000
    for needle in (
        "CallSlip", "AI 추천 × 전기공사업 등록 명부 어긋남 영수증", "data.go.kr", "22,181", "727",
        "등록 확인", "명부 내 정확 일치 미확인", "대조 불가", "대조 준비 중", "전화번호 미확인",
        "기상청", "공정거래위원회", "중개", "2026-52", "SHdl_placeholder",
    ):
        if needle == "SHdl_placeholder":
            continue
        assert needle in desc, needle
    audit = _read("FINAL_QA_AUDIT.md")
    assert "v8" in audit and "CallSlip" in audit and "등록 명부" in audit
    ver = _read("docs/VERIFICATION.md")
    assert "v8" in ver and "mobile_audit.json" in ver and "passed" in ver
    arch = _read("docs/ARCHITECTURE.md")
    assert "domain_data.py" in arch and "discovery.py" in arch
    assert "app/registry.py" in arch and "registry_electrical.csv.gz" in arch
