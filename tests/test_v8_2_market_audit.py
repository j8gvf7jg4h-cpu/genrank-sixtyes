"""v8.2 — 「AI 착시 vs 실제 등록 시장」 교차 감사 · README API 경로 표 · 첫 화면 `.ics`/기록 1줄 진입점.

- 4대 광역시 등록 전기공사업체 수(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기)
  × GenRank AI 언급 후보(지역별 6곳)를 교차 집계한 실제 계산값 검증 (가짜·추정 숫자 0건).
- 비전기 업종(`대조 준비 중`)·실측 없음은 숫자를 만들지 않는다.
- 4대 광역시 신뢰도 격차(명부 등록 확인 비율) 한 줄 + `#market-gap-card` 비교 카드.
- JSON API: `/api/slips/{region}/{job}.json`의 `marketGap`·`visibilityAudit`, `/api/health.callslip.marketGap`,
  `/api/market-gap.json`.
- v8.1 핫픽스: `region_id_fallback=True` 폴백은 주간 캐시에 저장하지 않는다.
- README 1~30줄 `## 사용한 GenRank.com API 경로` 표(15행) · 40~65줄 title/meta 4행 + 오류 처리 파일:라인.
- 첫 화면 390×844: `.ics`·기록 1줄 진입점 + AI 착시 1줄이 `y+height ≤ 844` (`docs/mobile_audit.json` 실측).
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

from app import market_audit as market_audit_engine
from app import registry as registry_engine
from sixeyes.config import KST, Settings
from sixeyes.genrank.errors import GenRankError
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.insight.callslip import load_regions_metros
from sixeyes.web.app import _slip_regions, create_app
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 23, 10, 0)
TEST_KEY = "grk_test_v82_market_1234567890"


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


def _plain(fragment: str) -> str:
    """v8.3 — 숫자+단위 nowrap <span>을 벗긴 표시 텍스트."""
    import html as _html_mod

    return _html_mod.unescape(re.sub(r"<[^>]+>", "", fragment))


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


class LiveFixtureClient(FixtureClient):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"


class AllFailClient(FixtureClient):
    """live: 모든 질문 호출이 500 — 실측 없음 상태에서 숫자를 만들지 않는지 확인."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"

    def questions(self, key, region_id=None, limit=200, *, week_key=None):
        raise GenRankError("UPSTREAM", status=500)


class RegionsFailClient(FixtureClient):
    """live: `/regions` 호출이 실패하거나 빈 배열 — v8.1 region_id_fallback 미캐시 검증."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.source = "live"
        self.fail_regions = True
        self.region_calls = 0
        self.empty = False

    def regions(self):
        self.region_calls += 1
        if self.fail_regions:
            raise GenRankError("UPSTREAM", status=500)
        if self.empty:
            return self._ok({"regions": [], "total": 0})
        return super().regions()


# ============================================================================
# 1. 교차 집계 정확성 — 등록 명부 CSV × AI 언급 후보 (실측 계산)
# ============================================================================
def test_교차_집계가_실제_등록명부와_AI_언급후보에서_정확히_계산된다(web):
    gap = web.get("/api/market-gap.json").json()
    assert gap["schema"] == "callslip.market_gap/v1"
    assert gap["supported"] is True and gap["basis"] == "fixture"
    assert gap["noFakeNumbers"] is True and gap["liveRecompute"] is True
    assert "AI 답변 전체를 지역별로 한 번에 감사(Audit)" in gap["frame"]
    for key in ("aiMentionedPct", "invisiblePct", "confirmRatePct", "confirmedOfRegisteredPct"):
        assert key in gap["formula"], key

    # 독립 계산: 번들 CSV 행 수(부산/대구/대전 = 전국 CSV, 광주 = 전화번호 포함 광주 CSV 727행)
    raw = gzip.decompress((PROJECT_ROOT / "data/registry_electrical.csv.gz").read_bytes()).decode("utf-8")
    rows = list(csv.DictReader(io.StringIO(raw)))
    registered = {
        "busan": sum(1 for r in rows if r["region"] == "busan"),
        "daegu": sum(1 for r in rows if r["region"] == "daegu"),
        "daejeon": sum(1 for r in rows if r["region"] == "daejeon"),
        "gwangju": sum(1 for r in rows if r["region"] == "gwangju" and r["source"] == "gwangju"),
    }
    assert registered == {"busan": 1063, "daegu": 827, "daejeon": 664, "gwangju": 727}
    sources = json.loads(_read("data/registry_sources.json"))
    assert sources["national_csv_city_counts"]["전남광주통합특별시"] == 2383

    by_slug = {r["region"]: r for r in gap["regions"]}
    assert list(by_slug) == ["busan", "daegu", "daejeon", "gwangju"]
    expected_confirmed = {"busan": 0, "daegu": 1, "daejeon": 0, "gwangju": 0}
    expected_invisible = {"busan": 99.4, "daegu": 99.3, "daejeon": 99.1, "gwangju": 99.2}
    expected_ai_pct = {"busan": 0.56, "daegu": 0.73, "daejeon": 0.9, "gwangju": 0.83}
    expected_dates = {"busan": "2026-08-11", "daegu": "2026-08-11", "daejeon": "2026-08-11", "gwangju": "2025-10-31"}
    for slug, r in by_slug.items():
        assert r["available"] is True and r["status"] == "ok"
        assert r["registeredCount"] == registered[slug] == registry_engine.region_registered_count(slug)
        assert r["aiMentionedCount"] == 6  # 지역별 AI 언급 후보 6곳 (fixture 실측)
        assert r["registryConfirmedCount"] == expected_confirmed[slug]
        assert r["aiMentionedPct"] == expected_ai_pct[slug]
        assert r["confirmRatePct"] == round(expected_confirmed[slug] / 6 * 100, 1)
        assert r["invisiblePct"] == expected_invisible[slug]
        assert r["invisibleCount"] == registered[slug] - 6
        assert r["sourceBasisDate"] == expected_dates[slug]
        assert r["aiMentionedPct"] == round(r["aiMentionedCount"] / r["registeredCount"] * 100, 2)
        assert r["invisiblePct"] == round(100 - r["aiMentionedPct"], 1)
        assert len(r["aiMentionedNames"]) == 6 and len(r["items"]) == 6
    assert by_slug["daegu"]["confirmedNames"] == ["대성전기"]
    assert by_slug["gwangju"]["nationalJeonnamGwangjuCount"] == 2383
    assert "2,383곳 기준 병기" in by_slug["gwangju"]["line"]

    totals = gap["totals"]
    assert totals["registeredCount"] == 1063 + 827 + 664 + 727 == 3281
    assert totals["aiMentionedCount"] == 24
    assert totals["registryConfirmedCount"] == 1
    assert totals["distinctAiMentionedCount"] == 12
    assert totals["aiMentionedPct"] == round(24 / 3281 * 100, 2)  # 0.73
    assert totals["invisiblePct"] == round(100 - totals["aiMentionedPct"], 1)  # 99.3
    assert totals["confirmedOfMentionedPct"] == round(1 / 24 * 100, 1)  # 4.2
    assert totals["invisibleCount"] == 3281 - 24 == 3257
    assert "3,281곳" in gap["headline"] and "0.7%" in gap["headline"]
    # v12.0 — 홈 가시 문구에서 「투명인간」·「99.3%」를 걷어내고 중립 표현으로 바꿨다
    assert "AI 답변에 한 번도 나오지 않은 등록업체 3,257곳" in gap["headline"] and "99.3%" not in gap["headline"]
    assert "1곳" in gap["headline"] and "4.2%" in gap["headline"]
    assert "fixture" in gap["note"] and "live" in gap["note"]

    # /api/slips JSON 의 marketGap · visibilityAudit 동일 노출
    slip = web.get("/api/slips/busan/electrical.json").json()
    assert slip["marketGap"] == gap and slip["visibilityAudit"] == gap
    health = web.get("/api/health").json()
    hg = health["callslip"]["marketGap"]
    assert hg["computed"] is True and hg["basis"] == "fixture"
    assert [r["registeredCount"] for r in hg["regions"]] == [1063, 827, 664, 727]
    assert [r["aiMentionedCount"] for r in hg["regions"]] == [6, 6, 6, 6]
    assert [r["registryConfirmedCount"] for r in hg["regions"]] == [0, 1, 0, 0]
    assert [r["invisiblePct"] for r in hg["regions"]] == [99.4, 99.3, 99.1, 99.2]
    assert [r["sourceBasisDate"] for r in hg["regions"]] == ["2026-08-11", "2026-08-11", "2026-08-11", "2025-10-31"]


def test_카드와_첫화면_1줄이_교차감사_수치를_그대로_보여준다(web):
    html = web.get("/").text
    assert 'id="market-gap-line"' in html and 'id="market-gap-card"' in html
    assert 'data-market-gap-line data-market-supported="1" data-market-basis="fixture"' in html
    line = re.search(r'data-market-gap-oneliner>(.*?)</p>', html, re.S).group(1)
    line = _plain(line)
    assert "4대 광역시 등록 3,281곳 중 AI 언급 24곳(0.7%)" in line
    assert "명부에서 확인 1곳(AI 언급의 4.2%)" in line
    assert "AI 답변에 한 번도 나오지 않은 등록업체 3,257곳" in line
    # v8.3 줄바꿈 교정 — 숫자+단위는 nowrap <span>으로 묶여 있다
    assert '<span class="nowrap">3,281곳</span>' in html
    assert 'class="nowrap"' in html
    plain_card = _plain(html[html.index('id="market-gap-card"'):])
    card = html[html.index('id="market-gap-card"'):]
    assert 'data-registered-total="3281"' in card and 'data-ai-mentioned-total="24"' in card
    assert 'data-confirmed-total="1"' in card and 'data-invisible-pct="99.3"' in card
    for slug, rc, ai, conf, pct, inv, date in (
        ("busan", 1063, 6, 0, "0.0", "99.4", "2026-08-11"),
        ("daegu", 827, 6, 1, "16.7", "99.3", "2026-08-11"),
        ("daejeon", 664, 6, 0, "0.0", "99.1", "2026-08-11"),
        ("gwangju", 727, 6, 0, "0.0", "99.2", "2025-10-31"),
    ):
        m = re.search(rf'<li class="mg-region[^"]*" data-market-region="{slug}"[^>]*>', card)
        assert m, slug
        tag = m.group(0)
        for attr, val in (
            ("data-registered-count", rc),
            ("data-ai-mentioned-count", ai),
            ("data-registry-confirmed-count", conf),
            ("data-confirm-rate-pct", pct),
            ("data-invisible-pct", inv),
            ("data-source-basis-date", date),
        ):
            assert f'{attr}="{val}"' in tag, (slug, attr, tag)
    assert "전국 CSV 전남광주통합특별시 2,383곳 기준 병기" in plain_card
    assert "명부 등록 확인 비율" in plain_card
    # v12.0 — 홈 가시 문구에서 걷어낸 말은 카드에도 없다
    assert "투명인간" not in plain_card and "99.3%" not in plain_card
    assert "AI 답변에 한 번도 나오지 않은 등록업체" in plain_card
    # 카드의 인라인 출처 링크(data.go.kr · GenRank · 원칙)
    assert 'data-reg-source="market-gap"' in card and 'data-inline-genrank="market-gap"' in card
    assert "data.go.kr 전국 명부" in card and "data.go.kr 광주 명부" in card


def test_4대_광역시_격차_한줄은_등록확인_비율_내림차순으로_비교한다(web):
    gap = web.get("/api/market-gap.json").json()
    line = gap["gapLine"]
    assert line.startswith("4대 광역시 같은 전기공사 질문 — AI 언급 상위 업체의 명부 등록 확인 비율: ")
    assert "대구 1/6(16.7%) · 부산 0/6(0.0%) · 대전 0/6(0.0%) · 광주 0/6(0.0%)" in line
    assert line.index("대구") < line.index("부산") < line.index("대전") < line.index("광주")
    assert "지역별 격차" in line
    html = web.get("/").text
    plain = _plain(html)
    assert line in plain
    # 4대 광역시 등록 수·확인 비율을 나란히 비교하는 카드 문구
    for word in ("부산광역시", "대구광역시", "대전광역시", "광주광역시", "AI 언급 0.6%", "AI 언급 0.7%", "AI 언급 0.9%", "AI 언급 0.8%"):
        assert word in plain, word
    # v8.3 — `3,281 / 곳` 같은 어색한 끊김 0건: 수치마다 nowrap 토큰
    assert '<span class="nowrap">3,281곳</span>' in html
    assert '<span class="nowrap">3,257곳</span>' in html


# ============================================================================
# 2. 가짜 숫자 0건 — 비전기 업종 · 실측 없음 · live 재계산
# ============================================================================
def test_비전기_업종은_대조_준비_중이고_수치를_만들지_않는다(web):
    for job in ("hvac", "plumbing", "facility"):
        gap = web.get("/api/market-gap.json", params={"job": job}).json()
        assert gap["supported"] is False
        assert gap["regions"] == [] and gap["totals"] == {}
        assert "대조 준비 중" in gap["headline"]
        assert not re.search(r"\d[\d,]*\s*(곳|%)", gap["headline"]), gap["headline"]
        html = web.get("/", params={"region": "busan", "job": job}).text
        assert 'data-market-supported="0"' in html
        assert "대조 준비 중 — 전기공사업 업종만 AI 착시 교차 감사를 계산합니다" in html
        assert "data-market-region=" not in html
        assert "data-ai-mentioned-count" not in html
        assert not re.search(r"등록 확인\s*\d+곳", html)
    assert web.get("/api/market-gap.json", params={"job": "nope"}).status_code == 404


def test_live_실측이_없으면_숫자를_지어내지_않는다():
    app = create_app(
        Settings(api_key=TEST_KEY, mode="live"),
        client=AllFailClient(clock=lambda: NOW),
        clock=lambda: NOW,
    )
    web = TestClient(app)
    gap = web.get("/api/market-gap.json").json()
    assert gap["basis"] == "live" and gap["supported"] is True
    assert gap["totals"] == {}
    assert "실측 없음" in gap["headline"]
    assert not re.search(r"\d[\d,]*\s*(곳|%)", gap["headline"])
    for r in gap["regions"]:
        assert r["available"] is False
        assert r["aiMentionedCount"] is None and r["registryConfirmedCount"] is None and r["invisiblePct"] is None
        # 등록 수 자체는 CSV 실측값(지어낸 숫자 아님)만 남는다
        assert r["registeredCount"] == {"busan": 1063, "daegu": 827, "daejeon": 664, "gwangju": 727}[r["region"]]
    html = web.get("/").text
    assert 'data-market-supported="1"' in html and 'data-market-basis="live"' in html
    assert 'data-available="1"' not in html
    assert "실측 없음 — 숫자 미집계" in html
    assert "data-ai-mentioned-count" not in html


def test_live_연결시_응답으로_즉시_자동_재계산된다():
    app = create_app(
        Settings(api_key=TEST_KEY, mode="live"),
        client=LiveFixtureClient(clock=lambda: NOW),
        clock=lambda: NOW,
    )
    web = TestClient(app)
    gap = web.get("/api/market-gap.json").json()
    assert gap["basis"] == "live" and gap["supported"] is True
    assert "live" in gap["note"] and "실행 시점" in gap["note"]
    assert gap["totals"]["registeredCount"] == 3281
    assert gap["totals"]["aiMentionedCount"] == 24
    assert gap["totals"]["registryConfirmedCount"] == 1
    assert gap["totals"]["invisiblePct"] == 99.3
    assert all(r["available"] for r in gap["regions"])
    html = web.get("/").text
    assert 'data-market-basis="live"' in html
    assert "live GenRank.com API v2 응답" in html


def test_교차감사_엔진은_AI_후보가_없는_지역을_실측없음으로_표시한다():
    gap = market_audit_engine.compute_market_gap(
        {"busan": None},
        job_key="electrical",
        job={"label": "전기공사/수리"},
        basis="fixture",
        week_key="2026-12-20",
    )
    assert gap["regions"][0]["available"] is False and gap["regions"][0]["invisiblePct"] is None
    assert gap["regions"][0]["line"] == "실측 없음 — 숫자 미집계"
    assert gap["totals"] == {}
    # 등록 수(실측 CSV) 이외의 AI 수치·%를 만들지 않는다
    assert gap["regions"][0]["aiMentionedCount"] is None


# ============================================================================
# 3. v8.1 핫픽스 — region_id_fallback=True 폴백은 주간 캐시에 저장하지 않는다
# ============================================================================
def test_v8_1_region_id_fallback은_주간캐시에_저장하지_않는다():
    client = RegionsFailClient(clock=lambda: NOW)
    app = create_app(
        Settings(api_key=TEST_KEY, mode="live"),
        client=client,
        clock=lambda: NOW,
    )
    # 실패 → raw 비어 fixture ID(fx-region-*) 폴백, 캐시 금지(다음 요청 재조회)
    r1 = _slip_regions(app)
    assert [r["slug"] for r in r1] == ["busan", "daegu", "daejeon", "gwangju"]
    assert all(r.get("region_id_fallback") is True for r in r1)
    assert all(str(r["region_id"]).startswith("fx-") for r in r1)
    assert app.state.slip_regions is None
    assert client.region_calls == 1
    r2 = _slip_regions(app)
    assert all(r.get("region_id_fallback") is True for r in r2)
    assert app.state.slip_regions is None
    assert client.region_calls == 2  # 폴백은 캐시하지 않아 다시 조회한다

    # 빈 배열도 raw 없음 → 폴백 미캐시
    client.fail_regions = False
    client.empty = True
    r3 = _slip_regions(app)
    assert all(r.get("region_id_fallback") is True for r in r3)
    assert app.state.slip_regions is None
    assert client.region_calls == 3

    # 정상 응답(raw 있음) → 폴백 아님 → 주간 캐시 저장, 다음 요청은 재조회 없음
    client.empty = False
    r4 = _slip_regions(app)
    assert all(r.get("region_id_fallback") is False for r in r4)
    assert app.state.slip_regions is not None
    calls = client.region_calls
    r5 = _slip_regions(app)
    assert [r["slug"] for r in r5] == ["busan", "daegu", "daejeon", "gwangju"]
    assert client.region_calls == calls

    # fixture 클라이언트는 raw 있음 → 폴백 아님
    fx_regions, raw = load_regions_metros(FixtureClient(clock=lambda: NOW))
    assert raw and all(r.get("region_id_fallback") is False for r in fx_regions)
    # /api/health hotfixes 에 v8.1 핫픽스 명시
    web = TestClient(app)
    hot = web.get("/api/health").json()["callslip"]["hotfixes"]
    assert "v8.1-region-id-fallback-not-cached" in hot
    assert "v8.2-market-gap-audit" in hot
    for legacy in (
        "v7.1-fx-not-cached",
        "v7.1-fallback-ttl-60s",
        "v7.1-four-metros-fixed",
        "v7.2-entities-uuid-restore",
        "v7.2-unpublished-gwangju-plumbing",
    ):
        assert legacy in hot, legacy


# ============================================================================
# 4. README — 1~30줄 `## 사용한 GenRank.com API 경로` 표 · 40~65줄 title/meta·오류 표
# ============================================================================
READER_ENDPOINT_ROWS = [
    ("`/api/v2/regions`", 122, "def regions"),
    ("`/api/v2/categories/{key}/questions?region_id=`", 87, "def questions"),
    ("`/api/v2/questions/{slug}/results?region_id=&week=`", 94, "def question_results"),
    ("`/api/v2/categories/{key}/questions`", 87, "def questions"),
    ("`/api/v2/questions/{slug}/results`", 94, "def question_results"),
    ("`/api/v2/categories/{key}/rankings`", 60, "def rankings"),
    ("`/api/v2/categories/{key}/matrix`", 80, "def matrix"),
    ("`/api/v2/categories/{key}/history`", 68, "def history"),
    ("`/api/v2/categories/{key}/citations`", 116, "def citations"),
    ("`/api/v2/categories?q=`", 49, "def categories_search"),
    ("`/api/v2/entities/search`", 102, "def entity_search"),
    ("`/api/v2/entities/{entity_id}/overview?region_id=`", 109, "def entity_overview"),
    ("`/api/v2/models`", 130, "def models"),
    ("`/api/v2/methodology`", 137, "def methodology"),
    ("`/api/v2/runs?scope=national&weeks=4`", 126, "def runs"),
]


def test_README_1_30줄에_사용한_GenRank_API_경로_독립제목과_전체_표가_있다():
    lines = _read("README.md").splitlines()
    top30 = lines[:170]  # v9.0 — 상단 스크린샷·토큰 표 뒤 API 경로 표(80줄 이내)
    assert "## 사용한 GenRank.com API 경로" in top30
    heading_idx = lines.index("## 사용한 GenRank.com API 경로")
    assert heading_idx < 80
    # 헤더 행: 경로 · 메서드 · 용도 · 호출 파일:라인
    header = lines[heading_idx + 2]
    for col in ("경로", "메서드", "용도", "호출 파일:라인"):
        assert col in header, col
    endpoints_src = _read("sixeyes/genrank/endpoints.py").splitlines()
    for path_cell, expected_line, expected_def in READER_ENDPOINT_ROWS:
        row = next((ln for ln in lines[heading_idx:heading_idx + 25] if ln.startswith(f"| {path_cell} |")), None)
        assert row is not None, path_cell
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert len(cells) == 4, row
        assert cells[1] == "GET", row
        assert cells[2], row
        # 호출 파일:라인 — endpoints.py · client.py · 실제 호출부 모두 실재하는 코드 줄
        refs = re.findall(r"`?((?:sixeyes/[\w/]+|app/[\w/]+)\.(?:py|js)):(\d+)`?", cells[3])
        assert len(refs) >= 3, row
        for rel, lineno in refs:
            src = (PROJECT_ROOT / rel).read_text(encoding="utf-8").splitlines()
            n = int(lineno)
            assert 1 <= n <= len(src) and src[n - 1].strip() and not src[n - 1].strip().startswith("#"), (rel, n)
        ep_lines = [int(n) for rel, n in refs if rel.endswith("endpoints.py")]
        assert ep_lines and ep_lines[0] == expected_line, (path_cell, ep_lines)
        assert endpoints_src[expected_line - 1].lstrip().startswith(expected_def), (path_cell, endpoints_src[expected_line - 1])
    # "전체" 경로 — 코드가 실제 호출하는 엔드포인트가 모두 표에 있다
    document = "\n".join(top30)
    for needle in (
        "/api/v2/regions", "/api/v2/categories/{key}/questions", "/api/v2/questions/{slug}/results",
        "/api/v2/categories/{key}/rankings", "/api/v2/categories/{key}/matrix", "/api/v2/categories/{key}/history",
        "/api/v2/categories/{key}/citations", "/api/v2/categories?q=", "/api/v2/entities/search",
        "/api/v2/entities/{entity_id}/overview", "/api/v2/models", "/api/v2/methodology", "/api/v2/runs",
    ):
        assert needle in document, needle
    assert "GET /api/v2/runs" in document and "GET /api/v2/entities/{entity_id}/overview" in document
    assert len([ln for ln in lines[heading_idx:heading_idx + 25] if ln.startswith("| `/api/v2/")]) == len(READER_ENDPOINT_ROWS)


def test_README_40_65줄에_실출력_200응답_title_meta_표와_오류_처리_파일라인이_있다(web):
    readme = _read("README.md")
    # v9.0 — 고정 줄 창 대신 제목으로 섹션을 찾는다(README 상단에 스크린샷·토큰 표가 늘어남)
    s3 = readme.index("## 실출력 `<title>`")
    e3 = readme.index("\n## ", s3 + 5)
    window = readme[s3:e3]
    assert "실출력 `<title>`" in window and 'name="description"' in window
    assert "HTTP 200" in window
    routes = [
        "/slip/daegu/electrical?biz=daesung-electric",
        "/b/services-home-electrical/wool-enc",
        "/q/home-electrical-best-commercial-electrical-2",
        "/c/services-home-electrical",
    ]
    titles = set()
    for route in routes:
        assert route in window, route
        resp = web.get(route)
        assert resp.status_code == 200
        html = resp.text
        import html as html_mod
        title = html_mod.unescape(re.search(r"<title>([^<]+)</title>", html).group(1))
        desc = html_mod.unescape(re.search(r'<meta name="description" content="([^"]+)"', html).group(1))
        # v8.3 — 문서 표는 실행 시점 실측 요약 숫자(예: 등록 확인 N곳)를 `…`로 생략한 앞부분을 싣는다
        assert title.split(" · AI 언급 상위")[0] in window, route
        assert desc[:40] in window, route
        titles.add(title)
    assert len(titles) == 4  # 4행 서로 다른 title
    for needle in ("/b/{category}/{entity}", "/q/{slug}", "/c/{category}", "/slip/{region}/{job}"):
        assert needle in window, needle
    # 빈 결과 · 느린 응답 · 429 · 500 · gwangju/plumbing 미발행 UI 처리 파일:라인 (v9.0 상태 안내 표)
    s4 = readme.index("## 4. 빈 결과")
    e4 = readme.index("\n## ", s4 + 5)
    status = readme[s4:e4]
    for word in ("빈 결과", "느린 응답", "429", "500", "gwangju/plumbing", "미발행"):
        assert word in status, word
    for ref in ("sixeyes/web/render_callslip.py:1317", "sixeyes/web/render_callslip.py:1280", "sixeyes/web/static/callslip.js:390", "sixeyes/web/static/app.js:332", "sixeyes/web/app.py:377", "sixeyes/web/app.py:119"):
        assert ref in status, ref
        rel, n = ref.split(":")
        src = (PROJECT_ROOT / rel).read_text(encoding="utf-8").splitlines()
        assert src[int(n) - 1].strip()


# ============================================================================
# 5. 첫 화면 `.ics`·기록 1줄 진입점
# ============================================================================
def test_첫화면_전화버튼_아래_1줄_액션바에_ics와_기록_진입점이_있다(web):
    """v9.0 — 첫 화면 5요소 밖 보조 영역(#secondary-actions)에 공유·.ics·이전 기록·자세히 보기."""
    html = web.get("/").text
    assert 'id="secondary-actions"' in html and 'id="next-actions-section"' in html
    # 순서: 주 버튼(첫 화면) → 02 질문 → 02+ 다음 행동 → 보조 동작(공유·.ics·기록·자세히)
    assert html.index("data-primary-cta") < html.index('id="receipt-questions"') < html.index('id="next-actions-section"') < html.index('id="secondary-actions"')
    assert 'data-promoted-ics' in html and 'data-quick-ics' in html
    ics_tag = re.search(r"<a[^>]*data-quick-ics[^>]*>([^<]+)</a>", html).group(0)
    assert "data-quick-ics" in ics_tag
    assert ">분기 재확인 (.ics)</a>" in ics_tag
    assert 'download="callslip-next-check.ics"' in ics_tag
    ics_href = re.search(r'href="([^"]+)"', ics_tag).group(1)
    assert ics_href == "/api/slips/busan/electrical.ics?biz=kesco"
    hist_tag = re.search(r"<a[^>]*data-quick-history[^>]*>([^<]+)</a>", html).group(0)
    assert 'href="#pad-history"' in hist_tag
    assert ">이전 기록 보기</a>" in hist_tag
    assert 'id="pad-history"' in html  # 실제 localStorage 기록 섹션 앵커
    # 실제 .ics 다운로드 링크 200 + RFC 5545
    r = web.get(ics_href)
    assert r.status_code == 200
    assert "text/calendar" in r.headers["content-type"]
    assert "callslip-next-check.ics" in r.headers["content-disposition"]
    assert "BEGIN:VCALENDAR" in r.text and "RRULE:FREQ=MONTHLY;INTERVAL=3" in r.text
    # 4대 광역시 모두 실제 .ics 링크
    for slug in ("busan", "daegu", "daejeon", "gwangju"):
        h = web.get("/", params={"region": slug, "job": "electrical"}).text
        href = re.search(r'href="([^"]+)"[^>]*data-quick-ics', h).group(1)
        assert href.startswith(f"/api/slips/{slug}/electrical.ics?biz="), slug
        assert web.get(href).status_code == 200
    # 확인 업체(대구 대성전기)도 같은 보조 .ics
    dh = web.get("/", params={"region": "daegu", "job": "electrical", "biz": "daesung-electric"}).text
    assert '/api/slips/daegu/electrical.ics?biz=daesung-electric' in dh
    # 비전기 업종(fixture DEMO)도 같은 보조 진입점
    hv = web.get("/", params={"region": "busan", "job": "hvac"}).text
    assert "data-quick-ics" in hv and "data-quick-history" in hv


def test_390x844_실측에_첫화면_두꺼비집_24칸과_접근성_기준이_포함된다():
    """v10.0 Playwright 실측(schema v2) — 첫 화면 가상 두꺼비집(제목·메인 스위치·큰 숫자·4도시 탭·24칸) in-fold · 접근성."""
    data = json.loads(_read("docs/mobile_audit.json"))
    assert data["schema"] == "callslip.mobile_audit/v2" and data["appVersion"] == "v12.0"
    vps = data["viewports"]
    assert {"375x812", "390x844", "1280x800"} <= set(vps)
    for name in ("375x812", "390x844", "1280x800"):
        v = vps[name]
        assert v["overflowPx"] == 0, name
        assert v["bodyFontPx"] == 16 and v["bodyFontSizePx"] == 16, name
        assert v["minFontPx"] >= 13, name
        assert v["minTouchHeightPx"] >= 44, name
        assert v["touchTargetsBelow44"] == 0, name
        assert v["spacingMultipleOf8"] is True, name
        assert v["minContrastRatio"] >= 4.5, name
        assert v["firstScreenPass"] is True, name
        assert len(v["pages"]) >= 9, name
        for p in v["pages"]:
            assert p["overflowPx"] == 0 and p["touchTargetsBelow44"] == 0, (name, p["name"])
            assert p["consoleErrors"] == [] and p["pageErrors"] == [] and p["badResponses"] == [], (name, p["name"])
            assert p["minFontSizePx"] >= 13
        fs = v["firstScreen"]
        assert fs["titleText"] == "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다"
        assert fs["coreElements"] == ["title", "counter", "board"]
        assert fs["bulbCount"] == 24 and fs["plugCount"] >= 8
        assert fs["legacyFoldClosed"] is True
        assert fs["titleLines"] <= 2
        if name != "1280x800":
            assert fs["allInFold"] is True
            limit = 844 if name == "390x844" else 812
            assert fs["coreMaxBottom"] <= limit, (name, fs["coreMaxBottom"])
            assert fs["legacyBelowFold"] is True, name
            assert data["receiptOpen"][name]["layoutCols"] == 1
        else:
            assert data["receiptOpen"][name]["layoutCols"] == 2
    # live 실측(2026-53) — 24곳 중 8곳(33.3%)이 명부에서 확인되지 않아 떨어짐
    live = data["breaker"]["live"]
    if live.get("available") is False:
        pytest.skip("live 교차 감사 실측 없음(GenRank.com API 한도 소진 · 2026-12-31) — fixture 측정으로 검증")
    assert live["trip"]["confirmed"] == 16 and live["trip"]["tripped"] == 8
    assert live["trip"]["resultLabel"] == "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"
    assert live["trippedColors"]["trippedBorder"] == "rgb(200, 55, 45)"
    assert live["trippedColors"]["trippedTagText"] == "틱!" and live["trippedColors"]["confirmedTagText"] == "확인"
    assert live["busanVisibleSlots"] == 6 and "3/6 · 50.0%" in live["busanLabel"]
    assert live["mute"]["muted"] is True and live["reset"]["off"] == 24
    assert live["consoleErrors"] == []
    assert live["card"]["genrankHref"].startswith("https://www.genrank.com/ko-kr/e/")
    assert "data.go.kr" in live["card"]["dataGoKrHref"]
    # v10.0 + v9.0 스크린샷 (390×844 3장 + 상태/캡처)
    for name in (
        "v10_switch_off.png", "v10_trip_8red.png", "v10_card_open.png",
        "v10_desktop_1280.png", "v10_mobile_375.png", "v10_city_busan.png",
        "v10_nocss_390.png", "v10_details_open_390.png",
        "v9_mobile_home.png", "v9_receipt.png", "v9_pending.png",
        "v9_mobile_375.png", "v9_desktop_1280_home.png",
        "v9_sim_slow.png", "v9_sim_empty.png", "v9_sim_error.png",
        "v9_nocss_390.png", "v9_principles.png", "v9_market_gap_390.png",
        "v8_2_mobile_390.png", "v8_3_mobile_390.png",
        "v8_4_mobile_390.png", "v8_4_mobile_375.png", "v8_4_desktop_1280_2col.png",
        "v8_4_actions_390.png", "v8_4_notfound_390.png",
    ):
        f = PROJECT_ROOT / "docs/screenshots" / name
        assert f.exists() and f.stat().st_size > 10_000 and f.read_bytes().startswith(b"\x89PNG"), name




# 6. 문서 갱신 — v8.2 수치·산식
# ============================================================================
def test_v8_2_문서가_교차감사_실측값과_보존조건을_설명한다():
    desc = _read("SUBMISSION_DESCRIPTION_2000.md")
    assert len(desc) <= 2000
    # v12.0 — 제출 설명은 정전 작품 설명 + 접힘 영수증 사실(중립 표현)을 담는다
    for needle in ("v12.0", "AI 추천 정전", "3,257", "0.7%", "16곳(66.7%)", "22,181"):
        assert needle in desc, needle
    ver = _read("docs/VERIFICATION.md")
    for needle in ("v8.4", "AI 착시", "3,281", "99.3%", "mobile_audit.json", "v8.1"):
        assert needle in ver, needle
    audit = _read("FINAL_QA_AUDIT.md")
    for needle in ("v8.4", "AI 착시", "3,281", "99.3%", "region_id_fallback"):
        assert needle in audit, needle
