#!/usr/bin/env python3
"""CallSlip (전화 전 10초 확인증) 로컬 실행 진입점: `python run.py` → http://127.0.0.1:8000

API 키가 없으면 자동으로 fixture(예시 데이터) 모드로 뜬다.
실서버: GENRANK_API_KEY=... python run.py
"""

from __future__ import annotations

import os

import uvicorn


def main() -> None:
    host = os.environ.get("SIXEYES_HOST", "127.0.0.1")
    port = int(os.environ.get("SIXEYES_PORT", "8000"))
    uvicorn.run("sixeyes.web.app:app", factory=True, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
