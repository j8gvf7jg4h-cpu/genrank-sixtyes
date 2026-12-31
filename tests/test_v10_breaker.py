"""v10.0 가상 두꺼비집(분전함) 차단기 체험 계약 테스트.

- 첫 화면: 24칸(4도시 × 6) · 메인 스위치 · 4도시 탭 · 24곳 정적 JSON 인라인
- 수치: live 2026-53 실측 24곳 / 8곳 / 33.3% → 「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」(합성 live gap + audit 실측)
- 4도시 전환 · Web Audio 음소거 · 정적 스냅샷 빌드 · 금지어 0 · 안전 문구 고정
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import APP_VERSION, KST, Settings
from sixeyes.web.app import create_app
from sixeyes.web.breaker import (
    CHECK_BASIS,
    CONFIRMED_LABEL,
    PHONE_FIRST_LINE,
    SAFE_NOTICE,
    SCHEMA,
    UNCONFIRMED_LABEL,
    build_breaker_data,
    render_breaker_section,
)
from tests.conftest import PROJECT_ROOT

NOW = datetime(2026, 12, 30, 10, 0, tzinfo=KST)
SITUATION = "AI 6표면 답변에 언급된 전기업체, 명부 내 정확 일치 미확인"
FIXED_SOURCE = "GenRank.com (2026-53) · data.go.kr (2026-08-11)"
# 금지어(단정 표현) — 테스트 파일에만 둔다. 화면·문서·코드에는 0건이어야 한다.
FORBIDDEN = ("누전", "불법", "사기", "부실", "위험 업체", "위험업체")


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def web():
    app = create_app(Settings(api_key=None, mode="fixture"), clock=lambda: NOW)
    return TestClient(app)


def _breaker_json(html: str) -> dict:
    m = re.search(r'<script type="application/json" id="cs-breaker-data">(.*?)</script>', html, re.S)
    assert m, "cs-breaker-data 없음"
    return json.loads(m.group(1))


def _live_gap() -> dict:
    """live 2026-53 실측 모양의 합성 gap(부산 3/6 · 대구 5/6 · 대전 3/6 · 광주 5/6 → 16/24 · 8/24 33.3%)."""
    layout = {"busan": (1063, 3), "daegu": (827, 1), "daejeon": (664, 3), "gwangju": (727, 1)}
    names = {"busan": "부산광역시", "daegu": "대구광역시", "daejeon": "대전광역시", "gwangju": "광주광역시"}
    regions = []
    for slug, (reg_n, nf_n) in layout.items():
        items = []
        for i in range(6):
            not_found = i < nf_n
            items.append(
                {
                    "name": f"{names[slug][:2]}업체{i + 1}",
                    "stampCode": "not_found" if not_found else "confirmed",
                    "stampLabel": "명부 내 정확 일치 미확인" if not_found else "등록 확인",
                    "regNo": None if not_found else f"{slug[:2]}-0000{i + 1}",
                    "rank": i + 1,
                    "address": None if not_found else f"{names[slug]} 어딘가",
                    "asOf": "2026-08-11",
                    "matchKind": None if not_found else "normalized",
                    "reason": f"{names[slug]} 전기공사업 등록 명부에서 일치하는 등록업체를 찾지 못했습니다." if not_found else "명부에서 상호·지역이 정규화 일치했습니다.",
                    "candidateNote": "",
                    "token": f"tok-{slug}-{i + 1}",
                    "entityUrl": f"https://www.genrank.com/ko-kr/e/tok-{slug}-{i + 1}",
                }
            )
        regions.append(
            {
                "region": slug,
                "regionName": names[slug],
                "registeredCount": reg_n,
                "available": True,
                "aiMentionedCount": 6,
                "registryConfirmedCount": 6 - nf_n,
                "registryNotFoundCount": nf_n,
                "unverifiableCount": 0,
                "sourceBasisDate": "2026-08-11",
                "items": items,
            }
        )
    return {
        "schema": "callslip.market_gap/v1",
        "supported": True,
        "basis": "live",
        "weekStart": "2026-12-27",
        "regions": regions,
        "totals": {"registeredCount": 3281, "aiMentionedCount": 24, "registryConfirmedCount": 16},
    }


def _strip_quoted(html: str) -> str:
    """인용된 AI 답변 원문·출처 제목(상대방 글)을 걷어낸 우리 문구만 남긴다."""
    html = re.sub(r'<script type="application/json" id="cs-outage-data">.*?</script>', "", html, flags=re.S)
    html = re.sub(r'<details class="og-static".*?</details>', "", html, flags=re.S)
    html = re.sub(r'<p class="og-static-text">.*?</p>', "", html, flags=re.S)
    html = re.sub(r'class="og-answer-text">.*?</p>', 'class="og-answer-text"></p>', html, flags=re.S)
    return html


def _forbidden_hits(text: str) -> list[str]:
    return [w for w in FORBIDDEN if w in text]


# ============================================================================
# 1. 버전 · 첫 화면 24칸 · 정적 JSON
# ============================================================================
def test_버전과_health가_v10_0이고_핫픽스를_기록한다(web):
    assert APP_VERSION == "v12.0"
    health = web.get("/api/health").json()
    assert health["appVersion"] == "v12.0"
    hot = health["callslip"]["hotfixes"]
    for key in (
        "v10.0-breaker-experience",
        "v10.0-breaker-evidence-card",
        "v10.0-breaker-4city-tabs",
        "v10.0-breaker-web-audio-mute",
        "v10.0-breaker-safe-wording",
        "v10.0-breaker-static-snapshot-inline",
        # v9.0 이전 핫픽스 보존
        "v9.0-keepalive-static-snapshot",
        "v8.4-deadend-zero-next-actions",
    ):
        assert key in hot, key


def test_홈_첫화면에_가상_두꺼비집_24칸과_3동작_컨트롤이_있다(web):
    html = web.get("/").text
    assert 'id="breaker-panel"' in html and "data-breaker-root" in html
    assert html.count("data-breaker-item") == 24
    assert html.count('data-breaker-row="') == 4
    for slug in ("busan", "daegu", "daejeon", "gwangju"):
        assert f'data-breaker-row="{slug}"' in html
        assert f'data-breaker-city="{slug}"' in html
    assert 'data-breaker-city="all"' in html
    assert html.count("data-breaker-city=") == 5
    # ① 메인 스위치 ② 떨어진 칸 버튼(24칸) ③ 4도시 탭
    assert 'data-breaker-main' in html and 'aria-label="메인 차단기 스위치 올리기"' in html
    assert 'data-breaker-mute' in html and 'aria-pressed="false"' in html
    assert 'id="breaker-card"' in html and 'data-breaker-card-close' in html
    # SVG 차단기 스위치 · 외부 오디오 파일 0
    assert html.count('class="brk-svg"') == 24 and 'class="brk-main-svg"' in html
    for ext in (".mp3", ".wav", ".ogg", ".m4a", "<audio"):
        assert ext not in html, ext
    # 고정 출처 · 안전 문구
    for needle in (UNCONFIRMED_LABEL, "전화로 등록번호 확인", SAFE_NOTICE, FIXED_SOURCE, "3,281곳", "AI 추천 24곳"):
        assert needle in html, needle
    # 이전 확인증은 접힘 섹션으로 유지
    assert 'id="receipt-fold"' in html and "<details" in html and 'id="receipt-questions"' in html
    # v12.0 — 차단기·영수증은 첫 화면에서 접힘(#receipt-fold) 안으로 내려갔다(안에서 순서 유지)
    assert html.index('id="receipt-fold"') < html.index('id="breaker-panel"') < html.index('id="callslip-receipt"')


def test_브레이커_정적_JSON에_24곳과_대조_필드가_있다(web):
    data = _breaker_json(web.get("/").text)
    assert data["schema"] == SCHEMA and data["available"] is True
    assert data["edition"] == "2026-52"  # fixture 스냅샷
    assert data["totalCount"] == 24 and len(data["regions"]) == 4
    assert sum(len(r["items"]) for r in data["regions"]) == 24
    assert data["sourceLine"] == FIXED_SOURCE
    assert data["safeNotice"] == SAFE_NOTICE
    assert data["unconfirmedLabel"] == UNCONFIRMED_LABEL
    assert data["confirmedLabel"] == CONFIRMED_LABEL
    assert data["phoneFirstLine"] == PHONE_FIRST_LINE
    assert data["checkBasis"] == CHECK_BASIS
    idxs = []
    for reg in data["regions"]:
        assert len(reg["items"]) == 6
        assert reg["confirmedCount"] + reg["unconfirmedCount"] == reg["aiCount"] == 6
        for it in reg["items"]:
            idxs.append(it["idx"])
            assert it["name"] and it["reason"]
            assert it["officialUrl"].startswith("https://www.data.go.kr/data/")
            assert it["entityUrl"].startswith("https://www.genrank.com/ko-kr/e/")
            assert it["inquiryText"].startswith(PHONE_FIRST_LINE)
            assert it["confirmed"] is (it["tripped"] is False)
            assert it["stampLabel"] == (CONFIRMED_LABEL if it["confirmed"] else UNCONFIRMED_LABEL)
    assert sorted(idxs) == list(range(24))
    # 모든 숫자는 실행 시점 계산 — 라벨 == ratioText + (못 찾음/전체 · %)
    assert data["ratioLabel"] == f"{data['ratioText']} ({data['unconfirmedCount']}/{data['totalCount']} · {data['unconfirmedPct']:.1f}%) 명부 미확인"
    assert data["registeredTotal"] == 3281


# ============================================================================
# 2. 수치 24곳 / 8곳 / 33.3% — live 2026-53 모양
# ============================================================================
def test_live_모양_24곳_중_8곳_33_3퍼센트가_그대로_계산된다():
    slip = SimpleNamespace(market_gap=_live_gap(), edition="2026-53")
    data = build_breaker_data(slip)
    assert data["available"] is True
    assert data["totalCount"] == 24 and data["confirmedCount"] == 16 and data["unconfirmedCount"] == 8
    assert data["unconfirmedPct"] == 33.3
    assert data["ratioText"] == "3곳 중 1곳"
    assert data["ratioLabel"] == "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"
    by = {r["slug"]: r for r in data["regions"]}
    assert by["busan"]["ratioLabel"] == "2곳 중 1곳 (3/6 · 50.0%) 명부 미확인"
    assert by["daegu"]["unconfirmedCount"] == 1
    assert by["daejeon"]["confirmedCount"] == 3 and by["gwangju"]["confirmedCount"] == 5
    assert data["registeredTotal"] == 3281
    assert "3,281곳" in data["factsLine"] and "부산 1,063곳" in data["factsLine"]
    # 렌더 결과: 24칸 중 8칸이 tripped · 16칸이 confirmed · 큰 숫자 문장 그대로
    html = render_breaker_section(slip)
    assert html.count("data-breaker-item") == 24
    assert html.count('data-brk-tripped="1"') == 8
    assert html.count('data-brk-tripped="0"') == 16
    assert "3곳 중 1곳" in html and "(8/24 · 33.3%)" in html and "명부 미확인" in html
    assert f'data-breaker-label="3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"' in html


def test_기존_pytest_숫자와_audit_live_실측이_일치한다():
    audit = json.loads(_read("docs/mobile_audit.json"))
    live = audit["breaker"]["live"]
    if live.get("available") is False:
        pytest.skip("live 교차 감사 실측 없음(GenRank API 한도 소진 · 2026-12-31) — fixture 측정·정전 화면으로 검증")
    assert live["edition"] == "2026-53"
    assert live["trip"]["confirmed"] == 16 and live["trip"]["tripped"] == 8
    assert live["trip"]["resultLabel"] == "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"
    assert live["trippedColors"]["chipText"] == "3곳 중 1곳"
    assert live["trippedColors"]["subText"] == "(8/24 · 33.3%)"
    assert live["trippedColors"]["trippedTagText"] == "틱!" and live["trippedColors"]["confirmedTagText"] == "확인"
    assert live["trippedColors"]["trippedBorder"] == "rgb(200, 55, 45)"
    assert audit["liveReference"]["unconfirmedCount"] == 8 and audit["liveReference"]["unconfirmedPct"] == 33.3
    assert audit["liveReference"]["ratioLabel"] == "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"
    # fixture(오프라인) 계산도 24곳 = 4도시 × 6, 숫자는 실행 시점 계산
    fx = audit["breaker"]["fixture"]
    assert fx["initialOff"] == 24 and fx["resetOff"] == 24 and fx["resetResultHidden"] is True
    assert fx["trippedCount"] + fx["confirmedCount"] == 24
    assert fx["cardOpen"] is True and fx["cardName"] == "KESCO"


# ============================================================================
# 3. 금지어 0 · 안전 문구 고정
# ============================================================================
def test_금지어_0건_홈_JSON_문서_코드_스냅샷_전수(web):
    html = web.get("/").text
    data_json = json.dumps(_breaker_json(html), ensure_ascii=False)
    # v12.0 — 인용된 AI 답변 원문·출처 제목은 상대방 글이라 우리 문구 검사에서 제외한다(화면 첫 화면·플러그·전구·안내만).
    home_ours = re.sub(r'<script type="application/json" id="cs-outage-data">.*?</script>', "", html, flags=re.S)
    home_ours = re.sub(r'<details class="og-static".*?</details>', "", home_ours, flags=re.S)
    home_ours = re.sub(r'<section class="og-panel".*?</section>', lambda m: re.sub(r'<p class="og-static-text">.*?</p>', "", m.group(0), flags=re.S), home_ours, flags=re.S)
    surfaces = {
        "home": home_ours,
        "breaker-json": data_json,
        "breaker.py": _read("sixeyes/web/breaker.py"),
        "render_callslip.py": _read("sixeyes/web/render_callslip.py"),
        "callslip.js": _read("sixeyes/web/static/callslip.js"),
        "callslip.css": _read("sixeyes/web/static/callslip.css"),
        "market_audit.py": _read("app/market_audit.py"),
        "shoot_v10.py": _read("shoot_v10.py"),
        "build_static_snapshot.py": _read("scripts/build_static_snapshot.py"),
        "README.md": _read("README.md"),
        "SUBMISSION_DESCRIPTION_2000.md": _read("SUBMISSION_DESCRIPTION_2000.md"),
        "docs/DESIGN.md": _read("docs/DESIGN.md"),
        "docs/index.html": _strip_quoted(_read("docs/index.html")),
        "docs/mobile_audit.json": _read("docs/mobile_audit.json"),
        "playwright_report_v10.json": _read("playwright_report_v10.json"),
    }
    hits = {name: _forbidden_hits(text) for name, text in surfaces.items()}
    hits = {k: v for k, v in hits.items() if v}
    assert hits == {}, hits


def test_안전_문구는_고정이고_카드에_모두_들어간다(web):
    html = web.get("/").text
    for needle in (UNCONFIRMED_LABEL, "전화로 등록번호 확인", SAFE_NOTICE, FIXED_SOURCE):
        assert needle in html, needle
    card = html[html.index('id="breaker-card"'): html.index("</section>", html.index('id="breaker-card"'))]
    for needle in ("명부 미확인 근거", "확인 기준", "원자료", "전화 첫 질문", CHECK_BASIS, SAFE_NOTICE, FIXED_SOURCE):
        assert needle in card, needle
    # 원자료 링크는 GenRank /e/ · data.go.kr만 (새 탭 + noopener)
    data = _breaker_json(html)
    for reg in data["regions"]:
        for it in reg["items"]:
            assert it["entityUrl"].startswith("https://www.genrank.com/ko-kr/e/")
            assert it["officialUrl"] in (
                "https://www.data.go.kr/data/15157295/fileData.do",
                "https://www.data.go.kr/data/15043913/fileData.do",
            )
    # 외부 링크는 모두 새 탭 + noopener
    for a in re.findall(r"<a\b[^>]*>", html):
        if "http" in a and "genrank-sixtyes" not in a:
            assert 'target="_blank"' in a and 'rel="noopener"' in a, a[:120]


# ============================================================================
# 4. 4도시 전환 · 5. Web Audio 음소거
# ============================================================================
def test_4도시_전환은_탭과_도시별_비율로_동작한다(web):
    html = web.get("/").text
    assert html.count('role="tab"') == 5
    assert html.count('role="tab"') >= 5 and 'role="tablist"' in html
    for slug in ("all", "busan", "daegu", "daejeon", "gwangju"):
        assert f'data-breaker-city="{slug}"' in html
    js = _read("sixeyes/web/static/callslip.js")
    assert "function applyView(" in js and "data-breaker-city" in js and "is-active" in js
    css = _read("sixeyes/web/static/callslip.css")
    assert '.brk-panel[data-view]:not([data-view="all"]) .brk-row' in css
    assert 'grid-template-columns: repeat(3, minmax(0, 1fr))' in css
    audit = json.loads(_read("docs/mobile_audit.json"))
    live = audit["breaker"]["live"]
    if live.get("available") is False:
        pytest.skip("live 교차 감사 실측 없음(GenRank API 한도 소진 · 2026-12-31) — fixture 측정·정전 화면으로 검증")
    assert live["busanVisibleSlots"] == 6 and live["busanLabel"] == "2곳 중 1곳 (3/6 · 50.0%) 명부 미확인"
    fx = audit["breaker"]["fixture"]
    assert fx["cityVisibleSlots"] == 6 and "5/6 · 83.3%" in fx["cityLabel"]


def test_web_audio_틱은_합성이고_음소거_토글이_있다(web):
    js = _read("sixeyes/web/static/callslip.js")
    assert "AudioContext" in js and "webkitAudioContext" in js
    assert "function playBreakerTick(" in js and "createOscillator" in js and "createGain" in js
    assert "data-breaker-mute" in js and "음소거됨" in js and "소리 켜짐" in js
    assert "aria-pressed" in js
    # 외부 오디오 파일 0
    for ext in (".mp3", ".wav", ".ogg", ".m4a", "new Audio("):
        assert ext not in js, ext
        assert ext not in web.get("/").text, ext
    audit = json.loads(_read("docs/mobile_audit.json"))
    fx = audit["breaker"]["fixture"]
    assert fx["mutePressed"] is True and fx["muteLabel"] == "음소거됨"
    assert fx["audioCreated"] is True and fx["audioSupported"] is True
    live = audit["breaker"]["live"]
    if live.get("available") is False:
        pytest.skip("live 교차 감사 실측 없음(GenRank API 한도 소진 · 2026-12-31) — fixture 측정·정전 화면으로 검증")
    assert live["mute"]["muted"] is True and live["mute"]["audioCreated"] is True
    # 음소거 버튼은 44px 이상 터치 타깃
    css = _read("sixeyes/web/static/callslip.css")
    block = css[css.index(".brk-mute {"):css.index(".brk-mute {") + 420]
    assert "min-height: 44px" in block


# ============================================================================
# 6. 정적 스냅샷 빌드 — 24곳 정적 JSON + 인라인 JS + <1초
# ============================================================================
def test_정적_스냅샷_빌더가_브레이커와_24곳_JSON을_인라인한다():
    script = _read("scripts/build_static_snapshot.py")
    assert "data-static-snapshot" in script and 'v12"' in script
    assert "cs-inline-js" in script and "cs-breaker-data" in script
    assert "cs-full-css" in script and "data-static-snapshot" in script
    snap = PROJECT_ROOT / "docs/index.html"
    assert snap.exists() and snap.stat().st_size > 60_000
    s = snap.read_text(encoding="utf-8")
    assert 'data-static-snapshot="v12"' in s and 'id="outage-panel"' in s
    # v12.0 — 스냅샷은 첫 화면 정전(전구 24)을 인라인한다. 차단기는 live 실측일 때만 들어가므로 선택 사항.
    assert s.count("data-bulb=") >= 24
    if 'id="breaker-panel"' in s:
        assert s.count('class="brk-slot"') == 24
    assert 'id="cs-inline-js"' in s and "initBreaker" in s and "AudioContext" in s
    assert "/static/callslip.js" not in s and 'id="cs-full-css"' in s
    if 'id="cs-breaker-data"' not in s:
        # live 교차 감사가 '실측 없음'인 날에는 차단기 섹션이 렌더되지 않는다(정직 표시). 그 경우는 통과.
        assert 'id="cs-outage-data"' in s
        return
    m = re.search(r'<script type="application/json" id="cs-breaker-data">(.*?)</script>', s, re.S)
    assert m, "스냅샷에 cs-breaker-data 없음"
    data = json.loads(m.group(1))
    assert data["available"] is True and data["totalCount"] == 24
    assert sum(len(r["items"]) for r in data["regions"]) == 24
    assert data["sourceLine"] == FIXED_SOURCE
    assert data["registeredTotal"] == 3281 and "3,281곳" in data["factsLine"]
    # live 2026-53 실측 그대로 — 「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」
    assert data["ratioLabel"] == "3곳 중 1곳 (8/24 · 33.3%) 명부 미확인"
    assert data["unconfirmedCount"] == 8 and data["confirmedCount"] == 16
    assert s.count('data-brk-tripped="1"') == 8
    # 상대 링크가 배포 주소로 바뀌었다 · 실시간 앱 열기 배너
    assert 'href="/slip/' not in s and "https://genrank-sixtyes.onrender.com/slip/" in s
    assert "실시간 앱 열기" in s
    # 24곳 JSON 은 24개 item 전부 (이름·근거·링크)
    for reg in data["regions"]:
        for it in reg["items"]:
            assert it["name"] and it["entityUrl"].startswith("https://www.genrank.com/ko-kr/e/")
            assert it["officialUrl"].startswith("https://www.data.go.kr/")


# ============================================================================
# 7. README · SUBMISSION_DESCRIPTION · DESIGN.md · /principles
# ============================================================================
def test_README_상단에_v10_스크린샷_3장과_차단기_설명이_있다():
    from PIL import Image

    readme = _read("README.md")
    top = "\n".join(readme.splitlines()[:80])
    assert "CallSlip v12.0" in top and "AI 추천 정전" in top
    # v12.0 — 첫 화면은 전구·플러그이고, v10 차단기 화면은 같은 페이지 안(접힘)에 남아 있다
    for shot in ("v10_switch_off.png", "v10_trip_8red.png", "v10_card_open.png"):
        assert f"docs/screenshots/{shot}" in top, shot
        f = PROJECT_ROOT / "docs/screenshots" / shot
        assert f.exists() and f.stat().st_size > 10_000 and f.read_bytes().startswith(b"\x89PNG"), shot
        with Image.open(f) as im:
            assert im.size == (390, 844), (shot, im.size)
    for needle in ("명부 내 정확 일치 미확인", "전화로 등록번호 확인", "틱!", "Web Audio", FIXED_SOURCE, "4도시"):
        assert needle in readme, needle
    assert "## v10.0 가상 두꺼비집(분전함) 차단기 체험" in readme


def test_제출_설명과_DESIGN과_원칙_화면에_v10이_있다(web):
    desc = _read("SUBMISSION_DESCRIPTION_2000.md")
    assert len(desc) <= 2000
    for needle in ("v12.0", "AI 추천 정전", "가상 두꺼비집", "명부 내 정확 일치 미확인", "전화로 등록번호 확인", FIXED_SOURCE):
        assert needle in desc, needle
    design = _read("docs/DESIGN.md")
    for needle in ("v12.0", "AI 추천 정전", "가상 두꺼비집", "근거 카드", "Web Audio", "critical CSS", "첫 화면 5요소", "simulate"):
        assert needle in design, needle
    principles = web.get("/principles").text
    for needle in ("v10.0 — 가상 두꺼비집", "Web Audio", UNCONFIRMED_LABEL, "4도시"):
        assert needle in principles, needle


# ============================================================================
# 8. 실측(audit) · 민감정보 0건
# ============================================================================
def test_audit_세_뷰포트와_live_실측이_v10_기준을_통과한다():
    audit = json.loads(_read("docs/mobile_audit.json"))
    assert audit["schema"] == "callslip.mobile_audit/v2" and audit["appVersion"] == "v12.0"
    assert {"375x812", "390x844", "1280x800"} <= set(audit["viewports"])
    for name in ("375x812", "390x844", "1280x800"):
        v = audit["viewports"][name]
        assert v["overflowPx"] == 0 and v["touchTargetsBelow44"] == 0
        assert v["minFontPx"] >= 13 and v["minTouchHeightPx"] >= 44
        assert v["spacingMultipleOf8"] is True and v["minContrastRatio"] >= 4.5
        assert v["firstScreenPass"] is True
        fs = v["firstScreen"]
        assert fs["coreElements"] == ["title", "counter", "board"]
        assert fs["bulbCount"] == 24 and fs["plugCount"] >= 8 and fs["legacyFoldClosed"] is True
        assert fs["titleText"] == "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다" and fs["titleLines"] <= 2
        for pg in v["pages"]:
            assert pg["overflowPx"] == 0 and pg["touchTargetsBelow44"] == 0
            assert pg["consoleErrors"] == [] and pg["pageErrors"] == [] and pg["badResponses"] == []
    live = audit["breaker"]["live"]
    if live.get("available") is False:
        pytest.skip("live 교차 감사 실측 없음(GenRank API 한도 소진 · 2026-12-31) — fixture 측정·정전 화면으로 검증")
    assert live["consoleErrors"] == []
    assert live["overflowPx"] == 0 and live["touchTargetsBelow44"] == 0
    assert live["minFontPx"] >= 13 and live["minContrastRatio"] >= 4.5 and live["spacingMultipleOf8"] is True
    assert live["firstScreen"]["pass"] is True and live["firstScreen"]["allInFold"] is True
    assert live["firstScreen"]["coreMaxBottom"] <= 844
    assert live["desktopFirstScreen"]["pass"] is True and live["desktopOverflowPx"] == 0
    assert live["card"]["stamp"] == UNCONFIRMED_LABEL
    assert live["card"]["reasonLabel"] == "명부 미확인 근거"
    assert live["card"]["genrankHref"] == "https://www.genrank.com/ko-kr/e/마린전기-busan"
    assert live["card"]["dataGoKrHref"] == "https://www.data.go.kr/data/15157295/fileData.do"
    assert "전기공사업 등록번호 확인 부탁드립니다" in live["card"]["question"]
    assert "AI 언급 횟수이며 품질·시공 순위가 아닙니다" in live["card"]["foot"]
    assert FIXED_SOURCE in live["card"]["foot"]
    # critical CSS 차단 실측 — 분전함 패널도 스타일 유지
    rep = json.loads(_read("playwright_report_v10.json"))
    n = rep["criticalCssBlocked"]
    assert n["criticalPresent"] is True and n["externalSheetLoaded"] is False
    assert n["panelBorder"] == "2px rgb(17, 17, 17)" and n["mainBg"] == "rgb(17, 17, 17)"
    assert n["slotCols"] == 6 and n["slotCount"] == 24
    assert n["h1Size"] >= 18 and n["bodyFont"] == "16px"
    for shot in ("v10_switch_off.png", "v10_trip_8red.png", "v10_card_open.png", "v10_nocss_390.png", "v10_desktop_1280.png", "v10_mobile_375.png"):
        f = PROJECT_ROOT / "docs/screenshots" / shot
        assert f.exists() and f.stat().st_size > 10_000 and f.read_bytes().startswith(b"\x89PNG"), shot


def test_v10_공개_파일에_API키_학교명_개인계정이_없다():
    scan = [
        "sixeyes/web/breaker.py", "sixeyes/web/render_callslip.py", "sixeyes/web/static/callslip.js",
        "sixeyes/web/static/callslip.css", "app/market_audit.py", "shoot_v10.py",
        "scripts/build_static_snapshot.py", "README.md", "SUBMISSION_DESCRIPTION_2000.md",
        "docs/DESIGN.md", "docs/index.html", "docs/mobile_audit.json", "playwright_report_v10.json",
    ]
    env_key = os.environ.get("GENRANK_API_KEY")
    for rel in scan:
        text = _read(rel)
        assert "grk_" not in text, rel
        assert ("계" + "명문화") not in text, rel
        assert "godyd8486" not in text, rel
        assert ("park" + "haeyong") not in text.lower(), rel
        if env_key and len(env_key) > 8:
            assert env_key not in text, rel
