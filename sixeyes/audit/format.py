"""숫자·날짜·증감 표기 — 표시 문자열만 바꾼다. 원값은 바꾸지 않는다."""

from __future__ import annotations

from datetime import date, datetime

from ..config import KST, edition_number


def fmt_score(value: float | int | None) -> str:
    """API가 준 점수를 그대로 표시한다(반올림·재계산 없음)."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, int):
        return str(value)
    text = repr(float(value))
    if text.endswith(".0"):
        return text[:-2] + ".0"
    return text


def fmt_rank(rank: int | None, total: int | None) -> str:
    if rank is None:
        return f"순위 없음 ({total}곳 안)" if total is not None else "순위 없음"
    if total is not None:
        return f"{rank}위 / {total}곳"
    return f"{rank}위"


def fmt_delta(previous_rank: int | None, current_rank: int | None) -> str:
    """이전 주 대비 순위 변화. previous_rank가 없으면 '신규'."""
    if current_rank is None:
        return "—"
    if previous_rank is None:
        return "신규"
    diff = previous_rank - current_rank
    if diff > 0:
        return f"▲{diff}"
    if diff < 0:
        return f"▼{-diff}"
    return "—"


def fmt_week_start(value: str | date | None) -> str:
    if value is None:
        return "—"
    if isinstance(value, str):
        d = date.fromisoformat(value)
    else:
        d = value
    return f"{edition_number(d)} ({d.isoformat()} 에디션)"


def fmt_edition(week_start: str | None) -> str:
    if not week_start:
        return "—"
    return edition_number(week_start)


def fmt_rate(mentions: int | None, trials: int | None) -> str:
    """자체 계산 비율(표시용). trials가 0이면 '측정 답변 없음'."""
    if mentions is None or trials is None:
        return "—"
    if trials <= 0:
        return "측정 답변 없음"
    return f"{mentions / trials * 100:.1f}%"


def fmt_kst(value: datetime | None) -> str:
    if value is None:
        return "—"
    local = value.astimezone(KST)
    return local.strftime("%Y-%m-%d %H:%M KST")


def fmt_weight(weight: float | int | None, scale: str) -> str:
    """표면 가중치 표시. matrix는 0~100 정수 스케일, models는 0~1 스케일."""
    if weight is None:
        return "—"
    if scale == "matrix100":
        return f"{weight:g}% (0~100 스케일 원값 {weight:g})"
    if scale == "models1":
        return f"{float(weight) * 100:.0f}% (0~1 스케일 원값 {float(weight):g})"
    return f"{weight}"


def fmt_signed_delta_value(current: float | None, previous: float | None) -> str:
    if current is None or previous is None:
        return "—"
    diff = current - previous
    sign = "+" if diff > 0 else ""
    return f"{sign}{diff:.4f}".rstrip("0").rstrip(".") if "." in f"{sign}{diff:.4f}" else "0"
