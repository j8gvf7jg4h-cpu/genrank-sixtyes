"""질의 문자열 → AuditInput 검증. 화이트리스트 정규식만 통과시킨다."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Mapping

from ..genrank import endpoints
from .rules import CLAIM_LABELS

MAX_ENTITY_LEN = 100
MAX_NOTE_LEN = 60


class InputError(ValueError):
    def __init__(self, field: str, message: str) -> None:
        self.field = field
        self.message = message
        super().__init__(message)


@dataclass(frozen=True)
class AuditInput:
    entity: str
    category: str
    claim: str
    region_id: str | None = None
    claim_n: int | None = None
    need: str | None = None
    week: str | None = None
    note: str | None = None


def _first(params: Mapping[str, str], name: str) -> str:
    value = params.get(name, "") if hasattr(params, "get") else ""
    return (value or "").strip()


def parse_audit_input(params: Mapping[str, str]) -> AuditInput:
    category = _first(params, "category").lower()
    if not category:
        raise InputError("category", "업종을 골라 주세요")
    try:
        endpoints.validate_category_key(category)
    except ValueError:
        raise InputError("category", "업종 형식이 올바르지 않습니다") from None

    entity_raw = _first(params, "entity")
    entity = entity_raw[:MAX_ENTITY_LEN].strip()
    if len(entity) < 2:
        raise InputError("entity", "업체 이름은 2자 이상 적어 주세요")

    claim = _first(params, "claim") or "national_1st"
    if claim not in CLAIM_LABELS:
        raise InputError("claim", "주장 유형을 골라 주세요")

    claim_n: int | None = None
    if claim == "top_n":
        raw_n = _first(params, "n") or _first(params, "claim_n")
        if not raw_n.isdigit():
            raise InputError("n", "상위 몇 위 안인지 숫자로 적어 주세요")
        claim_n = int(raw_n)
        if not 1 <= claim_n <= 1000:
            raise InputError("n", "상위 N위는 1~1000 사이여야 합니다")

    region_id = _first(params, "region") or _first(params, "region_id") or None
    if region_id:
        try:
            endpoints.validate_region_id(region_id)
        except ValueError:
            raise InputError("region", "지역 형식이 올바르지 않습니다") from None

    if claim == "regional_1st" and not region_id:
        raise InputError("region", "지역 1위 주장은 지역을 골라야 합니다")

    need = _first(params, "need") or None
    if need:
        try:
            endpoints.validate_question_slug(need)
        except ValueError:
            raise InputError("need", "질문 형식이 올바르지 않습니다") from None

    week = _first(params, "week") or None
    if week:
        try:
            endpoints.validate_week(week)
            parsed_week = date.fromisoformat(week)
        except ValueError:
            raise InputError("week", "측정 주 형식이 올바르지 않습니다") from None
        if parsed_week.weekday() != 6:
            raise InputError("week", "측정 주는 일요일 시작일이어야 합니다")
        week = parsed_week.isoformat()

    note = _first(params, "note")[:MAX_NOTE_LEN] or None
    return AuditInput(
        entity=entity,
        category=category,
        claim=claim,
        region_id=region_id,
        claim_n=claim_n,
        need=need,
        week=week,
        note=note,
    )


def looks_like_entity_token(text: str) -> bool:
    """id/slug 형태(공백 없음·영숫자·하이픈)인지. 이름 검색과 구분한다.

    라이브 GenRank 업체 slug는 한글+하이픈을 섞는다(예: 한라전기-pohang, 우일이엔씨-주식회사).
    하이픈이 들어간 한글 문자열을 slug로 보고 overview로 바로 조회한다.
    """
    if not text or text.isdigit():
        return False
    if re.match(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,127}$", text):
        return True
    return "-" in text and bool(re.match(r"^[A-Za-z0-9가-힣][A-Za-z0-9가-힣_-]{3,127}$", text))
