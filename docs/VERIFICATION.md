# VERIFICATION — 빌드·테스트·런타임·시각 검수 결과 (v6)

검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · FastAPI 0.168.1 · Pydantic 2.14.4 · Playwright 1.66.0 (Chromium headless) · 2026-12-23 KST
대상 패키지: `Batch26_01_GenRank_BlindSpotMap_v6` (참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2 · fixture 모드)

## 1. pytest (클린 압축 해제본 포함)

- 결과: **366 passed** (`pytest -q`, 경고 1: starlette TestClient deprecation) — 상세 로그 `Batch26_01_GenRank_BlindSpotMap_v6.pytest.txt`
- 신규 v6 회귀 테스트: `tests/test_v6_patch.py` (24개)
  - 표면명 6종 정식 통일 · 구 표면명/구 fixture 수치 하드코딩 0건
  - 시·도 17개 좌표·경계 데이터 · 지역 스팟 지표 정의 재계산 · 사각지대 등급 라벨
  - 지도 SVG 17개 지역 링크·마커·`data-heat` · `/api/map/{category}.json`
  - 첫 GET HTML의 지도·지역 패널·블라인드 배틀 6카드(정체 숨김 + details) · 전국 matrix 폴백 배틀
  - 실행 4버튼(네이버 지도·카카오맵·1초 비교·문의 문구·공유 카드) · `/compare` 2업체 비교
  - `2026-53` `.ics` + localStorage 스트릭/관심 지역 · 앱 JS 외부 통신 0건
  - README 상위 25줄 API 경로 표 + 모바일/시각 설계 요약
  - 다른 업종(측정 전) 안전 렌더 · 사이트맵 `/compare`·지역 URL · 제출 설명 2,000자 이내
- 기존 v3·v4·v5 테스트는 v6 피벗에 맞춰 기대값만 갱신(인프라 회귀는 그대로 유지: 한글 slug 핫픽스 4건, `.env` 분리, `entity=None` 실패 번들 캐시 3중 가드, 429 분/일 분리, 5xx 스냅샷, 패스포트 봉인, RFP Export, `.ics`).

## 2. 라우트 상태 (fixture 서버 127.0.0.1:8793)

| 경로 | 상태 | 비고 |
|---|---|---|
| `/` · `/?region=pohang` · `/?region=seoul` · `/?category=services-home-plumbing` | 200 | 지도·패널·배틀 SSR |
| `/compare` · `/compare?category=…&a=soomgo&b=wool-enc&region=jeju-do` | 200 | 6표면 나란히 비교 |
| `/board` · `/resilience` · `/about` · `/docket` | 200 | v5 자산 보존 |
| `/audit?…` (예시 1·2·3) · `/passport/YS-…` | 200 | 검증서·패스포트 |
| `/b/services-home-electrical/hanra-electric` · `/c/…` · `/q/…` | 200 | 200 SSR |
| `/api/map/services-home-electrical.json` · `/api/insights/…json` · `/api/health` | 200 | JSON |
| `/api/calendar/2026-53.ics` · `/api/passport/…json` · `/api/export/rfp…` | 200 | 다운로드 |
| `/robots.txt` · `/sitemap.xml` · `/og.png` · `/static/*` | 200 | 검색·정적 |

- 확인된 라우트 26개 전부 200, 4xx/5xx 0건.

## 3. Playwright 인터랙션 검수 (자동)

| 점검 | 결과 |
|---|---|
| 지도 지역 클릭 → 즉시 패널 교체 | 제주(55.6) → 서울(44.4), URL `?category=…&region=seoul#blind-spot-map`, `#action-board data-region=seoul`, 배틀 카드 6개 재생성 ✅ |
| 블라인드 배틀 카드 탭 | `#battle-result` 표시: "내 직관과 가장 닮은 AI: Gemini 3.5 Flash-Lite · 33.3점 · 상위 6곳 중 2곳" ✅ |
| 주간 스트릭 | `이번 주 챌린지 완료 ✓ · 연속 1주`, `localStorage blindspot.battle.v1` 저장 ✅ |
| 관심 지역 저장 | `blindspot.region.v1 = {"slug":"seoul","name":"서울특별시"}` · `#saved-region` 표시 ✅ |
| 문의 문구 복사 | `복사했습니다.` 상태 표시 ✅ |
| JS 비활성(no-JS) | 지도 17개 지역 링크·배틀 카드 6개·지역 패널 SSR 표시, 포항 클릭 → `/?category=…&region=pohang#blind-spot-map` 이동 후 "포항시 · AI 만장일치 · 사각지대 0.0" ✅ |
| 콘솔 오류 | 0건 (전 화면) ✅ |

## 4. 시각 검수 (자동 측정 · 1280×800 · 768×1024 · 375×812)

- 가로 넘침(`scrollWidth > innerWidth`): `/`·`/compare`·`/board`·`/audit`·`/resilience`·`/?region=pohang` 전부 **0건**
- 모바일 375px 터치 대상 44px 미만: **0건** (button·chip·select·input·nav·map-link·battle-card)
- 인라인 SVG(지도·차트)에 `<script>`·이벤트 핸들러 0건
- 스크린샷 28장 (`docs/screenshots/`):

| 파일 | 내용 |
|---|---|
| `home_1280x800_desktop.png` / `home_375x812_mobile.png` | 첫 화면(히어로 + 시·도 히트맵 + 지역 사이드) |
| `home_1280x800_desktop_full.png` / `home_375x812_mobile_full.png` | 전체 페이지 |
| `home_768x1024_tablet.png` | 태블릿 폭 |
| `map_1280x900_desktop.png` / `region_panel_1280x900_desktop.png` 외 | 지도·지역 패널 섹션 |
| `battle_1280x800_desktop.png` / `battle_375x812_mobile.png` | 30초 블라인드 AI 배틀 |
| `actions_1280x800_desktop.png` / `actions_375x812_mobile.png` | 결과→즉시 실행 4버튼 |
| `weekly_1280x900_desktop.png` / `verify_1280x900_desktop.png` | 주간 챌린지 · 접수 폼 |
| `region_pohang_1280x800_desktop.png` | 포항시(AI 만장일치) |
| `compare_1280x800_desktop.png` / `compare_375x812_mobile.png` | 2업체 1초 비교 |
| `audit_1280x800_desktop.png` / `audit_375x812_mobile.png` / `audit_ex3_empty_1280x800_desktop.png` | 검증서 |
| `board_1280x800_desktop.png` / `board_375x812_mobile.png` | 비교 보드 |
| `resilience_1280x800_desktop.png` | 폴백 데모 |

## 5. 패키징

- zip: `work/contest/share_packs/Batch26_01_GenRank_BlindSpotMap_v6.zip` (15MB 이하)
- 클린 압축 해제본에서 `pytest -q` 재실행·`compileall` 통과 (`*.validation.json`의 `extract_check`)
- `.env`·`__pycache__`·`.pytest_cache` 미포함 · API 키 리터럴 0건 · `docs/screenshots/` 포함
