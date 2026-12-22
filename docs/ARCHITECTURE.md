# ARCHITECTURE — 블라인드 스팟 맵 (BlindSpotMap) 구현 구조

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
