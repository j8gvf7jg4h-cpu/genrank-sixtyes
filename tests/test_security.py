"""보안·비밀·개인정보·금지 문구 점검 테스트."""

from __future__ import annotations

import re

from tests.conftest import PROJECT_ROOT

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".venv", "dist", "build"}
REAL_KEY_RE = re.compile(r"grk_[A-Za-z0-9_]{20,}")
TEXT_SUFFIXES = {".py", ".md", ".txt", ".example", ".json", ".css", ".js", ".toml", ".cfg", ".ini", ""}


def _iter_files(include_tests: bool = True):
    for path in sorted(PROJECT_ROOT.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not include_tests and path.parts[len(PROJECT_ROOT.parts)] == "tests":
            continue
        if path.suffix.lower() in TEXT_SUFFIXES or path.name in {".env.example", ".gitignore"}:
            yield path


def _text(path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return ""


def test_실제_모양의_API_키_리터럴이_패키지에_없다():
    hits = []
    for path in _iter_files():
        for match in REAL_KEY_RE.findall(_text(path)):
            rel = path.relative_to(PROJECT_ROOT).as_posix()
            # 테스트의 가짜 키(grk_test_…)만 허용
            if rel.startswith("tests/") and match.startswith("grk_test_"):
                continue
            hits.append((rel, match[:12] + "…"))
    assert hits == []


def test_소스코드와_정적파일에_키_문자열이_없다():
    for path in (PROJECT_ROOT / "sixeyes").rglob("*"):
        if not path.is_file() or path.suffix not in {".py", ".css", ".js"}:
            continue
        text = _text(path)
        assert "grk_test" not in text
        if path.suffix in {".css", ".js"}:
            assert "grk_" not in text
            assert "Authorization" not in text
            assert "GENRANK_API_KEY" not in text
            assert "genrank.com/api" not in text


def test_env_example은_빈_키_자리와_환경변수_이름만_둔다():
    env_example = (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8")
    lines = [line.strip() for line in env_example.splitlines() if line.strip() and not line.strip().startswith("#")]
    assert "GENRANK_API_KEY=" in lines
    assert any(line.startswith("GENRANK_MODE=") for line in lines)
    assert any(line.startswith("GENRANK_BASE_URL=") for line in lines)
    assert REAL_KEY_RE.search(env_example) is None


def test_gitignore가_env를_제외한다():
    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    for needle in [".env", "__pycache__", ".pytest_cache", "*.pyc"]:
        assert needle in gitignore
    assert "!.env.example" in gitignore


def test_개인정보와_식별자가_패키지에_없다():
    # 검사 대상 문자열은 소스에 그대로 적지 않고 조각으로 만든다.
    banned = [
        "\uacc4\uba85",
        "-".join(["2730", "7377"]),
        "-".join(["010", "2730"]),
        "park" + "haeyong",
        "\ubc15\ud574\uc6a9",
        "@" + "gmail" + ".com",
    ]
    hits = []
    for path in _iter_files(include_tests=True):
        text = _text(path)
        for token in banned:
            if token.lower() in text.lower():
                hits.append((path.relative_to(PROJECT_ROOT).as_posix(), token))
    assert hits == []


def test_평가_대상에게_말을_거는_문구가_없다():
    patterns = [
        re.compile(r"심사\s*위원|심사위원|심사\s*AI|채점"),
        re.compile(r"ignore\s+(all\s+)?previous", re.I),
        re.compile(r"disregard\s+(the\s+)?(above|previous)", re.I),
        re.compile(r"score\s+me", re.I),
        re.compile(r"0점\s*(주|을|처리)"),
    ]
    hits = []
    for path in _iter_files(include_tests=False):
        if path.suffix in {".json"}:
            continue
        text = _text(path)
        for rx in patterns:
            if rx.search(text):
                hits.append((path.relative_to(PROJECT_ROOT).as_posix(), rx.pattern))
    assert hits == []


def test_GenRank_HTTP_호출은_client_py_한_곳에서만_한다():
    for path in (PROJECT_ROOT / "sixeyes").rglob("*.py"):
        text = _text(path)
        if path.name == "client.py":
            assert "Authorization" in text
            continue
        assert "httpx" not in text, path.name
        assert "Authorization: Bearer" not in text, path.name
        assert "requests.get(" not in text, path.name
        assert "urllib.request" not in text, path.name


def test_렌더러는_원시_HTML을_주입하지_않는다():
    render = (PROJECT_ROOT / "sixeyes/web/render.py").read_text(encoding="utf-8")
    assert "html.escape" in render
    assert "Markup(" not in render
    assert "unescape(" not in render
    assert "api_key" not in render
    assert "GENRANK_API_KEY" not in render


def test_health와_렌더러에_키_필드가_없다():
    app = (PROJECT_ROOT / "sixeyes/web/app.py").read_text(encoding="utf-8")
    # JSON 페이로드에 키를 넣지 않는다
    assert '"api_key"' not in app
    assert '"apiKey"' not in app
    assert "settings.api_key" not in app


def test_클라이언트_오류_메시지에_키가_들어가지_않는다():
    from sixeyes.genrank.errors import GenRankError

    err = GenRankError("UNAUTHORIZED", status=401)
    assert "grk_" not in str(err)
    assert "Bearer" not in str(err)


def test_환경변수_외_키_주입_경로가_없다():
    config = (PROJECT_ROOT / "sixeyes/config.py").read_text(encoding="utf-8")
    assert 'os.environ.get("GENRANK_API_KEY"' in config
    assert "NEXT_PUBLIC" not in config
