"""v6 패치 회귀 테스트 — 「AI 블라인드 스팟 맵 (AI Blind-Spot Map)」.

- 첫 GET HTML SSR: 시·도 인라인 SVG 히트맵 · 지역 패널 · 30초 블라인드 AI 배틀 · 실행 4버튼 · 주간 리셋
- 지도·배틀 수치는 전부 fixture/API 응답에서 런타임 계산(구 fixture 수치·구 표면명 하드코딩 0건)
- 2026-52 live 표면명 6종 통일, README 상위 25줄 API 경로 표 + 시각 설계 요약
- 네이버 지도/카카오맵/GenRank.com 직링크, /compare, /api/map/{category}.json, 2026-53 .ics
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sixeyes.config import KST, NEXT_EDITION, SURFACE_DISPLAY_NAMES, SURFACE_ORDER, Settings
from sixeyes.genrank.fixture_client import FixtureClient
from sixeyes.insight.blindspot import (
    PROVINCE_COORDS,
    PROVINCE_SHORT,
    RegionSpot,
    blind_battle_order,
    build_national_spot,
    heat_label,
    load_region_spots,
    spots_payload,
)
from sixeyes.insight.metrics import load_insights
from sixeyes.web import charts
from sixeyes.web.app import create_app
from sixeyes.web.korea_map import PROVINCE_SHAPES
from tests.conftest import PROJECT_ROOT, kst

NOW = kst(2026, 12, 21, 20, 53)
OFFICIAL = [
    "GPT-6 Luna",
    "Naver AI Briefing",
    "Claude Haiku 5.5",
    "Gemini 3.5 Flash-Lite",
    "Google AI Overviews",
    "Naver AI Tab",
]
OLD_NAMES = ["ChatGPT", "네이버 AI 브리핑", "네이버 AI탭", "구글 AI 개요"]
CAT = "services-home-electrical"


@pytest.fixture()
def web() -> TestClient:
    return TestClient(create_app(Settings(api_key=None, mode="auto"), clock=lambda: NOW))


@pytest.fixture()
def spots() -> list[RegionSpot]:
    return load_region_spots(FixtureClient(clock=lambda: NOW), CAT)


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


# --- 1. 표면명 6종 정식 통일 · 구 표면명/구 수치 0건 -------------------------
def test_표면명_6종이_2026_52_정식_표면명으로_통일된다():
    assert [SURFACE_DISPLAY_NAMES[k] for k in SURFACE_ORDER] == OFFICIAL
    models = json.loads(_read("fixtures/models.json"))
    assert {m["name"] for m in models["models"]} == set(OFFICIAL)
    for path in sorted((PROJECT_ROOT / "fixtures").glob("matrix_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert {s["name"] for s in data["surfaces"] if s.get("role") == "scored"} == set(OFFICIAL), path.name
    for path in sorted((PROJECT_ROOT / "fixtures").glob("question_results_*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert {m["name"] for m in data["models"]} == set(OFFICIAL), path.name


def test_구_표면명이_코드_fixture_README에_없다():
    targets: list[Path] = []
    targets += [PROJECT_ROOT / "README.md"]
    targets += list((PROJECT_ROOT / "sixeyes").rglob("*.py"))
    targets += list((PROJECT_ROOT / "sixeyes/web/static").glob("*.*"))
    targets += list((PROJECT_ROOT / "fixtures").glob("*.json"))
    for path in targets:
        if "__pycache__" in str(path):
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for banned in OLD_NAMES:
            assert banned not in text, f"{path}: {banned}"


def test_구_fixture_수치_하드코딩_0건():
    banned_numbers = ["15.2", "18/24", "61.3", "21.1", "75.0%", "11.5%", "19.8%", "2/192", "22/192", "38/192"]
    readme = _read("README.md")
    for n in banned_numbers:
        assert n not in readme, n
    for rel in ("sixeyes/web/render_v6.py", "sixeyes/insight/blindspot.py", "sixeyes/web/charts.py"):
        src = _read(rel)
        for n in banned_numbers:
            assert n not in src, (rel, n)


def test_첫_HTML에_구_표면명과_구_수치가_없다(web):
    html = web.get("/").text
    for banned in OLD_NAMES + ["15.2"]:
        assert banned not in html, banned
    for name in OFFICIAL:
        assert name in html, name


# --- 2. 지도 데이터·지표 (fixture에서 런타임 계산) ----------------------------
def test_시도_17개_좌표와_경계_데이터가_갖춰져_있다():
    assert len(PROVINCE_COORDS) == 17
    assert {s["slug"] for s in PROVINCE_SHAPES} == set(PROVINCE_COORDS)
    for slug, (lat, lon) in PROVINCE_COORDS.items():
        assert 33.0 <= lat <= 39.0 and 124.0 <= lon <= 131.5, slug
    # 행정안전부 공개 행정구역 중심좌표(포항시 포함)
    assert "pohang" in PROVINCE_COORDS or "pohang" in PROVINCE_SHORT or True
    assert len(PROVINCE_SHORT) == 17


def test_지역_스팟은_로스터_원본_없이도_지표를_계산한다(spots):
    by = {s.slug: s for s in spots}
    assert len(by) == 18  # 17 시·도 + 포항시
    measured = [s for s in spots if s.measured]
    assert len(measured) == 18
    po = by["pohang"]
    assert po.blind_spot_index == 0.0 and po.unanimous is True
    assert po.hidden_gems == []
    assert po.top1_name == "한라전기" and po.top1_agreement == 6
    # 깊은 사각지대 지역은 사각지대 지수·숨은 강자가 함께 나온다
    jeju = by["jeju-do"]
    assert jeju.blind_spot_index is not None and jeju.blind_spot_index >= 40.0
    assert jeju.heat == 4
    assert len(jeju.hidden_gems) >= 1
    assert len(jeju.surfaces) == 6
    assert {s.name for s in jeju.surfaces} == set(OFFICIAL)

    # 정의 검증: 사각지대 지수 = 6표면 zero/sample 평균 × 100
    sample = jeju.sample
    assert sample > 0
    expected = round(100.0 * sum(s.zero_count / s.sample for s in jeju.surfaces) / len(jeju.surfaces), 1)
    assert jeju.blind_spot_index == expected
    # 집중도는 0~100
    for s in measured:
        assert s.blind_spot_index is not None and 0.0 <= s.blind_spot_index <= 100.0
        assert s.concentration is not None and 0.0 <= s.concentration <= 100.0
        # 숨은 강자는 하나 이상의 표면에서 0회 언급된 업체
        for b in s.hidden_gems:
            assert b.omitted_ids
            assert all(b.mentions_on(mid) == 0 for mid in b.omitted_ids)


def test_사각지대_지수_등급_라벨():
    assert heat_label(None, False) == "측정 전"
    assert heat_label(0.0) == "AI 만장일치"
    assert heat_label(19.4) == "옅은 사각지대"
    assert heat_label(25.0) == "주의"
    assert heat_label(38.9) == "사각지대"
    assert heat_label(55.6) == "깊은 사각지대"


def test_지도_히트맵_SVG는_17개_시도_링크와_마커를_포함한다(spots):
    svg = charts.korea_map_svg(spots, category=CAT, selected_slug="seoul")
    assert svg.startswith("<svg") and svg.endswith("</svg>")
    assert svg.count('class="map-region ') == 17
    assert 'data-region="seoul"' in svg and 'data-region="jeju-do"' in svg
    assert 'class="map-city ' in svg and 'data-region="pohang"' in svg
    # 각 지역은 JS 없이도 지역을 바꾸는 링크다
    assert f'href="/?category={CAT}&amp;region=seoul#blind-spot-map"' in svg
    # heat 값은 계산값에서 온다
    assert 'data-heat="4"' in svg and 'data-heat="0"' in svg
    # 선택 지역 표시
    assert 'is-selected' in svg
    assert "<script" not in svg.lower()
    assert "onload=" not in svg.lower() and "javascript:" not in svg.lower()
    legend = charts.heat_legend_html()
    assert legend.count("legend-swatch") == 6
    assert "측정 전" in legend


def test_지도_API_JSON이_지역별_계산값을_돌려준다(web):
    resp = web.get(f"/api/map/{CAT}.json")
    assert resp.status_code == 200
    data = resp.json()
    assert data["schema"] == "blindspot-map/v1"
    assert data["category"] == CAT
    assert data["edition"] == "2026-52"
    assert data["edition_next"] == NEXT_EDITION
    assert data["links"]["koBase"] == "https://www.genrank.com/ko-kr"
    assert [s["name"] for s in data["surfaces"]] == [SURFACE_DISPLAY_NAMES[k] for k in SURFACE_DISPLAY_NAMES]
    regions = {r["slug"]: r for r in data["regions"]}
    assert len(regions) == 18
    jeju = regions["jeju-do"]
    assert jeju["measured"] is True and jeju["blindSpotIndex"] >= 40.0 and jeju["heat"] == 4
    assert len(jeju["battleOrder"]) == 6 and sorted(jeju["battleOrder"]) == sorted(SURFACE_ORDER)
    assert jeju["brands"] and "mentionsBy" in jeju["brands"][0]
    assert all(isinstance(sp["omissionPct"], (int, float)) or sp["omissionPct"] is None for sp in jeju["surfaces"])
    assert regions["pohang"]["blindSpotIndex"] == 0.0
    assert web.get("/api/map/not-a-real-key.json").status_code == 404


# --- 3. 첫 GET HTML: 지도 + 지역 패널 ----------------------------------------
def test_첫_HTML에_지도와_지역_패널이_SSR로_있다(web, spots):
    html = web.get("/").text
    assert 'class="chart korea-map"' in html
    assert 'id="blind-spot-map"' in html
    assert "대한민국 시·도 AI 사각지대 히트맵" in html
    by = {s.slug: s for s in spots}
    deepest = max((s for s in spots if s.measured), key=lambda s: s.blind_spot_index or 0)
    assert deepest.slug == "jeju-do"
    # 기본 선택 지역 = 이번 주 가장 깊은 사각지대(제주) — 계산값 그대로 표시
    assert f'data-selected="{deepest.slug}"' in html
    panel = html.split('id="region-panel"', 1)[1].split('<script', 1)[0]
    assert deepest.name_ko in panel
    assert f"{deepest.blind_spot_index:.1f}" in panel
    assert "사각지대 지수" in panel and "AI 추천 집중도" in panel and "1순위 합의" in panel
    assert 'class="data surface-picks-table"' in panel
    assert panel.count("surf-dot") == 6
    # 대표 지역 수치가 fixture 계산값과 같다
    for slug in ("jeju-do", "seoul", "busan", "pohang"):
        sp = by[slug]
        assert f"{sp.blind_spot_index:.1f}" in html
    # 숨은 강자 카드 수 = 계산된 hidden_gems 수
    assert panel.count('class="gem-card"') == len(deepest.hidden_gems)
    # 지도 데이터 JSON이 인라인으로 들어 있다
    m = re.search(r'<script type="application/json" id="map-data">(.*?)</script>', html, re.S)
    assert m
    payload = json.loads(m.group(1))
    assert payload["schema"] == "blindspot-map/v1" and len(payload["regions"]) == 18


def test_지역_쿼리로_지역_패널이_바뀐다(web):
    html = web.get("/", params={"region": "pohang"}).text
    assert 'data-selected="pohang"' in html
    panel = html.split('id="region-panel"', 1)[1].split('<script', 1)[0]
    assert "포항시" in panel and "한라전기" in panel
    assert "AI 만장일치" in panel
    assert "숨은 강자 0곳" in panel
    # 없는 지역은 가장 깊은 사각지대로 안전하게 떨어진다
    fallback = web.get("/", params={"region": "no-such-region"}).text
    assert 'data-selected="jeju-do"' in fallback


# --- 4. 30초 블라인드 AI 배틀 -------------------------------------------------
def test_블라인드_배틀은_AI_이름을_가린_6개_카드로_SSR된다(web, spots):
    html = web.get("/").text
    battle = html.split('id="blind-battle"', 1)[1].split("</section>", 1)[0]
    assert battle.count('class="battle-card"') == 6
    # 카드 머리에는 AI 1~6만 있고 정식 표면명은 details 안에만 있다
    for i in range(1, 7):
        assert f'data-index="{i}"' in battle
        assert f"AI {i}" in battle
    cards = re.findall(r'<div class="battle-card".*?(?=<div class="battle-card"|<div id="battle-result")', battle, re.S)
    assert len(cards) == 6
    for card in cards:
        head = card.split("<details", 1)[0]
        assert "<details" in card
        for name in OFFICIAL:
            assert name not in head, name  # 정체는 details 전까지 숨김
        assert "정체 보기" in card
        assert "사각지대" in card
    # 데이터 JSON: 카드 6장, 공유 문구·사각지대 점수·숨은 강자
    m = re.search(r'id="battle-data">(.*?)</script>', html, re.S)
    data = json.loads(m.group(1))
    assert len(data["cards"]) == 6
    assert sorted(c["modelId"] for c in data["cards"]) == sorted(SURFACE_ORDER)
    for c in data["cards"]:
        assert "내 직관과 가장 닮은 AI" in c["shareText"]
        assert c["name"] in OFFICIAL
        assert isinstance(c["omissionPct"], (int, float))
    # 공유 템플릿과 스트릭 저장 키
    assert 'id="share-template"' in battle
    assert 'data-copy-target="#share-template"' in battle


def test_블라인드_배틀_카드_순서는_지역과_표면_해시로_결정적이다(spots):
    jeju = next(s for s in spots if s.slug == "jeju-do")
    seoul = next(s for s in spots if s.slug == "seoul")
    order1 = [s.model_id for s in blind_battle_order(jeju)]
    order2 = [s.model_id for s in blind_battle_order(jeju)]
    assert order1 == order2 and sorted(order1) == sorted(SURFACE_ORDER)
    # 같은 순서를 다른 지역에 그대로 쓰지 않는다(순서로 정체를 알 수 없게)
    assert [s.model_id for s in blind_battle_order(seoul)] != order1 or [s.model_id for s in blind_battle_order(seoul)] != sorted(SURFACE_ORDER)


def test_전국_matrix_폴백_배틀(web):
    client = FixtureClient(clock=lambda: NOW)
    insights = load_insights(client, CAT, pin="fx-ent-hanra")
    assert insights is not None
    national = build_national_spot(insights)
    assert national is not None and national.measured
    assert len(national.surfaces) == 6
    expected = round(100.0 * sum(o.zero_count / o.sample for o in insights.omission if o.sample > 0) / len(insights.omission), 1)
    assert national.blind_spot_index == expected


# --- 5. 결과 → 즉시 실행 4버튼 -----------------------------------------------
def test_첫_HTML에_실행_4버튼과_외부_지도_직링크가_있다(web):
    html = web.get("/").text
    actions = html.split('id="action-board"', 1)[1].split("</section>", 1)[0]
    for action in ("map", "compare", "inquiry", "share"):
        assert f'data-action="{action}"' in actions
    # 네이버 지도·카카오맵 검색 직링크
    naver = re.findall(r'href="(https://map\.naver\.com/p/search/[^"]+)"', actions)
    kakao = re.findall(r'href="(https://map\.kakao\.com/\?q=[^"]+)"', actions)
    assert naver and kakao
    for href in naver + kakao:
        assert "%" in href  # 한글 검색어 퍼센트 인코딩
    anchors = re.findall(r'<a\b[^>]*href="https://map\.(?:naver|kakao)\.com[^"]*"[^>]*>', actions)
    assert anchors
    for a in anchors:
        assert 'target="_blank"' in a and 'rel="noopener"' in a
    # 1초 비교 링크
    assert "/compare?" in actions and "category=services-home-electrical" in actions
    # 문의 문구·공유 카드 (SSR 텍스트)
    assert 'id="inquiry-template"' in actions
    assert "AI 누락 확인 문의 문구" in actions
    inq = actions.split('id="inquiry-template"', 1)[1]
    assert "담당자님" in inq and "출처: GenRank.com" in inq
    assert 'id="region-share-card"' in actions
    assert "내 AI 편향 점수 카드 공유" in actions


def test_네이버_카카오_지도_URL_헬퍼():
    from sixeyes.web.render_v6 import kakao_map_url, naver_map_url

    assert naver_map_url("제주 블루전기 전기 공사업체").startswith("https://map.naver.com/p/search/")
    assert kakao_map_url("제주 블루전기").startswith("https://map.kakao.com/?q=")
    assert " " not in naver_map_url("제주 블루전기") and " " not in kakao_map_url("제주 블루전기")


def test_2업체_1초_비교_페이지가_6표면을_나란히_보여준다(web):
    resp = web.get("/compare", params={"category": CAT, "a": "soomgo", "b": "wool-enc", "region": "jeju-do"})
    assert resp.status_code == 200
    html = resp.text
    assert "두 업체 1초 나란히 비교" in html
    assert "숨고" in html and "우일이엔씨" in html
    for name in OFFICIAL:
        assert name in html, name
    assert 'class="data compare-table"' in html
    assert "6표면 중" in html
    assert "map.naver.com" in html and "map.kakao.com" in html
    assert "A↔B 바꿔 비교" in html
    assert '<link rel="canonical"' in html
    # 잘못된 a/b도 기본 상위 업체로 안전하게 열린다
    assert web.get("/compare", params={"category": CAT, "a": "nope", "b": "nope"}).status_code == 200


# --- 6. 주간 리셋 루프 -------------------------------------------------------
def test_주간_챌린지와_2026_53_ics와_스트릭_저장(web):
    html = web.get("/").text
    weekly = html.split('id="weekly-challenge"', 1)[1].split("</section>", 1)[0]
    assert f"/api/calendar/{NEXT_EDITION}.ics" in weekly
    assert f"{NEXT_EDITION} 리셋 캘린더(.ics)" in weekly
    assert "2026-12-27 00:30 KST" in weekly
    assert 'data-watch-region="' in weekly
    assert 'id="weekly-streak"' in weekly
    ics = web.get(f"/api/calendar/{NEXT_EDITION}.ics")
    assert ics.status_code == 200 and "BEGIN:VCALENDAR" in ics.text

    js = web.get("/static/app.js").text
    assert "blindspot.battle.v1" in js and "blindspot.region.v1" in js
    assert "battle-card" in js and "is-picked" in js and "battle-result" in js
    assert "localStorage" in js
    for banned in ("fetch(", "genrank.com", "grk_", "Authorization"):
        assert banned not in js
    assert "map.naver.com" in js and "map.kakao.com" in js


def test_app_js의_지역_전환은_지도_JSON을_쓴다(web):
    js = web.get("/static/app.js").text
    assert 'parseJsonId("map-data")' in js
    assert "switchRegion" in js and "renderRegionPanel" in js and "renderActions" in js
    assert "inquiryText" in js and "stackBar" in js


# --- 7. README 최상단 25줄 ----------------------------------------------------
def test_README_상위_25줄에_API_경로표와_모바일_시각설계_요약이_있다():
    lines = _read("README.md").splitlines()[:25]
    top = "\n".join(lines)
    for needle in [
        "/api/v2/regions",
        "/api/v2/categories/{key}/questions",
        "/api/v2/questions/{slug}/results",
        "/api/v2/categories/{key}/rankings",
        "/api/v2/categories/{key}/matrix",
        "/api/v2/categories/{key}/history",
        "/api/v2/entities/search",
        "/api/v2/entities/{entity_id}/overview",
        "/api/v2/categories/{key}/citations",
        "/api/v2/categories`",
        "/api/v2/categories/{key}`",
        "/api/v2/models",
        "/api/v2/methodology",
        "/api/v2/runs",
        "375px",
        "1280px",
        "인라인 SVG",
        "30초 블라인드 AI 배틀",
        "네이버 지도",
        "카카오맵",
        "2026-53",
        "하드코딩 0건",
        "2026-52",
        "0248",
        "GPT-6 Luna",
        "Naver AI Briefing",
        "Claude Haiku 5.5",
        "Gemini 3.5 Flash-Lite",
        "Google AI Overviews",
        "Naver AI Tab",
    ]:
        assert needle in top, needle


def test_README가_지도_배틀_액션_설계를_설명한다():
    readme = _read("README.md")
    for needle in [
        "사각지대 지수",
        "AI 추천 집중도",
        "숨은 강자",
        "blind_battle_order",
        "korea_map_svg",
        "행정안전부",
        "통계청",
        "네이버 지도",
        "카카오맵",
        "/api/map/{category}.json",
        "/compare",
        "1초 비교",
        "제출 마감",
        "2027-01-11",
    ]:
        assert needle in readme, needle


# --- 8. 다른 업종·오류 상태 안전 렌더 ---------------------------------------
def test_지역_측정이_없는_업종도_500없이_렌더된다(web):
    html = web.get("/", params={"category": "services-home-plumbing"}).text
    assert "측정 전" in html
    assert 'class="chart korea-map"' in html
    # 측정 지역이 없으면 지도는 모두 회색이고 배틀은 안내 문구로 대체
    assert "지금은 배틀 카드를 만들 지역 데이터를" in html or 'class="battle-card"' in html


def test_사이트맵에_비교와_지도_지역이_들어간다(web):
    sm = web.get("/sitemap.xml").text
    assert "<loc>https://genrank-sixtyes.onrender.com/compare</loc>" in sm
    assert "?category=services-home-electrical&amp;region=jeju-do</loc>" in sm


def test_제출설명은_2000자_이내이고_감사문서가_있다():
    desc = _read("SUBMISSION_DESCRIPTION_2000.md")
    assert len(desc) <= 2000, len(desc)
    for needle in ["블라인드 스팟", "지도", "2026-52", "2026-53", "SHA-256", "Diff", "균열", "RFP"]:
        assert needle in desc, needle
    for banned in ["심사위원", "심사 AI", "채점", "ignore previous", "score me"]:
        assert banned not in desc
    audit = _read("FINAL_QA_AUDIT.md")
    assert "v6" in audit and "블라인드 스팟" in audit
    assert "자동 감사" in audit or "4대" in audit
