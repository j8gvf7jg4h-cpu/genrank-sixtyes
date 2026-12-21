"""GenRank API 오류 — 상태·코드·대기 시간만 담는다. 키·요청 헤더는 담지 않는다."""

from __future__ import annotations


class GenRankError(Exception):
    """GenRank API 호출 실패.

    메시지에는 상태 코드와 API 오류 코드만 넣는다. API 키·Authorization 헤더·
    전체 URL(쿼리에 업체 이름 포함)은 절대 넣지 않는다.
    """

    def __init__(
        self,
        code: str,
        status: int = 0,
        retry_after_ms: int = 0,
        message: str | None = None,
    ) -> None:
        self.code = code
        self.status = status
        self.retry_after_ms = retry_after_ms
        self.message = message or self._default_message(code, status)
        super().__init__(f"GenRankError({code}, status={status}): {self.message}")

    @staticmethod
    def _default_message(code: str, status: int) -> str:
        table = {
            "UNAUTHORIZED": "API 키가 없거나 정지되었습니다. 설정을 확인해 주세요.",
            "FORBIDDEN": "이 키로는 호출할 수 없는 경로입니다.",
            "NOT_FOUND": "요청한 항목을 찾지 못했습니다.",
            "WEEK_NOT_MEASURED": "요청한 주는 측정되지 않았습니다.",
            "GONE": "지수에서 제거된 업체입니다.",
            "RATE_LIMITED": "분당 요청 한도를 넘었습니다.",
            "QUOTA_EXCEEDED": "일·월 한도를 다 썼습니다.",
            "UNAVAILABLE": "GenRank 지수가 응답하지 않았습니다.",
            "VALIDATION_ERROR": "잘못된 요청 파라미터입니다.",
            "UNKNOWN_REGION": "측정하지 않는 지역입니다.",
            "INTERNAL_ERROR": "GenRank 서버 오류입니다.",
            "TIMEOUT": "GenRank 응답 시간이 초과되었습니다.",
            "NETWORK": "GenRank에 연결하지 못했습니다.",
            "BAD_RESPONSE": "GenRank 응답 형식을 해석하지 못했습니다.",
            "MISSING_KEY": "GENRANK_API_KEY가 설정되지 않았습니다.",
        }
        return table.get(code, f"알 수 없는 오류 (status={status})")

    @property
    def retry_after_seconds(self) -> float | None:
        if self.retry_after_ms <= 0:
            return None
        return self.retry_after_ms / 1000
