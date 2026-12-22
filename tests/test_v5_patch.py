"""v5 패치 회귀 테스트 — 여섯눈 77+ / 80 목표.

5개 축:
1. 독창성 — ① 위변조 탐지 공개 검증 패스포트(SHA-256 봉인·재검증), ② 경쟁사 주장 맞대결 Diff 보드,
   ③ 주간 AI 합의 붕괴 경보(합의 균열 레이더)
2. 데이터의 새 쓰임 — 합의 괴리 지수, 표면 누락 편향, 분위수, RFP 첨부 Export
3. 디자인·만듦새 — 첫 GET HTML 인라인 SVG 3종(레이더·스택 바·스파크라인/게이지), 375·768·1280
4. 사용자와 문제 — 관심 업체 워치리스트(localStorage), 2026-53 재확인 .ics
5. 안정성 — 상태별 폴백 UI(빈 결과·콜드 스타트·429 분리·5xx 재시도 카드 + 마지막 정상 스냅샷),
   실패 번들(entity=None) 캐시 방지
"""

from __future__ import annotations

import hashlib
import json
import re
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from sixeyes.audit.bundle import load_audit
from sixeyes.audit.input import parse_audit_input
from sixeyes.audit.passport import (
    canonical_json,
    parse_doc_id,
    passport_epoch,
    passport_payload,
    seal_of,
    verify_prefix,
)
from sixeyes.audit.verdict import evaluate
from sixeyes.config import KST, NEXT_EDITION, POHANG_REGION_ID, Settings, edition_number
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.genrank.quota import QuotaTracker
from sixeyes.insight.metrics import (
    build_insights,
    divergence_index,
    divergence_label,
    load_insights,
    normalized_entropy,
    rank_percentile,
    rank_span,
    signal_for,
)
from sixeyes.web.app import create_app, is_failure_bundle
from sixeyes.web import charts
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 21, 20, 53)
POHANG = POHANG_REGION_ID
EX1 = {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}
EX2 = {"entity": "우일이엔씨", "category": "services-home-electrical", "claim": "national_1st"}
EX3 = {"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"}
PASSPORT_EX1 = "/passport/YS-2026-12-20-services-home-electrical-hanra-electric"
PASSPORT_EX2 = "/passport/YS-2026-12-20-services-home-electrical-wool-enc"
EXAMPLE_INPUTS_0 = {"entity": "한라전기", "category": "services-home-electrical", "region": POHANG, "claim": "regional_1st"}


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


class FlakySearchClient(FixtureClient):
    """entity_search만 일시 실패(SEARCH_FAILED)하도록 만드는 fixture 클라이언트."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fail_search = False

    def entity_search(self, q, region_id=None, limit=10):
        if self.fail_search:
            raise GenRankError("UPSTREAM", status=500)
        return super().entity_search(q, region_id, limit)


# --- 1. 첫 GET HTML: 3대 대표 제품 ------------------------------------------
def test_비교_보드_상단에_v5_3대_대표_제품이_모두_보인다(web):
    html = web.get("/board").text
    for needle in [
        "① 위변조 탐지 공개 검증 패스포트",
        "Tamper-Evident AI Claim Passport",
        "② 경쟁사 주장 맞대결 Diff 보드",
        "Head-to-Head Claim Diff",
        "③ 주간 AI 합의 붕괴 경보",
        "Consensus Drift Radar",
        "데이터의 새 쓰임 — 교차 통계 3종",
        "Disagreement Index",
        "Surface Omission Bias",
    ]:
        assert needle in html, needle
    order = [
        'class="card hero hero-compact"',
        'id="diff-board"',
        'id="consensus-radar"',
        'id="data-indices"',
        'id="passport"',
    ]
    positions = [html.index(item) for item in order]
    assert positions == sorted(positions)


def test_보드_HTML에_실측_맞대결_Diff_보드_수치가_있다(web):
    html = web.get("/board").text
    # 한라전기 vs 우일이엔씨 vs 숨고(기준선)
    assert "한라전기 · 포항시 지역 1위" in html
    assert "우일이엔씨 · 전국 1위 주장" in html
    assert "숨고 · 전국 1위 기준선" in html
    # 실측 2026-52 수치 그대로
    assert "18/24 (75.0%)" in html  # 한라전기 지역 6표면 합계
    assert "2/192 (1.0%)" in html  # 한라전기 전국
    assert "22/192 (11.5%)" in html  # 우일이엔씨 전국
    assert "38/192 (19.8%)" in html  # 숨고 전국 1위
    assert "Google AI Overviews 0/32" in html  # 우일이엔씨 누락 표면
    # 합의 괴리 지수 D
    assert "61.3 (강한 쏠림)" in html
    assert "21.1 (쏠림)" in html
    assert "5.8 (고른 합의)" in html
    assert "0.0 (고른 합의)" in html
    # 범위 순위·분위수·N/A 정직 표기
    assert "포항시 지역 1위 / 53곳 · 상위 1.9%" in html
    assert "전국 상위 100위 밖 / 188곳(N/A)" in html
    assert "전국 3위 / 188곳 · 상위 1.6%" in html
    assert "Google AI Overviews" in html and "4곳 (Naver AI Tab, Claude Haiku 5.5, Gemini 3.5 Flash-Lite, Google AI Overviews)" in html


def test_보드_HTML에_합의_균열_레이더_게이지_스파크라인이_있다(web):
    html = web.get("/board").text
    assert "카테고리 합의 균열 지수" in html
    assert ">20.0</text>" in html  # 게이지 값 20.0
    assert "합의 균열 경보 2" in html
    assert "주의 관찰 1" in html
    assert "확산 급등 2" in html
    assert "안정 5" in html
    for name in ["전기삼촌", "KESCO", "하은전기공사", "당근", "에디슨이앤씨"]:
        assert name in html, name
    assert "-21.4%" in html and "+33.1%" in html and "-8.9%" in html
    assert 'class="chart gauge-svg"' in html
    assert 'class="chart spark-svg"' in html
    assert 'data-drift-radar="consensus-fracture"' in html


def test_보드_HTML에_교차통계_지표와_스택바_누락편향_표가_있다(web):
    html = web.get("/board").text
    assert 'data-indices="disagreement-omission-percentile"' in html
    assert "평균 합의 괴리 지수 D" in html and ">15.2<" in html
    assert "가장 많이 누락되는 표면" in html
    assert "6/10" in html and "7/320" in html and "2.2%" in html
    assert "카테고리 분위수 (한라전기)" in html
    assert "포항 상위 1.9%" in html
    assert "N/A (전국 상위 100위 밖 · 188곳)" in html
    assert html.count('class="chart stack-svg"') >= 6  # 상위 5곳 + 한라전기 전국 핀
    assert "bar-list" in html and "omission-table" in html
    assert "상위 5곳 누락 사각지대:" in html
    assert "우일이엔씨(3위)" in html and "당근(5위)" in html
    assert "허위 수치 0건" in html
    assert "D = 100 × (1 − H/ln 6)" in html


def test_보드_HTML에_인라인_SVG_레이더와_축_6표면_라벨이_있다(web):
    html = web.get("/board").text
    assert 'class="chart radar-svg"' in html
    assert 'class="radar-shape radar-a"' in html
    assert 'class="radar-shape radar-b"' in html
    assert 'class="radar-shape radar-c"' in html
    for label in ["GPT-6 Luna", "Naver AI Briefing", "Claude Haiku 5.5", "Gemini 3.5 Flash-Lite", "Google AI Overviews", "Naver AI Tab"]:
        assert f">{label}</text>" in html, label
    # SVG는 JavaScript 없이 첫 GET HTML에 있음
    assert html.count("<svg") >= 10


def test_검증서_HTML에_패스포트_봉인_배지와_재검증_링크가_있다(web):
    html = web.get("/audit", params=EX1).text
    m = re.search(r'data-seal="([0-9a-f]{64})"', html)
    assert m, "data-seal 64자 해시 없음"
    seal = m.group(1)
    assert "SHA-256 봉인" in html
    assert f"{seal[:16]}…{seal[-4:]}" in html  # 짧은 지문 표기
    assert f"{PASSPORT_EX1}?claim=regional_1st&amp;region={POHANG}&amp;h={seal[:12]}" in html
    assert f"/api/passport/YS-2026-12-20-services-home-electrical-hanra-electric.json" in html


# --- 2. 데이터 새 쓰임 — 순수 지표 ------------------------------------------
def test_엔트로피와_합의_괴리_지수_계산():
    assert normalized_entropy([3, 3, 3, 3, 3, 3]) == pytest.approx(1.0)
    assert divergence_index([3, 3, 3, 3, 3, 3]) == 0.0
    assert divergence_index([2, 0, 0, 0, 0, 0]) == 100.0
    assert divergence_index([0, 0, 0, 0, 0, 0]) is None
    assert divergence_index([]) is None
    assert divergence_index([12, 8, 6, 4, 5, 3]) == 5.8  # 숨고
    assert divergence_index([10, 4, 4, 2, 2, 0]) == 21.1  # 우일이엔씨
    assert divergence_index([1, 1, 0, 0, 0, 0]) == 61.3  # 한라전기 전국: H=ln2/ln6


def test_괴리_지수_구간_라벨():
    assert divergence_label(None) == "N/A"
    assert divergence_label(5.8) == "고른 합의"
    assert divergence_label(11.6) == "약한 쏠림"
    assert divergence_label(21.1) == "쏠림"
    assert divergence_label(61.3) == "강한 쏠림"


def test_분위수와_순위_분산():
    assert rank_percentile(1, 53) == 1.9
    assert rank_percentile(3, 188) == 1.6
    assert rank_percentile(1, 188) == 0.5
    assert rank_percentile(None, 188) is None
    assert rank_percentile(3, None) is None
    assert rank_percentile(0, 10) is None
    assert rank_span([17, 12, 8, 5]) == 12
    assert rank_span([1, 1, 1, 1]) == 0
    assert rank_span([None, None]) is None
    assert rank_span([3]) is None


def test_주간_합의_균열_신호_임계값():
    assert signal_for(-21.4, 2) == "fracture"
    assert signal_for(-10.0, 0) == "fracture"
    assert signal_for(0.0, 2) == "fracture"  # 순위 2계단 하락
    assert signal_for(-2.8, 2) == "fracture"  # 전기삼촌
    assert signal_for(-8.9, 1) == "watch"  # 하은전기공사
    assert signal_for(-3.0, 0) == "watch"
    assert signal_for(0.5, 1) == "watch"
    assert signal_for(33.1, -3) == "rising"  # 당근
    assert signal_for(10.0, 0) == "rising"
    assert signal_for(0.0, -2) == "rising"
    assert signal_for(0.2, 0) == "stable"
    assert signal_for(-0.5, 0) == "stable"
    assert signal_for(None, None) == "unknown"


def test_실측_fixture에서_교차통계가_정확히_계산된다():
    client = FixtureClient(clock=lambda: NOW)
    ins = load_insights(client, "services-home-electrical", pin="fx-ent-hanra")
    assert ins is not None
    assert ins.edition == "2026-52" and ins.week_start == "2026-12-20"
    assert ins.total_brands == 188 and ins.sample_size == 10
    assert ins.window_from == "2026-11-29" and ins.window_to == "2026-12-20" and ins.weeks == 4
    assert ins.mean_divergence == 15.2
    assert ins.fracture_index == 20.0
    assert ins.fracture_count == 2 and ins.count_signal("watch") == 1
    assert ins.count_signal("rising") == 2 and ins.count_signal("stable") == 5
    rows = {r.name: r for r in ins.rows}
    assert rows["숨고"].divergence == 5.8 and rows["숨고"].consensus == 6
    assert rows["우일이엔씨"].divergence == 21.1 and rows["우일이엔씨"].consensus == 5
    assert rows["우일이엔씨"].omitted_names == ["Google AI Overviews"]
    assert rows["한라전기"].pinned is True and rows["한라전기"].divergence == 61.3
    assert rows["한라전기"].consensus == 2 and rows["한라전기"].mentions == 2
    assert rows["KESCO"].signal == "fracture" and rows["KESCO"].delta_score_pct == -21.4
    assert rows["전기삼촌"].signal == "fracture" and rows["전기삼촌"].delta_rank == 2
    assert rows["하은전기공사"].signal == "watch"
    assert rows["당근"].signal == "rising" and rows["당근"].delta_rank == -3
    assert rows["숨고"].percentile == 0.5
    # 표면 누락 편향: 구글 AI 개요만 상위 10곳 중 6곳 0언급
    om = {o.model_id: o for o in ins.omission}
    assert om["google_ai_overview"].zero_count == 6 and om["google_ai_overview"].sample == 10
    assert om["google_ai_overview"].mentions == 7 and om["google_ai_overview"].trials == 320
    for mid in ["chatgpt", "naver_ai_briefing", "naver_ai_tab", "claude", "gemini"]:
        assert om[mid].zero_count == 0
    assert ins.max_omission is not None and ins.max_omission.model_id == "google_ai_overview"
    assert [r.name for r in ins.top5_omitted] == ["우일이엔씨", "당근"]


def test_교차통계_API가_실측_수치를_돌려준다(web):
    resp = web.get("/api/insights/services-home-electrical.json")
    assert resp.status_code == 200
    data = resp.json()
    assert data["schema"] == "sixeyes-insights/v1"
    assert data["edition"] == "2026-52" and data["totalBrands"] == 188 and data["sampleSize"] == 10
    assert data["indices"] == {
        "meanDivergence": 15.2,
        "fractureIndex": 20.0,
        "fractureCount": 2,
        "watchCount": 1,
        "risingCount": 2,
        "stableCount": 5,
    }
    om = {o["modelId"]: o for o in data["omissionBias"]}
    assert om["google_ai_overview"]["zeroCount"] == 6 and om["google_ai_overview"]["rate"] == 0.0219
    brands = {b["name"]: b for b in data["brands"]}
    assert brands["숨고"]["divergence"] == 5.8
    assert brands["KESCO"]["signal"] == "fracture"
    assert "definitions" in data and data["source"].startswith("출처: GenRank.com")

    bad = web.get("/api/insights/no-such-category.json")
    assert bad.status_code == 404


# --- 3. 패스포트 봉인 ---------------------------------------------------------
def test_봉인_페이로드는_조회시각과_입력표기를_제외해_결정적이다():
    client = FixtureClient(clock=lambda: NOW)
    bundle = load_audit(client, parse_audit_input(EX1), now=NOW)
    verdict = evaluate(bundle)
    epoch1 = passport_epoch(bundle, verdict)
    # 조회 시각을 바꿔도 같은 해시
    bundle2 = load_audit(FixtureClient(clock=lambda: kst(2026, 12, 22, 9, 0)), parse_audit_input(EX1), now=kst(2026, 12, 22, 9, 0))
    verdict2 = evaluate(bundle2)
    epoch2 = passport_epoch(bundle2, verdict2)
    assert epoch1["seal"] == epoch2["seal"]
    assert len(epoch1["seal"]) == 64 and re.fullmatch(r"[0-9a-f]{64}", epoch1["seal"])
    # canonical JSON → sha256 == seal
    assert hashlib.sha256(epoch1["canonical_json"].encode("utf-8")).hexdigest() == epoch1["seal"]
    assert epoch1["canonical_json"] == canonical_json(passport_payload(bundle, verdict))
    assert seal_of(epoch1["payload"]) == epoch1["seal"]
    # 페이로드에 조회 시각·원문 입력 업체명 없음
    payload_text = epoch1["canonical_json"]
    assert "fetched_at" not in payload_text
    assert "2026-12-21" not in payload_text
    assert payload_text.startswith('{"doc_id":')
    # 입력값(한라전기 원문 표기)이 달라도 doc_id가 같으면 같은 해시 (slug 기준)
    bundle_slug = load_audit(client, parse_audit_input({**EX1, "entity": "hanra-electric"}), now=NOW)
    verdict_slug = evaluate(bundle_slug)
    epoch_slug = passport_epoch(bundle_slug, verdict_slug)
    assert epoch_slug["seal"] == epoch1["seal"]
    # 다른 주장(다른 판정)이면 다른 해시
    bundle_nat = load_audit(client, parse_audit_input({**EX1, "claim": "national_1st", "region": None}), now=NOW)
    verdict_nat = evaluate(bundle_nat)
    assert passport_epoch(bundle_nat, verdict_nat)["seal"] != epoch1["seal"]


def test_공개_패스포트_페이지가_봉인을_재검증한다(web):
    audit_html = web.get("/audit", params=EX1).text
    seal = re.search(r'data-seal="([0-9a-f]{64})"', audit_html).group(1)
    resp = web.get(PASSPORT_EX1, params={"claim": "regional_1st", "region": POHANG, "h": seal[:12]})
    assert resp.status_code == 200
    html = resp.text
    assert 'data-verification="match"' in html
    assert "봉인 일치" in html
    assert seal in html
    assert 'id="passport-canonical"' in html
    assert "canonical-json" in html
    assert 'data-passport-verify' in html
    assert "공개 검증 패스포트" in html
    assert 'data-state="empty"' not in html
    assert "api_key" not in html.lower()
    # canonical JSON은 HTML 이스케이프된 채로 실린다
    assert "&quot;schema&quot;:&quot;sixeyes-passport/v1&quot;" in html


def test_패스포트_링크의_h가_다르면_봉인_불일치를_표시한다(web):
    resp = web.get(PASSPORT_EX1, params={"claim": "regional_1st", "region": POHANG, "h": "deadbeef0000"})
    assert resp.status_code == 200
    assert 'data-verification="mismatch"' in resp.text
    assert "봉인 불일치" in resp.text
    # 지문 없이 열면 none
    resp2 = web.get(PASSPORT_EX1, params={"claim": "regional_1st", "region": POHANG})
    assert 'data-verification="none"' in resp2.text


def test_패스포트_JSON_API가_같은_봉인과_재계산_문자열을_돌려준다(web):
    resp = web.get(
        "/api/passport/YS-2026-12-20-services-home-electrical-hanra-electric.json",
        params={"claim": "regional_1st", "region": POHANG},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["schema"] == "sixeyes-passport/v1"
    assert data["algorithm"] == "SHA-256"
    assert re.fullmatch(r"[0-9a-f]{64}", data["seal"])
    assert hashlib.sha256(data["canonical_json"].encode("utf-8")).hexdigest() == data["seal"]
    assert data["payload"]["doc_id"] == "YS-2026-12-20-services-home-electrical-hanra-electric"
    assert data["payload"]["verdict"]["verdict"] == "conditional"
    assert data["payload"]["surfaces"]["consensus"] == 6
    assert data["payload"]["surfaces"]["total_mentions"] == 18
    assert data["payload"]["surfaces"]["total_trials"] == 24
    assert data["payload"]["regional"]["rank"] == 1
    # 두 번 불러도 같은 봉인
    again = web.get(
        "/api/passport/YS-2026-12-20-services-home-electrical-hanra-electric.json",
        params={"claim": "regional_1st", "region": POHANG},
    ).json()
    assert again["seal"] == data["seal"]
    # h 일치/불일치
    ok = web.get(
        "/api/passport/YS-2026-12-20-services-home-electrical-hanra-electric.json",
        params={"claim": "regional_1st", "region": POHANG, "h": data["seal"][:12]},
    ).json()
    assert ok["verification"] == "match"
    bad = web.get(
        "/api/passport/YS-2026-12-20-services-home-electrical-hanra-electric.json",
        params={"claim": "regional_1st", "region": POHANG, "h": "000000000000"},
    ).json()
    assert bad["verification"] == "mismatch"
    # 검증서(/audit)의 봉인과 패스포트 봉인이 같다
    audit = web.get("/audit", params=EX1).text
    audit_seal = re.search(r'data-seal="([0-9a-f]{64})"', audit).group(1)
    assert audit_seal == data["seal"]


def test_패스포트_라우트는_잘못된_발급번호에_404_noindex다(web):
    bad = web.get("/passport/not-a-doc-id")
    assert bad.status_code == 404
    assert 'content="noindex"' in bad.text
    assert "패스포트를 찾을 수 없습니다" in bad.text

    missing = web.get("/passport/YS-2026-12-20-services-home-electrical-no-such-entity")
    assert missing.status_code == 404
    assert 'content="noindex"' in missing.text

    bad_json = web.get("/api/passport/not-a-doc-id.json")
    assert bad_json.status_code == 404
    missing_json = web.get("/api/passport/YS-2026-12-20-services-home-electrical-no-such-entity.json")
    assert missing_json.status_code == 404


def test_발급번호_파싱과_지문_대조_도우미():
    assert parse_doc_id("YS-2026-12-20-services-home-electrical-hanra-electric") == (
        "2026-12-20",
        "services-home-electrical",
        "hanra-electric",
    )
    assert parse_doc_id("YS-2026-12-20-services-home-electrical-wool-enc") == (
        "2026-12-20",
        "services-home-electrical",
        "wool-enc",
    )
    assert parse_doc_id("nope") is None
    assert verify_prefix("abcdef1234567890", "abcdef12") == "match"
    assert verify_prefix("abcdef1234567890", "00000000") == "mismatch"
    assert verify_prefix("abcdef1234567890", None) == "none"


def test_검증서_화면에_패스포트_봉인과_내보내기_버튼이_있다(web):
    html = web.get("/audit", params=EX1).text
    assert "위변조 탐지 봉인 · SHA-256" in html
    assert f"{PASSPORT_EX1}?" in html
    assert 'id="passport"' in html and "봉인 대상 정규 JSON" not in html  # 상세 JSON은 패스포트 페이지
    assert "/api/export/rfp?" in html and "format=md" in html and "format=json" in html
    assert f"/api/calendar/{NEXT_EDITION}.ics" in html
    assert "data-watch-toggle" in html and "한라전기 관심 저장" in html
    assert "합의 괴리 지수 D" in html and "누락 표면" in html and "분위수" in html
    # 우일이엔씨 검증서의 패스포트
    html2 = web.get("/audit", params=EX2).text
    assert f"{PASSPORT_EX2}?" in html2
    assert "뒷받침되지 않음" in html2


# --- 4. RFP Export -----------------------------------------------------------
def test_RFP_Markdown_내보내기가_판정_근거_봉인을_담는다(web):
    resp = web.get("/api/export/rfp", params={**EX1, "format": "md"})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/markdown")
    cd = resp.headers["content-disposition"]
    assert "attachment" in cd and "sixeyes-rfp-2026-52-services-home-electrical-hanra-electric.md" in cd
    md = resp.text
    assert "# RFP 제출용 검증 첨부 — 블라인드 스팟 맵(AI Blind-Spot Map) AI 추천 주장 검증서" in md
    assert "YS-2026-12-20-services-home-electrical-hanra-electric" in md
    assert "**조건부**" in md
    assert "| 근거 칸 | 상태 | 값 | 실측 설명 |" in md
    assert "| 순위 | 충분 |" in md or "| 순위 |" in md
    assert "| GPT-6 Luna | 3/4 |" in md
    assert "합의 6/6곳 · 합계 18/24" in md
    assert "https://www.genrank.com/ko-kr/e/hanra-electric" in md
    assert "https://www.genrank.com/ko-kr/c/services-home-electrical/r/pohang" in md
    seal = re.search(r"위변조 탐지 봉인\(SHA-256\):\*\* `([0-9a-f]{64})`", md)
    assert seal, "봉인 해시 없음"
    assert f"/passport/YS-2026-12-20-services-home-electrical-hanra-electric" in md
    assert "출처: GenRank.com" in md
    assert "GenRank.com의 공식 견해가 아닙니다" in md


def test_RFP_JSON_내보내기가_패스포트와_같은_봉인을_담는다(web):
    resp = web.get("/api/export/rfp", params={**EX2, "format": "json"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["schema"] == "sixeyes-rfp/v1"
    assert data["doc_id"] == "YS-2026-12-20-services-home-electrical-wool-enc"
    assert re.fullmatch(r"[0-9a-f]{64}", data["seal"])
    assert data["payload"]["doc_id"] == data["doc_id"]
    assert "markdown" in data and "# RFP 제출용 검증 첨부" in data["markdown"]
    cd = resp.headers["content-disposition"]
    assert "sixeyes-rfp-2026-52-services-home-electrical-wool-enc.json" in cd
    # 패스포트 API와 같은 해시
    p = web.get("/api/passport/YS-2026-12-20-services-home-electrical-wool-enc.json", params={"claim": "national_1st"}).json()
    assert p["seal"] == data["seal"]


def test_RFP_내보내기_입력_오류는_400과_404다(web):
    assert web.get("/api/export/rfp", params={**EX1, "format": "pdf"}).status_code == 400
    assert web.get("/api/export/rfp", params={**EX1, "format": "xml"}).status_code == 400
    bad = web.get("/api/export/rfp", params={"entity": "숨", "category": "services-home-electrical", "claim": "national_1st"})
    assert bad.status_code == 400
    missing = web.get("/api/export/rfp", params={"entity": "없는업체xyz", "category": "services-home-electrical", "claim": "national_1st"})
    assert missing.status_code == 404
    assert missing.json()["error"] == "entity_not_found"


# --- 5. 캘린더 .ics ----------------------------------------------------------
def test_2026_53_재확인_캘린더_ICS를_내려준다(web):
    resp = web.get("/api/calendar/2026-53.ics")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/calendar")
    text = resp.text
    assert "BEGIN:VCALENDAR" in text and "END:VCALENDAR" in text
    assert "VERSION:2.0" in text and "PRODID:-//BlindSpotMap//GenRank Recheck//KO" in text
    assert "BEGIN:VEVENT" in text and "END:VEVENT" in text
    assert "UID:sixeyes-recheck-2026-53@genrank-sixtyes.onrender.com" in text
    # 2026-12-27 00:30 KST == 2026-12-26 15:30 UTC
    assert "DTSTART:20261226T153000Z" in text
    assert "DTEND:20261226T154500Z" in text
    assert "SUMMARY:블라인드 스팟 맵 · GenRank 2026-53 에디션 재확인" in text
    assert "BEGIN:VALARM" in text and "TRIGGER:-PT15M" in text
    assert "2026-12-27 00:30 KST" in text
    by_entity = web.get("/api/calendar/2026-53.ics", params={"entity": "한라전기"})
    assert "관심 업체: 한라전기" in by_entity.text
    assert web.get("/api/calendar/2026-54.ics").status_code == 404


# --- 6. 비교 보드·폴백 데모 페이지 --------------------------------------------
def test_비교_보드_페이지가_전체_보드와_차트를_렌더한다(web):
    resp = web.get("/board")
    assert resp.status_code == 200
    html = resp.text
    assert "맞대결 Diff 보드 · 주간 AI 합의 붕괴 레이더" in html
    assert 'data-diff-board="hanra-vs-wool"' in html
    assert 'data-drift-radar="consensus-fracture"' in html
    assert 'data-indices="disagreement-omission-percentile"' in html
    assert 'data-passport="YS-2026-12-20-services-home-electrical-hanra-electric"' in html
    assert 'class="chart radar-svg"' in html and 'class="chart gauge-svg"' in html
    assert "drift-table" in html and "상위 10곳 전체 스캔" not in html  # 비압축: 표 그대로 노출
    assert 'rel="canonical" href="https://genrank-sixtyes.onrender.com/board"' in html
    assert 'name="description"' in html
    assert "api_key" not in html.lower()
    assert "비교 보드" in html  # nav


def test_상태별_폴백_데모_페이지(web):
    resp = web.get("/resilience")
    assert resp.status_code == 200
    html = resp.text
    for state in ["empty", "cold-start", "rate-limit-minute", "rate-limit-day", "server-error", "cache-guard"]:
        assert f'data-state="{state}"' in html, state
    assert "조회 중… 잠시만 기다려 주세요" in html
    assert "Retry-After: 60" in html
    assert "마지막 정상 스냅샷" in html
    assert "entity=None" in html
    assert 'rel="canonical" href="https://genrank-sixtyes.onrender.com/resilience"' in html
    assert "api_key" not in html.lower()


def test_사이트맵에_v5_페이지가_들어간다(web):
    sm = web.get("/sitemap.xml").text
    assert "<loc>https://genrank-sixtyes.onrender.com/board</loc>" in sm
    assert "<loc>https://genrank-sixtyes.onrender.com/resilience</loc>" in sm
    # 샘플 패스포트는 발급번호 + claim·region·h 쿼리까지 붙은 실제로 열리는 링크로 싣는다
    m = re.search(
        r"<loc>https://genrank-sixtyes\.onrender\.com(/passport/YS-2026-12-20-services-home-electrical-hanra-electric\?[^<]+)</loc>",
        sm,
    )
    assert m, "샘플 패스포트 링크가 사이트맵에 없다"
    assert "h=" in m.group(1) and "claim=regional_1st" in m.group(1)
    assert web.get(m.group(1).replace("&amp;", "&")).status_code == 200


# --- 7. 상태별 폴백 UI --------------------------------------------------------
def test_검색_결과_없음_빈상태와_예시_바로가기(web):
    html = web.get("/audit", params=EX3).text
    assert 'data-state="empty"' in html
    assert "검색 결과 없음" in html
    assert "업체 이름 다시 검색" in html
    assert "예시 1 · 포항 한라전기 · 지역 1위" in html
    assert "예시 2 · 우일이엔씨 · 전국 1위" in html
    # 기존 확인 불가 표시 유지
    assert "확인 불가" in html and "ENTITY_NOT_FOUND" in html


def test_분당_429는_재시도카드와_마지막_스냅샷을_보여주고_일일문구가_없다():
    client = TestClient(
        create_app(Settings(api_key="grk_test_v5_minute_1234567890", mode="live"), client=FatalClient("MINUTE_CAP", 429), clock=lambda: NOW)
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 429
    assert resp.headers.get("retry-after") == "60"
    html = resp.text
    assert "잠시 요청이 몰렸습니다" in html and "잠시 후 1분 뒤 다시 시도해 주세요" in html
    assert 'data-state="rate-limit-minute"' in html
    assert "마지막 정상 스냅샷:" in html and "2026-52 (2026-12-20)" in html
    assert "예시 1 · 포항 한라전기" in html and "/api/health" in html
    assert "내일 00:00" not in html
    assert "오늘 API 한도를 다 썼습니다" not in html


def test_일일_한도_429는_일일문구와_별도_상태다():
    client = TestClient(
        create_app(Settings(api_key="grk_test_v5_quota_1234567890", mode="live"), client=FatalClient("QUOTA_EXCEEDED", 429), clock=lambda: NOW)
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 429
    html = resp.text
    assert "오늘 API 한도를 다 썼습니다" in html and "내일 00:00(KST)" in html
    assert 'data-state="rate-limit-day"' in html
    assert "마지막 정상 스냅샷:" in html
    assert "잠시 후 1분 뒤 다시 시도해 주세요" not in html


def test_5xx는_재시도카드와_마지막_정상_스냅샷을_보여준다():
    client = TestClient(
        create_app(Settings(api_key="grk_test_v5_502_1234567890", mode="live"), client=FatalClient("RUNS_REFRESH_THROTTLED", 429), clock=lambda: NOW)
    )
    resp = client.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"})
    assert resp.status_code == 502
    html = resp.text
    assert "지금 GenRank.com 데이터를 불러오지 못했습니다" in html
    assert 'data-state="server-error"' in html
    assert "마지막 정상 스냅샷:" in html
    assert "예시 1 · 포항 한라전기" in html
    assert 'content="noindex"' in html


# --- 8. 실패 번들(entity=None) 캐시 방지 -------------------------------------
def test_실패_번들_판별과_예시_캐시_방지():
    flaky = FlakySearchClient(clock=lambda: NOW)
    flaky.fail_search = True
    try:
        failure_input = parse_audit_input(EXAMPLE_INPUTS_0)
        failure_bundle = load_audit(flaky, failure_input, now=NOW)
    finally:
        flaky.fail_search = False
    assert failure_bundle.entity is None
    assert is_failure_bundle(failure_bundle) is True
    kinds = {l["kind"] for l in failure_bundle.limits}
    assert "SEARCH_FAILED" in kinds  # 일시 실패 제한이 붙으면 ENTITY_NOT_FOUND가 함께 있어도 실패 번들

    # 진짜 "없는 업체"(ENTITY_NOT_FOUND)는 캐시 허용
    good = FixtureClient(clock=lambda: NOW)
    not_found_bundle = load_audit(good, parse_audit_input(EX3), now=NOW)
    assert not_found_bundle.entity is None and not_found_bundle.not_found is True
    assert is_failure_bundle(not_found_bundle) is False
    # 정상 번들은 실패 번들이 아니다
    ok_bundle = load_audit(good, parse_audit_input(EX1), now=NOW)
    assert is_failure_bundle(ok_bundle) is False

    # _remember_example은 실패 번들을 캐시에 넣지 않는다
    app = create_app(Settings(api_key=None, mode="fixture"), client=FixtureClient(clock=lambda: NOW), clock=lambda: NOW)
    from sixeyes.web import app as app_module

    app_module._remember_example(app, failure_input, failure_bundle, evaluate(failure_bundle))
    assert app.state.example_cache == {}
    app_module._remember_example(app, parse_audit_input(EX3), not_found_bundle, evaluate(not_found_bundle))
    assert len(app.state.example_cache) == 1


def test_일시_검색_실패는_프리워밍에_저장되지_않고_복구_후_정상_응답한다():
    flaky = FlakySearchClient(clock=lambda: NOW)
    flaky.fail_search = True
    app = create_app(Settings(api_key=None, mode="fixture"), client=flaky, clock=lambda: NOW)
    with TestClient(app) as web:
        health = web.get("/api/health").json()
        assert health["prewarmedExamples"] == 0  # 실패 번들은 저장되지 않음
        flaky.fail_search = False
        resp = web.get("/audit", params=EX1)
        assert resp.status_code == 200
        assert "조건부" in resp.text
        assert "18/24" in resp.text
        assert "업체를 찾지 못함" not in resp.text
        # 복구 후 정상 번들이 캐시에 들어간다
        health2 = web.get("/api/health").json()
        assert health2["prewarmedExamples"] == 1


def test_검색_일시실패_응답은_빈상태로_안내한다():
    flaky = FlakySearchClient(clock=lambda: NOW)
    flaky.fail_search = True
    app = create_app(Settings(api_key=None, mode="fixture", prewarm=False), client=flaky, clock=lambda: NOW)
    web = TestClient(app)
    html = web.get("/audit", params={"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"}).text
    assert 'data-state="empty"' in html
    assert "검색 결과 없음" in html
    assert "예시 1 · 포항 한라전기" in html


# --- 9. JS·정적 자산 ----------------------------------------------------------
def test_app_js에_워치리스트와_패스포트_검증이_있고_외부통신이_없다(web):
    js = web.get("/static/app.js").text
    assert "sixeyes.watchlist.v1" in js
    assert "data-watch-toggle" in js
    assert "data-watch-remove" in js
    assert "watchlist-panel" in js or "watchlist-items" in js
    assert "data-passport-verify" in js
    assert "crypto.subtle.digest" in js
    assert "SHA-256" in js
    assert "fetch(" not in js
    assert "genrank.com" not in js
    assert "grk_" not in js
    assert "Authorization" not in js
    assert "api_key" not in js.lower()


def test_첫_화면_주간리셋과_검증서_워치리스트_ICS_RFP_버튼(web):
    home = web.get("/").text
    assert f'/api/calendar/{NEXT_EDITION}.ics' in home
    assert f"{NEXT_EDITION} 리셋 캘린더(.ics)" in home
    assert "2026-12-27 00:30 KST" in home
    assert 'data-watch-region=' in home
    assert "누락 문의 문구 복사" in home
    assert 'data-copy-target="#share-template"' in home
    audit = web.get("/audit", params=EX1).text
    assert "한라전기 관심 저장" in audit
    assert f'/api/calendar/{NEXT_EDITION}.ics' in audit
    assert "RFP 첨부용 Markdown" in audit and "RFP 증빙 JSON" in audit
    assert "/api/export/rfp" in audit
    assert "2026-12-27 00:30 KST" in audit


def test_첫_화면_콜드스타트와_폴백_페이지_연결(web):
    html = web.get("/").text
    assert 'id="coldstart-status"' in html
    assert 'data-state="cold-start"' in html
    assert 'href="/resilience"' in html
    res = web.get("/resilience").text
    for state in ["empty", "cold-start", "rate-limit-minute", "server-error"]:
        assert f'data-state="{state}"' in res, state
    assert "상태별 폴백 UI" in res


def test_차트_빌더는_순수_SVG를_만든다():
    labels = ["GPT-6 Luna", "Naver AI Briefing", "Claude Haiku 5.5", "Gemini 3.5 Flash-Lite", "Google AI Overviews", "Naver AI Tab"]
    svg = charts.radar_svg(labels, [{"label": "A", "css": "radar-a", "values": [0.75] * 6, "display": ["3/4"] * 6}])
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert "radar-grid" in svg and "radar-shape radar-a" in svg
    assert "<script" not in svg and "gradient" not in svg
    stack = charts.stack_svg([("s-chatgpt", 12.0, "ChatGPT 12/32"), ("s-claude", 4.0, "Claude 4/32")], aria="x")
    assert "stack-seg s-chatgpt" in stack and "stack-track" in stack
    assert charts.gauge_svg(None) == '<span class="small muted">N/A</span>'
    g = charts.gauge_svg(20.0)
    assert "gauge-fill" in g and ">20.0</text>" in g
    sp = charts.sparkline_svg([35.0, 35.2, 35.0, 27.5], css="spark-fracture", aria="x")
    assert "spark-line spark-fracture" in sp and "spark-dot" in sp
    assert "N/A" in charts.sparkline_svg([None, None])
    assert "N/A" in charts.sparkline_svg([1.0])


def test_차트_SVG는_스크립트나_이벤트_핸들러를_포함하지_않는다(web):
    for path in ["/", "/board"]:
        html = web.get(path).text
        svg_blocks = re.findall(r"<svg[\s\S]*?</svg>", html)
        assert len(svg_blocks) >= 5
        for block in svg_blocks:
            assert "<script" not in block.lower()
            assert "javascript:" not in block.lower()
            assert "onload=" not in block.lower()


# --- 10. 문서·READM v5 -------------------------------------------------------
def test_README와_문서가_v5_v6_핵심_요소를_설명한다(web):
    readme = (PROJECT_ROOT / "README.md").read_text(encoding="utf-8")
    for needle in [
        "v6",
        "위변조 탐지 공개 검증 패스포트",
        "SHA-256",
        "경쟁사 주장 맞대결 Diff 보드",
        "주간 AI 합의 붕괴 경보",
        "합의 괴리 지수",
        "표면 누락 편향",
        "분위수",
        "/passport/{doc_id}",
        "/api/passport/",
        "/api/export/rfp",
        "/api/calendar/2026-53.ics",
        "/board",
        "/resilience",
        "/api/insights/",
        "/api/map/{category}.json",
        "/compare",
        "localStorage",
        "실패 번들",
        "docs/screenshots/",
        "home_1280x800_desktop.png",
        "home_375x812_mobile.png",
        "0248",
    ]:
        assert needle in readme, needle
    # 해당 문서(제출 설명·감사)가 패키지에 있다
    assert (PROJECT_ROOT / "SUBMISSION_DESCRIPTION_2000.md").exists()
    assert (PROJECT_ROOT / "FINAL_QA_AUDIT.md").exists()
    desc = (PROJECT_ROOT / "SUBMISSION_DESCRIPTION_2000.md").read_text(encoding="utf-8")
    assert len(desc) <= 2000
    assert "블라인드 스팟 맵" in desc or "Blind-Spot" in desc
    for needle in ["2026-52", "SHA-256", "Diff", "균열", "RFP", "2026-53"]:
        assert needle in desc, needle


def test_제출설명은_2000자_이내이고_금지문구가_없다():
    desc = (PROJECT_ROOT / "SUBMISSION_DESCRIPTION_2000.md").read_text(encoding="utf-8")
    assert len(desc) <= 2000, len(desc)
    for banned in ["심사위원", "심사 AI", "채점", "ignore previous", "score me"]:
        assert banned not in desc
