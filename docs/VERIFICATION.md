## v8.4 검증 요약 (2026-12-24 KST)

> - **AI 착시 vs 실제 등록 시장(live 실측 2026-52 · 100% 실측·가짜 숫자 0건)**: 4대 광역시 등록 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 **24곳**(지역별 6곳, **0.7%**) → 명부 등록 확인 **16곳(66.7%)** · **명부 내 정확 일치 미확인 8곳(33.3%)** · 투명인간 **3,257곳(99.3%)**. 지역별: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%).
> - **반전 헤드라인(동적 계산, 하드코딩 0건)**: `AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)`. 합성 live 응답(24−16=8)으로 33.3% 재현 테스트 통과, fixture에서는 fixture 응답으로 계산.
> - **1줄 인라인 SVG 막대 · 1탭 공유 카드 · `<details>` 접기 · 승격 `.ics` · dead-end 0개 다음 행동 4유형** — `tests/test_v8_4_upgrade.py` 신규.
> - **v8.3.1(0d7443c) `/q/{slug}` 핫픽스**: 신선한 주간 캐시의 전기공사 질문 목록을 API 0회 peek(`WeekCache.iter_fresh`) → live 질문 슬러그 정상 렌더 · 캐시 미스·만료 슬러그는 `대조 준비 중` 0회. 비전기 업종 API 0회(v8.3 0feb157) · v8.1/v7.1/v7.2 보존.
> - **Playwright 실측(`docs/mobile_audit.json`)**: 375×812 · 390×844 · 1280×900 × 9화면 → 수평 넘침 0px · 최소 터치 44px · 44px 미만 0 · 최소 글자 13px · 본문 16px · 최소 대비 4.94:1 · 여백 8px 배수 true · `nowrapBrokenTokens []` · 첫 화면 핵심 요소 y+height ≤ 844(390×844)/≤812(375×812) · 데스크톱 1280 layoutCols 2(desktopTwoColumn true) · 모바일 1단(layoutCols 1) · `nextActionsDisabled 0`.
> - **스크린샷**: `docs/screenshots/v8_4_mobile_390.png` · `v8_4_mobile_375.png` · `v8_4_desktop_1280_2col.png` · `v8_4_actions_390.png` · `v8_4_notfound_390.png` · 인쇄 PDF `docs/callslip-print-preview.pdf` **1쪽**.
> - **`APP_VERSION` v8.4** · `requirements.txt` 상단 주석 v8.4 · 문서 구 fixture 수치 0건 · 클린 압축 해제본 `pytest -q` 전수 통과 · `compileall` 0 · API 키/개인정보 리터럴 0건.

---

# VERIFICATION — 빌드·테스트·런타임·시각 검수 결과 (v8.4 CallSlip · v8.3.1/v8.3/v8.2/v8 registry/v7 계승)

> **v8.3 검증 요약 (2026-12-23 KST)**: `pytest -q` **458 passed** (기존 441 + v8.3 신규 `tests/test_v8_3_fixes.py` 17건) · 클린 압축 해제본 동일 통과 · `compileall` 0 · API 키/개인정보 리터럴 0건.
> - **AI 착시 vs 실제 등록 시장 교차 감사(100% 실측 · 가짜 숫자 0건 · live 실측 2026-52)**: 4대 광역시 등록 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 24곳(지역별 6곳) → AI 노출률 **0.7%** · 명부 등록 확인 **16곳(66.7%)** · 투명인간 **99.3%**(3,257곳). 지역별 등록 확인: **대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%)**. 광역시별 AI 언급률·투명인간: 부산 6곳(0.6%)·99.4% / 대구 6곳(0.7%)·99.3% / 대전 6곳(0.9%)·99.1% / 광주 6곳(0.8%)·99.2%. live 연결 시 자동 재계산, 실측 없는 지역·비전기 업종은 숫자 미생성. 문서 수치는 live 실측값으로 통일(테스트용 구 수치 문서 0건).
> - **비전기 업종 API 헛호출 차단(0feb157 · 일일 1,000회 한도 보호)**: live 모드에서 전기공사(electrical / services-home-electrical) 외 업종(hvac·plumbing·facility=roofing 등)은 GenRank.com API를 **호출하지 않고(0회)** 즉시 `대조 준비 중`(pending) 상태만 주간 캐시·반환. 스파이/카운터 live 클라이언트로 `/` · `/slip/{region}/{job}` · `/api/slips/{region}/{job}.json` · `.ics` · `/api/market-gap.json`(visibilityAudit) · `/api/insights/{category}.json` · `/b/{category}/{entity}` · `/c/{category}` · `/q/{slug}` · `/sitemap.xml` · `/audit` · `/api/export/rfp`의 호출 **0회** 검증.
> - **JSON API**: `/api/slips/{region}/{job}.json`의 `marketGap`·`visibilityAudit`(비전기 업종은 `status:"pending"`·`apiCalls:0`), `/api/health.callslip.marketGap`, `GET /api/market-gap.json?job=electrical`.
> - **Playwright 모바일 실측(`docs/mobile_audit.json`, schema `callslip.mobile_audit/v1`)**: 375×812 · 390×844 · 1280×900 × 9화면(`/`·대구·대구 등록확인·대전·광주 전화·hvac·`/slip/daegu/electrical`·`/principles`·`/slips`) → **수평 넘침 0px · 최소 터치타깃 44px · 44px 미만 0개 · 최소 글자 13px · 본문 16px · 최소 대비 4.94:1(WCAG AA) · 여백 8px 배수 true · 첫 화면 pass · 콘솔 오류 0건**.
> - **390×844 첫 화면 완결 자동 assert(v8.3 줄바꿈 교정)**: 2줄 제목 · 지역/업종 select 나란히(1fr 1fr, ≥44px) · 업체명 · 등록 도장 · 전화 버튼 + `[data-quick-ics]` **`분기 재확인 (.ics)`**(1줄 고정 · 높이 ≥44px) + `[data-quick-history]` **`이전 기록 보기`**(1줄 고정 · 같은 줄) + 요약 줄 + `AI 착시 vs 실제 등록 시장` 1줄(`word-break: keep-all` + 숫자+단위 `<span class="nowrap">` — `3,281 / 곳` 같은 끊김 **0건**) — 모두 `y+height ≤ 844`, 스크롤 0px. 하단 `기준·원칙` 링크는 명부·GenRank 링크와 높이 44px로 나란히 정렬.
> - **README**: 1~30줄 `## 사용한 GenRank.com API 경로` 표(15행) · 40~65줄 실출력 HTTP 200 title/meta 표(5경로) · 오류 안내 파일:라인(전 참조 실재 검증).
> - **스크린샷**: `docs/screenshots/v8_3_mobile_390.png` · `v8_3_mobile_375.png` · `v8_3_desktop_home.png` · `v8_3_market_gap_390.png` (+ `v8_2_*.png`·`v8_registry_*.png`·대표 4장 재캡처) · 인쇄 PDF `docs/callslip-print-preview.pdf` **1쪽**.
> - **v8.1 · v7.1/v7.2 핫픽스 보존**: `region_id_fallback=True` 폴백 시 `_slip_regions` 주간 캐시 미저장(재조회 확인) · `fx-` 미캐시 · fallback 60초 TTL · 4대 광역시 고정 · `entities[]` 실명 복원 · 미발행 UI(전기공사 조합 404·빈 questions) · `/api/health.callslip.hotfixes`에 `v8.1-region-id-fallback-not-cached`·`v8.2-market-gap-audit`·`v8.3-non-electrical-api-block-0feb157`·`v8.3-mobile-nowrap-keepall`.
> - **`requirements.txt` 상단 주석 v8.3 통일** · `APP_VERSION` v8.3.
> - 2026-52 기준 · 다음 에디션 2026-53 · 다음 방법론 v7.3(2026-12-27).
---

## (v8 registry 기록) VERIFICATION — v8 registry CallSlip

> **v8 registry 검증 요약 (2026-12-23 KST)**: `pytest -q` **428 passed** (기존 412 중 변경 계약 갱신 + 신규 `tests/test_v8_registry.py` 14 + `tests/test_v8_discovery.py` 갱신) · 클린 압축 해제본 동일 통과 · `compileall` 0 · API 키/개인정보 리터럴 0건.
> - **공공데이터 실제 다운로드**: data.go.kr 15157295 기후에너지환경부_전국 전기공사업 등록업체 리스트_20260811(22,181행 · 기준일 2026-08-11 · 전화번호 없음 · SHA-256 `9e89efe3…7ebcef`) + 15043913 전남광주통합특별시_전기공사업체 현황_20251031(727행 · 기준일 2025-10-31 · 전화번호 컬럼 · SHA-256 `b50020bd…583cf44`). 부산·대구·대전 전화번호 포함 CSV는 data.go.kr에 없음(2026-12-23 검색 확인) → 전국 CSV 상호·주소 대조 + `전화번호 미확인` disabled. 번들 `data/registry_electrical.csv.gz` 22,221행(전국 21,494 + 광주 727) · `data/registry_sources.json`.
> - **Playwright 모바일 실측(`docs/mobile_audit.json`, schema `callslip.mobile_audit/v1`)**: 375×812 · 390×844 · 1280×900 × 7화면(`/`·대구·광주 전화·hvac·`/slip/daegu/electrical`·`/principles`·`/slips`) → **수평 넘침 0px · 최소 터치타깃 44px · 44px 미만 0개 · 최소 글자 13px · 본문 16px/줄간격 24.8px · 최소 대비 4.94:1(WCAG AA) · 여백 8px 배수 true · 첫 화면 5요소 pass · 콘솔 오류 0건**.
> - **390×844 첫 화면 완결 자동 assert**: 2줄 제목(`titleLines=2`) · 지역/업종 select 나란히(1fr 1fr, ≥44px) · 업체명 · 등록 도장 · 전화 버튼 모두 `y+height ≤ 844`, 스크롤 0px. 요약 줄은 실행 시점 실측값(live 2026-52: 부산 3곳 · 대구 6곳 · 대전 3곳 · 광주 4곳)으로 계산됩니다.
> - **스크린샷**: `docs/screenshots/v8_registry_mobile_390.png` · `v8_registry_mobile_375.png` · `v8_registry_desktop_home.png` · `v8_registry_principles.png` · `v8_registry_gwangju_phone_390.png` · `v8_registry_confirmed_390.png` · `v8_registry_hvac_pending_390.png` (+ 대표 4장 재캡처 `desktop_home.png`·`desktop_slip.png`·`mobile_home.png`·`print_slip.png`, 기존 이름 `v8_mobile_375.png` 등도 새 화면으로 재캡처) · 인쇄 PDF `docs/callslip-print-preview.pdf` **1쪽**.
> - **v7.1/v7.2 핫픽스 회귀**: `fx-` 미캐시(60초 TTL) · fallback 60초 TTL 후 즉시 live 전환 · 4대 광역시 고정 · `entities[]` UUID→실명 복원 · `gwangju/plumbing` 미발행 UI.
> - 2026-52 기준 · 다음 에디션 2026-53 · 다음 방법론 v7.3(2026-12-27).
---

## (v7 기록) VERIFICATION — v7 CallSlip

검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · FastAPI 0.168.1 · Pydantic 2.14.4 · Playwright 1.66.0 (Chromium headless) · 2026-12-23 KST
대상 패키지: `Batch26_01_GenRank_CallSlip_v7` (참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2 · fixture / DEMO FALLBACK 모드)

## 1. pytest (클린 압축 해제본 포함)

- 결과: **388 passed** (`pytest -q`, 경고 1: starlette TestClient deprecation) — 상세 로그 `Batch26_01_GenRank_CallSlip_v7.pytest.txt`
- 신규 v7 CallSlip 계약 테스트: `tests/test_v7_callslip.py` (v6의 지도·배틀·4타일 테스트는 이 파일로 대체)
  - 첫 GET HTML에 영수증 1장(6표면·질문 3개·실행 버튼·`SLIP-2026W52-BSN-###`) SSR · 지도·배틀·4타일 KPI 격자 0건
  - 지역 선택기 `부산·대구·대전·광주` 정확히 4곳 · 포항/13개 미측정 시·도 0건 · 4대 광역시 × 4개 항목 16조합 전수 200
  - 합의 체크 줄 `[■ ■ ■ □ □ □] 3/6 언급 — 전화 확인 권장` · `1~2/6 → [합의 부족 · 꼭 물어볼 것]` · `5~6/6 → [다수 일치]` · fixture 계산값과 일치
  - 전화로 꼭 물어볼 3가지 자동 맞춤(항목·지역·합의 상태별로 달라짐) · 체크박스·메모 입력
  - localStorage 통화 이력(`callslip.history.v1`) · `/slips` 패드 · `recheckEntry()` 재확인 · `/api/slips/{region}/{job}.json`
  - `tel:` 안전 안내 · 가짜 전화번호 0건(`PHONE_PATTERN`) · 네이버/카카오/GenRank 직링크 `target=_blank rel=noopener`
  - 다음 분기 점검 `.ics` RFC 5545 검증(CRLF·UID·DTSTAMP·DTSTART `20270104T000000Z`·VALARM·RRULE·75 octet 접기) · 인쇄 미리보기 PDF 1쪽
  - README 1~40줄 필수 6항목 + 파일:라인 참조 실재 검증 · title/meta/canonical/JSON-LD · 레거시 라우트 200 · 사이트맵
  - live 시뮬레이션(LIVE 배지·DEMO 없음) / live 실패(DEMO FALLBACK 전환) / 동적 광역시 확장
- 기존 회귀 테스트는 v7 계약에 맞춰 기대값 갱신(지도·포항·4타일 가정 제거). 검증 인프라 회귀는 그대로 유지: 한글 slug 핫픽스 4건, `.env` 분리, `entity=None` 실패 번들 캐시 3중 가드, 429 분/일 분리, 5xx 스냅샷, 패스포트 봉인, RFP Export, 2026-53 `.ics`.

## 2. 라우트 상태 (fixture 서버 127.0.0.1:8794)

| 경로 | 상태 | 비고 |
|---|---|---|
| `/` · `/?region=daegu&job=electrical` · `/?region=busan&job=hvac` | 200 | CallSlip 영수증 1장 SSR + 통화 패드 |
| `/slip/busan/electrical` · `/slip/daegu/electrical?biz=bareun-electric` | 200 | 영수증 전용(고유 title/meta/canonical) |
| `/slip/seoul/electrical` · `/slip/nope/electrical` | 404 | noindex 오류 영수증 |
| `/slips` | 200 | 내 통화 이력 패드(재확인) |
| `/api/slips/busan/electrical.json` · `/api/slips/seoul/electrical.json` | 200 · 404 | 재확인용 JSON |
| `/api/slips/busan/electrical.ics` (Content-Disposition `callslip-next-check.ics`) | 200 | RFC 5545 영수증 1장 |
| `/board` · `/compare` · `/audit?…` · `/passport/YS-…` · `/resilience` · `/about` · `/docket` | 200 | 레거시 보존 · 영수증 톤 스킨 |
| `/b/services-home-electrical/wool-enc` · `/c/…` · `/q/…` | 200 | 200 SSR · title/meta/canonical |
| `/api/health` · `/api/insights/…json` · `/api/export/rfp…` · `/api/calendar/2026-53.ics` · `/api/passport/…json` | 200 | JSON·다운로드 |
| `/robots.txt` · `/sitemap.xml` · `/og.png` · `/static/*` | 200 | 검색·정적 |

- 확인된 라우트 전부 200(의도한 404 제외), 500 0건.

## 3. Playwright 인터랙션 검수 (자동)

| 점검 | 결과 |
|---|---|
| 통화 기록 저장 | 체크박스·메모 입력 → `통화 기록 저장` → `저장했습니다 — /slips 패드에서 다음 분기 재확인을 할 수 있습니다.` · `localStorage callslip.history.v1` 1건 저장 ✅ |
| `/slips` 재확인 | 행 1건 표시 → `전체 재확인` → `재확인 ✓ 변동 없음 — 2026-52 · 3/6 언급 그대로` (`data-recheck-state="same"`) ✅ |
| JS 비활성(no-JS) | 첫 HTML에 영수증 1개 · 질문 3개 · 네이버/카카오/GenRank 링크 3개 그대로 표시 ✅ |
| 콘솔 오류 | 0건 (전 화면 · 3개 뷰포트) ✅ |

## 4. 시각 검수 (자동 측정 · 1280×900 · 390×844 · 375×812)

- 가로 넘침(`scrollWidth > innerWidth`): 3개 뷰포트 × 11개 화면(`/`, `/?region=daegu&job=electrical`, `/?region=busan&job=hvac`, `/slip/daegu/electrical?biz=bareun-electric`, `/slip/busan/electrical`, `/slips`, `/compare`, `/board`, `/about`, `/resilience`, `/audit`) **전부 0px** ✅
- 인쇄: `emulate_media('print')` + `page.pdf()` → `docs/callslip-print-preview.pdf` **1페이지** (A4 8mm 여백, 영수증 1장) ✅
- 콘솔 오류 0건 · 실패 응답 0건(의도한 404 오류 영수증은 별도 페이지에서 캡처) ✅
- 모바일 375~430px 1열: 히어로 아래 선택기 → 영수증 → 패드 순서, 44px 버튼·선택 버튼·탭(인라인 텍스트 링크 제외) ✅
- 스크린샷 16장 (`docs/screenshots/`):

| 파일 | 내용 |
|---|---|
| `desktop_home.png` / `desktop_home_full.png` | 홈 1280×900 — 히어로 + 선택기 + 영수증 + 통화 패드 |
| `desktop_slip.png` / `desktop_receipt_closeup.png` | 영수증 상세(대구·전기·바른전기) — `[합의 부족 · 꼭 물어볼 것]` 붉은 도장 |
| `desktop_home_hvac.png` | 부산·에어컨·냉난방 영수증 |
| `mobile_home.png` / `mobile_home_full.png` / `mobile_slip.png` | 모바일 390×844 1열 |
| `print_slip.png` / `print_slip_closeup.png` | 인쇄 미디어 뷰(A4 794×1123) |
| `desktop_slips_pad.png` / `desktop_slips_recheck.png` / `mobile_slips_recheck.png` | `/slips` 통화 이력 패드 · 재확인 |
| `desktop_about.png` / `desktop_board.png` / `desktop_compare.png` | 레거시 페이지 영수증 톤 스킨 · v7 교차 통계 보드 |
| `error_404.png` | 404 오류 영수증(noindex) |

## 5. 패키징

- zip: `work/contest/share_packs/Batch26_01_GenRank_CallSlip_v7.zip` (≤15MB) + `.sha256` + `.validation.json` + `.pytest.txt`
- 클린 압축 해제(`/workspace/tmp/genrank_v7_zip_check`) 후 `GENRANK_API_KEY` 제거 환경에서 `pytest -q` 동일 통과 · `compileall` 0 · API 키/개인정보 리터럴 0건.
