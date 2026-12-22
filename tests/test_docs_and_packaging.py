"""문서·패키징 요구사항 점검 테스트."""

from __future__ import annotations

from tests.conftest import PROJECT_ROOT

REQUIRED_FILES = [
    "README.md",
    ".env.example",
    ".gitignore",
    "requirements.txt",
    "run.py",
    "sixeyes/__init__.py",
    "sixeyes/config.py",
    "sixeyes/genrank/client.py",
    "sixeyes/genrank/fixture_client.py",
    "sixeyes/genrank/quota.py",
    "sixeyes/genrank/cache.py",
    "sixeyes/genrank/types.py",
    "sixeyes/genrank/endpoints.py",
    "sixeyes/genrank/errors.py",
    "sixeyes/audit/bundle.py",
    "sixeyes/audit/verdict.py",
    "sixeyes/audit/rules.py",
    "sixeyes/audit/input.py",
    "sixeyes/audit/history.py",
    "sixeyes/audit/surface.py",
    "sixeyes/audit/fit.py",
    "sixeyes/audit/sources.py",
    "sixeyes/audit/format.py",
    "sixeyes/audit/docid.py",
    "sixeyes/web/app.py",
    "sixeyes/web/render.py",
    "sixeyes/web/render_callslip.py",
    "sixeyes/insight/callslip.py",
    "sixeyes/web/static/style.css",
    "sixeyes/web/static/app.js",
    "sixeyes/web/static/callslip.css",
    "sixeyes/web/static/callslip.js",
    "sixeyes/web/static/receipt_skin.css",
    "app/main.py",
    "docs/API_QUIRKS.md",
    "docs/ARCHITECTURE.md",
    "docs/LIVE_SERVER_GUIDE.md",
    "docs/FIXTURE_NOTES.md",
    "docs/VERIFICATION.md",
]


def _read(rel: str) -> str:
    return (PROJECT_ROOT / rel).read_text(encoding="utf-8")


def test_필수_파일이_모두_있다():
    for rel in REQUIRED_FILES:
        assert (PROJECT_ROOT / rel).exists(), rel


def test_README가_요구_내용을_담는다():
    readme = _read("README.md")
    # 첫 문단에 사용자·상황 한 문장
    first_para = readme.strip().split("\n\n")[0] + "\n\n" + readme.strip().split("\n\n")[1]
    assert "CallSlip" in first_para
    assert "전화 걸기 10초 전" in first_para
    assert "통화 체크 영수증" in first_para
    assert "영수증" in readme and "합의 부족" in readme
    assert "협력업체" in readme or "건물·시설 관리자" in readme
    assert "설비" in readme or "자영업자" in readme
    for needle in [
        "GENRANK_API_KEY",
        ".env",
        "pytest",
        "30",
        "1,000",
        "10,000",
        "2027-01-19",
        "2027-01-11",
        "출처: GenRank.com",
        "fixture",
        "실서버",
        "예시 데이터",
        "AI 도구",
        "로그인",
        "entity.site",
        "2026-52",
        "v7.2",
        "v7.3",
        "uvicorn",
        "DEMO FALLBACK",
    ]:
        assert needle in readme, needle


def test_문서에_한도_상수와_기한이_정확히_적혀_있다():
    for rel in ["README.md", "docs/LIVE_SERVER_GUIDE.md", "docs/API_QUIRKS.md"]:
        text = _read(rel)
        if rel == "docs/API_QUIRKS.md":
            assert "30" in text and "2027-01-19" in text
            continue
        assert "2027-01-19" in text
        assert "1,000" in text
        assert "10,000" in text


def test_환경변수_예시는_필수_변수를_설명한다():
    env = _read(".env.example")
    assert "GENRANK_API_KEY" in env
    assert "GENRANK_MODE" in env
    assert "auto" in env and "fixture" in env and "live" in env
    assert "GENRANK_BASE_URL" in env
    assert "https://www.genrank.com/api/v2" in env


def test_requirements에_필요한_의존성만_있다():
    req = _read("requirements.txt")
    for name in ["fastapi", "uvicorn", "httpx", "pydantic", "pytest"]:
        assert name in req.lower(), name


def test_문서가_8가지_구조_차이를_모두_설명한다():
    text = _read("docs/API_QUIRKS.md")
    for needle in [
        "/history",
        "최상위",
        "window",
        "weeks",
        "0~100",
        "cells_4w",
        "8표면",
        "weight",
        "meta.scope",
        "national",
        "collection",
        "blog.naver.com",
        "portal",
        "question_rank_formula",
        "publish_gate",
        "gate",
        "entity.site",
        "null",
        "2026-52",
        "62.8999",
        "200.9959",
    ]:
        assert needle in text, needle


def test_실서버_연결_가이드가_환경변수와_검증_절차를_설명한다():
    text = _read("docs/LIVE_SERVER_GUIDE.md")
    for needle in [
        "GENRANK_API_KEY",
        ".env",
        "/api/health",
        "/runs",
        "2027-01-19",
        "uvicorn",
        "pytest",
        "fixture",
        "curl",
    ]:
        assert needle in text, needle
