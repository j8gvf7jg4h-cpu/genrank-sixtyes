"""GenRank API v2 경로·쿼리 빌더. 문자열 조합은 이 파일 한 곳에서만 한다."""

from __future__ import annotations

import re
from urllib.parse import quote

from ..config import LANGUAGE

CATEGORY_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,80}$")
# 라이브 GenRank slug는 한글+하이픈을 섞는다(예: 한라전기-pohang, 우일이엔씨-주식회사).
# 경로에 넣을 때는 quote(safe="")로 퍼센트 인코딩한다.
ENTITY_TOKEN_RE = re.compile(r"^[A-Za-z0-9가-힣][A-Za-z0-9가-힣_-]{1,127}$")
QUESTION_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,127}$")
WEEK_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REGION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{3,80}$")


def _check(value: str, pattern: re.Pattern[str], label: str) -> str:
    if not isinstance(value, str) or not pattern.match(value):
        raise ValueError(f"invalid {label}")
    return value


def validate_category_key(key: str) -> str:
    return _check(key, CATEGORY_KEY_RE, "category key")


def validate_entity_token(token: str) -> str:
    return _check(token, ENTITY_TOKEN_RE, "entity")


def validate_question_slug(slug: str) -> str:
    return _check(slug, QUESTION_SLUG_RE, "question slug")


def validate_week(week: str) -> str:
    return _check(week, WEEK_RE, "week")


def validate_region_id(region_id: str) -> str:
    return _check(region_id, REGION_ID_RE, "region_id")


def _week_params(week: str | None) -> dict[str, str]:
    return {"week": validate_week(week)} if week else {}


def categories_search(q: str | None = None, limit: int = 50) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "limit": limit}
    if q:
        params["q"] = q[:100]
    return "/categories", params


def category_detail(key: str) -> tuple[str, dict]:
    return f"/categories/{validate_category_key(key)}", {"language": LANGUAGE}


def rankings(key: str, week: str | None = None, limit: int = 100, offset: int = 0) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "limit": limit}
    if offset:
        params["offset"] = offset
    params.update(_week_params(week))
    return f"/categories/{validate_category_key(key)}/rankings", params


def history(
    key: str,
    weeks: int = 8,
    top: int = 10,
    entity: str | None = None,
) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "weeks": weeks, "top": top}
    if entity:
        params["entity"] = validate_entity_token(entity)
    return f"/categories/{validate_category_key(key)}/history", params


def matrix(key: str, limit: int = 15, pin: str | None = None) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "limit": limit}
    if pin:
        params["pin"] = validate_entity_token(pin)
    return f"/categories/{validate_category_key(key)}/matrix", params


def questions(key: str, region_id: str | None = None, limit: int = 200) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "limit": limit}
    if region_id:
        params["region_id"] = validate_region_id(region_id)
    return f"/categories/{validate_category_key(key)}/questions", params


def question_results(slug: str, region_id: str | None = None, week: str | None = None) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE}
    if region_id:
        params["region_id"] = validate_region_id(region_id)
    params.update(_week_params(week))
    return f"/questions/{validate_question_slug(slug)}/results", params


def entity_search(q: str, region_id: str | None = None, limit: int = 10) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "q": q[:100], "limit": limit}
    if region_id:
        params["region_id"] = validate_region_id(region_id)
    return "/entities/search", params


def entity_overview(entity_id: str, region_id: str | None = None) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE}
    if region_id:
        params["region_id"] = validate_region_id(region_id)
    return f"/entities/{quote(validate_entity_token(entity_id), safe='')}/overview", params


def citations(key: str, week: str | None = None, limit: int = 20, urls: int = 3) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE, "limit": limit, "urls": urls}
    params.update(_week_params(week))
    return f"/categories/{validate_category_key(key)}/citations", params


def regions() -> tuple[str, dict]:
    return "/regions", {"language": LANGUAGE}


def runs(scope: str = "national", weeks: int = 4) -> tuple[str, dict]:
    return "/runs", {"language": LANGUAGE, "scope": scope, "weeks": weeks}


def models(scope: str | None = None) -> tuple[str, dict]:
    params: dict = {"language": LANGUAGE}
    if scope:
        params["scope"] = scope
    return "/models", params


def methodology() -> tuple[str, dict]:
    return "/methodology", {"language": LANGUAGE}
