"""판정 규칙·임계값 상수 표.

DESIGN_SPEC.md §4.3의 규칙표를 코드에서 읽히도록 한 곳에 모았다.
숫자가 바뀌면 이 표만 조정하고, 문장 템플릿은 그대로 둔다.
"""

from __future__ import annotations

CLAIM_LABELS: dict[str, str] = {
    "national_1st": "전국 1위",
    "regional_1st": "지역 1위",
    "top_n": "상위 N위 안",
    "ai_recommends": "AI가 추천한다",
}

CLAIM_SENTENCES: dict[str, str] = {
    "national_1st": "전국 1위라고 합니다",
    "regional_1st": "지역 1위라고 합니다",
    "top_n": "상위 {n}위 안이라고 합니다",
    "ai_recommends": "AI가 추천한다고 합니다",
}

PANEL_KEYS: tuple[str, ...] = ("rank", "consistency", "consensus", "provenance", "fit")
PANEL_LABELS: dict[str, str] = {
    "rank": "순위",
    "consistency": "꾸준함",
    "consensus": "AI 합의",
    "provenance": "근거 출처",
    "fit": "조건 일치",
}

PANEL_STATUS_LABELS: dict[str, str] = {
    "good": "충분",
    "caution": "주의",
    "weak": "빈칸",
    "unknown": "확인 못 함",
}

VERDICT_LABELS: dict[str, str] = {
    "confirmed": "확인됨",
    "conditional": "조건부",
    "not_supported": "뒷받침되지 않음",
    "unknown": "확인 불가",
}

# ② 꾸준함
CONSISTENCY_GOOD_MIN_QUESTIONS = 3
CONSISTENCY_WEAK_MAX_QUESTIONS = 1
CONSISTENCY_GOOD_MAX_SPAN = 3
CONSISTENCY_WEAK_MIN_SPAN = 10

# ③ AI 합의 (6개 점수 표면 기준)
CONSENSUS_GOOD_MIN = 5
CONSENSUS_CAUTION_MIN = 3
CONSENSUS_DENOMINATOR = 6

# ④ 근거 출처
SOURCES_GOOD_MIN_THIRD_PARTY = 3

# ⑤ 조건 일치
FIT_GOOD_MAX_RANK = 3
FIT_CATEGORY_QUESTIONS_GOOD_MIN = 3

# 최종 판정 합성
CONFIRMED_MAX_CAUTION = 1
WEAK_PANELS_FOR_WEAK_EVIDENCE = 3
CORE_PANELS: tuple[str, ...] = ("rank", "consistency", "consensus")

# 표시용 유형(도메인 유형 이름)
SOURCE_TYPE_LABELS: dict[str, str] = {
    "portal": "포털",
    "social": "소셜",
    "community": "커뮤니티",
    "directory": "디렉터리",
    "shopping": "쇼핑",
    "media": "언론",
    "reference": "참고자료",
    "public": "공공",
    "other": "기타",
}

# 공용 블로그 호스팅 라벨 (type은 API가 준 값을 그대로 두고 표시만 덧붙인다)
SHARED_BLOG_HOSTS: tuple[str, ...] = ("blog.naver.com", "blog.daum.net", "velog.io", "tistory.com")

INTENT_LABELS: dict[str, str] = {
    "best": "추천",
    "compare": "비교",
    "choose": "선택",
    "transactional": "거래·예약",
}


def claim_sentence(claim: str, claim_n: int | None) -> str:
    template = CLAIM_SENTENCES.get(claim, claim)
    if "{n}" in template:
        return template.format(n=claim_n if claim_n is not None else "N")
    return template
