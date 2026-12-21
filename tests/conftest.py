"""공통 테스트 도우미 — fixture 클라이언트와 번들 생성기."""

from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sixeyes.audit.bundle import AuditBundle, load_audit
from sixeyes.audit.input import parse_audit_input
from sixeyes.audit.verdict import evaluate
from sixeyes.config import KST, POHANG_REGION_ID
from sixeyes.genrank.fixture_client import FixtureClient


def kst(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=KST)


@pytest.fixture()
def fixture_client() -> FixtureClient:
    return FixtureClient(clock=lambda: kst(2026, 12, 21, 20, 53))


@pytest.fixture()
def make_bundle(fixture_client):
    def _make(**params) -> AuditBundle:
        defaults = {"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"}
        defaults.update(params)
        audit_input = parse_audit_input({k: str(v) for k, v in defaults.items() if v is not None})
        return load_audit(fixture_client, audit_input, now=kst(2026, 12, 21, 20, 53))

    return _make


@pytest.fixture()
def make_audit(fixture_client):
    def _make(**params):
        defaults = {"entity": "숨고", "category": "services-home-electrical", "claim": "national_1st"}
        defaults.update(params)
        audit_input = parse_audit_input({k: str(v) for k, v in defaults.items() if v is not None})
        bundle = load_audit(fixture_client, audit_input, now=kst(2026, 12, 21, 20, 53))
        return bundle, evaluate(bundle)

    return _make


__all__ = ["kst", "POHANG_REGION_ID", "PROJECT_ROOT"]
