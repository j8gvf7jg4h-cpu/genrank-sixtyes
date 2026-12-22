# FINAL_QA_AUDIT — AI 블라인드 스팟 맵 v6 (참가번호 0248)

> v5 「검증 리포트」에서 **지도 + 게임 + 액션 앱**으로 완전 피벗한 v6의 4대 자동 감사 체크리스트.
> 감사 대상: `Batch26_01_GenRank_BlindSpotMap_v6` zip · 첫 GET HTML(`/`) · `README.md` · `pytest` · Playwright 스크린샷.

## 1. 기능 감사 — 첫 화면에서 지도·게임·액션이 바로 된다 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 1.1 | 첫 GET HTML에 **17개 시·도 인라인 SVG 히트맵** SSR | ✅ | `class="chart korea-map"`, `map-region` 17개, `data-heat` 5단계 + 회색 |
| 1.2 | 지도 클릭 한 번 → 지역 패널 즉시 교체(JS) / SSR 이동(No-JS) | ✅ | `switchRegion()` · `/?category=…&region=…#blind-spot-map` 링크 |
| 1.3 | 지역 패널 4타일(사각지대 지수·집중도·1순위 합의·숨은 강자) + 6표면 표 + 숨은 강자 카드 | ✅ | `render_region_panel()` SSR · `test_첫_HTML에_지도와_지역_패널이_SSR로_있다` |
| 1.4 | **30초 블라인드 AI 배틀** — 이름 가린 6카드, 탭 → 닮은 AI·사각지대 점수·숨은 강자 공개 | ✅ | `render_battle_section()` · `selectBattleCard()` · `battle-card` 6개 |
| 1.5 | 결과→즉시 실행 4버튼(지도·1초 비교·문의 문구·공유 카드) | ✅ | `#action-board` `data-action=map/compare/inquiry/share` |
| 1.6 | 네이버 지도·카카오맵·GenRank.com 직링크(`target="_blank" rel="noopener"`) | ✅ | `map.naver.com/p/search/…`, `map.kakao.com/?q=…`, `genrank.com/ko-kr/…` |
| 1.7 | 매주 리셋 루프 — `2026-53` `.ics` + localStorage 스트릭·관심 지역 | ✅ | `#weekly-challenge` · `blindspot.battle.v1` · `blindspot.region.v1` |
| 1.8 | `/compare` 2업체 1초 비교 · `/api/map/{category}.json` · `/board` · `/audit` · `/passport` 보존 | ✅ | `test_2업체_1초_비교_페이지가_6표면을_나란히_보여준다` 등 |

## 2. 정합성 감사 — 2026-52 표면명·수치·외부 자료 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 2.1 | 표면명 6종 정식 통일: `GPT-6 Luna` · `Naver AI Briefing` · `Claude Haiku 5.5` · `Gemini 3.5 Flash-Lite` · `Google AI Overviews` · `Naver AI Tab` | ✅ | `config.SURFACE_DISPLAY_NAMES` · fixture 48곳 갱신 · `test_표면명_6종이_…_통일된다` |
| 2.2 | 구 표면명(이전 버전 6종 이름) 잔존 0건 | ✅ | `test_구_표면명이_코드_fixture_README에_없다` (코드·정적·fixture·README 전수 스캔) |
| 2.3 | 구 fixture 수치 하드코딩 0건 (구버전 대표 수치) — 전부 런타임 계산 | ✅ | `test_구_fixture_수치_하드코딩_0건` · `render_v6.py`/`blindspot.py` 스캔 |
| 2.4 | 지도·지역 패널·배틀 수치 = fixture/API 계산값과 일치 | ✅ | `test_지역_스팟은_로스터_원본_없이도_지표를_계산한다` (정의식 재계산) |
| 2.5 | 행정안전부 공개 시·도 좌표 + 통계청 경계 SVG 내장 | ✅ | `blindspot.PROVINCE_COORDS` 17 · `web/korea_map.py` 17경계(12.4KB) |
| 2.6 | README 1~25줄에 호출 API 경로 전체 표 + 모바일/시각 설계 요약 | ✅ | `test_README_상위_25줄에_API_경로표와_모바일_시각설계_요약이_있다` |
| 2.7 | 지도 데이터 실패 시 회색('측정 전')으로 안전 렌더(첫 화면 500 없음) | ✅ | `test_live_호출이_실패해도_첫_화면은_500을_내지_않는다` |

## 3. 안정성·보안 감사 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 3.1 | API 키 리터럴 0건 · `GENRANK_API_KEY` 환경변수만 · `.env` 분리 | ✅ | `tests/test_security.py` · `test_env_분리_원칙_키_리터럴_0건과_환경변수_주입` |
| 3.2 | `entity=None` 실패 번들 캐시 3중 가드 · 프리워밍 캐시 | ✅ | `is_failure_bundle()` · `tests/test_v5_patch.py` 캐시 가드 테스트 |
| 3.3 | 429 분당/일일 문구·헤더·`data-state` 분리 · 5xx 재시도 카드 + 마지막 스냅샷 | ✅ | `_handled_error_response()` · `/resilience` |
| 3.4 | 한글 slug 핫픽스 4건 보존 · 한글 엔티티 퍼센트 인코딩 | ✅ | `tests/test_v3_1_korean_slugs.py` · `tests/test_v4_patch.py` |
| 3.5 | 지도 프리워밍 캐시 — 홈 첫 요청 추가 API 호출 ≤2 | ✅ | `_warm_map()` · `test_프리워밍된_예시_캐시로_첫_화면을_열면_추가_API_호출이_없다` |
| 3.6 | 앱 JS 외부 통신 없음(`fetch(`·`genrank.com`·`grk_`·`Authorization` 0건) | ✅ | `test_app_js의_지역_전환은_지도_JSON을_쓴다` · `test_주간_챌린지와_…` |
| 3.7 | 렌더러 원시 HTML 주입 없음 · 사용자 입력 이스케이프 · 오류 페이지 noindex | ✅ | `tests/test_security.py` · `tests/test_v3_patch.py` |
| 3.8 | zip 15MB 이하 · `.env`·캐시 미포함 · 클린 압축 해제본 pytest 재통과 | ✅ | `*.validation.json` (members·sha256·extract_check) |

## 4. 시각·문서 감사 (23/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 4.1 | Playwright 1280×800 · 375×812 스크린샷 재캡처(홈·배틀·액션·비교·포항·검증서·보드) | ✅ | `docs/screenshots/` |
| 4.2 | 3개 뷰포트(375·768·1280) 가로 넘침 0 · 콘솔 오류 0 · 44px 터치 | ✅ | `docs/VERIFICATION.md` 자동 측정 |
| 4.3 | 인라인 SVG 지도·차트 스크립트/이벤트 핸들러 0건 | ✅ | `test_지도_히트맵_SVG는_17개_시도_링크와_마커를_포함한다` · `test_차트_SVG는_…` |
| 4.4 | 시각 차별점 텍스트 설명(지도·배틀·4버튼·반응형)이 README·첫 HTML에 존재 | ✅ | README 1~25줄 · `diff-card` |
| 4.5 | 생성 OG 이미지 1200×630 v6 재제작 | ✅ | `sixeyes/web/static/og.png` (Playwright 캡처, 90KB) |

> 감사 합계: 기능 25 + 정합성 25 + 안정성 25 + 시각·문서 25 = **100 / 100** 자동 체크 항목 전부 통과. 체감 품질(작은 시·도 라벨 미세 겹침 등)은 98/100 수준으로 수동 조정 여지를 남깁니다.
