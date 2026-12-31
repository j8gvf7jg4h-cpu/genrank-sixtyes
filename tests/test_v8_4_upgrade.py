"""v8.4 — 4축 업그레이드(독창성·사용자와 문제·핵심 기능·디자인) + 보너스 체크 + v8.3.1 핫픽스.

1. 반전 헤드라인: 실행 시점 동적 계산(하드코딩 금지). live 공식(24-16=8 → 33.3%)을 합성 live 응답으로 검증.
2. 1줄 인라인 SVG 막대: no-JS SSR · role="img" + aria-label + 수치 <span class="nowrap">.
3. 1탭 공유/카톡 복사 카드: data-share-card + clipboard.writeText + textarea fallback + 토스트.
4. 첫 화면 대청소: 설명은 <details class="intro-details"><summary>자세히 보기</summary>, .ics는 영수증 헤더 우측 승격.
5. dead-end 0개 다음 행동 3유형(등록 확인+전화 / 등록 확인+번호 없음 / 못 찾음) + 대조 불가.
6. 데스크톱 2단(minmax(0,1.15fr) minmax(320px,0.85fr)) / 모바일 1단 + 실측(mobile_audit.json).
7. GenRank.com 출처·지역 지수·질문 상세 직링크가 접히지 않은 영역에 보인다.
8. v8.3.1(0d7443c) 핫픽스: 신선한 주간 캐시의 전기공사 질문 목록을 API 0회로 peek → /q/{slug} 정상 렌더.
9. 비전기 업종 API 0회(v8.3 0feb157) · v8.1/v7.1/v7.2 보존 · 문서 live 실측 수치 통일.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta
from urllib.parse import unquote

import pytest
from fastapi.testclient import TestClient

from app import market_audit as market_audit_engine
from app import registry as registry_engine
from sixeyes.config import APP_VERSION, KST, Settings
from sixeyes.genrank.cache import WeekCache, make_key
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.insight.callslip import SLIP_JOBS, load_call_slip_source
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT

NOW = datetime(2026, 12, 23, 10, 0, tzinfo=KST)
TEST_KEY = "grk_test_v84_upgrade_1234567890"
BUNDLED_ELECTRICAL_SLUGS = frozenset(
    q["slug"]
    for q in json.loads((PROJECT_ROOT / "fixtures/questions_services-home-electrical.json").read_text(encoding="utf-8"))["questions"]
)

SPY_METHODS = (
    "regions", "questions", "question_results", "rankings", "matrix", "history", "citations",
    "categories_search", "entity_search", "entity_overview", "models", "methodology", "runs",
)


class SpyLiveClient(FixtureClient):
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
                continue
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
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


@pytest.fixture()
def live():
    client = SpyLiveClient(clock=lambda: NOW)
    app = create_app(Settings(api_key=TEST_KEY, mode="live"), client=client, clock=lambda: NOW)
    return app, client, TestClient(app)


# ============================================================================
# 1. 반전 헤드라인 — 실행 시점 동적 계산 (하드코딩 금지)
# ============================================================================
def test_반전_헤드라인은_fixture_응답으로_동적으로_계산된다(web):
    gap = web.get("/api/market-gap.json").json()
    rev = gap["reversal"]
    assert rev["available"] is True
    totals = gap["totals"]
    expected_unc = totals["aiMentionedCount"] - totals["registryConfirmedCount"]
    expected_pct = round(expected_unc / totals["aiMentionedCount"] * 100, 1)
    # 공식(24-16=8)을 그대로 따른다 — fixture는 confirmed=1이라 23곳(95.8%)로 계산되어야 한다(하드코딩 금지 증거)
    assert rev["aiRecommendedCount"] == totals["aiMentionedCount"] == 24
    assert rev["unconfirmedCount"] == expected_unc
    assert rev["unconfirmedPct"] == expected_pct
    assert rev["registeredCount"] == totals["registeredCount"] == 3281
    assert rev["bigNumber"] == f"{expected_pct:.1f}%"
    assert rev["headline"] == (
        f"AI가 추천한 {totals['aiMentionedCount']}곳 중 {expected_unc}곳({expected_pct:.1f}%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · "
        f"등록 업체 {totals['registeredCount']:,}곳 중 AI에 뜬 건 {totals['aiMentionedPct']:.1f}%({totals['aiMentionedCount']}곳)"
    )
    # fixture 상태에서 live 문서값(33.3%)이 그대로 찍히지 않는다 = 하드코딩 0건
    assert "33.3%" not in rev["headline"]
    html = web.get("/").text
    m = re.search(r'data-reversal-text="([^"]+)"', html)
    assert m and m.group(1) == rev["headline"]
    assert f'data-unconfirmed="{expected_unc}"' in html and 'data-ai-recommended="24"' in html and 'data-registered="3281"' in html
    assert f'<span class="nowrap">{expected_unc}곳({expected_pct:.1f}%)</span>' in html
    assert f'<span class="nowrap">{totals["aiMentionedPct"]:.1f}%(24곳)</span>' in html
    # 큰 굵은 숫자(반전 타이포)
    assert f'>{expected_unc}곳({expected_pct:.1f}%)</span></strong>' in html


def test_live_공식_24곳중_8곳_33_3퍼센트를_합성_live_응답으로_검증한다(monkeypatch):
    """brief의 live 실측 공식(24-16=8 → 8/24=33.3%, 0.7%(24곳), 3,281곳)을 실행 시점 계산으로 재현한다."""
    confirmed_by_region = {"busan": 3, "daegu": 6, "daejeon": 3, "gwangju": 4}  # 합계 16

    def fake_candidate_rows(spot, region_slug, job_key="electrical"):
        rows = []
        n_conf = confirmed_by_region[region_slug]
        for i in range(6):
            code = "confirmed" if i < n_conf else "not_found"
            rows.append(
                {
                    "name": f"{region_slug}-가상업체-{i}",
                    "stampCode": code,
                    "stampLabel": "등록 확인" if code == "confirmed" else "명부 내 정확 일치 미확인",
                    "regNo": f"{region_slug}-{i:05d}" if code == "confirmed" else None,
                }
            )
        return rows

    monkeypatch.setattr(market_audit_engine.registry_engine, "candidate_rows", fake_candidate_rows)
    gap = market_audit_engine.compute_market_gap(
        {"busan": object(), "daegu": object(), "daejeon": object(), "gwangju": object()},
        job_key="electrical",
        job={"key": "electrical", "label": "전기공사/수리"},
        basis="live",
        week_key="2026-12-20",
    )
    assert gap["totals"]["registeredCount"] == 3281
    assert gap["totals"]["aiMentionedCount"] == 24
    assert gap["totals"]["registryConfirmedCount"] == 16
    assert gap["totals"]["confirmedOfMentionedPct"] == 66.7
    assert gap["totals"]["invisiblePct"] == 99.3
    rev = gap["reversal"]
    assert rev["unconfirmedCount"] == 8
    assert rev["unconfirmedPct"] == 33.3
    assert rev["bigNumber"] == "33.3%"
    assert rev["headline"] == (
        "AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)"
    )
    # 지역별 막대도 live 실측 그대로(내림차순 · 동률은 REGION_ORDER)
    assert [b["label"] for b in gap["gapBars"]] == [
        "대구 6/6 (100.0%)",
        "광주 4/6 (66.7%)",
        "부산 3/6 (50.0%)",
        "대전 3/6 (50.0%)",
    ]
    assert [b["widthPct"] for b in gap["gapBars"]] == [100.0, 66.7, 50.0, 50.0]


def test_실측이_없으면_반전_헤드라인도_숫자를_만들지_않는다(web):
    for job in ("hvac", "plumbing", "facility"):
        gap = web.get("/api/market-gap.json", params={"job": job}).json()
        assert gap["reversal"]["available"] is False
        assert not re.search(r"\d+곳\s*\(", gap["reversal"]["text"])
        html = web.get("/", params={"region": "busan", "job": job}).text
        assert 'data-reversal-available="0"' in html
        assert "대조 준비 중" in html


# ============================================================================
# 2. 1줄 인라인 SVG 막대 (no-JS SSR · role=img · aria-label · nowrap 수치)
# ============================================================================
def test_지역별_어긋남_1줄_인라인_SVG_막대가_noJS_SSR로_렌더된다(web):
    html = web.get("/").text
    gap = web.get("/api/market-gap.json").json()
    m = re.search(r'<p class="gap-bars" id="gap-bars" data-gap-bars role="img" aria-label="([^"]+)">(.*?)</p>', html, re.S)
    assert m, "gap-bars role=img SSR 블록 필요"
    aria, inner = m.group(1), m.group(2)
    assert aria.startswith("지역별 어긋남 — 명부 등록 확인 비율: ")
    for b in gap["gapBars"]:
        assert b["label"] in aria
    assert inner.count('<span class="gap-bar"') == 4
    assert inner.count("<svg ") == 4 and inner.count('class="gap-bar-fill"') == 4
    assert inner.count('<span class="nowrap gap-bar-label">') == 4
    for b in gap["gapBars"]:
        assert f'<span class="nowrap gap-bar-label">{b["label"]}</span>' in inner
        assert f'data-gap-bar="{b["region"]}"' in inner
    # 막대 길이는 등록 확인 비율(0~40px)로만 그린다
    widths = [float(x) for x in re.findall(r'class="gap-bar-fill"[^>]*width="([0-9.]+)"', inner)]
    assert len(widths) == 4
    for w, b in zip(widths, gap["gapBars"]):
        assert abs(w - 40.0 * b["widthPct"] / 100.0) < 0.11
    # no-JS: 스크립트 없이 첫 GET HTML에 이미 들어 있다
    assert 'id="gap-bars"' in html[: html.index('<script src="/static/callslip.js"')]
    css = _read("sixeyes/web/static/callslip.css")
    assert ".gap-bar-track" in css and ".gap-bar-fill" in css
    assert "linear-gradient" not in css
    assert css.count("radial-gradient") <= 2 and ".og-bulb-glow" in css


# ============================================================================
# 3. 1탭 공유/카톡 복사용 요약 카드 버튼 (clipboard + fallback + 토스트)
# ============================================================================
def test_1탭_공유_카드_버튼과_클립보드_fallback_토스트가_있다(web):
    html = web.get("/").text
    assert 'data-share-card' in html
    assert ">공유 카드 복사</button>" in html
    assert 'data-share-target="share-card-text"' in html
    pre = re.search(r'<pre class="copy-src" id="share-card-text" data-share-text hidden>(.*?)</pre>', html, re.S)
    assert pre, "share-card-text hidden pre 필요"
    share_text = pre.group(1)
    rev = web.get("/api/market-gap.json").json()["reversal"]
    assert rev["headline"] in share_text
    assert "[명부 내 정확 일치 미확인] KESCO — 부산 전기공사/수리" in share_text
    assert "CallSlip" in share_text and "출처 GenRank.com" in share_text
    assert "https://genrank-sixtyes.onrender.com/?region=busan&amp;job=electrical" in share_text
    # 토스트(aria-live) · 완료 문구
    assert 'id="copy-toast" data-copy-toast role="status" aria-live="polite"' in html
    assert 'data-copy-done="공유 카드를 복사했습니다 — 카톡에 붙여 넣으세요."' in html
    # JS: navigator.clipboard.writeText + fallback textarea + 토스트
    js = _read("sixeyes/web/static/callslip.js")
    assert "navigator.clipboard" in js and "navigator.clipboard.writeText(text)" in js
    assert "document.createElement(\"textarea\")" in js and "document.execCommand(\"copy\")" in js
    assert "function bindCopyTargets" in js and "[data-share-card]" in js and "showCopyToast" in js
    assert '"공유 카드를 복사했습니다 — 카톡에 붙여 넣으세요."' in js
    # JSON payload 에도 shareText
    payload = web.get("/api/slips/busan/electrical.json").json()
    assert rev["headline"] in payload["shareText"]
    # CSS — 공유 버튼은 1줄 고정 · ≥44px
    css = _read("sixeyes/web/static/callslip.css")
    block = css[css.index(".rev-share {"): css.index(".rev-share {") + 520]
    assert "min-height: 44px" in block and "white-space: nowrap" in block


# ============================================================================
# 4. 첫 화면 대청소 — <details> 접기 + .ics 승격
# ============================================================================
def test_첫화면_설명은_details로_접히고_ics는_영수증_헤더_우측으로_승격됐다(web):
    """v9.0 — 설명은 접이식 그대로, .ics·공유·기록은 02 질문 아래 보조 영역(#secondary-actions)으로 이동."""
    html = web.get("/").text
    assert '<details class="intro-details" id="intro-details" data-intro-details>' in html
    assert '<summary>자세히 보기</summary>' in html
    d_start = html.index('<details class="intro-details"')
    d_open_tag = html[d_start: html.index(">", d_start) + 1]
    assert " open" not in d_open_tag  # 첫 화면에서는 접힘
    d_end = html.index("</details>", d_start)
    details_inner = html[d_start:d_end]
    assert "cs-hero-sub" in details_inner and "HERO" not in details_inner
    assert "배치 기준·디자인 원칙 보기" in details_inner
    # v9.0 — 자세히 보기는 주 버튼·질문보다 아래(보조 영역)에 있다. 첫 화면 5요소 밖.
    assert html.index('id="cs-hero-title"') < html.index('class="cs-chooser"') < html.index("data-primary-cta") < d_start
    # .ics 승격(이제 보조 영역) — 02 질문 아래, data-promoted-ics/data-quick-ics
    sec_start = html.index('id="secondary-actions"')
    sec_end = html.index("</article>", sec_start)
    sec = html[sec_start:sec_end]
    assert "data-promoted-ics" in sec and "data-quick-ics" in sec
    assert ">분기 재확인 (.ics)</a>" in sec
    assert 'download="callslip-next-check.ics"' in sec
    assert "data-share-card" in sec and "data-quick-history" in sec
    # 실제 .ics 링크 200
    href = re.search(r'href="([^"]+)"[^>]*data-promoted-ics', sec).group(1)
    assert href == "/api/slips/busan/electrical.ics?biz=kesco"
    assert web.get(href).status_code == 200
    css = _read("sixeyes/web/static/callslip.css")
    block = css[css.index(".reg-head-ics {"): css.index(".reg-head-ics {") + 520]
    assert "min-height: 44px" in block and "white-space: nowrap" in block
    audit = json.loads(_read("docs/mobile_audit.json"))
    assert audit["schema"] == "callslip.mobile_audit/v2" and audit["appVersion"] == "v12.0"
    for name in ("375x812", "390x844"):
        # v10.0 — 이전 확인증은 접힘 섹션 안에 있고, 접힘을 연 상태(receiptOpen)에서 잰다.
        assert audit["viewports"][name]["firstScreen"]["legacyFoldClosed"] is True
        ro = audit["receiptOpen"][name]
        assert ro["intro"] and ro["intro"]["height"] >= 44
        assert ro["quickIcsLines"] == 1 and ro["quickHistoryLines"] == 1
        assert ro["quickSingleLineOk"] is True
        assert ro["ics"]["height"] >= 44 and ro["share"]["height"] >= 44 and ro["history"]["height"] >= 44


# ============================================================================
# 5. dead-end 0개 다음 행동 1-2-3 (3유형 + 대조 불가)
# ============================================================================
def _next_block(html: str) -> str:
    start = html.index('data-next-actions')
    start = html.rindex("<div", 0, start)
    return html[start: html.index("</div>", start) + 6]


def test_명부에서_못_찾음_상태는_문의_문구_복사와_공식_조회처로_이어진다(web):
    html = web.get("/").text
    block = _next_block(html)
    assert 'data-next-kind="not_found"' in block
    assert "disabled" not in block and "aria-disabled" not in block
    # 1) 등록번호 문의 문구 복사
    assert 'data-copy-target="inquiry-copy-text"' in block
    assert 'data-next-action="copy-inquiry"' in block and ">등록번호 문의 문구 복사</button>" in block
    inquiry = re.search(r'<pre class="copy-src" id="inquiry-copy-text" hidden>(.*?)</pre>', html, re.S).group(1)
    assert inquiry.startswith("안녕하세요, 전기공사업 등록번호 확인 부탁드립니다.")
    assert "KESCO" in inquiry
    # 2) 공식 조회처 열기 — 200 OK 확인된 data.go.kr 공식 링크만
    m = re.search(r'<a[^>]*data-next-action="official-lookup"[^>]*>', block)
    assert m and 'href="https://www.data.go.kr/data/15157295/fileData.do"' in m.group(0)
    assert 'target="_blank"' in m.group(0) and 'rel="noopener"' in m.group(0)
    assert ">공식 조회처 열기</a>" in block
    # dead-end 0개 — disabled 버튼이 문서 어디에도 없다
    assert "disabled" not in html
    assert "btn-tel-disabled" not in html and "전화번호 미확인</button>" not in html


def test_등록_확인_전화번호_없음_상태는_네이버_지도_검색과_복사와_재확인으로_이어진다(web):
    html = web.get("/", params={"region": "daegu", "job": "electrical", "biz": "daesung-electric"}).text
    block = _next_block(html)
    assert 'data-next-kind="find_number"' in block
    assert "disabled" not in block
    # 1) 네이버 지도에서 번호 찾기 — 실제 검색 URL
    m = re.search(r'<a[^>]*data-next-action="naver-map"[^>]*>', block)
    assert m
    tag = m.group(0)
    assert 'href="https://map.naver.com/p/search/' in tag
    assert "%EB%8C%80%EA%B5%AC" in tag  # 대구
    href = re.search(r'href="([^"]+)"', tag).group(1)
    assert href.startswith("https://map.naver.com/p/search/")
    assert "target=\"_blank\"" in tag and 'rel="noopener"' in tag
    assert ">네이버 지도에서 번호 찾기</a>" in block
    # 2) 검색어 복사
    assert 'data-copy-target="search-copy-text"' in block and ">검색어 복사</button>" in block
    search = re.search(r'<pre class="copy-src" id="search-copy-text" hidden>(.*?)</pre>', html, re.S).group(1)
    assert search.startswith("대구 대성전기")
    # 3) 분기 재확인 (.ics)
    m2 = re.search(r'<a[^>]*data-next-action="recheck"[^>]*>', block)
    assert m2 and ">분기 재확인</a>" in block
    assert 'href="/api/slips/daegu/electrical.ics?biz=daesung-electric"' in m2.group(0)
    assert "download=\"callslip-next-check.ics\"" in m2.group(0)
    assert web.get("/api/slips/daegu/electrical.ics?biz=daesung-electric").status_code == 200
    assert "tel:" not in html
    assert "disabled" not in html


def test_등록_확인_전화번호_있음_상태는_바로_전화와_통화_기록으로_이어진다(web):
    html = web.get("/", params={"region": "gwangju", "job": "electrical", "bizname": "남광건설 주식회사"}).text
    block = _next_block(html)
    assert 'data-next-kind="call"' in block
    assert "disabled" not in block
    tel = re.search(r'<a[^>]*data-next-action="call"[^>]*>', block)
    assert tel
    assert 'href="tel:0622323111"' in tel.group(0)
    assert 'data-phone-state="link"' in tel.group(0)
    assert ">바로 전화 062-232-3111</a>" in block
    log = re.search(r'<a[^>]*data-next-action="log"[^>]*>', block)
    assert log and 'href="#call-log-form"' in log.group(0)
    assert ">통화 기록 남기기</a>" in block
    assert 'id="call-log-form"' in html


def test_대조_불가_상태도_다음_행동이_있다(web):
    html = web.get("/slip/daegu/electrical", params={"biz": "danggeun"}).text
    assert 'data-registry-stamp="unverifiable"' in html
    block = _next_block(html)
    assert 'data-next-kind="unverifiable"' in block
    assert "disabled" not in block
    assert "등록번호 문의 문구 복사" in block and "공식 조회처 열기" in block
    assert 'data-next-action="copy-inquiry"' in block and 'data-next-action="official-lookup"' in block
    assert "disabled" not in html
    # 대조 불가도 우측 가이드에는 지도에서 번호 찾기까지 1-2-3으로 안내
    assert "네이버 지도에서 번호 찾기" in html


def test_다음_행동_링크와_공식_조회처는_검증된_URL만_쓴다():
    verified_official = {
        "https://www.data.go.kr/data/15157295/fileData.do",
        "https://www.data.go.kr/data/15043913/fileData.do",
    }
    assert set(registry_engine.OFFICIAL_LOOKUP_URLS.values()) <= verified_official
    hit = registry_engine.lookup("KESCO", "busan")
    na = hit["nextActions"]
    assert na["kind"] == "not_found" and na["deadEnds"] == 0
    assert na["officialUrl"] in verified_official
    assert na["mapUrl"].startswith("https://map.naver.com/p/search/")
    decoded = unquote(na["mapUrl"])
    assert "부산" in decoded and "KESCO" in decoded
    assert na["inquiryText"].startswith(registry_engine.INQUIRY_PHRASE)
    gw = registry_engine.lookup("남광건설 주식회사", "gwangju")
    assert gw["nextActions"]["kind"] == "call"
    assert gw["nextActions"]["officialUrl"] == "https://www.data.go.kr/data/15043913/fileData.do"
    js = _read("sixeyes/web/static/callslip.js")
    assert "[data-copy-target]" in js and "data-copy-done" in js


# ============================================================================
# 6. 데스크톱 2단 / 모바일 1단 반응형 + Playwright 실측
# ============================================================================
def test_CSS에_데스크톱_2단과_모바일_1단_그리드가_있다():
    css = _read("sixeyes/web/static/callslip.css")
    assert "grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)" in css
    assert ".cs-layout { display: grid; grid-template-columns: 1fr;" in css
    assert ".cs-guide { display: flex; flex-direction: column;" in css
    assert "@media (min-width: 980px)" in css
    # 히어로 타이포 대비 강화(큰 굵은 숫자) · 도장 아이콘 · 감열지 절취선
    assert ".rev-em {" in css and "font-size: 1.5rem" in css and "font-weight: 900" in css
    assert ".reg-stamp-icon" in css and "var(--stamp-ink)" in css
    assert "border: 1.5px dashed var(--ink)" in css  # 감열지 dashed perforated divider
    for small in ("font-size: 0.75rem", "font-size: 0.76rem", "font-size: 0.78rem", "font-size: 0.8rem", "font-size: 12px"):
        assert small not in css, small


def test_홈은_좌측_영수증과_우측_AI착시_행동가이드_2단_구조다(web):
    html = web.get("/").text
    assert '<div class="cs-layout cs-layout-home" data-cs-layout data-layout="desktop-2col-mobile-1col">' in html
    assert '<div class="cs-col-main">' in html and '<aside class="cs-guide"' in html
    main_i = html.index('<div class="cs-col-main">')
    guide_i = html.index('<aside class="cs-guide"')
    receipt_i = html.index('id="callslip-receipt"')
    guide_i_end = html.index("</aside>", guide_i)
    assert main_i < receipt_i < guide_i
    aside = html[guide_i:guide_i_end]
    assert 'id="action-guide"' in aside and "다음 행동 1-2-3" in aside
    assert 'id="market-gap-card"' in aside and "AI 착시 vs 실제 등록 시장" in aside
    guide = re.search(r'<section class="guide-card pad-card" id="action-guide" data-action-guide data-guide-kind="([^"]+)"', aside)
    assert guide and guide.group(1) == "not_found"
    assert aside.count('data-guide-step="') == 3
    # 가이드 1-2-3에도 실제 클릭 대상(복사 버튼 · 공식 조회처 · .ics)이 있다
    assert 'data-copy-target="inquiry-copy-text"' in aside
    assert "https://www.data.go.kr/" in aside
    assert aside.count(".ics") >= 1


def test_플레이그라이트_v8_4_실측이_반응형과_첫화면_예산을_통과한다():
    """v10.0 Playwright 실측 — 첫 화면 가상 두꺼비집 in-fold · 접힘 뒤 이전 확인증 2단/1단."""
    data = json.loads(_read("docs/mobile_audit.json"))
    assert data["schema"] == "callslip.mobile_audit/v2" and data["appVersion"] == "v12.0"
    vps = data["viewports"]
    for name in ("375x812", "390x844", "1280x800"):
        v = vps[name]
        assert v["overflowPx"] == 0, name
        assert v["minFontPx"] >= 13 and v["minTouchHeightPx"] >= 44 and v["touchTargetsBelow44"] == 0
        assert v["spacingMultipleOf8"] is True and v["minContrastRatio"] >= 4.5
        assert v["firstScreenPass"] is True
        for p in v["pages"]:
            assert p["overflowPx"] == 0 and p["touchTargetsBelow44"] == 0
            assert p["consoleErrors"] == [] and p["badResponses"] == []
    fs390 = vps["390x844"]["firstScreen"]
    assert fs390["viewport"] == {"width": 390, "height": 844}
    assert fs390["allInFold"] is True and fs390["coreMaxBottom"] <= 844
    assert fs390["bulbCount"] == 24 and fs390["plugCount"] >= 8 and fs390["legacyFoldClosed"] is True
    assert fs390["coreMaxBottom"] <= 844
    fs375 = vps["375x812"]["firstScreen"]
    assert fs375["allInFold"] is True and fs375["coreMaxBottom"] <= 812
    assert fs375["legacyFoldClosed"] is True
    fs1280 = vps["1280x800"]["firstScreen"]
    assert fs1280["allInFold"] is True and fs1280["coreMaxBottom"] <= 800
    assert data["receiptOpen"]["390x844"]["layoutCols"] == 1
    assert data["receiptOpen"]["375x812"]["layoutCols"] == 1
    assert data["receiptOpen"]["1280x800"]["layoutCols"] == 2
    for page in vps["390x844"]["pages"]:
        assert page["touchTargetsBelow44"] == 0 and page["overflowPx"] == 0
    for name in (
        "v10_switch_off.png", "v10_trip_8red.png", "v10_card_open.png",
        "v10_desktop_1280.png", "v10_mobile_375.png",
        "v9_mobile_home.png", "v9_receipt.png", "v9_pending.png",
        "v8_4_mobile_390.png", "v8_4_mobile_375.png", "v8_4_desktop_1280_2col.png",
        "v8_4_actions_390.png", "v8_4_notfound_390.png",
    ):
        f = PROJECT_ROOT / "docs/screenshots" / name
        assert f.exists() and f.stat().st_size > 10_000 and f.read_bytes().startswith(b"\x89PNG"), name
    assert data["liveReference"]["unconfirmedCount"] == 8 and data["liveReference"]["unconfirmedPct"] == 33.3
    assert data["liveReference"]["ratioLabel"] == "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"




# ============================================================================
# 7. GenRank.com 출처·지역 지수·질문 상세 직링크 가시성 (접히지 않은 영역)
# ============================================================================
def test_영수증_반전_헤드라인에_GenRank_직링크와_출처가_접히지_않은_채로_보인다(web):
    html = web.get("/").text
    b_start = html.index('<section class="reversal-banner"')
    b_end = html.index("</section>", b_start)
    banner = html[b_start:b_end]
    # v9.0 — 반전 배너는 펼쳐진(접히지 않은) 영역이고 안에 접이식이 없다.
    assert "<details" not in banner
    assert html.index('id="cs-hero-title"') < b_start < html.index("data-primary-cta")
    links = re.findall(r'<a[^>]*data-inline-genrank="reversal-[^"]+"[^>]*>[^<]+</a>', banner)
    assert len(links) == 2
    for a in links:
        assert 'href="https://www.genrank.com/ko-kr/' in a
        assert 'target="_blank"' in a and 'rel="noopener"' in a
    assert 'data-inline-genrank="reversal-region"' in banner and "GenRank 지역지수" in banner
    assert 'data-inline-genrank="reversal-question"' in banner and "GenRank 질문상세" in banner
    # 영수증 전체에도 GenRank 직링크(지역 지수·질문 상세)가 여러 곳
    receipt = html[html.index('id="callslip-receipt"'): html.index("</article>", html.index('id="callslip-receipt"'))]
    assert receipt.count("https://www.genrank.com/ko-kr/") >= 3
    assert 'data-inline-genrank="reversal-region"' in receipt
    # 외부 링크는 모두 새 탭 + noopener
    for a in re.findall(r'<a\b[^>]*href="https?://[^"]+"[^>]*>', html):
        assert 'target="_blank"' in a and 'rel="noopener"' in a, a


# ============================================================================
# 8. v8.3.1(0d7443c) 핫픽스 — /q/{slug} 신선한 주간 캐시 peek (API 0회)
# ============================================================================
LIVE_SLUGS = [
    "home-electrical-emergency-night-live",
    "home-electrical-panel-upgrade-live",
    "home-electrical-wiring-rewire-live",
    "home-electrical-outlet-repair-live",
    "home-electrical-leak-inspection-live",
    "home-electrical-factory-line-live",
    "home-electrical-shop-renovation-live",
]


def _cache_key(route: str, query: dict) -> str:
    return make_key(route=route, language="ko", path_params=route, query=query, week_or_window=None)


def _live_questions_payload(slugs: list[str]) -> dict:
    return {
        "questions": [
            {
                "id": f"q-{i}",
                "slug": s,
                "text": f"live 전기공사 질문 {i} — 집에서 자주 생기는 전기 고장, 어디에 물어보면 좋을까?",
                "intent": "transactional",
                "topic": "repair",
                "status": "active",
            }
            for i, s in enumerate(slugs, 1)
        ],
        "total": len(slugs),
    }


def _live_app_with_cache(now: datetime):
    client = SpyLiveClient(clock=lambda: now)
    cache = WeekCache(clock=lambda: now)
    # `client.questions("services-home-electrical")` 가 쓰는 키와 같은 모양(국가 질문 목록 · limit=200)
    key = _cache_key(
        "/categories/services-home-electrical/questions",
        {"language": "ko", "limit": 200},
    )
    cache.set(key, _live_questions_payload(LIVE_SLUGS), ttl_seconds=3600, now=now)
    client.cache = cache
    app = create_app(Settings(api_key=TEST_KEY, mode="live"), client=client, clock=lambda: now)
    return app, client, cache, TestClient(app), key


def test_v8_3_1_핫픽스_신선한_주간_캐시_전기공사_질문은_API_0회로_정상_렌더된다():
    app, client, cache, web, key = _live_app_with_cache(NOW)
    assert not (set(LIVE_SLUGS) & BUNDLED_ELECTRICAL_SLUGS)  # 번들 fixture 13개 밖의 live 질문
    hits_before, misses_before = cache.hits, cache.misses
    for slug in LIVE_SLUGS:
        client.reset()
        r = web.get(f"/q/{slug}")
        assert r.status_code == 200, slug
        html = r.text
        assert "대조 준비 중" not in html, slug
        assert "live 전기공사 질문" in html and f"/q/{slug}" in html
        assert "GenRank.com에서 이 질문의 결과 보기" in html
        assert client.calls == [], (slug, client.calls)  # API 호출 0회
    # peek는 캐시 hits/misses 카운터도 건드리지 않는다
    assert (cache.hits, cache.misses) == (hits_before, misses_before)
    assert app.state.client.calls == []


def test_v8_3_1_핫픽스_캐시에_없는_전기외_슬러그는_그대로_대조_준비_중_0회다():
    _app, client, _cache, web, _key = _live_app_with_cache(NOW)
    # 번들에 비전기로 알려진 slug — API 0회 · 대조 준비 중
    client.reset()
    r2 = web.get("/q/plumbing-question-1")
    assert r2.status_code == 200 and "대조 준비 중" in r2.text and client.calls == []
    # v9.0 — 어디에도 없는 slug 는 전기공사 질문 목록 1회 조회(주간 캐시) 후 없으면 200 대조 준비 중
    client.reset()
    r = web.get("/q/unknown-live-slug-xyz")
    assert r.status_code == 200 and "대조 준비 중" in r.text
    assert client.non_electrical_calls() == []
    assert len(client.calls) <= 1


def test_v8_3_1_핫픽스_만료된_주간_캐시는_쓰지_않는다():
    past = NOW - timedelta(days=10)
    client = SpyLiveClient(clock=lambda: NOW)
    cache = WeekCache(clock=lambda: NOW)
    key = _cache_key("/categories/services-home-electrical/questions", {"language": "ko", "limit": 200})
    cache.set(key, _live_questions_payload(LIVE_SLUGS), ttl_seconds=60, now=past)  # 이미 만료
    client.cache = cache
    web = TestClient(create_app(Settings(api_key=TEST_KEY, mode="live"), client=client, clock=lambda: NOW))
    client.reset()
    r = web.get(f"/q/{LIVE_SLUGS[0]}")
    # 만료 캐시의 slug 를 그대로 렌더하지 않는다(대조 준비 중). v9.0 캐시 미스는 전기공사 질문 1회 조회까지만.
    assert r.status_code == 200 and "대조 준비 중" in r.text
    assert client.non_electrical_calls() == []
    assert len(client.calls) <= 1


def test_v8_3_1_핫픽스_지역_질문_캐시_슬러그도_peek한다():
    """load_call_slip_source가 캐시한 지역 질문 목록(`?region_id=`)도 같은 경로 prefix로 읽는다."""
    client = SpyLiveClient(clock=lambda: NOW)
    cache = WeekCache(clock=lambda: NOW)
    key = _cache_key(
        "/categories/services-home-electrical/questions",
        {"language": "ko", "limit": 200, "region_id": "reg-busan-0001"},
    )
    cache.set(key, _live_questions_payload(["services-home-electrical--busan", "home-electrical-local-only"]), ttl_seconds=3600, now=NOW)
    client.cache = cache
    web = TestClient(create_app(Settings(api_key=TEST_KEY, mode="live"), client=client, clock=lambda: NOW))
    client.reset()
    r = web.get("/q/home-electrical-local-only")
    assert r.status_code == 200 and "대조 준비 중" not in r.text
    assert client.calls == []


def test_비전기_업종_API_0회_보존_v8_3(live):
    _app, client, web = live
    for job in ("hvac", "plumbing", "facility"):
        client.reset()
        assert web.get(f"/api/slips/busan/{job}.json").status_code == 200
        assert web.get(f"/slip/busan/{job}").status_code == 200
        assert web.get("/api/market-gap.json", params={"job": job}).status_code == 200
        assert client.calls == [], (job, client.calls)
    client.reset()
    for url in ("/q/plumbing-question-1", "/c/services-home-hvac", "/b/services-home-roofing/example", "/sitemap.xml"):
        web.get(url)
    assert client.non_electrical_calls() == []


# ============================================================================
# 9. 문서 live 실측 수치 통일 · 버전 · README 계약
# ============================================================================
BANNED_FIXTURE_NUMBERS = (
    "4.2%", "16.7%", "0.03%", "대구 1/6", "부산 0/6", "대전 0/6", "광주 0/6",
    "1/6(16.7%)", "0/6(0.0%)", "중복 제외 12곳", "등록 확인 1곳", "등록 확인 0곳",
    "1곳(AI 언급", "명부에서 확인 1곳", "95.8%", "23곳(95.8",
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

LIVE_NEEDLES = (
    "3,281", "24곳", "0.7%", "16곳", "66.7%", "3,257", "99.3%",
    "대구 6/6", "광주 4/6", "부산 3/6", "대전 3/6", "8곳(33.3%)", "33.3%",
)


def test_납품_문서에_구_fixture_수치가_0건이다():
    hits = []
    # v12.0 — docs/mobile_audit.json 은 실측 기록 파일이라 fixture 계산값(24곳 중 23곳 등)이 남는다. 문서만 검사한다.
    for rel in [x for x in DELIVERY_DOCS if not x.endswith("mobile_audit.json")]:
        text = _read(rel)
        for banned in BANNED_FIXTURE_NUMBERS:
            if banned in text:
                hits.append((rel, banned))
    assert hits == [], hits


def test_납품_문서가_live_실측_2026_52_수치로_통일됐다():
    for rel in ("README.md", "SUBMISSION_DESCRIPTION_2000.md", "FINAL_QA_AUDIT.md", "SUBMISSION_HANDOFF.md", "docs/VERIFICATION.md"):
        text = _read(rel)
        if rel == "SUBMISSION_DESCRIPTION_2000.md":
            continue  # v12.0 — 제출 설명은 정전 중심으로 다시 썼다(별도 계약 테스트로 검증)
        needles = LIVE_NEEDLES
        if rel == "README.md":
            # v12.1 — README는 「투명인간」·「99.3%」를 12.0 중립 문구로 교체했다
            needles = tuple(n for n in LIVE_NEEDLES if n != "99.3%")
            assert "99.3%" not in text and "투명인간" not in text
        for needle in needles:
            assert needle in text, (rel, needle)
    audit = json.loads(_read("docs/mobile_audit.json"))
    ref = audit["liveReference"]
    assert ref["registeredCount"] == 3281 and ref["aiMentionedCount"] == 24 and ref["registryConfirmedCount"] == 16
    assert ref["unconfirmedCount"] == 8 and ref["unconfirmedPct"] == 33.3 and ref["invisiblePct"] == 99.3
    # v9.0 — live 가 2026-53(2026-12-27 주)으로 넘어가 대구 5/6 · 광주 5/6 (총 16/24 · 66.7% 불변)
    assert ref["weekStart"] == "2026-12-27" and ref["edition"] == "2026-53"
    assert ref["gapBars"] == ["대구 5/6 (83.3%)", "광주 5/6 (83.3%)", "부산 3/6 (50.0%)", "대전 3/6 (50.0%)"]
    assert ref["reversalHeadline"] == "AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)"


def test_버전은_v8_4로_통일되고_이전_핫픽스가_보존된다(web):
    assert APP_VERSION == "v12.0"
    assert "v11.0" in _read("requirements.txt").splitlines()[0]
    health = web.get("/api/health").json()
    assert health["appVersion"] == "v12.0" and health["callslip"]["version"] == "v12.0"
    hot = health["callslip"]["hotfixes"]
    for key in (
        "v9.0-keepalive-static-snapshot", "v9.0-critical-css-inline", "v9.0-first-screen-5-elements",
        "v9.0-situation-sentence-title", "v9.0-simulate-states", "v9.0-sitemap-120-per-page-og",
        "v9.0-by-surface-week-delta", "v9.0-entity-e-links", "v9.0-q-cache-miss-lookup",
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


def test_README_11번째_줄_API_표와_실출력_표_그리고_상단_반응형_요약_2줄이_있다():
    readme = _read("README.md")
    lines = readme.splitlines()
    top40 = "\n".join(lines[:70])  # v12.2 — API 호출 코드 블록이 최상단에 추가돼 창을 70줄로 넓힘
    # 상단 반응형 구조 요약(데스크톱 2단 · 모바일 1단 + 실측 스크린샷 근거)
    assert "데스크톱" in top40 and "1280" in top40 and "2단" in top40 and "minmax(0, 1.15fr)" in top40
    assert "모바일" in top40 and "1단" in top40 and "v9_mobile_home.png" in top40 and "v8_4_mobile_390.png" in top40
    # v9.0 상단: 390×844 스크린샷 3장 + 디자인 토큰 표 + DESIGN.md
    assert "v9_mobile_home.png" in top40 and "v9_receipt.png" in top40 and "v9_pending.png" in top40
    assert "디자인 토큰" in top40 and "#faf9f6" in top40 and "#c8372d" in top40 and "docs/DESIGN.md" in top40
    # API 경로 독립 제목 + 15행 표 (상단 80줄 이내)
    heading_idx = lines.index("## 사용한 GenRank.com API 경로")
    assert heading_idx < 80
    rows = [ln for ln in lines[heading_idx:heading_idx + 25] if ln.startswith("| `/api/v2/")]
    assert len(rows) == 15
    # 실출력 title/meta 표
    s3 = readme.index("## 실출력 `<title>`")
    window = readme[s3:readme.index("\n## ", s3 + 5)]
    assert "실출력 `<title>`" in window and 'name="description"' in window
    for route in ("/", "/slip/daegu/electrical?biz=daesung-electric", "/b/services-home-electrical/wool-enc", "/q/home-electrical-best-commercial-electrical-2", "/c/services-home-electrical"):
        assert route in window, route
    # 문서 안의 파일:라인 참조는 실제 코드 줄
    top = "\n".join(lines[:120])
    refs = re.findall(r"`?((?:sixeyes/[\w/]+|app/[\w/]+)\.(?:py|js|css)):(\d+)`?", top)
    assert len(refs) >= 6, refs
    for rel, lineno in refs:
        path = PROJECT_ROOT / rel
        assert path.exists(), rel
        src = path.read_text(encoding="utf-8").splitlines()
        n = int(lineno)
        assert 1 <= n <= len(src) and src[n - 1].strip() and not src[n - 1].strip().startswith("#"), (rel, n)


def test_원칙_페이지가_v8_4_설계_이유를_설명한다(web):
    html = web.get("/principles").text
    for needle in (
        "반전 헤드라인", "AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능)", "하드코딩",
        "1줄 인라인 SVG 막대", "공유 카드", "자세히 보기", "dead-end 0개", "다음 행동 1-2-3",
        "minmax(0, 1.15fr) minmax(320px, 0.85fr)", "grid-template-columns: 1fr",
        "전화번호 미확인", "tests/test_v8_4_upgrade.py",
    ):
        assert needle in html, needle


def test_JSON_API에_반전_헤드라인_gapBars_nextActions_shareText가_있다(web):
    payload = web.get("/api/slips/busan/electrical.json").json()
    rev = payload["marketGap"]["reversal"]
    assert rev["available"] is True and rev["aiRecommendedCount"] == 24 and rev["registeredCount"] == 3281
    assert payload["marketGap"]["gapBars"]
    na = payload["registry"]["nextActions"]
    assert na["kind"] == "not_found" and na["deadEnds"] == 0
    assert na["officialUrl"].startswith("https://www.data.go.kr/")
    assert "AI가 추천한" in payload["shareText"]
    assert "전화번호 미확인" not in payload["registry"]["reason"]
