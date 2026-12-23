# ARCHITECTURE — CallSlip v8 (v7 피벗 계승)

## v8 추가 모듈 (외부 데이터 결합 · 발견 엔진)

| 파일 | 책임 |
|---|---|
| `app/domain_data.py` | 공개 도메인 데이터: 기상청 기후평년값 1991~2020 4도시(`KMA_NORMALS`), 업종별 하자보증·분쟁 포인트(`dispute_points`·`JOB_WARRANTY`), 한국소비자원 피해주의보 실측 수치(`KCA_WARNING_STATS`), 중개·매칭 플랫폼 이름 정확 일치 분류(`platform_of`, CallSlip 자체 분류), 공개 출처 레지스트리 로더(`load_sources` → `data/external_sources.json`), 계절·도시·업종 긴급도 판정(`climate_risk`) |
| `app/discovery.py` | 발견 엔진: `platform_skew`(상위 6곳·1순위 픽 중 중개앱 비중 + Hidden Direct Contractor), `intent_gap`(전국 의도 질문 대비 1순위 중개앱 격차), `outlier_fact`(단독 1순위 주장·중앙값 이상치), `build_discoveries`(「여기서만 알 수 있는 사실 3가지」 조립), `reuse_reason`(바로 쓰고 다시 찾아올 이유) |
| `data/external_sources.json` | 인용한 공개 출처 14건(기관·제목·URL·기준일·확인일·인용 수치 메모). 확인되지 않은 통계를 만들지 않는다 |
| `sixeyes/insight/callslip.py` | `build_call_slip`이 `discovery.build_discoveries`를 호출해 `CallSlip.discoveries`·`reuse`·`status`·`unpublished`를 채운다. `load_call_slip_source`가 `ok`/`unpublished`/`error`를 구분하고 v7.2 `entities[]` 복원 결과를 사용한다. `load_contrast_question`이 의도 비교 질문을 가져온다 |
| `sixeyes/web/render_callslip.py` | `_discovery_section_html`(발견 3카드) · `_consensus_details_html`(접이식 참고 근거) · `_reuse_strip_html`(상단·하단) · `_empty_receipt`(미발행 UI) · `_status_links_html` · `render_resilience_v8_section` |
| `sixeyes/web/app.py` | `FALLBACK_TTL_SECONDS = 60`, `_slip_spot_for`(TTL 캐시·fx- 미캐시·미발행/오류 분기), `_slip_regions`(4대 광역시 고정), `_slip_contrast_for`(의도 질문 캐시), `/resilience` v8 주입 |
| `sixeyes/insight/blindspot.py` | `build_region_spot`이 최상위 `entities[]`로 UUID `entity_id`를 실명 복원(v7.2) |

## v8 데이터 흐름

```
요청 / or /slip/{region}/{job}
  ▼
app.py _slip_spot_for
  ├─ (fixture 모드) FixtureClient → load_call_slip_source → spot + contrast(의도 질문)
  ├─ (live) GET /regions? ×  → load_regions_metros(dynamic=False)  ← 4대 광역시 고정(v7.1)
  │        GET /categories/{key}/questions?region_id=…  → active 없음/404 → status="unpublished"
  │        GET /questions/{slug}/results?region_id=…    → build_region_spot (+entities[] 실명 복원 v7.2)
  │        GET /categories/{key}/questions              → 의도 비교 질문 선정(transactional/repair)
  │        GET /questions/{contrast_slug}/results       → contrast.first_picks
  │        오류 → DEMO FALLBACK(fixture 스냅샷) + 60초 TTL(v7.1), fx- ID는 영구 캐시 금지
  ▼
sixeyes/insight/callslip.build_call_slip → app/discovery.build_discoveries
  ├─ ① climate_risk(도시·업종·이번 달 KST) ← app/domain_data.KMA_NORMALS + data/external_sources.json
  ├─ ② dispute_points(업종 3종)            ← 소비자분쟁해결기준·KCA·약관법·건설산업기본법·전기공사업법·부가가치세법
  └─ ③ platform_skew · intent_gap/outlier · hidden → GenRank question/region URLs
  ▼
render_callslip.render_receipt: 00 발견 3가지 → 현장·선택 업체 → 02 질문 3(출처 근거·행동·확인됨)
  → 03 통화 기록 → 04 전화·길찾기·원문 → 05 참고 근거(AI 6표면, 접이식) → 상·하단 reuse 스트립
```

---

# (기존) ARCHITECTURE — 레거시 구조

## 1. 계층과 흐름

```
브라우저 (모바일·PC)
  │ GET /  , GET /audit?entity=…&category=…&region=…&claim=…&n=…&need=…&week=…
  │ (로그인 없음, localStorage는 대장만)
  ▼
FastAPI (sixeyes/web/app.py, 서버 렌더링)
  ├─ 라우트: /, /audit, /c/{category}, /q/{slug}, /b/{category}/{entity}(200 브랜드 페이지), /docket, /about, /api/health, /robots.txt, /sitemap.xml, /og.png, /static/*
  ├─ sixeyes/audit/input.py     질의 → AuditInput 검증(화이트리스트 정규식)
  ├─ sixeyes/audit/bundle.py    load_audit(): 병렬 호출(ThreadPoolExecutor 8) → AuditBundle
  ├─ sixeyes/audit/verdict.py   evaluate(): 순수 판정 함수 → VerdictResult
  └─ sixeyes/web/render.py      html.escape로 서버 렌더링(인쇄 CSS·모바일 카드 CSS)
  ▼  HTTPS  Authorization: Bearer ${GENRANK_API_KEY}   (서버 → 서버, client.py 한 곳)
GenRank.com API v2  https://www.genrank.com/api/v2
```

원칙: `app/`·`components`에 해당하는 `web/`와 `audit/`은 HTTP를 직접 부르지 않는다. GenRank 호출은 `sixeyes/genrank/client.py` 하나뿐이다. `audit/*`는 순수 함수 중심이라 fixture만으로 단위·통합 검증이 가능하다.

## 2. 모듈 책임

| 파일 | 책임 |
|---|---|
| `sixeyes/config.py` | 한도 상수(30/1,000/10,000, 일요일 10/100/10,000, 기한 2027-01-19), 공모전 마감 2027-01-11 23:59 KST, 에디션 번호 계산, 대표 6개 업종 key, `Settings`(환경변수, 키는 repr에서 숨김) |
| `sixeyes/genrank/types.py` | API v2 응답 pydantic 모델. 실측 quirks(최상위 `history.points`, `matrix.window.weeks=None`, `cells_4w` 평탄 배열·`entity_id`·8표면, 지역 overview `questions[].models[]`, `entity.site: Optional`) 반영 |
| `sixeyes/genrank/endpoints.py` | 경로·쿼리 빌더. `category`·`entity`·`question slug`·`week`·`region_id` 화이트리스트 검증 |
| `sixeyes/genrank/errors.py` | `GenRankError(code, status, retry_after_ms)` — 키·헤더·URL을 담지 않음 |
| `sixeyes/genrank/client.py` | `GenRankClient`: Bearer 헤더, 8초 타임아웃, 503·네트워크·타임아웃 1회 재시도(600ms+지터), 429 RATE_LIMITED(≤2초만 재시도)·QUOTA_EXCEEDED(재시도 없음), 301 병합 1회 재요청, 304 ETag 재사용, `X-GenRank-Stale`, stale-if-error, 헤더 한도 갱신, 로그에는 경로·상태·ms만 |
| `sixeyes/genrank/cache.py` | `WeekCache`: 프로세스 메모리 L1(최대 200개), 다음 일요일 00:00 KST+30분 TTL(1시간~7일 클램프), 종류별 TTL(runs 60초, search 6시간, categories 24시간, static 7일), ETag 저장, 적중/미스 카운터 |
| `sixeyes/genrank/quota.py` | `QuotaTracker`: 헤더 기록(`X-RateLimit-*`, `X-Quota-*`, `Retry-After`), KST 날짜·분 창 롤오버, 일요일 분기, 일요일 새 호출 30회 상한, 일요일 `/runs` 5분 스로틀, 일·월 잔여 바닥 보호(20/25/300), 내부 분당 상한(28/8, v3) |
| `sixeyes/genrank/fixture_client.py` | `FixtureClient`: `fixtures/*.json`을 API 응답처럼 반환(같은 메서드 시그니처). 응답 `source="fixture"` |
| `sixeyes/audit/input.py` | `parse_audit_input()` — 필수·정규식 검증, claim 4종, top_n 숫자, 60자 메모 절단 |
| `sixeyes/audit/rules.py` | 판정 임계값 상수 표, 라벨 표, 도메인 유형 9종 이름 |
| `sixeyes/audit/history.py` | 최상위 `points[]` 파싱, 업체 점 필터, 순위 폭, 방법론 major 변경 지점(`methodology_break`) |
| `sixeyes/audit/surface.py` | matrix/overview models/questions[].models[]/cells_4w 집계, window 주 수 계산, weight 스케일 구분, `entity_id`로 대상 업체 행만 필터, 은퇴 표면 분리, 지역·전국 가중치 차이(`weights_differ`) |
| `sixeyes/audit/fit.py` | 조건 질문 일치(언급·최고 순위·상위 3곳·응답 상태), 은퇴 질문 `replaced_by` 1회 후속, 키워드 정렬, overview top questions |
| `sixeyes/audit/sources.py` | API 유형 유지(`blog.naver.com`=`portal`), 자사 도메인 판별(`website`+`site.host`, 하위 도메인), 제3자 수, 출처 없을 때 citations 보완(업체 한정 아님 표시) |
| `sixeyes/audit/bundle.py` | `load_audit()` — `/runs`로 기준 주 결정(측정 중 주 표시), 업체 해석(토큰/slug vs 이름 검색, exact·alias 1개만 자동 선택, 다수면 후보), ranking/history/matrix/questions/overview/models/categories(+regional questions) 병렬 호출, 지역 overview 표면은 `overview.models` → `overview.questions[].models[]` → 지역 질문 결과 `cells_4w` 순으로 집계, 지역 `total`·`consensus_entities`는 질문 `gate`로 보완, 부분 실패는 `limits[]`에, 측정 안 된 주는 최근 완료 주로 대체, 발급번호 |
| `sixeyes/audit/verdict.py` | `evaluate()` — 근거 5칸 상태 + 주장별 기본 일치 + 최종 판정 합성 + 문장 템플릿(숫자 삽입, LLM 없음) + 업체에 확인할 것 |
| `sixeyes/audit/format.py` | 점수 원값 표기, 순위/증감(신규), 에디션/주 표기, 비율(자체 계산, trials 0 → "측정 답변 없음"), KST 시각, 가중치 스케일 표기 |
| `sixeyes/audit/docid.py` | `YS-{week_start}-{categoryKey}-{entitySlug}` 결정적 발급번호 |
| `sixeyes/web/app.py` | FastAPI 팩토리 `create_app()`·`app()`(factory). fixture/live 자동 선택, 기동 시 대표 예시 3건 프리워밍(`example_cache`, `SIXEYES_PREWARM=0`으로 끔), `_home_sample()`으로 `/` 첫 HTML에 2026-52/v7.2 실측 샘플 카드(캐시 우선·없으면 즉석 계산, live 실패 시 생략), 429 분기(`MINUTE_CAP` → `Retry-After: 60`), `/api/health`, 400/404/429/503/502 안내, `/og.png`, `/b/{category}/{entity}` 200 브랜드 페이지, `/sitemap.xml`(대표 브랜드·`<lastmod>`), `last_meta` 기록 |
| `sixeyes/web/render.py` | 홈·후보 선택·검증서·업체 페이지·업종/질문 페이지·대장·원칙·오류 HTML. 모든 동적 값 `html.escape`, 페이지별 canonical·OG·JSON-LD, 오류 `noindex`, 근거 5칸 표(`evidence-table`). v4: `render_home_sample()`(주장 vs 실측 근거표·AI 6곳 합의 구조·발급번호·후속 조치), `followup_block()`(증빙 인쇄·`suggested_claim_revision()` 수정 문구 복사·2026-53 재확인 체크리스트), `genrank_link()` 직링크(`target="_blank" rel="noopener"`), `table_wrap()` |
| `sixeyes/web/static/style.css` | v4 375px~768px 미디어쿼리(`min-width: 375px`~`max-width: 768px`), `.table-wrap` 가로 스크롤, 44px 터치, 2단 `.top-grid`, `.followup-grid`, 480px 이하 폰트·패딩 최적화, A4 `@media print`, 흑백 인쇄에서 도장 구분 |
| `sixeyes/web/static/app.js` | 대장(localStorage `sixeyes.docket.v1`), 링크 복사, **주장 수정 문구 클립보드 복사(`data-copy-text`, `navigator.clipboard`/폴백)**, **재확인 체크리스트 저장(localStorage `sixeyes.recheck.v1`)**, 주장·지역 폼 보조. 외부 통신 없음 |

## 3. 요청 흐름 (`/audit`)

1. `parse_audit_input(query_params)` — 오류이면 400/404 안내 화면.
2. `load_audit(client, input, now)`:
   - `/runs?language=ko&scope=national&weeks=4` → 최신 completed 주(2026-12-20), running 주 기록.
   - 업체 해석: 토큰(id/slug)이면 `overview` 직행, 이름이면 `/entities/search`. `exact`/`alias` 후보가 정확히 1개일 때만 자동 선택, 아니면 후보 카드.
   - 병렬 호출: `rankings(limit=100)`, `history(weeks=8, top=10, entity)`, `matrix(limit=15, pin)`, `questions`, `questions(region_id)`(지역 선택 시), `entities/{id}/overview(region_id?)`, `models`, `categories?q=`.
   - `overview` 지역 호출 실패 시 국가 overview로 대체하고 `REGIONAL_OVERVIEW_UNAVAILABLE` 기록.
   - 지역 선택 시: 지역 질문 목록 + `overview.regions[]`로 지역 순위(`total`·`consensus_entities`는 없으면 질문 `gate`의 `entities`·`models_agreeing`으로 보완). scope는 `meta.scope`가 아니라 쿼리 파라미터 기준. 지역 표면은 최상위 `models[]`가 없으면 `questions[].models[]` 또는 지역 질문 결과 `cells_4w`로 집계한다.
   - 조건 질문: 업종 질문 목록에서 `retired`면 `replaced_by` 1회 후속 후 `/questions/{slug}/results` 1회 호출(질문 1개씩만).
   - 출처: `overview.sources[]`, 비면 `citations` 상위 5개로 보완(업체 한정 아님 표시).
3. `evaluate(bundle)` — 판정.
4. `render_report()` — 검증서 HTML. `bundle.meta.fixture_mode`면 예시 데이터 배지.

## 4. 캐시·한도

- 캐시 키: `{route}:{language}:{path}:{sorted query}:{weekOrWindow}`. bundle은 기준 주(`week_start`)를 `week_key`로 넘겨 새 에디션이 오면 키가 바뀐다.
- TTL: 주간 데이터 → 다음 일요일 00:00 KST+30분(1h~7d 클램프), `/runs` 60초, `/entities/search` 6시간, `/categories` 검색 24시간, `/regions`·`/models`·`/methodology` 7일.
- 한도: 모든 응답 헤더를 `QuotaTracker`에 기록. 남은 일 한도 ≤20(일요일 25), 월 ≤300이면 새 호출 중단(캐시 있으면 제공). 일요일 새 호출 30회 상한. `429 QUOTA_EXCEEDED` 수신 시 당일 자동 호출 중단 플래그.
- `/api/health`는 `configured`·`mode`·`week`·`edition`·`methodologyVersion`·`sundayMode`·`devTrackActive`·`devTrackUntil`·`contestDeadline`·`quota`·`internalMinuteCap`·`cache`·`prewarmedExamples`를 반환하고 키·업체명은 넣지 않는다.
- 예시 캐시: 기동 시 `PREWARM_ORDER`(없는 업체 → 한라전기 → 우일이엔씨) 순으로 한 번씩만 계산한다. 분당 상한에서 8회 여유가 남지 않으면 중단하고, 실패하면 즉시 멈춘다(재시도 없음). 주(KST 일요일 시작)가 바뀌면 저장본을 버리고 일반 경로로 다시 계산한다.

## 5. 환경변수

| 이름 | 필수 | 설명 |
|---|---|---|
| `GENRANK_API_KEY` | 실서버 시 ✔ | `grk_…` 서버 전용. 비면 fixture 모드 |
| `GENRANK_MODE` | – | `auto`(기본, 키 있으면 live) / `fixture` / `live` |
| `GENRANK_BASE_URL` | – | 기본 `https://www.genrank.com/api/v2` |
| `GENRANK_DEV_TRACK` | – | `1`(기본) 개발 트랙 한도 적용, `0` 기본 키 한도 |
| `GENRANK_PUBLIC_URL` | – | canonical·sitemap·og:image 공개 주소(기본 `https://genrank-sixtyes.onrender.com`) |
| `SIXEYES_PREWARM` | – | `1`(기본) 기동 시 대표 예시 3건 프리워밍, `0` 끄기 |
| `SIXEYES_HOST` / `SIXEYES_PORT` | – | `run.py` 로컬 바인딩(기본 127.0.0.1:8000) |

## 6. 기술 스택

- Python 3.11+ · FastAPI · Starlette · Pydantic v2 · httpx · uvicorn · pytest
- 템플릿 엔진 없이 `html.escape` 기반 서버 렌더링(외부 CDN·폰트·이미지 없음)
- 저장: 브라우저 localStorage만(계정·DB·쿠키·분석 도구 없음)
- v4 문서·검증 흔적: `docs/screenshots/`(Playwright 375×812·1280×800 PNG 10장), `docs/VERIFICATION.md`

## 7. v5 모듈 — 교차 통계·패스포트·내보내기·차트

```
sixeyes/insight/metrics.py   순수 지표(정규화 엔트로피·괴리 지수·분위수·균열 신호) + load_insights(client, category, pin)
sixeyes/audit/passport.py    passport_payload / canonical_json / seal_of / parse_doc_id / verify_prefix
sixeyes/audit/export.py      rfp_markdown / rfp_json / build_ics / export_filename
sixeyes/web/charts.py        radar_svg / stack_svg / sparkline_svg / gauge_svg (인라인 SVG, JS 없음)
```

- **요청 흐름(홈 `/`)**: `_home_sample()`(예시 캐시 우선, 없으면 즉석 1회) → `_home_insights()`(프리워밍 캐시 우선, 3개 API `rankings`·`matrix(pin)`·`history` 주간 캐시) → `render_home(sample, insights)`.
- **프리워밍 순서**: `_prewarm_examples()`(없는 업체 → 한라전기 → 우일이엔씨) 뒤 `_warm_insights()`(기본 업종·핀=한라전기). 둘 다 실패하면 중단하고 앱은 정상 기동, 홈은 폴백 문구로 렌더. 실패 번들(`is_failure_bundle`)은 저장하지 않는다.
- **패스포트 재검증**: `parse_doc_id()` → 예시 캐시(입력 일치 → 발급번호 일치) → 없으면 발급 주를 고정해 `load_audit()` 재계산 → `passport_epoch()` → 링크 `h`와 `verify_prefix()`. 봉인 페이로드에서 조회 시각·원문 입력 업체명을 제외해 같은 주·같은 입력이면 해시 고정.
- **오류 폴백**: `_handled_error_response(exc, snapshot=…)`이 429 분당/일일/일요일·키 오류를 나눠 `render_error(state=…)`로 보낸다. `_error_snapshot()`은 `app.state.last_meta`의 마지막 정상 주·조회 시각.
- **인사이트 캐시**: `app.state.insights_cache[(category, pin)]` — 주(KST 일요일)가 바뀌면 폐기 후 재계산. `/api/insights/{category}.json`은 `pin=None` 키로 캐시.
- **로컬 저장소**: `sixeyes.docket.v1`(검증 대장) · `sixeyes.recheck.v1`(2026-53 체크리스트) · `sixeyes.watchlist.v1`(관심 업체 워치리스트). 모두 브라우저에만 저장.


## 8. v6 모듈 — AI 블라인드 스팟 맵 (지도·배틀·액션)

```
sixeyes/insight/blindspot.py   지역 스팟·지도 데이터 (PROVINCE_COORDS·SIGUNGU_COORDS·load_region_spots·build_region_spot·build_national_spot·blind_battle_order·spots_payload)
sixeyes/web/korea_map.py       17개 시·도 단순화 SVG 경로(PROVINCE_SHAPES) — 통계청 2013 센서스 경계·행안부 좌표 기반
sixeyes/web/charts.py          korea_map_svg(지도 히트맵) · heat_legend_html + 기존 radar/stack/sparkline/gauge
sixeyes/web/render_v6.py       render_home_v6 · render_region_panel · render_battle_section · render_action_board · render_weekly_section · render_compare_page · naver_map_url · kakao_map_url
```

- **홈 `/` 요청 흐름**: `_home_spots(app, category)`(지역 스팟, `app.state.map_cache[(category, week)]`) → `_select_spot(spots, region)`(요청 지역 우선, 없으면 이번 주 가장 깊은 사각지대) → `_category_insights(app, category)`(전국 교차 통계 캐시) → `build_national_spot(insights)`(지역 측정이 없을 때 배틀 폴백) → `render_v6.render_home_v6(...)`.
- **지도 데이터 로딩**: `load_region_spots(client, category, limit)` — `/regions`에서 `leaves`에 해당 업종 `published`인 지역만(시·도 우선) 질문 목록 `/categories/{key}/questions?region_id=` → `/questions/{slug}/results?region_id=` → `build_region_spot()`으로 지표 계산. 실패 지역은 건너뛰고 회색('측정 전'). fixture는 18개 지역(17 시도+포항시) 전부 즉시, live는 최대 10개 지역.
- **프리워밍**: `_prewarm_examples()` → `_warm_insights()` → `_warm_map()`(기본 업종 지도 스팟). 홈 첫 요청에서 추가 호출 없음(캐시).
- **지역 전환(JS)**: 첫 HTML에 인라인 `<script type="application/json" id="map-data">`(spots_payload)를 심고, 지도 클릭 시 `switchRegion()`이 `renderRegionPanel`·`renderActions`·`renderBattle`을 즉시 다시 그린다. JS가 없으면 각 지역이 `/?category=…&region=…#blind-spot-map` 링크라 SSR로 이동.
- **블라인드 배틀**: 카드 순서는 `sha256("{region}::{model_id}")` 정렬(`blind_battle_order`) — 순서로 정체를 알 수 없게. 카드에는 `AI 1~6`과 추천 1~3순위만 보이고 정체·사각지대 점수·빼먹은 숨은 강자는 `<details>`(JS가 결과 패널로도 표시). 탭 결과는 `blindspot.battle.v1`(에디션·선택·점수·streak)에 저장.
- **실행 4버튼**: 네이버 지도(`map.naver.com/p/search/{q}`) · 카카오맵(`map.kakao.com/?q={q}`) · 1초 비교(`/compare?category=…&a=…&b=…`) · 문의 문구·공유 카드 복사(`data-copy-target` → clipboard API/execCommand) — 모두 SSR 텍스트로도 존재.
- **새 라우트**: `/compare`(2업체 6표면 비교 SSR), `/api/map/{category}.json`(spots_payload). 사이트맵에 `/compare`와 `/?category=…&region=…` 추가.
- **표면명**: `config.SURFACE_DISPLAY_NAMES`(2026-52 정식 6종) + `canonical_surface_name()`을 `surface.py`·`metrics.py`·`charts.py`·`blindspot.py`에서 공통 적용.


---

## v7 CallSlip (전화 전 10초 확인증) 구조 — 2026-12-23 추가

- `sixeyes/insight/callslip.py`: CallSlip 데이터 계층. `SLIP_REGIONS`(부산·대구·대전·광주 4대 광역시) · `SLIP_JOBS`(전기공사/수리·에어컨·냉난방·보일러·배관·설비/기타 → 업종 key) · `load_regions_metros(client, dynamic)` · `load_call_slip_spot(client, region, job)`(지역 1곳 × 항목 1개를 `/questions` + `/results` 두 번으로 계산) · `build_call_slip()` → `CallSlip` · `consensus_stamp()` · `meter_line()` · `build_call_questions()` · `slip_ics()` · `next_quarter_check()` · `slip_payload()`.
- `sixeyes/web/render_callslip.py`: 감열지 영수증 렌더러. `layout()`(title·meta·canonical·OG·JSON-LD) · `render_home()` · `render_slip_detail()` · `render_slips_page()` · `render_receipt()` · `render_board_page_v7()` · `render_error_page()` · `_empty_receipt()`.
- `sixeyes/web/static/callslip.css` · `callslip.js`: 영수증 디자인(@media print A4 1장) · localStorage 이력(`callslip.history.v1`) · `/api/slips/{region}/{job}.json` 재확인(Re-check) · 문구 복사 · 인쇄.
- `sixeyes/web/static/receipt_skin.css`: 기존 라우트(`/audit`·`/compare`·`/passport`·`/b`·`/q`·`/c`·`/about`·`/docket`·`/resilience`)를 같은 종이·잉크 톤으로 덮는 스킨.
- `app/main.py`: `uvicorn app.main:app --port 8000` 진입점(`sixeyes.web.app.create_app()`).
- 데이터 흐름: `/regions` → 4대 광역시 선택기(동적 확장 옵션) → 선택 (지역, 항목) → `/categories/{key}/questions?region_id=` → `/questions/{slug}/results?region_id=` → `build_region_spot()`(6표면 `cells_4w`) → `build_call_slip()`(합의 수·도장·3질문) → 영수증 SSR. 실패·키 미설정은 `FixtureClient` DEMO FALLBACK 스냅샷 + `DEMO FALLBACK · …` 배지.
- v6의 `render_v6.py`(홈·배틀)·`charts.korea_map_svg`는 v7 홈에서 쓰지 않는다. `/compare`는 기존 `render_v6.render_compare_page`를 스킨과 함께 보존한다.

## v8 registry — 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 (2026-12-23)

- **데이터**: `data/registry_electrical.csv.gz`(22,221행 = 전국 21,494 + 광주 727, 컬럼 `reg_no,name,address,detail,phone,region,source,as_of`) · `data/registry_sources.json`(출처 URL·파일명·기준일·행 수·SHA-256·전화번호 컬럼 유무·부산/대구/대전 검색 결과). 원본 다운로드 스크립트: `build_registry_data.py`(작업 폴더 밖 — 번들에는 정규화 결과만).
- **엔진**: `app/registry.py` — `normalize_name`(법인 표기·공백·특수문자·지점 접미어 제거) · `normalize_phone`(마스킹·형식 불명 None) · `load_index`(lru_cache 인덱스) · `lookup(name, region, job)` → `confirmed`/`not_found`/`unverifiable`/`pending` + `entry`(등록번호·소재지·기준일·출처) · `candidate_rows` · `region_summary`(`AI 언급 상위 ○곳 중 등록 확인 ○곳`). 도장은 `STAMPS` 3종 + `pending`.
- **데이터 모델**: `CallSlip.registry` · `registry_summary` (`sixeyes/insight/callslip.py` `build_call_slip(..., bizname=None)`) · 기본 선택 업체는 AI 언급 1위(rank 1). `slip_payload`에 `registry`·`registrySummary`·`registryQuery` 추가.
- **렌더**: `sixeyes/web/render_callslip.py` — `_registry_section_html`(hero: 업체명·도장·전화 버튼·요약) · `_registry_detail_html`(등록번호/소재지/기준일/출처 또는 사유·후보) · `_registry_candidates_html`(01 상위 6곳 도장) · `_registry_search_html`(다른 업체명 조회 `bizname`) · `_registry_phone_button_html`(tel/disabled) · `render_principles_page`(`/principles`). AI 언급 수는 `_consensus_details_html`(접이식 05)만.
- **라우트**: `/` · `/slip/{region}/{job}` · `/api/slips/{region}/{job}.json` 모두 `bizname` 쿼리 지원 · `/principles` 신규 · `/api/health.callslip.registry`.
- **보조 데이터**: 기존 `app/domain_data.py`(기상청·공정위·소비자원·법령)와 `app/discovery.py`(플랫폼 편중·Hidden Direct Contractor·Intent Gap·Outlier), `data/external_sources.json`은 `/api/slips/*.json`의 `discoveries`와 중개 플랫폼 분류(`대조 불가` 판정)에 사용하며 영수증 헤드라인은 registry hero로 교체.


## v8.2 AI 착시 vs 실제 등록 시장 (교차 감사)

- `app/market_audit.py` — 4대 광역시 등록 전기공사업체 수(`app/registry.py`의 `region_registered_count`, 번들 `data/registry_electrical.csv.gz`) × GenRank AI 언급 후보(`sixeyes/insight/callslip.py`의 spot.brands)를 교차 집계. `compute_market_gap()`이 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`aiMentionedPct`·`invisiblePct`·`sourceBasisDate`를 실측 계산한다(가짜 숫자 0건, 비전기 업종 대조 준비 중).
- `sixeyes/web/app.py` `_market_gap_for()` — fixture는 스냅샷, live는 응답으로 즉시 재계산·캐시(미실측 지역은 실측 없음). `/api/slips/{region}/{job}.json`의 `marketGap`/`visibilityAudit`·`/api/health.callslip.marketGap`·`/api/market-gap.json`으로 노출.
- `sixeyes/web/render_callslip.py` — 첫 화면 1줄 `#market-gap-line` + 최상단 카드 `#market-gap-card`, 전화 버튼 아래 1줄 액션 바 `[data-quick-ics]`/`[data-quick-history]`.
- v8.1 핫픽스: `sixeyes/web/app.py` `_slip_regions()`가 `region_id_fallback=True`(raw 없음 폴백) 결과를 주간 캐시에 저장하지 않는다.

## v8.3 문서 live 실측 통일 · 비전기 업종 API 헛호출 차단(0feb157) · 모바일 줄바꿈 교정

- **비전기 업종 API 호출 0회(일일 1,000회 한도 보호)**: live 모드에서 전기공사(`electrical` / `services-home-electrical`) 외 업종(hvac · plumbing · facility=roofing 등)은 GenRank.com API를 호출하지 않고 즉시 `대조 준비 중`(pending)만 주간 캐시·반환한다.
  - `app/registry.py` `is_supported_job(job_key)` · `sixeyes/insight/callslip.py` `client_is_live(client)` · `job_live_api_allowed(job)` — `load_call_slip_source()`는 live + 비전기 업종이면 `{"spot": None, "status": "pending"}`을 client 호출 없이 반환하고, `load_contrast_question()`도 호출 없이 `None`을 반환한다.
  - `sixeyes/web/app.py` — `_slip_spot_for()`·`_market_gap_for()`·`_callslip_context()`·`_home_insights()`가 비전기 업종을 API 호출 전에 단락하고 `pending`을 캐시한다. 라우터 `/`, `/slip/{region}/{job}`, `/api/slips/{region}/{job}.json`(200 JSON `status:"pending"`·`apiCalls:0`·`message`), `.ics`(503 JSON `error:"pending"`), `/api/market-gap.json`·`visibilityAudit`(supported:false), `/api/insights/{category}.json`, `/b/{category}/{entity}`, `/c/{category}`, `/q/{slug}`, `/sitemap.xml`, `/audit`, `/api/export/rfp`이 같은 규칙을 따른다. `_pending_regions(app)`는 `/regions` API도 부르지 않는다.
  - `sixeyes/web/render_callslip.py` — `_pending_receipt()`(영수증 `data-state="pending"`·`data-empty-kind="pending"`·`[대조 준비 중]`·`#market-gap-card` supported 0) · `render_pending_page()`(업종·질문·브랜드·검증서 페이지의 `대조 준비 중` 200 SSR).
  - 오프라인 fixture 모드(`source="fixture"`)는 이 차단을 적용하지 않아 `pytest`가 16조합 fixture 스냅샷으로 계속 검증된다.
- **모바일 첫 화면 줄바꿈 교정**: `sixeyes/web/static/callslip.css` — `.reg-quick-btn` `white-space: nowrap`(라벨 `분기 재확인 (.ics)` · `이전 기록 보기`) · `.mg-line`/`.mg-headline`/`.mg-gap-line`/`.mg-region-line`/`.mg-region-basis`/`.mg-note` `word-break: keep-all; overflow-wrap: break-word` · `.nowrap { white-space: nowrap; }` · `.reg-inline-links` 링크 높이 44px 정렬. `render_callslip.py` `_nowrap_numbers()`가 숫자+단위(`3,281곳`·`66.7%`·`99.3%`·`6/6(100.0%)`)를 `<span class="nowrap">`으로 묶는다.
- **문서 수치 통일**: 모든 납품 문서의 「AI 착시 vs 실제 등록 시장」 값을 live 실측 2026-52(3,281곳 · AI 언급 24곳(0.7%) · 명부 확인 16곳(66.7%) · 투명인간 3,257곳(99.3%) · 대구 6/6 · 광주 4/6 · 부산 3/6 · 대전 3/6)로 통일. `tests/test_v8_3_fixes.py`가 문서 grep과 스파이 live 클라이언트 호출 0회를 검증한다.


---

## v8.4 추가 (2026-12-24) — 반전 헤드라인 · 1줄 SVG 막대 · 다음 행동 1-2-3 · 반응형 2단

- `app/market_audit.py` `compute_market_gap()`가 `reversal`(실행 시점 계산 반전 헤드라인: AI 추천 − 명부 확인 = 못 찾음, 예 live 24−16=8 → 33.3%)과 `gapBars`(지역별 등록 확인 비율 배열, 대구 6/6 (100.0%) · 광주 4/6 (66.7%) · 부산 3/6 (50.0%) · 대전 3/6 (50.0%))를 싣습니다.
- `sixeyes/web/render_callslip.py`: `_reversal_banner_html()`(반전 헤드라인 + `[공유 카드 복사]` + GenRank 지역지수·질문상세 직링크) · `_gap_bars_html()`(no-JS SSR 인라인 SVG 막대, `role="img"`+`aria-label`) · `_promoted_ics_html()`(영수증 헤더 우측 승격 `.ics`) · `_next_actions_html()`(dead-end 0개 상태별 다음 행동: call / find_number / not_found / unverifiable) · `_action_guide_html()`(우측 「다음 행동 1-2-3」). `render_home()`·`render_slip_detail()`은 `.cs-layout`(데스크톱 2단 `minmax(0,1.15fr) minmax(320px,0.85fr)` / 모바일 1단 `1fr`) + `.cs-col-main`(영수증) + `.cs-guide`(행동 가이드 · AI 착시 카드 · 후보/기록/재확인 패드)로 조립합니다.
- `app/registry.py` `next_actions()`가 `mapUrl`(`https://map.naver.com/p/search/<지역명>+<업체명>`) · `searchQuery` · `inquiryText`("안녕하세요, 전기공사업 등록번호 확인 부탁드립니다. …") · `officialUrl`(HTTP 200 확인 data.go.kr 15157295/15043913)을 만들고 `lookup()` 결과 `nextActions`에 넣습니다.
- `sixeyes/genrank/cache.py` `WeekCache.iter_fresh()` + `sixeyes/web/app.py` `_fresh_electrical_questions()` — v8.3.1(0d7443c) `/q/{slug}` 핫픽스: 신선한 주간 캐시의 전기공사 질문 목록을 API 0회로 peek해 live 전기공사 질문 슬러그를 바로 렌더합니다.
- `sixeyes/web/static/callslip.js` `bindCopyTargets()` — `[data-share-card]`·`[data-copy-target]` 버튼이 `navigator.clipboard.writeText` + textarea fallback으로 복사하고 `#copy-toast`(`aria-live`)에 완료 문구를 띄웁니다.
