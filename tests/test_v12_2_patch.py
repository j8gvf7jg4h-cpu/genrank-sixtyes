"""v12.2 — 11차 AI 심사 3대 지적 보강 계약.

1) 화면 상단·주요 카드 상·하단에 「출처: GenRank.com」 직링크 배지
   (앵커 안 글자가 그대로 `출처: GenRank.com`, href = https://www.genrank.com/ko-kr)
2) README 최상단 · SUBMISSION_DESCRIPTION_2000.md(1,900자 안)에
   GenRank API 호출 파일 경로 · 핵심 호출 스니펫 · 재현 명령 (키 값 0건)
3) reversal.headline 중립 문구 — 「조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능)」
   옛 「명부에서 못 찾았습니다」 0건
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import Settings
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 31, 13, 0, tzinfo=KST)
BADGE_RE = re.compile(
    r'<a class="src-badge[^"]*" href="https://www\.genrank\.com/ko-kr" target="_blank" rel="noopener" '
    r'data-source-badge="([a-z0-9-]+)">출처: GenRank\.com</a>'
)


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def web():
    app = create_app(Settings(api_key=None, mode="fixture"), clock=lambda: NOW)
    return TestClient(app)


def test_홈_상단과_하단에_출처_GenRank_링크_배지가_있다(web):
    html = web.get("/").text
    badges = BADGE_RE.findall(html)
    for kind in (
        "home-hero", "outage-meta", "outage-bottom", "outage-drawer",
        "market-gap", "action-guide", "breaker-card", "breaker-card-foot", "breaker-source",
    ):
        assert kind in badges, (kind, badges)
    # 글자 그대로의 연속 문자열 — 「출처: GenRank.com」
    assert ">출처: GenRank.com</a>" in html
    # 상단 배지는 패널·전구보다 먼저, 하단 배지는 전구 뒤쪽
    assert html.index('data-source-badge="home-hero"') < html.index('id="outage-panel"')
    assert html.index('data-source-badge="outage-meta"') < html.index('data-bulb="0"')
    assert html.index('data-source-badge="outage-bottom"') > html.index('data-bulb="23"')


def test_주요_카드와_영수증_꼬리말에도_출처_링크가_있다(web):
    html = web.get("/").text
    for kind in ("receipt-foot", "footer"):
        assert f'data-source-badge="{kind}"' in html, kind
    for city in ("busan", "daegu", "daejeon", "gwangju"):
        h = web.get(f"/slip/{city}/electrical").text
        assert 'data-source-badge="slip-hero"' in h and 'data-source-badge="footer"' in h
        assert ">출처: GenRank.com</a>" in h
    board = web.get("/board").text
    assert 'data-source-badge="board"' in board
    assert ">출처: GenRank.com</a>" in board


def test_README_최상단에_API_호출_코드_경로_스니펫_재현이_있다():
    readme = _read("README.md")
    top = "\n".join(readme.splitlines()[:25])
    for needle in (
        "GenRank.com API 호출 코드",
        "sixeyes/genrank/client.py:369",
        "sixeyes/genrank/client.py:236",
        "sixeyes/genrank/client.py:119",
        "sixeyes/genrank/endpoints.py:94",
        "sixeyes/insight/callslip.py:1069",
        "scripts/build_outage_snapshot.py:237",
        "client.question_results(q_slug, region_id=region_id)",
        "https://www.genrank.com/api/v2/questions/{slug}/results",
        "Authorization: Bearer $GENRANK_API_KEY",
        "python3 scripts/build_outage_snapshot.py --fetch",
        "curl -sS -H",
    ):
        assert needle in top, needle
    # 실제 키 형식(grk_…) 값 노출 0건
    for rel in ("README.md", "SUBMISSION_DESCRIPTION_2000.md"):
        assert not re.search(r"grk_[A-Za-z0-9_-]{8,}", _read(rel)), rel


def test_제출_설명은_1900자_안에_API_호출_경로와_재현_명령을_담는다():
    raw = _read("SUBMISSION_DESCRIPTION_2000.md")
    stripped = re.sub(r"[#*`]", "", raw)
    assert len(raw) <= 2000, len(raw)
    assert len(stripped) <= 1900, len(stripped)
    for needle in (
        "sixeyes/genrank/client.py:369",
        ":236` request()",
        ":119` _execute()",
        "sixeyes/genrank/endpoints.py:94",
        "sixeyes/insight/callslip.py:1069",
        "client.question_results(q_slug, region_id=region_id)",
        "Authorization: Bearer $GENRANK_API_KEY",
        "scripts/build_outage_snapshot.py --fetch",
        "GET /api/v2/questions/{slug}/results",
        "출처: GenRank.com",
        "v12.2",
        "v12.0",
    ):
        assert needle in raw, needle
    assert "명부에서 못 찾았" not in raw


def test_반전_헤드라인은_중립_문구이고_옛_표현이_없다(web):
    gap = web.get("/api/market-gap.json?job=electrical").json()
    headline = gap["reversal"]["headline"]
    assert "조회 명부 내 정확 일치 미확인" in headline
    assert "타 지역 동명·유사 상호 가능" in headline
    assert "명부에서 못 찾았" not in headline
    html = web.get("/").text
    m = re.search(r'data-reversal-text="([^"]+)"', html)
    assert m and m.group(1) == headline
    assert "명부에서 못 찾았습니다" not in html
    for city in ("busan", "daegu", "daejeon", "gwangju"):
        h = web.get(f"/slip/{city}/electrical").text
        assert "명부에서 못 찾았습니다" not in h
    principles = web.get("/principles").text
    assert "명부에서 못 찾았습니다" not in principles
    assert "조회 명부 내 정확 일치 미확인" in principles


def test_health_핫픽스에_v12_2가_기록된다(web):
    health = web.get("/api/health").json()
    hot = health["callslip"]["hotfixes"]
    assert "v12.2-source-badge-api-call-guide" in hot
    assert "v12.2-neutral-reversal-headline" in hot
