"""화면·푸터·`/api/health` 가 같은 측정 주·에디션·방법론을 말하게 하는 단일 소스.

배포 실측 결함(v11.0): 화면은 live spot 의 `2026-53 / 7.3` 을, `/api/health` 는 설정 상수
`2026-12-20 / 7.2` 를 말해 서로 달랐다. 이제 렌더에 실제로 쓴 값(spot → slip)을 여기에 한 번 적고,
푸터·health 가 같은 값을 읽는다. 아직 아무 페이지도 렌더하지 않았으면 설정 기본값을 쓴다.
"""
from __future__ import annotations

from ..config import LATEST_COMPLETED_WEEK, LATEST_EDITION, LATEST_METHODOLOGY

_STATE: dict[str, str] = {}


def set_served(*, week_start: str | None = None, edition: str | None = None, methodology: str | None = None) -> dict[str, str]:
    """렌더에 쓴 측정 주·에디션·방법론을 기록한다(값이 있는 항목만)."""
    if week_start:
        _STATE["weekStart"] = str(week_start)
    if edition:
        _STATE["edition"] = str(edition)
    if methodology:
        _STATE["methodologyVersion"] = str(methodology)
    return served()


def served() -> dict[str, str]:
    """화면·푸터·health 공통 값. 기록이 없으면 설정 기본값."""
    return {
        "weekStart": _STATE.get("weekStart") or LATEST_COMPLETED_WEEK,
        "edition": _STATE.get("edition") or LATEST_EDITION,
        "methodologyVersion": _STATE.get("methodologyVersion") or LATEST_METHODOLOGY,
    }


def reset() -> None:
    """테스트용 — 기록 초기화."""
    _STATE.clear()
