"""GenRank API v2 클라이언트 — HTTP 호출은 이 파일 하나뿐이다.

- Authorization: Bearer ${GENRANK_API_KEY} (서버 환경변수, 로그·오류에 키 값 없음)
- 타임아웃 8초, 503·네트워크·타임아웃 1회 재시도(600ms + 0~300ms 지터)
- 301 엔티티 병합: `redirected_to`의 새 id로 1회 재요청
- 304: 저장한 ETag로 If-None-Match → 저장 본문 재사용
- 429 RATE_LIMITED: Retry-After ≤ 2초일 때만 1회 재시도 / QUOTA_EXCEEDED: 재시도 안 함
- X-GenRank-Stale: 지연 대체 응답 표시
"""

from __future__ import annotations

import logging
import random
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

import httpx

from ..config import KST, Settings, now_kst
from . import endpoints
from .cache import WeekCache, make_key, ttl_for
from .errors import GenRankError
from .quota import QuotaTracker

logger = logging.getLogger("sixeyes.genrank")

REQUEST_TIMEOUT_SECONDS = 8.0
BACKOFF_BASE_SECONDS = 0.6
BACKOFF_JITTER_SECONDS = 0.3
MAX_RATE_LIMITED_RETRY_AFTER_SECONDS = 2.0


@dataclass
class ApiResponse:
    data: Any
    status: int = 200
    from_cache: bool = False
    stale_at: str | None = None
    etag: str | None = None
    redirected_from: str | None = None
    fetched_at: datetime = field(default_factory=now_kst)
    requested_path: str = ""
    source: str = "live"  # live | fixture


def _header(headers: Any, name: str) -> str | None:
    if headers is None:
        return None
    if hasattr(headers, "get"):
        value = headers.get(name)
        if value is not None:
            return str(value)
    lower = name.lower()
    for key, value in dict(headers).items():
        if key.lower() == lower:
            return str(value)
    return None


def _headers_to_dict(headers: Any) -> dict[str, str]:
    if headers is None:
        return {}
    return {str(k): str(v) for k, v in dict(headers).items()}


class GenRankClient:
    """실서버 클라이언트. 테스트에서는 httpx.MockTransport를 주입한다."""

    def __init__(
        self,
        settings: Settings,
        *,
        http_client: httpx.Client | None = None,
        cache: WeekCache | None = None,
        quota: QuotaTracker | None = None,
        clock: Callable[[], datetime] = now_kst,
        sleep: Callable[[float], None] = time.sleep,
        rng: random.Random | None = None,
    ) -> None:
        self.settings = settings
        self.clock = clock
        self.cache = cache or WeekCache(clock=clock)
        self.quota = quota or QuotaTracker(clock=clock)
        self._sleep = sleep
        self._rng = rng or random.Random(0)
        self._owns_http = http_client is None
        self._http = http_client or httpx.Client(
            base_url=self.settings.base_url,
            timeout=REQUEST_TIMEOUT_SECONDS,
            follow_redirects=False,
        )

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    # --- 공통 요청 ---------------------------------------------------------
    def _now(self) -> datetime:
        return self.clock().astimezone(KST)

    def _auth_headers(self) -> dict[str, str]:
        key = self.settings.api_key
        if not key:
            raise GenRankError("MISSING_KEY", status=401)
        if not self.settings.key_format_ok():
            raise GenRankError("UNAUTHORIZED", status=401, message="API 키 형식이 올바르지 않습니다.")
        return {"Authorization": f"Bearer {key}", "Accept": "application/json"}

    def _backoff_seconds(self, retry_after_seconds: float | None = None) -> float:
        jitter = self._rng.uniform(0, BACKOFF_JITTER_SECONDS)
        if retry_after_seconds is not None and retry_after_seconds > 0:
            return min(float(retry_after_seconds), 2.0) + jitter
        return BACKOFF_BASE_SECONDS + jitter

    def _execute(self, path: str, params: dict[str, Any], etag: str | None) -> tuple[int, Any, Any]:
        """HTTP GET 1회(+재시도). (status, body, response_headers) 반환."""
        headers = self._auth_headers()
        if etag:
            headers["If-None-Match"] = etag
        url = f"{self.settings.base_url}{path}"
        started = time.monotonic()
        retried_network = False
        retried_503 = False
        retried_429 = False

        while True:
            try:
                response = self._http.get(
                    url,
                    params=params,
                    headers=headers,
                    timeout=REQUEST_TIMEOUT_SECONDS,
                    follow_redirects=False,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                if not retried_network:
                    retried_network = True
                    self._sleep(self._backoff_seconds())
                    continue
                code = "TIMEOUT" if isinstance(exc, httpx.TimeoutException) else "NETWORK"
                raise GenRankError(code, status=0) from None

            status = response.status_code
            elapsed_ms = int((time.monotonic() - started) * 1000)
            headers_out = _headers_to_dict(response.headers)
            retry_after_raw = _header(response.headers, "Retry-After")
            try:
                retry_after = float(retry_after_raw) if retry_after_raw is not None else None
            except ValueError:
                retry_after = None

            # 429·503·500은 본문이 JSON 오류일 수 있으므로 상태 코드로 먼저 분기한다.
            if status == 503:
                if retry_after is not None:
                    self.quota.mark_rate_limited(int(retry_after))
                if not retried_503:
                    retried_503 = True
                    self._sleep(self._backoff_seconds(retry_after))
                    continue
                code = self._error_code(response)
                raise GenRankError(code or "UNAVAILABLE", status=503, retry_after_ms=int((retry_after or 0) * 1000))

            if status == 500:
                if not retried_503:
                    retried_503 = True
                    self._sleep(self._backoff_seconds())
                    continue
                code = self._error_code(response)
                raise GenRankError(code or "INTERNAL_ERROR", status=500)

            if status == 429:
                code = self._error_code(response) or "RATE_LIMITED"
                retry_after_ms = int((retry_after or 0) * 1000)
                if code == "RATE_LIMITED" and not retried_429 and retry_after is not None and retry_after <= MAX_RATE_LIMITED_RETRY_AFTER_SECONDS:
                    retried_429 = True
                    self._sleep(self._backoff_seconds(retry_after))
                    continue
                if code == "QUOTA_EXCEEDED":
                    body = self._safe_json(response)
                    limits = (body or {}).get("limits") or {}
                    retry_after_s = (body or {}).get("retry_after_seconds") or retry_after
                    scope = "month"
                    if limits.get("per_month") and limits.get("per_day"):
                        # 남은 일 한도가 0이면 day, 아니면 month
                        remaining = (body or {}).get("remaining") or {}
                        scope = "day" if remaining.get("day") == 0 else "month"
                    self.quota.mark_quota_exceeded(
                        scope=scope,
                        retry_after_seconds=int(retry_after_s) if retry_after_s else None,
                    )
                else:
                    self.quota.mark_rate_limited(int(retry_after) if retry_after else None)
                logger.info("genrank request path=%s status=429 code=%s ms=%d", path, code, elapsed_ms)
                raise GenRankError(code, status=429, retry_after_ms=retry_after_ms)

            if status == 304:
                logger.info("genrank request path=%s status=304 ms=%d", path, elapsed_ms)
                return 304, None, headers_out

            body = self._safe_json(response)
            if 200 <= status < 300 or status == 301:
                logger.info("genrank request path=%s status=%s ms=%d", path, status, elapsed_ms)
                return status, body, headers_out

            code = (body or {}).get("code") or self._default_code(status)
            logger.info("genrank request path=%s status=%s code=%s ms=%d", path, status, code, elapsed_ms)
            raise GenRankError(code, status=status, retry_after_ms=int((retry_after or 0) * 1000))

    @staticmethod
    def _safe_json(response: httpx.Response) -> Any:
        try:
            return response.json()
        except Exception:
            return None

    def _error_code(self, response: httpx.Response) -> str | None:
        body = self._safe_json(response)
        if isinstance(body, dict):
            return body.get("code")
        return None

    @staticmethod
    def _default_code(status: int) -> str:
        return {
            400: "VALIDATION_ERROR",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            410: "GONE",
        }.get(status, "UNKNOWN")

    def request(
        self,
        path: str,
        params: dict[str, Any],
        *,
        ttl_kind: str = "weekly",
        week_key: str | None = None,
        now: datetime | None = None,
    ) -> ApiResponse:
        now = (now or self._now()).astimezone(KST)
        cache_key = make_key(
            route=path,
            language=str(params.get("language", "ko")),
            path_params=path,
            query=params,
            week_or_window=week_key,
        )
        entry = self.cache.get_fresh(cache_key, now)
        if entry is not None:
            self.quota.record_cache_hit(now)
            return ApiResponse(
                data=entry.payload,
                from_cache=True,
                etag=entry.etag,
                fetched_at=now,
                requested_path=path,
                source="live",
            )

        decision = self.quota.can_call(now, dev_track=self.settings.dev_track)
        if decision.blocked:
            stale = self.cache.peek(cache_key)
            if stale is not None:
                return ApiResponse(
                    data=stale.payload,
                    from_cache=True,
                    stale_at=stale.stored_at.isoformat() if stale.stored_at else None,
                    etag=stale.etag,
                    fetched_at=now,
                    requested_path=path,
                )
            raise GenRankError(decision.reason or "QUOTA_EXCEEDED", status=429)

        stored = self.cache.peek(cache_key)
        try:
            status, body, headers = self._execute(path, params, stored.etag if stored else None)
        except GenRankError as exc:
            if exc.code in {"TIMEOUT", "NETWORK", "UNAVAILABLE", "INTERNAL_ERROR", "RATE_LIMITED", "QUOTA_EXCEEDED"}:
                if stored is not None:
                    return ApiResponse(
                        data=stored.payload,
                        from_cache=True,
                        stale_at=stored.stored_at.isoformat() if stored.stored_at else None,
                        etag=stored.etag,
                        fetched_at=now,
                        requested_path=path,
                    )
            raise

        self.quota.update_from_headers(headers, now)

        if status == 304 and stored is not None:
            self.cache.refresh(cache_key, ttl_for(ttl_kind, now), now)
            self.quota.record_call(now)
            return ApiResponse(
                data=stored.payload,
                status=304,
                from_cache=True,
                etag=stored.etag,
                fetched_at=now,
                requested_path=path,
            )

        if status == 301:
            redirect = (body or {}).get("redirected_to") or {}
            new_id = redirect.get("id") or redirect.get("slug")
            if not new_id:
                raise GenRankError("BAD_RESPONSE", status=301)
            new_path = re.sub(r"/entities/[^/]+", f"/entities/{new_id}", path, count=1)
            status2, body2, headers2 = self._execute(new_path, params, None)
            self.quota.update_from_headers(headers2, now)
            if status2 != 200 or not isinstance(body2, dict):
                raise GenRankError("BAD_RESPONSE", status=status2)
            etag = _header(headers2, "ETag")
            self.cache.set(cache_key, body2, ttl_for(ttl_kind, now), etag=etag, now=now)
            self.quota.record_call(now)
            return ApiResponse(
                data=body2,
                status=200,
                etag=etag,
                redirected_from=path,
                stale_at=_header(headers2, "X-GenRank-Stale"),
                fetched_at=now,
                requested_path=new_path,
            )

        if not isinstance(body, (dict, list)):
            raise GenRankError("BAD_RESPONSE", status=status)

        etag = _header(headers, "ETag")
        self.cache.set(cache_key, body, ttl_for(ttl_kind, now), etag=etag, now=now)
        self.quota.record_call(now)
        return ApiResponse(
            data=body,
            status=status,
            etag=etag,
            stale_at=_header(headers, "X-GenRank-Stale"),
            fetched_at=now,
            requested_path=path,
        )

    # --- 경로별 래퍼 -------------------------------------------------------
    def runs(self, scope: str = "national", weeks: int = 4, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.runs(scope, weeks), ttl_kind="runs", week_key=week_key)

    def categories_search(self, q: str | None = None, limit: int = 50) -> ApiResponse:
        return self.request(*endpoints.categories_search(q, limit), ttl_kind="categories")

    def category_detail(self, key: str, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.category_detail(key), ttl_kind="weekly", week_key=week_key)

    def rankings(self, key: str, week: str | None = None, limit: int = 100, offset: int = 0, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.rankings(key, week, limit, offset), ttl_kind="weekly", week_key=week_key or week)

    def history(self, key: str, weeks: int = 8, top: int = 10, entity: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.history(key, weeks, top, entity), ttl_kind="weekly", week_key=week_key)

    def matrix(self, key: str, limit: int = 15, pin: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.matrix(key, limit, pin), ttl_kind="weekly", week_key=week_key)

    def questions(self, key: str, region_id: str | None = None, limit: int = 200, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.questions(key, region_id, limit), ttl_kind="weekly", week_key=week_key)

    def question_results(self, slug: str, region_id: str | None = None, week: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.question_results(slug, region_id, week), ttl_kind="weekly", week_key=week_key or week)

    def entity_search(self, q: str, region_id: str | None = None, limit: int = 10) -> ApiResponse:
        return self.request(*endpoints.entity_search(q, region_id, limit), ttl_kind="search")

    def entity_overview(self, entity_id: str, region_id: str | None = None, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.entity_overview(entity_id, region_id), ttl_kind="weekly", week_key=week_key)

    def citations(self, key: str, week: str | None = None, limit: int = 20, urls: int = 3, *, week_key: str | None = None) -> ApiResponse:
        return self.request(*endpoints.citations(key, week, limit, urls), ttl_kind="weekly", week_key=week_key or week)

    def regions(self) -> ApiResponse:
        return self.request(*endpoints.regions(), ttl_kind="static")

    def models(self, scope: str | None = None) -> ApiResponse:
        return self.request(*endpoints.models(scope), ttl_kind="static")

    def methodology(self) -> ApiResponse:
        return self.request(*endpoints.methodology(), ttl_kind="static")
