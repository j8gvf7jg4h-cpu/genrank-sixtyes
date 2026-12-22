"""`uvicorn app.main:app --port 8000` 진입점 — `sixeyes.web.app.create_app()` 팩토리를 그대로 쓴다.

환경변수 `GENRANK_API_KEY`가 없으면 자동으로 DEMO FALLBACK(fixture) 모드로 동작한다.
키는 서버 환경변수로만 주입하며 코드·문서·화면에 남기지 않는다.
"""

from __future__ import annotations

from sixeyes.web.app import create_app

app = create_app()
