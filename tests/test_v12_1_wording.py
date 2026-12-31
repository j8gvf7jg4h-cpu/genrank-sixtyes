"""v12.1 — 옛 P0 문구 잔존 수리 계약.

- `/slip/<도시>/electrical` 4장(부산·대전·광주·대구) H1·<title>·og·JSON-LD:
  옛 「AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다」(+ 대구 「대조할 수 없었습니다」) 삭제,
  12.0 관측 한정 문구(「AI 6표면 답변에 언급된 전기업체, …도장」)로 교체.
- 「빠뜨린」·「누락 표면」 가시·비가시(인라인 JSON 포함) 0건.
- 공개 README: 「투명인간」·「99.3%」·「명부에 없었」·「1위로 추천」 0건
  (3,257은 12.0 중립 문구 「AI 답변에 한 번도 나오지 않은 등록업체 3,257곳」으로만 남는다).
"""
from __future__ import annotations

import html as html_mod
import re
from datetime import datetime, timezone, timedelta

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import Settings
from sixeyes.web.app import create_app
from sixeyes.web.render_callslip import (
    SITUATION_TITLE,
    SITUATION_TITLE_CONFIRMED,
    SITUATION_TITLE_PENDING,
    SITUATION_TITLE_UNVERIFIABLE,
)
from tests.conftest import PROJECT_ROOT

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 31, 13, 0, tzinfo=KST)
CITIES = ("busan", "daejeon", "gwangju", "daegu")
OLD_PHRASES = (
    "1위로 추천",
    "명부에 없었",
    "대조할 수 없었",
    "빠뜨린",
    "누락 표면",
)
README_BANNED = ("투명인간", "99.3%", "명부에 없었", "1위로 추천")


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


def _h1(html: str) -> str:
    return html_mod.unescape(re.sub(r"<[^>]+>", "", re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S).group(1))).strip()


@pytest.fixture()
def web():
    app = create_app(Settings(api_key=None, mode="fixture"), clock=lambda: NOW)
    return TestClient(app)


def test_상황_문장_상수는_관측_한정_문구다():
    assert SITUATION_TITLE == "AI 6표면 답변에 언급된 전기업체, 명부 내 정확 일치 미확인"
    for text in (SITUATION_TITLE, SITUATION_TITLE_CONFIRMED, SITUATION_TITLE_UNVERIFIABLE, SITUATION_TITLE_PENDING):
        assert text.startswith("AI 6표면 답변에 언급된 전기업체, ")
        for banned in ("1위로 추천", "명부에 없었", "대조할 수 없었"):
            assert banned not in text


@pytest.mark.parametrize("city", CITIES)
def test_슬립_상세_4장에_옛_문구가_0건이다(web, city):
    resp = web.get(f"/slip/{city}/electrical")
    assert resp.status_code == 200
    html = resp.text
    # 부산·대전·광주 기본 = not_found → SITUATION_TITLE, 대구 기본 = 대조 불가 → SITUATION_TITLE_UNVERIFIABLE
    assert _h1(html) == (SITUATION_TITLE_UNVERIFIABLE if city == "daegu" else SITUATION_TITLE)
    for banned in OLD_PHRASES:
        assert banned not in html, (city, banned)
    for banned in README_BANNED:
        assert banned not in html, (city, banned)


def test_슬립_상세_상태별_문장은_도장과_맞는다(web):
    ok = web.get("/slip/daegu/electrical?biz=daesung-electric").text
    assert _h1(ok) == "대성전기, 등록 명부에서 확인"
    bad = web.get("/slip/daegu/electrical").text
    assert _h1(bad) == SITUATION_TITLE_UNVERIFIABLE
    assert "대조할 수 없었" not in bad


def test_슬립_페이지_JSON_포함_누락_표면_0건(web):
    for city in CITIES:
        html = web.get(f"/slip/{city}/electrical").text
        assert "누락 표면" not in html
    slips = web.get("/slips").text
    assert "누락 표면" not in slips


def test_공개_README에_옛_문구가_0건이다():
    readme = _read("README.md")
    for banned in README_BANNED:
        assert banned not in readme, banned
    assert "AI 답변에 한 번도 나오지 않은 등록업체" in readme


def test_about_페이지에_옛_판정_용어가_없다(web):
    resp = web.get("/about")
    assert resp.status_code == 200
    assert "뒷받침되지 않음" not in resp.text
    assert "명부 내 정확 일치 미확인" in resp.text
    assert "출처: GenRank.com" in resp.text


def test_사이트맵_b는_실제_전기공사_업체_24곳만_싣는다(web):
    import json as _json
    from urllib.parse import quote

    sm = web.get("/sitemap.xml").text
    locs = re.findall(r"<loc>([^<]+)</loc>", sm)
    b_paths = [u.split("genrank-sixtyes.onrender.com", 1)[-1] for u in locs if "/b/" in u]
    bulbs = _json.loads(_read("data/outage_2026-53.json"))["bulbs"]
    expected = {f"/b/services-home-electrical/{quote(b['token'], safe='')}" for b in bulbs}
    assert len(b_paths) == 24
    assert set(b_paths) == expected
    for banned in ("soomgo", "plumbing-example", "bosch-", "software-example", "ecount-erp", "toolbox-basic", "miso-electric"):
        assert banned not in sm, banned


def test_market_gap_json에_옛_문구가_없다(web):
    resp = web.get("/api/market-gap.json?job=electrical")
    assert resp.status_code == 200
    text = resp.text
    for banned in ("투명인간", "99.3%", "1위로 추천", "명부에 없었", "누락 표면", "뒷받침되지 않음"):
        assert banned not in text, banned
    assert "AI 답변에 한 번도 나오지 않은 등록업체 3,257곳" in text
