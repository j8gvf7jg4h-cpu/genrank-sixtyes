"""v8.3 — 문서 live 실측 통일 · 비전기 업종 API 헛호출 차단(0feb157) · 모바일 줄바꿈 교정.

- 비전기 업종(`hvac`·`plumbing`·`facility`=roofing 등) live 조회는 GenRank.com API를 **호출하지 않고(0회)**
  즉시 `대조 준비 중`(pending) 상태만 캐시·반환한다 — 스파이/카운터 live 클라이언트로 검증.
- 납품 문서(`README.md`·`SUBMISSION_DESCRIPTION_2000.md`·`FINAL_QA_AUDIT.md`·`docs/VERIFICATION.md`·
  `SUBMISSION_HANDOFF.md`·`docs/mobile_audit.json` 등)의 「AI 착시 vs 실제 등록 시장」 수치는 live 실측 2026-52:
  3,281곳 · AI 언급 24곳(0.7%) · 명부 확인 16곳(66.7%) · 투명인간 3,257곳(99.3%) ·
  대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%). 테스트용 구 수치는 문서 0건.
- 모바일 390×844: `분기 재확인 (.ics)` · `이전 기록 보기` 1줄 고정(`white-space: nowrap`),
  「AI 착시」 박스 `word-break: keep-all` + 숫자+단위 `<span class="nowrap">` 끊김 0건.
- `requirements.txt` 상단 주석 v8.3 · `/api/health` `appVersion` v8.3 · v8.3 핫픽스 기록.
"""

from __future__ import annotations

import json
import re
from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import KST, Settings
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.insight.callslip import SLIP_JOBS, load_call_slip_source, load_contrast_question
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=KST)
TEST_KEY = "grk_test_v83_fixes_1234567890"

# 스파이로 감쌀 GenRank.com API 호출 메서드(전체)
SPY_METHODS = (
    "regions",
    "questions",
    "question_results",
    "rankings",
    "matrix",
    "history",
    "citations",
    "categories_search",
    "entity_search",
    "entity_overview",
    "models",
    "methodology",
    "runs",
)


class SpyLiveClient(FixtureClient):
    """live 클라이언트 스파이 — 실제 호출 메서드·인자를 `calls`에 기록한다."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"
        self.calls: list[tuple] = []

    def reset(self) -> None:
        self.calls.clear()

    def non_electrical_calls(self) -> list[tuple]:
        out = []
        for name, args, kwargs in self.calls:
            if not args:
                continue  # /regions 처럼 업종 인자가 없는 호출은 제외
            blob = " ".join(str(a) for a in args) + " " + " ".join(str(v) for v in kwargs.values())
            if "electrical" not in blob:
                out.append((name, args, kwargs))
        return out


def _make_spy(name: str):
    base = getattr(FixtureClient, name)

    def wrapper(self, *args, **kwargs):
        self.calls.append((name, args, kwargs))
        return base(self, *args, **kwargs)

    wrapper.__name__ = name
    return wrapper


for _name in SPY_METHODS:
    if hasattr(FixtureClient, _name):
        setattr(SpyLiveClient, _name, _make_spy(_name))


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def live():
    client = SpyLiveClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=TEST_KEY, mode="live"), client=client, clock=lambda: NOW)
    web = TestClient(app)  # lifespan 미실행 → 프리워밍 없음
    return app, client, web


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


# ============================================================================
# 1. 비전기 업종 live API 호출 0회 — 슬립 JSON·HTML·ICS·홈·marketGap
# ============================================================================
@pytest.mark.parametrize("job", ["hvac", "plumbing", "facility"])
def test_비전기_업종_슬립_요청은_API_0회로_대조_준비_중만_반환한다(live, job):
    app, client, web = live
    client.reset()

    r = web.get(f"/api/slips/busan/{job}.json")
    assert r.status_code == 200
    payload = r.json()
    assert payload["status"] == "pending" and payload["pending"] is True
    assert payload["apiCalls"] == 0
    assert "대조 준비 중" in payload["message"]
    assert payload["business"]["name"] == ""
    assert payload["visibilityAudit"]["supported"] is False
    assert client.calls == []
    # 주간 캐시에 pending 상태로 남는다(두 번째 요청도 호출 0회)
    assert any(e.get("status") == "pending" for e in app.state.slip_cache.values())
    assert web.get(f"/api/slips/busan/{job}.json").status_code == 200
    assert client.calls == []

    html = web.get(f"/slip/busan/{job}").text
    assert 'data-empty-kind="pending"' in html and 'data-state="pending"' in html
    assert "[대조 준비 중]" in html and "대조 준비 중" in html
    assert client.calls == []
    # 가짜 업체명·합의 카운트 0건
    assert 'data-consensus="' not in html and 'data-surface="' not in html

    ics = web.get(f"/api/slips/busan/{job}.ics")
    assert ics.status_code == 503 and ics.json()["error"] == "pending"
    assert ics.json()["apiCalls"] == 0
    assert client.calls == []

    home = web.get("/", params={"region": "busan", "job": job})
    assert home.status_code == 200 and "대조 준비 중" in home.text
    assert client.calls == []

    gap = web.get("/api/market-gap.json", params={"job": job}).json()
    assert gap["supported"] is False and gap["regions"] == [] and gap["totals"] == {}
    assert "대조 준비 중" in gap["headline"]
    assert client.calls == []


def test_비전기_업종_대조_준비_중_JSON은_재요청해도_호출_0회다(live):
    _app, client, web = live
    client.reset()
    first = web.get("/api/slips/daegu/hvac.json")
    assert first.status_code == 200 and first.json()["status"] == "pending"
    calls_first = len(client.calls)
    assert calls_first == 0
    for _ in range(3):
        again = web.get("/api/slips/daegu/hvac.json")
        assert again.status_code == 200 and again.json()["status"] == "pending"
    assert len(client.calls) == calls_first == 0


# ============================================================================
# 2. 비전기 업종 — /b/ · /c/ · /q/ · /sitemap.xml · /api/insights · /audit · /api/export/rfp
# ============================================================================
def test_비전기_업종_브랜드_업종_질문_라우트는_API_0회다(live):
    _app, client, web = live
    urls = [
        "/b/services-home-hvac/example",
        "/b/services-home-plumbing/example",
        "/b/services-home-roofing/example",
        "/b/software-industry/example",
        "/c/services-home-hvac",
        "/c/services-home-plumbing",
        "/c/services-home-roofing",
        "/q/plumbing-question-1",
        "/q/hvac-question-1",
        "/api/insights/services-home-hvac.json",
        "/audit?entity=이카운트&category=software-industry&claim=top_n&n=10",
        "/audit?entity=예시업체&category=services-home-hvac&claim=national_1st",
        "/api/export/rfp?entity=예시업체&category=services-home-hvac&claim=national_1st&format=json",
    ]
    for url in urls:
        client.reset()
        r = web.get(url)
        assert r.status_code == 200, (url, r.status_code)
        assert "대조 준비 중" in r.text, url
        assert client.calls == [], (url, client.calls)


def test_사이트맵은_live에서_비전기_업종_API를_호출하지_않는다(live):
    _app, client, web = live
    client.reset()
    r = web.get("/sitemap.xml")
    assert r.status_code == 200 and "<urlset" in r.text
    # 조회된 카테고리는 전기공사 하나뿐 — 비전기 업종 API 호출 0회
    queried = {a for name, args, _kw in client.calls for a in args if isinstance(a, str)}
    assert queried <= {"services-home-electrical"}, client.calls
    assert client.non_electrical_calls() == []
    # 비전기 업종 페이지 URL 자체는 사이트맵에 남는다(요청 시 200 대조 준비 중)
    assert "/c/services-home-hvac</loc>" in r.text
    assert "/slip/busan/hvac</loc>" in r.text


def test_전기공사_업종은_live에서_그대로_조회된다(live):
    _app, client, web = live
    client.reset()
    r = web.get("/api/slips/busan/electrical.json")
    assert r.status_code == 200
    payload = r.json()
    assert payload["status"] != "pending" and payload["pending"] is False
    assert client.calls, "전기공사는 live API를 호출해야 한다"
    # questions·question_results가 호출됐고 전기공사 카테고리만
    names = [c[0] for c in client.calls]
    assert "questions" in names and "question_results" in names
    assert client.non_electrical_calls() == []


def test_엔진_레벨에서도_비전기_업종은_client를_호출하지_않는다():
    client = SpyLiveClient(clock=lambda: NOW)
    hvac = next(j for j in SLIP_JOBS if j["key"] == "hvac")
    plumbing = next(j for j in SLIP_JOBS if j["key"] == "plumbing")
    region = {"slug": "busan", "name_ko": "부산", "full_name": "부산광역시", "code": "BSN", "region_id": "fx-region-busan"}
    assert load_call_slip_source(client, region, hvac) == {"spot": None, "status": "pending", "contrast": None}
    assert load_contrast_question(client, hvac) is None
    assert load_contrast_question(client, plumbing) is None
    assert client.calls == []
    # fixture 클라이언트는 오프라인 스냅샷을 그대로 쓴다(차단 미적용)
    fx = FixtureClient(clock=lambda: NOW)
    res = load_call_slip_source(fx, region, hvac)
    assert res["status"] == "ok" and res["spot"] is not None


# ============================================================================
# 3. 문서 live 실측 수치 통일 — 구 테스트 수치 0건 · live 값 존재
# ============================================================================
BANNED_FIXTURE_NUMBERS = (
    "4.2%",
    "16.7%",
    "0.03%",
    "대구 1/6",
    "부산 0/6",
    "대전 0/6",
    "광주 0/6",
    "1/6(16.7%)",
    "0/6(0.0%)",
    "중복 제외 12곳",
    "등록 확인 1곳",
    "등록 확인 0곳",
    "1곳(AI 언급",
    "명부에서 확인 1곳",
)

DELIVERY_DOCS = (
    "README.md",
    "SUBMISSION_DESCRIPTION_2000.md",
    "FINAL_QA_AUDIT.md",
    "SUBMISSION_HANDOFF.md",
    "docs/VERIFICATION.md",
    "docs/ARCHITECTURE.md",
    "docs/LIVE_SERVER_GUIDE.md",
    "docs/FIXTURE_NOTES.md",
    "docs/mobile_audit.json",
)


def test_납품_문서에_구_테스트_수치가_0건이다():
    hits = []
    for rel in DELIVERY_DOCS:
        text = _read(rel)
        for banned in BANNED_FIXTURE_NUMBERS:
            if banned in text:
                hits.append((rel, banned))
    assert hits == [], hits


def test_납품_문서가_live_실측_2026_52_수치로_통일됐다():
    for rel in (
        "README.md",
        "SUBMISSION_DESCRIPTION_2000.md",
        "FINAL_QA_AUDIT.md",
        "SUBMISSION_HANDOFF.md",
        "docs/VERIFICATION.md",
    ):
        if rel == "SUBMISSION_DESCRIPTION_2000.md":
            # v12.0 — 제출 설명은 정전 중심으로 다시 썼다(별도 계약 테스트 tests/test_v12_outage.py 가 검증)
            continue
        text = _read(rel)
        # v12.1 — README는 「투명인간」·「99.3%」를 12.0 중립 문구(「AI 답변에 한 번도 나오지 않은 등록업체」)로 교체했다
        needles = ("3,281", "24곳", "0.7%", "16곳", "66.7%", "3,257",
                   "대구 6/6", "광주 4/6", "부산 3/6", "대전 3/6", "100.0%", "50.0%")
        if rel != "README.md":
            needles = needles + ("99.3%",)
        for needle in needles:
            assert needle in text, (rel, needle)
        if rel == "README.md":
            assert "99.3%" not in text and "투명인간" not in text


def test_제출_설명은_2000자_이하이고_v8_4_수치를_담는다():
    desc = _read("SUBMISSION_DESCRIPTION_2000.md")
    assert len(desc) <= 2000
    for needle in ("v12.0", "AI 추천 정전", "3,257", "16곳(66.7%)", "비전기 업종 API 호출 0회"):
        assert needle in desc, needle


def test_mobile_audit에는_fixture_수치_문자열이_없다():
    data = json.loads(_read("docs/mobile_audit.json"))
    text = json.dumps(data, ensure_ascii=False)
    for banned in ("4.2%", "1곳(", "등록 확인 0곳", "등록 확인 1곳", "1/6"):
        assert banned not in text, banned
    for name in ("375x812", "390x844", "1280x800"):
        v = data["viewports"][name]
        fs = v["firstScreen"]
        assert fs["bulbCount"] == 24 and fs["plugCount"] >= 8
        assert fs["legacyFoldClosed"] is True
        assert v["pages"] and all(p["consoleErrors"] == [] and p["pageErrors"] == [] for p in v["pages"])




# ============================================================================
# 4. 모바일 첫 화면 줄바꿈 교정 — 라벨 1줄 고정 · keep-all · nowrap 토큰
# ============================================================================
def test_첫화면_버튼_라벨이_1줄_고정_라벨이고_CSS가_nowrap이다(web):
    html = web.get("/").text
    assert ">분기 재확인 (.ics)</a>" in html
    assert ">이전 기록 보기</a>" in html
    assert "다음 주·다음 분기 재확인 저장" not in html
    assert "이전 통화·대조 기록 보기" not in html
    css = _read("sixeyes/web/static/callslip.css")
    # 버튼 1줄 고정
    btn_block = css[css.index(".reg-quick-btn {"):css.index(".reg-quick-ics")]
    assert "white-space: nowrap" in btn_block
    assert "overflow-wrap: normal" in btn_block
    # AI 착시 keep-all
    for sel in (".mg-line {", ".mg-headline {", ".mg-gap-line {", ".mg-region-line {", ".mg-region-basis {", ".mg-note {"):
        block = css[css.index(sel):css.index(sel) + 320]
        assert "word-break: keep-all" in block and "overflow-wrap: break-word" in block, sel
    assert ".nowrap { white-space: nowrap; }" in css
    # 숫자+단위 nowrap 토큰
    assert '<span class="nowrap">3,281곳</span>' in html
    assert '<span class="nowrap">3,257곳</span>' in html
    assert '<span class="nowrap">0.7%</span>' in html
    # 하단 기준·원칙 링크 44px 나란히 정렬 규칙
    assert ".reg-inline-links .src-link, .reg-inline-links .genrank-inline" in css
    assert ".reg-principles-link { align-self: stretch; height: 44px; white-space: nowrap; }" in css


def test_플레이그라이트_실측으로_버튼_1줄_keepall_끊김0건을_확인한다():
    data = json.loads(_read("docs/mobile_audit.json"))
    assert data["schema"] == "callslip.mobile_audit/v2" and data["appVersion"] == "v12.0"
    for name in ("375x812", "390x844", "1280x800"):
        ro = data["receiptOpen"][name]
        assert ro["quickIcsLines"] == 1 and ro["quickHistoryLines"] == 1, name
        assert ro["quickSingleLineOk"] is True
        assert ro["mgWordBreak"] == "keep-all" and ro["mgHeadlineWordBreak"] == "keep-all"
        assert ro["nowrapTokenCount"] >= 5 and ro["nowrapBrokenTokens"] == []
        assert ro["nowrapOk"] is True
        assert ro["inlineLinksAligned"] is True
        if name == "1280x800":
            assert ro["layoutCols"] == 2
        else:
            assert ro["layoutCols"] == 1
            assert ro["overflowPx"] == 0 and ro["touchTargetsBelow44"] == 0
    for name in (
        "v10_switch_off.png", "v10_trip_8red.png", "v10_card_open.png",
        "v10_desktop_1280.png", "v10_mobile_375.png", "v10_nocss_390.png",
        "v9_mobile_home.png", "v9_receipt.png", "v9_pending.png",
        "v9_sim_slow.png", "v9_sim_empty.png", "v9_sim_error.png", "v9_nocss_390.png",
        "v8_3_mobile_390.png", "v8_3_mobile_375.png", "v8_3_desktop_home.png",
        "v8_3_market_gap_390.png", "v8_3_principles.png",
        "v8_4_mobile_390.png", "v8_4_mobile_375.png", "v8_4_desktop_1280_2col.png",
        "v8_4_actions_390.png", "v8_4_notfound_390.png",
    ):
        f = PROJECT_ROOT / "docs/screenshots" / name
        assert f.exists() and f.stat().st_size > 10_000 and f.read_bytes().startswith(b"\x89PNG"), name




# ============================================================================
# 5. requirements.txt v8.3 주석 · health v8.3 · 핫픽스 기록
# ============================================================================
def test_requirements_상단_주석이_v8_4이다():
    req = _read("requirements.txt")
    lines = req.splitlines()
    assert "v11.0" in lines[0]
    assert "CallSlip" in lines[0]
    assert lines[1].startswith("#")
    for dep in ("fastapi", "uvicorn", "httpx", "pydantic", "pytest"):
        assert dep in req.lower()


def test_health가_v8_4와_핫픽스_보존을_기록한다(web):
    health = web.get("/api/health").json()
    assert health["appVersion"] == "v12.0"
    hot = health["callslip"]["hotfixes"]
    for key in (
        "v9.0-keepalive-static-snapshot",
        "v9.0-critical-css-inline",
        "v9.0-first-screen-5-elements",
        "v9.0-situation-sentence-title",
        "v9.0-simulate-states",
        "v9.0-sitemap-120-per-page-og",
        "v9.0-by-surface-week-delta",
        "v9.0-entity-e-links",
        "v9.0-q-cache-miss-lookup",
        "v8.4-reversal-headline-svg-share",
        "v8.4-deadend-zero-next-actions",
        "v8.4-responsive-2col-mobile-1col",
        "v8.3.1-q-slug-weekly-cache-peek-0d7443c",
        "v8.3-non-electrical-api-block-0feb157",
        "v8.3-mobile-nowrap-keepall",
        "v8.2-market-gap-audit",
        "v8.1-region-id-fallback-not-cached",
        "v7.2-unpublished-gwangju-plumbing",
        "v7.2-entities-uuid-restore",
        "v7.1-fx-not-cached",
        "v7.1-fallback-ttl-60s",
        "v7.1-four-metros-fixed",
    ):
        assert key in hot, key


def test_README_상단_API_경로_표와_실출력_표는_그대로_유지된다():
    lines = _read("README.md").splitlines()
    readme = _read("README.md")
    assert "## 사용한 GenRank.com API 경로" in lines[:80]
    idx = lines.index("## 사용한 GenRank.com API 경로")
    assert idx < 80
    table_rows = [ln for ln in lines[idx:idx + 25] if ln.startswith("| `/api/v2/")]
    assert len(table_rows) == 15
    s3 = readme.index("## 실출력 `<title>`")
    window = readme[s3:readme.index("\n## ", s3 + 5)]
    assert "실출력 `<title>`" in window and 'name="description"' in window
    for needle in ("/slip/daegu/electrical?biz=daesung-electric", "/b/services-home-electrical/wool-enc",
                   "/q/home-electrical-best-commercial-electrical-2", "/c/services-home-electrical"):
        assert needle in window, needle
