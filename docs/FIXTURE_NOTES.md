# FIXTURE NOT related — CallSlip v8 fixture·외부 데이터 메모

- v8은 외부 공개 데이터를 **fixture가 아니라 `app/domain_data.py` + `data/external_sources.json`의 실제 공개값**으로 계산한다(기상청 평년값 1991~2020, 공정위 고시, 소비자원 피해주의보, 법령 조문). 그래서 DEMO FALLBACK에서도 발견 카드의 출처·수치는 실재 공개 값이다.
- 지역 질문 결과 fixture(`fixtures/question_results_services-home-*.json`)는 2026-52 6표면 스냅샷이며, 전기 4대 광역시에는 실제 업체명(미소·숨고·당근 등 재현 업체 포함)이 들어 있다. 냉난방·배관·지붕 fixture의 `예시 ...업체 N`은 DEMO 전용 자리표시자이며 live에서는 쓰이지 않는다.
- 의도 비교 질문 fixture: `fixtures/questions_services-home-electrical.json`의 `electrical-callout-repair-cheap`(transactional·repair) + `fixtures/question_results_electrical-callout-repair-cheap.json`이 Intent Gap 계산에 쓰인다. 다른 업종은 비교 의도 질문이 없어 Outlier 카드로 대체된다.
- live `gwangju/plumbing`(실서버 미발행)은 fixture 스냅샷을 쓰지 않고 `data-empty-kind="unpublished"` 미발행 UI를 보여 준다(테스트 `tests/test_v8_discovery.py`).
- v8 스크린샷: `docs/screenshots/v8_*.png` 6장 + 기존 대표 4장 재캡처. 실측 `docs/mobile_audit.json`.

---

# FIXTURE_NOTES — 2026-52 fixture 출처와 실측값·예시값 구분

`fixtures/`의 JSON 35개는 API 키 없이 전 흐름(접수 → 감사 번들 → 판정 → 검증서 → health)을 돌리기 위한 **최소 표본**입니다. 전체 인덱스 덤프가 아니며, 실측 요약 수치를 기준값으로 고정하고 필드 모양은 API v2.11.2 · v2.12.0 실제 응답(8가지 구조 차이 포함)을 따랐습니다. fixture 모드에서는 모든 화면에 "예시 데이터(fixture) — 실제 API 응답이 아닙니다" 배지가 붙습니다.

## 1. 실측 요약에서 온 값 (고정 기준값)

출처: 2026-12-21 발급 개발 트랙 키로 받은 13단계 + 보강 41회 실측 요약(2026-52, `week_start 2026-12-20`, 방법론 `7.2`).

| 대상 | 실측 고정값 |
|---|---|
| `runs.json` | 최신 완료 주 `2026-12-20`(에디션 `2026-52`), 방법론 `7.2`, 측정 중 주 없음 |
| `categories.json` | `services-home-electrical` 188 · `services-home-plumbing` 190 · `services-home-roofing` 182 · `services-home-hvac` 208(신규) · `products-home-tools` 438 · `software-industry` 859(Q23) · `services-home-pest-control` 132 |
| `rankings_services-home-electrical.json` | total 188, 1 숨고 `200.9959`, 2 미소 `97.8349`, 3 우일이엔씨 `68.6598`, 4 바른전기 `68.4052`, 5 당근 `45.3892` |
| `questions_services-home-electrical.json` | active 8 / retired 5 (총 13), 국내 질문 `gate: null`, 공장 질문 점수 14, 출장 수리 질문 점수 56 |
| `regions.json` | 포항시 `id 44972680-30c1-4b92-9561-a584159d8a69`, `slug pohang`, `name_ko "포항시"`, 별칭 `"포항"`, leaves에 `services-home-electrical` |
| `overview_hanra-electric_pohang.json` | 순위 1위/53곳 · 점수 `62.8999` · 최상위 `models[]` 없음(실서버 모양) · `questions[0].models[]` 6점수 표면 각 3/4(합계 18/24) + 은퇴 2표면 각 1/1(`score_summary` 20/26) · `regions[0]`에 `total`·`consensus_entities` 없음(지역 질문 gate: `entities 53`, `models_agreeing 8`) · `entity.region.name_ko "포항시"` · `entity.site: null` |
| `question_results_services-home-electrical--pohang.json` | `cells_4w.cells` **평탄 배열**(4개 업체 × 8표면, 각 행 `entity_id`; 한라전기 점수 6표면 각 trials 4·mentions 3, 은퇴 2표면 각 trials 1·mentions 1), 지역 `models[].weight`가 전국과 다름(Naver AI Briefing 0.33), 모든 `collection: "api"`, `blog.naver.com` type `portal` |
| `question_results_home-electrical-best-commercial-electrical-2.json` | 실서버 active 공장 질문 `home-electrical-best-commercial-electrical-2` · 평탄 `cells_4w`(3개 업체 × 8표면; 우일이엔씨 4주 셀 `7/24` · 합의 4 / 6곳 · 은퇴 2곳 `(0/2)`) · 응답 엔티티 순위 2·3·4(답변 내 언급 순서, 최소 2위) — 상위 1 우일이엔씨 · 2 하은전기공사 · 3 기린전기 |
| `question_results_electrical-callout-repair-cheap.json` | 상위 1 숨고 · 2 당근 · 3 전기삼촌 |
| `rankings_software-industry.json` · `overview_ecount-erp.json` | 이카운트 ERP 10위 · 점수 `98.5691` · total 859 · 질문 23개 |
| `rankings_products-home-tools.json` | 1 Leatherman Wave+ `87.0` · 2 보쉬 GO 3 `61.3` · 3 전동 드릴(보쉬 GSR 120-LI) `53.5` · total 438 |
| `models.json` | 점수 표면 6곳(가중치 합 1.0), 은퇴 2곳 |
| `methodology.json` | current 7.2, next 7.3(2026-12-27), changelog의 `question_rank_formula`·`publish_gate`는 `null` |

## 2. 예시값(실측 요약에 없어 fixture용으로 채운 값)

아래 값은 실서버 응답을 대신하는 **예시**이며 실제 값과 다를 수 있습니다. live 모드에서는 모두 API 응답 값으로 대체됩니다.

- **식별자·slug**: `fx-ent-*`, `fx-q-*`, `fx-run-*` 등은 fixture 전용 id입니다. 질문 slug(`home-electrical-best-commercial-electrical-2`, `electrical-callout-repair-cheap`, `services-home-electrical--pohang` 등)와 지역 slug(`pohang`)는 실서버 `/categories/{key}/questions`·`/regions` 응답의 값을 따릅니다(공장 질문 `home-electrical-best-commercial-electrical-2`와 지역 질문 `services-home-electrical--pohang`·지역명 `포항시`는 실서버 실값).
- **`cells_4w` 평탄 배열**: 실서버와 같이 `entities[]` 없이 `{entity_id, model_id, trials, mentions, ...}` 행을 섞어 둡니다(대상 업체 행이 마지막이 아닌 경우 포함 — `entity_id` 필터 회귀 방지). 응답 `entities[].rank`(우일이엔씨 2위)는 개별 답변 내 언급 순서 예시이고, 공개 질문 페이지 종합순위(1위, `7/24`, `24.6`)와는 다른 값입니다.
- **은퇴 표면 2곳의 model_id·이름**(`perplexity`, `copilot`): 실측은 "은퇴 2표면 과거 주 1 trial"이라는 사실만 확인되었으므로 이름은 예시입니다. 합의 수 계산은 `models[]`(점수 6표면) 기준이라 은퇴 표면 이름과 무관합니다.
- **전기 외 업종의 순위·질문·업체명**: 배관 190·지붕 182·냉난방 208·방역 132·공구 438의 총계와 질문 수만 실측이고, 세부 업체·점수·질문 문장은 "예시 …" 이름의 예시값입니다. `software-industry` 상위 1~9위도 예시이며 10위 이카운트 ERP만 실측값입니다.
- **숨고·우일이엔씨·한라전기의 세부 항목**(4주 이력 점수, AI별 mentions 분포, `sources[]`·`co_mentions[]`·`questions[]` 세부값): 실측 요약에 있는 범위(순위·점수·6표면 합계 18/24 등)는 고정하고, 그 밖의 세부 분포는 예시입니다.
- **`analysis` 보조 필드**: 실서버는 지역 `overview.regions[]`에 `total`·`consensus_entities`를 주지 않고 지역 질문 `gate`(`entities: 53`, `models_agreeing: 8`)에 둡니다. fixture도 같이 맞췄고, 화면은 gate로 보완합니다.

## 3. 파일 목록 (35개)

- 기준 정보: `runs.json`, `categories.json`, `regions.json`, `models.json`, `methodology.json`, `search.json`
- 순위(7): `rankings_{key}.json`
- 이력: `history_services-home-electrical.json` (최상위 `points[]`에 `entity_id` 포함, `entities[]`에는 `points` 없음 — quirk #1)
- AI별 언급: `matrix_{key}.json` (전기·공구·산업SW; `window`에 `weeks` 없음, 가중치 0~100 정수 — quirk #2)
- 질문: `questions_{key}.json`, `questions_services-home-electrical--pohang.json` (`meta.scope: national`, `region_id: null` — quirk #4)
- 질문별 결과(4): 공장(`home-electrical-best-commercial-electrical-2`)·출장 수리·포항 지역·생산관리 소프트웨어 (`cells_4w` 평탄 배열 8표면 — quirk #3)
- 업체 개요(5): 한라전기(국가/포항시), 우일이엔씨, 숨고, 이카운트 ERP
- 인용 출처 보완: `citations_services-home-electrical.json`

## 4. fixture 검증 방법

- `pytest -q tests/test_fixture_validation.py` — 모든 파일 JSON 파싱 + pydantic 타입 파싱 + 위 실측 고정값 단언
- `pytest -q tests/test_quirks.py` — 구조 quirks 8가지 단언
- `pytest -q tests/test_bundle.py` — fixture 클라이언트로 전 흐름·부분 실패·후보 선택·주 대체 단언

fixture를 바꾸면 위 테스트와 `docs/VERIFICATION.md`의 수치를 함께 갱신합니다.

## 5. v5 교차 통계는 새 fixture 없이 기존 실측 fixture에서만 계산

- 새 fixture 파일은 추가하지 않았습니다. `matrix_services-home-electrical.json`(상위 10행 + 핀 행), `rankings_services-home-electrical.json`(15행·`total: 188`), `history_services-home-electrical.json`(4주, 상위 10곳), `overview_hanra-electric_pohang.json`·`overview_wool-enc.json`·`overview_soomgo.json`만으로 계산합니다.
- 계산값(2026-52): 평균 괴리 D `15.2`, 숨고 `5.8`·우일이엔씨 `21.1`·한라전기 전국 `61.3`/포항 `0.0`, Google AI Overviews 누락 `6/10`(합계 `7/320`), 균열 지수 `20.0`(경보 2·주의 1·확산 2·안정 5), 당근 `+33.1%`(8→5)·에디슨이앤씨 `+34.6%`(10→8)·KESCO `−21.4%`(7→9)·전기삼촌 순위 5→7·하은전기공사 `−8.9%`(9→10).
- **실측값 vs 예시값 구분**: 점수·순위·언급 수·4주 이력은 2026-52 실측 요약값입니다. 괴리 지수·누락 편향·분위수·균열 신호·봉인은 블라인드 스팟 맵이 그 값에서 계산한 값입니다. fixture에 없는 값(전국 분위수, 주별 표면별 수치)은 만들지 않고 `N/A`/`unknown`으로 둡니다.
- 갱신 시: fixture를 새 주 실측으로 바꾸면 `tests/test_v5_patch.py::test_실측_fixture에서_교차통계가_정확히_계산된다`의 기대값과 README·VERIFICATION의 수치를 함께 갱신합니다.


## 6. v6 지역 fixture (2026-52 · 17 시·도 + 포항시)

- `regions.json`을 18개 지역(17 시·도 + 포항시)으로 확장했고, 16개 시·도에 지역 질문(`questions_services-home-electrical--{slug}.json`)과 질문 결과(`question_results_services-home-electrical--{slug}.json`)를 추가했습니다. 포항시(`--pohang`)는 기존 fixture 그대로입니다.
- 모든 표면명은 2026-52 live 표면명 6종(`GPT-6 Luna` · `Naver AI Briefing` · `Claude Haiku 5.5` · `Gemini 3.5 Flash-Lite` · `Google AI Overviews` · `Naver AI Tab`)으로 통일했습니다(`models.json`, `matrix_*.json`, `question_results_*.json`).
- 지역 셀은 4주 창 `cells_4w`(trials=4, 6점수 표면 + 은퇴 2표면 1 trial)이며, 표면별로 다른 업체를 1순위로 꼽도록 회전시켜 **사각지대 지수 0.0(포항시)~55.6(제주도)** 분포를 만듭니다. 값은 전부 렌더 시점에 `blindspot.build_region_spot()`이 계산하며 렌더러·문서에는 수치를 하드코딩하지 않습니다.
- `region_coords.json`은 참고용 좌표표(행정안전부 공개 행정구역 중심좌표 기반)입니다. 런타임 좌표는 `blindspot.PROVINCE_COORDS`/`SIGUNGU_COORDS` 상수를 씁니다.
- 지역 fixture는 "예시 데이터 모드" 배지가 붙는 fixture 전용이며, live 서버는 `/regions`의 `leaves[].published`에 해당 업종이 있는 지역만 지역 질문을 조회해 같은 지표를 계산합니다.


## 7. v7 CallSlip DEMO FALLBACK 스냅샷 (4대 광역시 × 4항목)

- v7 런타임(`load_regions_metros(dynamic=False)`)은 fixture 모드에서 **부산·대구·대전·광주 4대 광역시만** 선택기에 올립니다. `regions.json`의 다른 시·도 항목은 v6 이전 백엔드 회귀 테스트(`tests/test_quirks.py` 등)용으로 남겨 두었고 v7 화면에는 나오지 않습니다.
- 기존 `question_results_services-home-electrical--{busan,daegu,daejeon,gwangju}.json`(2026-52)은 그대로 사용합니다.
- 신규 DEMO FALLBACK 스냅샷 24개 파일: `questions_services-home-{hvac,plumbing,roofing}--{busan,daegu,daejeon,gwangju}.json` + `question_results_…` 동일 12조합.
  - 업체 이름은 기존 *예시* 순위 fixture(`예시 냉난방업체 1~5`, `예시 배관업체 1~5`, `예시 지붕업체 1~5`)에서 가져온 **예시값**이며 실측값이 아닙니다. 화면에는 항상 `DEMO FALLBACK · GENRANK_API_KEY 미설정` 배지가 붙습니다.
  - 합의 수 패턴(지역별 회전): 부산·대전 `[6,5,3,2,1]`, 대구·광주 `[5,4,3,2,1]` — 각 업체가 언급되는 표면을 지역·순위별로 회전시켜 1~6/6 도장(`합의 부족`·`확인 권장`·`다수 일치`)이 모두 나오게 했습니다. trials=4(4주 창), 은퇴 2표면 trials=1.
  - 생성 스크립트: 작업 폴더의 `gen_metro_fixtures.py`(패키지 밖, 결과 JSON만 포함).
  - live 모드에서는 GenRank.com API v2 응답이 있으면 100% live 수치만 렌더하고, 응답이 없거나 발행되지 않은 지역·항목만 이 스냅샷으로 대체하며 배지 사유를 `live 실측 응답 없음 — 이 지역·항목 미발행`으로 바꿔 표시합니다.

## 8. v8.3 — fixture와 live의 경계(비전기 업종 API 호출 0회)

- `fixtures/` 스냅샷은 오프라인 `pytest`·DEMO FALLBACK 전용으로 그대로 유지한다(16조합 = 4대 광역시 × 4항목이 fixture 모드에서 계속 렌더된다).
- v8.3부터 live 모드에서 전기공사(`electrical` / `services-home-electrical`) 외 업종(hvac·plumbing·facility=roofing 등)은 GenRank.com API를 호출하지 않고 즉시 `대조 준비 중`(pending)만 캐시·반환한다(0feb157). `load_call_slip_source`·`load_contrast_question`·`_slip_spot_for`·`_market_gap_for`·`_callslip_context`가 client 호출 전에 단락하고, `/b/`·`/c/`·`/q/`·`/sitemap.xml`·`/audit`·`/api/export/rfp`도 같은 규칙을 따른다.
- v7.2 미발행 UI(`data-empty-kind="unpublished"`)는 live 전기공사 조합의 404·빈 questions 응답에 그대로 보존된다.
- 문서(`README.md`·`SUBMISSION_DESCRIPTION_2000.md`·`FINAL_QA_AUDIT.md`·`docs/VERIFICATION.md`·`SUBMISSION_HANDOFF.md`·`docs/mobile_audit.json`)의 「AI 착시 vs 실제 등록 시장」 수치는 live 실측 2026-52 값(3,281 / 24(0.7%) / 16(66.7%) / 3,257(99.3%) · 대구 6/6 · 광주 4/6 · 부산 3/6 · 대전 3/6)으로 통일한다. fixture 스냅샷의 계산값은 화면의 DEMO 모드(배지 표시)에서만 쓰인다.


---

## v8.4 fixture 동작 메모 (2026-12-24)

- fixture 모드에서도 반전 헤드라인은 **fixture 응답으로 같은 식**을 동적으로 계산합니다(하드코딩 0건). 그래서 `docs/screenshots/v8_4_*.png`(DEMO 캡처)의 배너 숫자는 live 실측 2026-52(24곳 중 8곳(33.3%))과 다를 수 있고, 납품 문서가 인용하는 값은 live 실측 2026-52로 통일합니다(`docs/mobile_audit.json.liveReference`).
- `gapBars`는 fixture에서도 4대 광역시 등록 수(1,063·827·664·727 = 3,281곳)와 fixture 대조 결과로 계산됩니다. mg-line·market-gap-card의 기존 fixture 수치 테스트 계약은 `tests/test_v8_2_market_audit.py`에 그대로 남아 있습니다.
- `/q/{slug}`의 신선한 주간 캐시 peek(v8.3.1)은 `GenRankClient.cache(WeekCache)`가 있는 live 클라이언트에서만 동작하며, fixture 클라이언트는 번들 fixture 13개 slug를 그대로 씁니다.
