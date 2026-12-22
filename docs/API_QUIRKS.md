# API 실제 응답 구조 주의점 8가지 (+ v2.12.0 `entity.site` null)

기준: 2026-12-21 실측(API v2.11.2 · v2.12.0), 최신 완료 주 `week_start 2026-12-20` = 에디션 `2026-52`, `methodology_version 7.2`, 측정 중 주 없음.
코드 위치는 `sixeyes/` 기준이며, 각 항목은 `tests/test_quirks.py`·`tests/test_entity_site.py` 테스트로 고정되어 있다.

| # | 문서와 다른 실제 구조 | 코드 처리 | 테스트 |
|---|---|---|---|
| 1 | `/history`의 `points[]`는 `entities[].points[]`가 아니라 **응답 최상위 배열** | `audit/history.py: parse_history_points()`가 최상위 `points`를 먼저 읽고, 문서 모양(`entities[].points`)은 대체로만 합친다. 최상위 점은 `entity_id`로 필터한다(`points_for_entity`). `genrank/types.py: HistoryResponse.points` | `test_quirk1_*` |
| 2 | `/matrix`의 `window`에 **`weeks` 없음**, `surfaces[].weight`는 **0~100 정수 스케일**(`/models`는 0~1 실수) | `audit/surface.py: matrix_window_weeks(from_week, to_week, reported_weeks)`가 날짜 차이로 주 수를 계산(11-29~12-20 → 4주). `surface_weight_scale("matrix") == "matrix100"`, overview/models는 `"models1"`. 표시는 `format.fmt_weight()`가 두 스케일을 구분 | `test_quirk2_*` |
| 3 | 질문 결과 `cells_4w.cells`는 `{entity_id, model_id, trials, mentions, ...}` **평탄 배열**(`entities[]` 없음)이고 **8표면**(점수 6표면 + 은퇴 2표면 과거 주 1 trial). **지역 질문 `models[].weight`가 전국과 다름**(예: 포항시 Naver AI Briefing `0.33`, 전국 `0.20`) | `audit/surface.py: summarize_question_cells()`가 `Cell4wItem.entity_id`(또는 slug)로 **대상 업체 행만** 골라(다른 업체 행이 마지막에 와도 덮어쓰지 않는다) 현재 `models[]`의 6점수 표면만 합의 수(`consensus_count`)에 세고, 은퇴 표면도 대상 업체 행만 `retired_cells`로 분리한다. 업체 행이 없으면 0으로 보고 측정 답변 수(trials)는 질문 전체 행에서 보완한다. `weights_differ()`로 지역·전국 가중치 차이를 표시 | `test_quirk3_*`, `test_live_fixes_v2.py` |
| 4 | `questions?region_id=`의 `meta.scope`가 `"national"`, `region_id: null`로 반환됨 | scope는 응답 `meta`가 아니라 **쿼리 파라미터 기준**으로 구분한다. `bundle.py: _regional_block()`은 `region_id` 요청 여부와 지역 질문 목록/`overview.regions[]`로 지역 측정 여부를 판단한다 | `test_quirk4_*` |
| 5 | 질문 결과 `models[].collection`이 serpapi 표면도 `"api"`(`/models`는 `"serp"`) | 값을 변환·보정하지 않고 그대로 보존한다. `surface.question_model_rows()`는 `collection`·`web_search`·`weight`를 원값으로 옮기고, 검색 표면 식별에 `collection`을 쓰지 않는다 | `test_quirk5_*` |
| 6 | `citations[].type`의 `blog.naver.com`은 `"portal"` | `audit/sources.py`는 API가 준 `type`을 재분류하지 않는다(`portal` → "포털"). 공용 블로그 호스팅은 `is_blog` 표시만 덧붙인다 | `test_quirk6_*` |
| 7 | `/methodology`의 `question_rank_formula`·`publish_gate`는 `null` | `genrank/types.py: MethodologyResponse`의 `changelog`는 자유 dict로 받고 null을 그대로 허용. 화면은 null을 오류로 다루지 않는다 | `test_quirk7_*` |
| 8 | 국내 질문 `gate`는 전부 `null` (지역 질문 전용 발행 기준). v7.3(12-27) 합산 목록 단정 금지 | `types.Question.gate: dict | None`. 국내 질문 목록은 gate를 표시하지 않고, 화면·문서·판정 문장은 "카테고리 순위에 어느 질문이 합산된다"고 단정하지 않는다. 조건 질문 판정은 `/questions/{slug}/results`의 질문별 결과만 사용 | `test_quirk8_*` |
| + | **v2.12.0 `entity.site`는 `null`일 수 있음** (한라전기 `site: null`) | `types.Entity.site: EntitySite | None`. `sources.self_domain_hosts()`는 `entity.website`와 `entity.site.host`를 모두 null 안전하게 읽는다. `site`가 null이면 검증서 한계 블록에 "entity.site가 null"이라고 안내한다 | `test_entity_site.py` 전체 |
| + (v2 실서버 교차 검증) | **지역 `overview`에는 최상위 `models[]`가 없다** — 표면별 수치는 `overview.questions[0].models[]`(6점수 표면 `18/24` + 은퇴 2표면 `1/1`씩 = `20/26`) 또는 지역 질문 결과 `cells_4w.cells`에 있다 | `bundle.py`가 지역 overview 분기에서 ① `overview.questions[].models[]` ② 없으면 지역 질문 결과 `summarize_question_results_surface()` 순으로 집계한다. `/models` 현재 점수 6표면을 `active_ids`로 넘겨 은퇴 표면은 `excluded`로 분리한다. 지역 엔티티를 전국 `/matrix?pin=` 행(`0/32`)으로 내리지 않는다 | `test_live_fixes_v2.py` |
| + (v2 실서버 교차 검증) | 지역 `overview.regions[]`에는 `total`·`consensus_entities`가 없을 수 있고 지역 질문 `gate`에 `entities: 53`·`models_agreeing: 8`이 있다. 지역명 실값은 `포항시`(검색 별칭 `포항`), 지역 엔티티는 `/history` points가 없다 | `bundle._regional_block()`이 `gate.entities`/`gate.models_agreeing`으로 `total`·`consensus_entities`를 보완한다. `regions.json`은 `name_ko: "포항시"`, `aliases: ["포항"]`. history `points`가 비면 `overview.trend`로 대체한다 | `test_live_fixes_v2.py` |
| + (v2 실서버 교차 검증) | 조건 질문 예시 slug는 실서버 active 8개에 있는 `home-electrical-best-commercial-electrical-2`("공장이나 창고 전기 공사 잘하는 업체 추천해 줘"). `responses[].entities[].rank` 최소값(우일이엔씨 2위)은 개별 답변의 언급 순서이고 공개 질문 페이지 종합순위(`1위(7/24, 24.6)`)와 다르다 | fixture·문서 예시를 새 slug로 정정. 화면은 "답변 내 언급 순서"라고 명시하고, 종합순위 기준 수치(4주 셀 합계 `7/24 · 합의 4/6곳`)와 구분한다 | `test_live_fixes_v2.py`, `test_web.py` |

## 실측 수치 메모

- 전기 `services-home-electrical`: 188곳, 질문 active 8 / retired 5, 1위 숨고 `200.9959`, 2위 미소 `97.8349`, 3위 우일이엔씨 `68.6598`, 4위 바른전기 `68.4052`, 5위 당근 `45.3892`.
- 포항시 `region_id 44972680-30c1-4b92-9561-a584159d8a69` (`services-home-electrical--pohang`): 53곳, 8곳 합의(`gate.models_agreeing`), 1위 한라전기 `62.8999`.
  - 점수 표면 6곳 합계 `18/24` (`overview.questions[0].models[]`의 6점수 표면 각 3/4; 최상위 `models[]` 없음).
  - `score_summary`는 `20/26` — 은퇴 2표면(각 trials 1, mentions 1)을 포함한 값이므로 AI 합의 수에는 쓰지 않는다. 검증서 "한계" 블록이 두 숫자의 차이를 설명한다.
  - 지역 엔티티는 전국 `/history`에 points가 없어 `overview.trend`(4주, 1위)로 대체한다.
- 전기 공장 질문 `home-electrical-best-commercial-electrical-2`(실서버 active 8개 중 하나): 우일이엔씨 4주 셀 `7/24` · 합의 `4/6`곳 · 은퇴 2곳 `(0/2)`. 응답 `entities[].rank` 최소값은 2위(답변 내 언급 순서)이고, 공개 질문 페이지 종합순위는 1위(`7/24`, 점수 `24.6`)다.
- 대표 6 key: `services-home-electrical`, `services-home-plumbing`(190), `services-home-roofing`(182), `services-home-hvac`(208, 신규), `products-home-tools`(438), `software-industry`(859, Q23, 이카운트 ERP `98.5691` 10위). 참고: `services-home-pest-control`(132).

## 한도 상수 (2026-12-21 기준)

- 개발 트랙: 분 **30** · 일 **1,000** · 월 **10,000**, 상향 기한 **2027-01-19** KST.
- 일요일 KST: 분 10 · 일 100, 월은 10,000 유지.
- 기한 이후(2027-01-20~) 또는 기본 키: 분 10 · 일 100 · 월 1,000.
- 구현: `sixeyes/config.py`(`DEV_TRACK_WEEKDAY_LIMITS`, `DEV_TRACK_SUNDAY_LIMITS`, `SITE_KEY_LIMITS`, `DEV_TRACK_UNTIL`)와 `sixeyes/genrank/quota.py`.

## v5 교차 통계에 영향을 준 구조 (추가)

- `/matrix`는 `window.from_week`~`to_week` **4주 창 집계**만 제공합니다 — 주별 표면별 수치가 없으므로 주간 합의 균열 신호는 `/history`의 점수·순위 드리프트로 계산하고, 표면 쏠림(괴리 지수)·누락 표면은 `matrix`로 계산합니다(두 축을 섞지 않음).
- `matrix` `pin=` 요청 시 순위 밖 업체는 `rank: null`, `pinned: true` 행으로 내려옵니다 — 상위 표본(누락 편향 분모)에서는 제외하고 핀 행으로 따로 표시합니다.
- `/rankings`의 `total`(188)은 응답 행 수(최대 100)보다 클 수 있습니다 — 분위수는 `rank / total`로 계산하고, `rank`가 없으면 `N/A`.
- `/history` 상위 10곳에 없는 업체는 주간 신호 `unknown`(이력 부족)으로 표시합니다.
