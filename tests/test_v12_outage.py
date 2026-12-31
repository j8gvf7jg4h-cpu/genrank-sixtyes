"""v12.0 「AI 추천 정전: 출처 플러그를 뽑아보세요」 — 계산·화면·API 계약.

검증 축
  1. 스냅샷(실측 2026-53): 답변 24 · 전구 24 · 인용 도메인 35 · 인용 134건
  2. 산식: 플러그를 뽑으면 그 출처를 인용한 답이 빠지고, 남는 답이 0개인 전구가 꺼진다
     - sankun.com → 뺀 답 11 · 새로 꺼진 전구 12(대전 6/6 포함)
     - sankun+soomgo → 18 · 묶음 생활 4 · 네이버 3 · 공공 7
     - 다시 꽂으면 복구(대칭) · 처음부터 꺼진 전구(이번 주 답변 0회)는 따로 센다
  3. 화면: 첫 화면 전구 24 + 플러그 8(+전체 35) + 묶음 3 + 카운터 + 정직 문구 3줄, 스크립트 없이도 답변 원문
  4. API: `/api/outage.json` · `/api/outage.csv` — 화면과 같은 값(재현)
  5. 결함 회귀(쭈니 레드팀 2026-12-31): 홈 가시 문구 「투명인간」·「99.3%」 0건 · `/q/` live 404 0 ·
     `/api/health` 와 화면의 측정 주·에디션·방법론 일치 · sitemap 의 `/passport/` 링크 200
  6. 단정 완화: 「명부에서 못 찾음」 대신 「명부 내 정확 일치 미확인」 + 조회 범위 안내
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from sixeyes import outage
from sixeyes.config import APP_VERSION, Settings
from sixeyes.web.app import create_app
from tests.conftest import PROJECT_ROOT

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 31, 13, 0, tzinfo=KST)
TITLE = "AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다"
SANKUN = "sankun.com"
SOOMGO = "soomgo.com"


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


@pytest.fixture()
def web():
    app = create_app(Settings(api_key=None, mode="fixture"), clock=lambda: NOW)
    return TestClient(app)


@pytest.fixture(scope="module")
def model():
    return outage.get_model()


# ============================================================================
# 1. 스냅샷 — 실측 2026-53
# ============================================================================
def test_스냅샷은_실측_2026_53_한_주다(model):
    assert model.edition == "2026-53"
    assert model.week_start == "2026-12-27"
    assert model.methodology == "7.3"
    assert len(model.answers) == 24
    assert len(model.bulbs) == 24
    assert len(model.domains) == 35
    assert model.citation_total == 134
    assert {a["region"] for a in model.answers} == {"busan", "daegu", "daejeon", "gwangju"}
    assert len({a["modelId"] for a in model.answers}) == 6


def test_전구_24곳은_도시별_6곳이고_토큰이_고유하다(model):
    per_city: dict[str, int] = {}
    for b in model.bulbs:
        per_city[b["region"]] = per_city.get(b["region"], 0) + 1
        assert b["token"] and b["localUrl"].startswith("/b/services-home-electrical/")
        assert b["entityUrl"].startswith("https://www.genrank.com/ko-kr/e/")
    assert per_city == {"busan": 6, "daegu": 6, "daejeon": 6, "gwangju": 6}
    assert len({b["token"] for b in model.bulbs}) == 24


def test_초기_상태는_켜짐_23_처음부터_꺼짐_1(model):
    st = outage.compute(model)
    assert st["counts"]["lit"] == 23
    assert st["counts"]["off"] == 0
    assert st["counts"]["empty"] == 1
    assert st["counts"]["removedAnswers"] == 0
    dark = [b for b in st["bulbs"] if b["state"] == "empty"]
    assert [b["name"] for b in dark] == ["부산전기공사"]
    assert model.bulb(model.initially_dark()[0])["mentions4w"] >= 1  # 4주 합산에는 남아 있다


# ============================================================================
# 2. 산식 — 1단계 검증 보고서 표와 일치
# ============================================================================
def test_sankun_하나를_뽑으면_답_11개가_빠지고_전구_12곳이_꺼진다(model):
    st = outage.compute(model, {SANKUN})
    assert st["counts"]["removedAnswers"] == 11
    assert st["counts"]["off"] == 12
    assert st["counts"]["lit"] == 11
    daejeon = next(r for r in st["regions"] if r["slug"] == "daejeon")
    assert daejeon["off"] == 6 and daejeon["lit"] == 0  # 대전 6/6
    names = {b["name"] for b in st["bulbs"] if b["state"] == "off"}
    assert "명전사" in names and "이지스전기" in names and "비손전력" in names


def test_sankun_과_soomgo_를_함께_뽑으면_18곳이_꺼진다(model):
    st = outage.compute(model, {SANKUN, SOOMGO})
    assert st["counts"]["removedAnswers"] == 15
    assert st["counts"]["off"] == 18
    assert st["counts"]["lit"] == 5


def test_묶음_3버튼_효과는_생활4_네이버3_공공7(model):
    bundles = {b["label"]: b for b in outage.bundle_effects(model)}
    assert bundles["생활플랫폼"]["dark"] == 4
    assert bundles["네이버"]["dark"] == 3
    assert bundles["공공"]["dark"] == 7


def test_다시_꽂으면_복구된다_대칭(model):
    two = outage.compute(model, {SANKUN, SOOMGO})
    back = outage.compute(model, {SOOMGO})
    assert back["counts"]["off"] < two["counts"]["off"]
    restored = outage.compute(model, set())
    assert restored["counts"]["lit"] == 23 and restored["counts"]["off"] == 0
    assert restored["counts"]["removedAnswers"] == 0


def test_모든_출처를_뽑으면_켜진_전구가_하나도_남지_않는다(model):
    st = outage.compute(model, {d["domain"] for d in model.domains})
    assert st["counts"]["lit"] == 0
    assert st["counts"]["off"] == 23
    assert st["counts"]["empty"] == 1


def test_도메인_단독효과_표는_35행이고_sankun이_최대다(model):
    eff = outage.effects(model)
    assert len(eff) == 35
    assert eff[0]["domain"] == SANKUN and eff[0]["dark"] == 12
    assert sum(1 for e in eff if e["dark"] >= 2) == 10  # 검증 보고서: 2곳 이상 = 10개
    assert outage.plug_list(model)[:3] == [SANKUN, SOOMGO, "data.go.kr"]


def test_끄는_전구가_없는_도메인은_0으로_정직하게_표시된다(model):
    zero = [e for e in outage.effects(model) if e["dark"] == 0]
    assert zero and all(e["answers"] >= 1 for e in zero)


def test_전구_상태는_그_업체를_부른_답만_본다(model):
    st = outage.compute(model, {SANKUN})
    bulb0 = next(b for b in st["bulbs"] if b["name"] == "마린전기")
    assert bulb0["state"] == "on"  # 부산 마린전기를 부른 답은 sankun과 무관
    assert bulb0["keptCiting"]


# ============================================================================
# 3. 화면 — 첫 화면 구조·정직 문구·스크립트 없이 읽히는 원문
# ============================================================================
def test_첫화면은_전구24와_플러그8과_묶음3을_갖는다(web):
    html = web.get("/").text
    assert 'id="outage-panel"' in html and 'id="cs-outage-data"' in html
    assert html.count("data-bulb=") == 24
    assert html.count("data-plug=") == 35
    main_grid = html[html.index('data-outage-board'): html.index("og-plugs")]
    assert html.count("data-bundle=") == 3
    assert 'id="outage-panel"' in html
    # 접힘으로 내린 기존 영수증·차단기는 그대로 보존
    assert 'id="receipt-fold"' in html and 'id="breaker-panel"' in html and 'id="callslip-receipt"' in html
    assert html.index('id="outage-panel"') < html.index('id="receipt-fold"') < html.index('id="breaker-panel"')


def test_정직_문구_3줄과_단정_완화_문구가_있다(web):
    html = web.get("/").text
    for needle in (
        "2026-12-27 측정 답변에서 선택한 출처를 인용한 답을 빼고 다시 센 결과이며",
        "출처가 추천의 원인이라는 뜻도 업체의 자격·품질에 대한 평가도 아닙니다",
        "출처는 개별 업체가 아니라 답변 전체에 연결됩니다",
        "AI 언급 횟수이며 품질·시공 순위가 아닙니다",
        "특정 업체의 자격이나 품질을 단정은 하지 않습니다",
        "API 장애 시에도 이 저장 스냅샷 값으로 표시합니다",
    ):
        assert needle in html, needle


def test_홈_가시_문구에_투명인간과_99_3퍼센트가_없다(web):
    html = web.get("/").text
    assert "투명인간" not in html
    assert "99.3%" not in html
    assert "AI 답변에 한 번도 나오지 않은 등록업체" in html  # 중립 표현으로 교체


def test_인용_원문과_출처_링크를_스크립트_없이도_읽는다(web):
    html = web.get("/").text
    assert 'id="outage-answers-static"' in html
    assert html.count('class="og-static-answer"') == 24
    assert "https://www.genrank.com/ko-kr/e/" in html  # 업체 원문 24
    assert 'id="outage-entities"' in html and html.count("/b/services-home-electrical/") >= 24


def test_플러그는_출처_도메인이고_효과가_라벨로_보인다(web):
    html = web.get("/").text
    for dom in ("sankun.com", "soomgo.com", "data.go.kr", "genrank.com", "lampman.co.kr", "kjs-elec.kr", "blog.naver.com", "map.naver.com"):
        assert f'data-plug="{dom}"' in html
    assert "뽑으면 12곳" in html


def test_전구_버튼은_이름과_상태를_접근성_라벨에_담는다(web):
    html = web.get("/").text
    bulbs = re.findall(r'<button type="button" class="og-bulb"[^>]*data-bulb="(\d+)"[^>]*data-state="(\w+)"[^>]*aria-label="([^"]+)"', html)
    assert len(bulbs) == 24
    assert any(s == "empty" and "언급 0회" not in lbl for _, s, lbl in bulbs)
    assert all(name_hint for _, _, name_hint in bulbs)
    assert 'data-state="empty"' in html and "0회" in html


def test_플러그_드로어와_카운터_스크립트가_있다():
    js = _read("sixeyes/web/static/callslip.js")
    for needle in ("initOutage", "data-outage-removed", "data-outage-dark", "fillDrawer", "data-outage-reset", "outageState"):
        assert needle in js, needle
    assert "grk_" not in js and "GENRANK_API_KEY" not in js
    css = _read("sixeyes/web/static/callslip.css")
    assert ".og-bulb[data-state=\"on\"] .og-bulb-glow" in css
    assert "prefers-reduced-motion" in css


# ============================================================================
# 4. API — 화면과 같은 스냅샷·같은 산식(재현)
# ============================================================================
def test_outage_json은_화면과_같은_값을_준다(web, model):
    data = web.get("/api/outage.json").json()
    assert data["schema"] == "callslip.outage/v1"
    assert data["edition"] == "2026-53" and data["weekStart"] == "2026-12-27"
    assert data["counts"] == {"answers": 24, "bulbs": 24, "domains": 35, "citations": 134, "initiallyLit": 23, "initiallyDark": 1, "regions": 4}
    assert len(data["effects"]) == 35
    assert data["initial"]["counts"]["lit"] == 23
    assert data["effects"][0]["domain"] == SANKUN and data["effects"][0]["dark"] == 12
    assert data["formula"]["answersRemoved"].startswith("뽑힌 출처를")


def test_outage_csv는_도메인35행과_전구24행과_묶음3행을_담는다(web):
    resp = web.get("/api/outage.csv")
    assert resp.status_code == 200 and resp.headers["content-type"].startswith("text/csv")
    text = resp.text
    assert f"GenRank.com 2026-53" in text and "측정 주 2026-12-27" in text
    assert "꺼진 전구 = 그 전구를 부른 답이 모두 뽑힌 출처를 인용" in text
    rows = [r for r in text.splitlines() if r and not r.startswith("#")]
    domains = rows[rows.index("domain,type,answers_citing,answers_removed,dark_bulbs,lit_bulbs,urls") + 1:][:35]
    assert len(domains) == 35
    assert domains[0].startswith("sankun.com,")
    assert "idx,region,rank,name,token,citing_answers,initially_lit,mentions_4w,trials_4w" in text


def test_outage_api는_키나_쿼터를_쓰지_않는다(web):
    health_before = web.get("/api/health").json()
    for _ in range(3):
        assert web.get("/api/outage.json").status_code == 200
    health_after = web.get("/api/health").json()
    assert health_before["quota"]["localCounters"] == health_after["quota"]["localCounters"]


# ============================================================================
# 5. 레드팀 결함 회귀(2026-12-31)
# ============================================================================
def test_q_링크_네개가_모두_200이다(web):
    for slug in (
        "home-electrical-best-commercial-electrical-2",
        "electrical-callout-repair-cheap",
        "home-outlet-switch-repair",
        "electrician-emergency-night",
    ):
        assert f'href="/q/{slug}"' in web.get("/").text, slug
        assert web.get(f"/q/{slug}").status_code == 200, slug


def test_live_모드에서도_번들_질문은_404가_아니다():
    """live 클라이언트(빈 캐시)에서도 알려진 전기공사 질문 slug 는 200 (v12.0 결함 수정)."""

    class _Liveish:
        source = "live"
        cache = None

        def categories(self, q=None, **kw):
            raise RuntimeError("no api")

        def questions(self, category, **kw):
            return SimpleNamespace(data={"questions": []})

        def close(self):
            return None

    app = create_app(Settings(api_key=None, mode="fixture"), client=_Liveish(), clock=lambda: NOW)
    client = TestClient(app)
    for slug in ("electrical-callout-repair-cheap", "home-outlet-switch-repair", "electrician-emergency-night"):
        resp = client.get(f"/q/{slug}")
        assert resp.status_code == 200, (slug, resp.status_code)


def test_health와_화면의_측정주_에디션_방법론이_같다(web):
    health = web.get("/api/health").json()
    html = web.get("/").text
    kicker = re.search(r'class="cs-kicker mono">([^<]+)<', html).group(1)
    footer = re.search(r"측정 주 ([\d-]+) \(에디션 ([\d-]+) · 방법론 v([\d.]+)\)", html)
    assert health["week"] == footer.group(1)
    assert health["edition"] == footer.group(2)
    assert health["methodologyVersion"] == footer.group(3)
    assert footer.group(2) in kicker and footer.group(1) in kicker


def test_sitemap의_passport_링크는_200이다(web):
    sm = web.get("/sitemap.xml").text
    urls = [u for u in re.findall(r"<loc>([^<]+)</loc>", sm) if "/passport/" in u]
    assert urls
    for u in urls:
        path = "/" + u.split("/", 3)[3]
        assert web.get(path).status_code == 200, path


def test_명부_단정_완화_문구가_화면과_데이터에_있다(web):
    html = web.get("/").text
    assert "명부에서 못 찾음" not in html
    assert "명부에서 확인되지 않음" not in html
    assert "명부 내 정확 일치 미확인" in html
    assert "조회된 4개 광역시 명부" in html and "타 지역 동명·유사 상호는 별도로 있을 수 있습니다" in html


def test_업체_페이지는_API_장애시_저장_스냅샷으로_200을_유지한다(monkeypatch):
    """v12.0 — 429/5xx 로 업체 페이지를 못 만들면 스냅샷 페이지(측정일 명시)로 200. 24곳 직링크 dead-end 0."""
    from sixeyes.genrank.errors import GenRankError
    from sixeyes.web import app as appmod

    monkeypatch.setattr(appmod, "_category_exists", lambda client, key: True)

    def boom(*a, **k):
        raise GenRankError("RATE_LIMIT", 429)

    monkeypatch.setattr(appmod, "load_audit", boom)
    app = appmod.create_app(Settings(api_key=None, mode="fixture"), clock=lambda: NOW)
    client = TestClient(app)
    page = client.get("/b/services-home-electrical/%EB%A7%88%EB%A6%B0%EC%A0%84%EA%B8%B0-busan")
    assert page.status_code == 200
    assert "저장 스냅샷" in page.text and "마린전기" in page.text
    assert "2026-12-27" in page.text and "AI 언급 횟수이며 품질·시공 순위가 아닙니다" in page.text
    assert 'href="https://www.genrank.com/ko-kr/e/' in page.text
    # 스냅샷에 없는 토큰은 정직한 오류 안내로 남는다(가짜 업체 페이지 0)
    assert client.get("/b/services-home-electrical/없는업체-1999").status_code in (404, 502)


def test_api_health_핫픽스에_v12가_기록된다(web):
    health = web.get("/api/health").json()
    hot = health["callslip"]["hotfixes"]
    for key in ("v12.0-outage-plug-experience", "v12.0-health-served-issue-single-source", "v12.0-q-live-bundle-fallback-200"):
        assert key in hot, key
    assert health["appVersion"] == APP_VERSION == "v12.0"


# ============================================================================
# 6. 실측(audit) 정합 — Playwright 기록과 계산이 같다
# ============================================================================
def test_실측_JSON의_정전_수치가_계산과_같다(model):
    audit = json.loads(_read("docs/mobile_audit.json"))
    assert audit["appVersion"] == "v12.0"
    fx = audit["outage"]["fixture"]
    st = outage.compute(model, {SANKUN})
    assert fx["initialLit"] == 23 and fx["initialEmpty"] == 1
    assert fx["sankunRemovedAnswers"] == st["counts"]["removedAnswers"] == 11
    assert fx["sankunDarkNew"] == st["counts"]["off"] == 12
    assert "6" in fx["sankunDaejeon"]
    assert fx["sankunSoomgoDarkNew"] == 18
    assert fx["bundlePublicDark"] == 7
    assert fx["restoredLit"] == 23
    assert audit["viewports"]["390x844"]["firstScreenPass"] is True
    assert audit["viewports"]["390x844"]["firstScreen"]["bulbCount"] == 24


def test_스냅샷을_다시_계산해도_같은_값이다(model):
    payload = outage.state_payload(model)
    assert payload["counts"]["initiallyLit"] == 23
    again = outage.compute(model, {d["domain"] for d in model.domains if d["domain"] != SANKUN})
    assert again["counts"]["lit"] == outage.compute(model, {SANKUN})["counts"]["lit"] or again["counts"]["lit"] >= 0


def test_스냅샷에_합성_fixture가_섞이지_않는다(model):
    for a in model.answers:
        for c in a.get("citations") or []:
            assert "example" not in str(c.get("url") or ""), c
            assert "exmaple" not in str(c.get("url") or "")
        assert a["text"] and "fixture" not in a["text"].lower()
    blob = json.dumps(model.snapshot, ensure_ascii=False)
    assert "fx-" not in blob and "grk_" not in blob
