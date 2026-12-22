# AI 블라인드 스팟 맵 (AI Blind-Spot Map) · v6

> **"AI가 당신 동네에서 빼먹은 숨은 강자를 지도에서 1초 만에 찾아라"** — GenRank.com 한국어 지수(**참가번호 0248** · 측정 주 **2026-52** · 방법론 **v7.2**)로 대한민국 17개 시·도 **인라인 SVG 사각지대 히트맵** · **30초 블라인드 AI 배틀** · **네이버/카카오 지도 직링크** · **1초 비교** · **2026-53 리셋 `.ics`**를 첫 화면에 바로 그리는 웹 앱입니다. 로그인·쿠키·분석 도구 없음.

## 호출하는 GenRank.com API v2 경로 (전체)

| 용도 | 호출 경로 (BASE `https://www.genrank.com/api/v2`, `language=ko`) |
|---|---|
| 지도·지역 질문 | `GET /api/v2/regions` · `GET /api/v2/categories/{key}/questions?region_id=…` · `GET /api/v2/questions/{slug}/results?region_id=…&week=…` |
| 전국 순위·교차 통계 | `GET /api/v2/categories/{key}/rankings` · `GET /api/v2/categories/{key}/matrix` · `GET /api/v2/categories/{key}/history` |
| 업체·질문·출처 | `GET /api/v2/entities/search` · `GET /api/v2/entities/{entity_id}/overview?region_id=…` · `GET /api/v2/categories/{key}/citations` |
| 업종·기준 정보 | `GET /api/v2/categories` · `GET /api/v2/categories/{key}` · `GET /api/v2/models` · `GET /api/v2/methodology` · `GET /api/v2/runs` |

## 첫 화면(첫 GET HTML, JS 없이 SSR) 시각 설계 요약 — 모바일 375px · 데스크톱 1280px 반응형

- **① 지도 히트맵(최상단, 설명 0줄)**: 행정안전부 공개 시·도 좌표 + 통계청 경계로 만든 17개 시·도 **인라인 SVG**(`charts.korea_map_svg`)를 첫 GET HTML에 그대로 렌더. 5단계 색(민트→빨강, 사각지대 지수 0~40+)과 포항시 등 시·군·구 마커, 지역마다 `<a href="/?category=…&region=…">` 링크. 클릭 한 번에 JS가 지역 패널·실행 버튼·배틀을 즉시 교체하고, JS가 없으면 SSR 페이지로 이동합니다.
- **② 지역 패널**: 4타일(사각지대 지수 · AI 추천 집중도 · 1순위 합의 · 숨은 강자) → 6표면별 1순위/누락 표 → 최다 추천 업체 4곳 + 숨은 강자 카드(네이버 지도 · 카카오맵 · GenRank.com · 1초 비교 · 문의 문구 복사).
- **③ 30초 블라인드 AI 배틀**: AI 이름을 가린 6개 추천 카드(AI 1~6, 실제 추천 1~3순위). 하나를 탭하면 **"내 직관과 가장 닮은 AI · 내가 놓친 사각지대 점수 · 그 AI가 빼먹은 숨은 강자"**가 바로 열리고 공유 문구 복사 + localStorage 주간 스트릭이 기록됩니다. JS 없이도 각 카드의 `<details>정체 보기`로 확인.
- **④ 결과→즉시 실행 4버튼**: `네이버 지도`(`map.naver.com/p/search/…`) · `카카오맵`(`map.kakao.com/?q=…`) · `1초 비교`(`/compare?a=…&b=…`) · `AI 누락 문의 문구 복사` · `내 편향 점수 카드 공유 복사`.
- **⑤ 주간 재방문 루프**: `/api/calendar/2026-53.ics`(2026-12-27 00:30 KST) + localStorage 스트릭/관심 지역. 매주 새 에디션 리셋(일요일 00:00 KST 전환 · 월요일 아침 확인)마다 지도·배틀이 리셋됩니다.
- **반응형**: 데스크톱 1280px는 지도 2단(지도 `1fr` + 지역 사이드 `300px`)·배틀 3열·액션 2열·타일 4열, ≤900px는 1단, 모바일 375~768px(`@media (min-width: 375px) and (max-width: 768px)`)는 지도·배틀·액션 1열과 44px 터치 영역. 3개 뷰포트 가로 넘침 0·콘솔 오류 0.

> **수치 정합성(하드코딩 0건)**: 화면·차트·문장의 모든 수치와 6표면명(`GPT-6 Luna` · `Naver AI Briefing` · `Claude Haiku 5.5` · `Gemini 3.5 Flash-Lite` · `Google AI Overviews` · `Naver AI Tab`)은 첫 GET HTML을 그리는 시점에 **live API 응답 또는 정합성 맞춘 2026-52 fixture에서 계산**합니다. 렌더러·산문·각주에 박아 둔 실적 수치는 0건이며, fixture 표면명도 2026-52 live 표면명 6종으로 통일했습니다. 출처: GenRank.com.

---

## 무엇을 해결하나

누군가 "우리 동네에서 전기 공사 잘하는 곳"을 AI에게 물으면, AI 6곳(GPT-6 Luna · Naver AI Briefing · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Tab)은 **당연하다는 듯 상위 몇 곳만** 추천합니다. 그런데 지역마다 어떤 AI는 상위 업체를 통째로 빼먹습니다. **AI 블라인드 스팟 맵**은 이 "AI가 빼먹은 사각지대"를 GenRank.com 한국어 지수의 실제 응답에서 계산해 **대한민국 지도 위에 먼저** 보여 주고, 지도를 누르면 그 동네의 **숨은 강자**·**AI별 1순위**·**바로 할 일(지도 열기 · 1초 비교 · 문의 · 공유)**까지 한 화면에 붙입니다.

- 기준 에디션: **2026-52** (2026-12-20 에디션, 방법론 v7.2) · 다음 방법론 **v7.3**(2026-12-27 적용 예고) · 다음 에디션 **2026-53**
- 데이터 출처: **출처: GenRank.com** — GenRank.com API v2 (`/api/v2/`, 한국어 `language=ko`)
- 공모전 제출 마감: **2027-01-11 23:59 KST** · 개발 트랙 API 한도 상향 기한: **2027-01-19 KST**
- 로그인·회원가입·쿠키·분석 도구 없음. 블라인드 배틀 스트릭·관심 지역은 이 기기 브라우저(localStorage)에만 저장됩니다.
- API 키는 코드·저장소·문서·fixture 어디에도 없고 **서버 환경변수 `GENRANK_API_KEY`로만** 주입합니다. 키가 없거나 `GENRANK_MODE=fixture`이면 화면에 **예시 데이터 모드** 배지와 함께 2026-52 fixture로 전 흐름이 동작합니다.

---

## v6에서 완전히 바꾼 것 (v5 "검증 리포트" → "지도 + 게임 + 액션 앱")

| 축 | v5 (검증 리포트) | v6 (AI 블라인드 스팟 맵) |
|---|---|---|
| 첫 화면 | 입력 폼 + 샘플 검증서 카드 | **시·도 인라인 SVG 히트맵** + 지역 패널 + **30초 블라인드 AI 배틀** + 실행 4버튼 + 주간 챌린지 (입력 폼·검증서는 아래 접수 섹션으로 이동) |
| 독창성 | AI 추천을 대조해 "확인됨/조건부" 판정서 | **AI가 놓친 숨은 강자를 지도에서 찾는 사각지대 지도** + AI 이름을 가린 6카드 배틀 게임 |
| 외부 자료 결합 | 없음 | **행정안전부 공개 시·도 좌표 · 통계청 경계 SVG 지도** + **네이버 지도/카카오맵 직링크** + **2026-53 `.ics` 캘린더** + 주간 스트릭(localStorage) |
| 결과 → 1클릭 실행 | 문서 저장·RFP Export | **① 지도·길찾기 ② 두 업체 1초 비교 ③ AI 누락 확인 문의 문구 복사 ④ 내 편향 점수 카드 공유** |
| 표면명·수치 | 구 fixture 표면명(이전 버전 이름) 혼재 | **2026-52 live 표면명 6종 통일** + 렌더러·문서 하드코딩 수치 0건(전부 런타임 계산) |
| README | API 경로가 본문 아래 | **1~25줄에 호출 API 경로 표 + 모바일/시각 설계 요약** |

기존 인프라(한글 slug 핫픽스 4건 · `.env` 분리 · `entity=None` 실패 번들 캐시 3중 가드 · `genrank.com` 직링크 · `robots.txt`/`sitemap.xml`/`og.png` · 429 분당/일일 분리 · `/api/calendar/2026-53.ics` · 검증서 `/audit`·패스포트 `/passport/{doc_id}`·비교 보드 `/board`)는 그대로 보존했습니다.

---

## 지표 정의 (블라인드 스팟 맵 자체 계산 — GenRank.com 공식 지표 아님)

| 지표 | 정의 | 입력 |
|---|---|---|
| **사각지대 지수** (Blind-Spot Index) | 지역 질문 결과 `cells_4w`에 등장한 상위 후보 중, 각 AI 표면(6곳)에서 `mentions = 0`인 업체 비율의 **6표면 평균 × 100**. 0 = AI 6곳이 모두 기억하는 지역, 100 = AI들이 거의 비워 둔 지역 | `questions/{slug}/results?region_id=…` 의 `cells_4w.cells` |
| **AI 추천 집중도** (Concentration) | 전체 언급 수 중 상위 3개 업체의 몫 × 100. 높을수록 소수 업체에 몰아줌 | 같은 `cells_4w` |
| **표면 합의** (Top-1 agreement) | 6개 표면 중 같은 업체를 1순위로 꼽은 표면 수 | `responses[].entities` + `cells_4w` |
| **숨은 강자** (Hidden gem) | 전체 언급 순위가 높은데 특정 표면에서 `mentions = 0`인 업체 | `cells_4w` (표면별 `mentions`) |
| **사각지대 점수** (블라인드 배틀) | 탭한 카드의 AI 표면이 상위 후보 중 0회 언급한 비율(%) — "내가 놓친 사각지대 점수" | 해당 표면 `zero_count / sample × 100` |
| **합의 괴리 지수 D** (교차 통계) | `D = 100 × (1 − H / ln 6)`, H는 6표면 언급 비중의 정규화 엔트로피 | `matrix` 4주 창 |
| **표면 누락 편향** | 전국 상위 10곳 중 각 표면에서 `mentions = 0`인 업체 수 | `matrix` |
| **주간 합의 균열 신호 · 주간 AI 합의 붕괴 경보** | 직전 주 대비 Δscore ≤ −10% 또는 순위 2계단 하락 = 합의 균열 경보 등 ("주간 AI 합의 붕괴 경보" 섹션) | `history` |
| **경쟁사 주장 맞대결 Diff 보드** · **카테고리 분위수** | 같은 업종 "1위" 주장 업체를 6표면 레이더로 맞대결("경쟁사 주장 맞대결 Diff 보드") · 분위수 = `100 × rank / total` | `matrix` · `rankings` |

- 지도 색 단계: **0~10 AI 만장일치** → **10~20 옅은 사각지대** → **20~30 주의** → **30~40 사각지대** → **40+ 깊은 사각지대** (측정 전 시·도는 회색).
- 주별 **표면별** 언급 수치는 API v2에 없으므로, 표면 쏠림(괴리 지수·누락 표면·사각지대 지수)은 4주 창 `matrix`/지역 `cells_4w`로 계산하고 주간 신호는 점수·순위 드리프트로 판정합니다. 값이 없는 칸은 숨기지 않고 `N/A`로 둡니다.
- 지도 좌표는 **행정안전부 공개 행정구역 중심좌표** 기반(등장방형 투영), 시·도 경계는 **통계청(KOSTAT) 2013 센서스 행정구역 경계**(공개 데이터, `southkorea/southkorea-maps`)를 단순화해 `sixeyes/web/korea_map.py`에 내장했습니다. 지도 타일·외부 스크립트 없이 인라인 SVG(`charts.korea_map_svg`)로만 그립니다.
- 계산·렌더 함수: `sixeyes/insight/blindspot.py`(`load_region_spots` · `build_region_spot` · `build_national_spot` · `blind_battle_order` · `spots_payload`) → `sixeyes/web/render_v6.py`(`render_home_v6` · `render_region_panel` · `render_battle_section` · `render_action_board` · `render_weekly_section` · `render_compare_page`).

---

## 화면·경로 (v6)

| 경로 | 역할 |
|---|---|
| `/` | **AI 블라인드 스팟 맵 첫 화면**(SSR) — 히어로(1줄) → **① 시·도 사각지대 히트맵**(인라인 SVG + 지역 사이드 + `#region-panel`) → **② 30초 블라인드 AI 배틀**(`#blind-battle`) → **③ 결과→즉시 실행 4버튼**(`#action-board`) → **④ 주간 리셋 챌린지**(`#weekly-challenge`, `.ics`) → 업체 검증 리포트 접수 폼(`#verify`) → 차별점 `<details>`. `?category=…&region=…`로 업종·지역을 바꿉니다(기본 지역은 이번 주 가장 깊은 사각지대). |
| `/compare?category=…&a=…&b=…&region=…` | **두 업체 1초 나란히 비교** — 6표면 언급 수·합의·괴리·누락 표면을 나란히, A↔B 바꾸기, 네이버/카카오 지도·GenRank.com 직링크 |
| `/api/map/{category}.json` | 지도·지역 패널·블라인드 배틀 원자료 JSON — 지역별 `blindSpotIndex`·`heat`·`concentration`·`top1Agreement`·`brands`·`surfaces`·`battleOrder` |
| `/audit?entity=…&category=…&region=…&claim=…` | 업체 검증 리포트(서버 렌더링) — 주장 vs 실측 근거 5칸 · AI 6표면 합의 · 패스포트 봉인 · RFP Export · `.ics` · 후속 조치(인쇄 `window.print()`, 주장 수정 문구 복사, 2026-53 재확인 체크리스트). 협력업체 제안서를 받은 설비·총무 담당자의 계약 품의 전 검증 흐름입니다. |
| `/board` | 비교 리포트 보드 — 맞대결 Diff · 합의 균열 레이더 · 교차 통계 · 레이더/스택바/스파크라인 SVG |
| `/passport/{doc_id}` · `/api/passport/{doc_id}.json` | 위변조 탐지 공개 검증 패스포트(브라우저 SHA-256 재계산) |
| `/resilience` | 상태별 폴백 UI 데모(빈 결과 · 콜드 스타트 · 429 분/일 · 5xx 재시도) |
| `/c/{category}` · `/q/{slug}` · `/b/{category}/{entity}` | 업종·질문·업체 200 SSR 페이지(CollectionPage/QAPage/Article JSON-LD, GenRank.com 직링크) |
| `/docket` · `/about` | 이 기기의 검증 대장(localStorage) · 원칙·용어 |
| `/api/insights/{category}.json` | 교차 통계 JSON(`indices`·`omissionBias`·`brands`·`definitions`) |
| `/api/export/rfp?…&format=md|json` | RFP 제출용 검증 첨부 Export |
| `/api/calendar/2026-53.ics` | **2026-53 리셋 캘린더** — 2026-12-27 00:30 KST 일정 + 15분 전 알림 |
| `/api/health` | 운영 상태 JSON(주·방법론·남은 한도·프리워밍 예시 수·`insightsCache`·`mapCache`·`appVersion`·`passport`·`calendar`, 키 없음) |
| `/robots.txt` · `/sitemap.xml` · `/og.png` | 검색 노출 — `Allow: /`+Sitemap, `<lastmod>` 사이트맵(`/`, `/compare`, `/board`, `/resilience`, `/passport/…`, `/?category=…&region=…`, `/c/…`, `/q/…`, `/b/…`), 1200×630 공유 그림 |

- 오류 페이지(400/404/429/502/503)는 `<meta name="robots" content="noindex">`를 붙이고 canonical을 생략합니다. 429·5xx는 상태별 폴백 카드(`data-state`)와 **마지막 정상 스냅샷**을 함께 보여 줍니다.
- 모든 정상 페이지는 SSR 본문·페이지별 `<title>`·`meta description`·`canonical`·OG 태그·JSON-LD(`WebApplication`, `Article`)를 갖습니다.
- 모든 GenRank.com 직링크는 `target="_blank" rel="noopener"`로 새 탭에서 열립니다.

---

## 안정성 — 상태별 폴백 UI(첫 HTML·`/resilience`에 실제 컴포넌트)

| 상태 | 실제 동작 | 증빙 |
|---|---|---|
| ① 검색 결과 없음 | `data-state="empty"` 빈 상태 카드 + **예시 1·2·3 바로가기** + `확인 불가` 판정 유지 | `render_report()` · `/resilience` |
| ② 콜드 스타트 지연 | 제출 시 버튼 `조회 중… 잠시만 기다려 주세요` + `aria-busy="true"` + `#coldstart-status`, 대표 예시는 저장본으로 즉시 | `app.js` · `render_intake_form()` |
| ③ API `429` 분리 | **분당**: `잠시 요청이 몰렸습니다` + `Retry-After: 60` + `data-state="rate-limit-minute"` / **일일·월**: `오늘 API 한도를 다 썼습니다` + `내일 00:00(KST)` + `data-state="rate-limit-day"` | `_handled_error_response()` · `tests/test_v3_patch.py` |
| ④ API `5xx` | 재시도 카드(`data-state="server-error"`) + **마지막 정상 스냅샷** + 예시 바로가기 + `/api/health` | `render_error()` · `_error_snapshot()` |
| ⑤ 실패 번들 캐시 방지 | `entity=None` 일시 실패(`SEARCH_FAILED`) 번들은 예시·인사이트 캐시에 **저장하지 않음**. 진짜 `ENTITY_NOT_FOUND`만 캐시 | `is_failure_bundle()` · 캐시 3중 가드 · 회귀 테스트 |
| ⑥ 지도 데이터 실패 | `/regions`·지역 질문 조회 실패 지역은 조용히 건너뛰고 **회색('측정 전')**으로 지도 유지(첫 화면 500 없음) | `load_region_spots()` · `_home_spots()` · `test_live_호출이_실패해도_첫_화면은_500을_내지_않는다` |

---

## 스크린샷 (Playwright 1.66.0 · Chromium headless, 픽스처 모드 2026-52)

| 화면 | 데스크톱 1280×800 | 모바일 375×812 |
|---|---|---|
| `/` 첫 화면(히어로 + 시·도 사각지대 히트맵 + 지역 패널) | [`docs/screenshots/home_1280x800_desktop.png`](docs/screenshots/home_1280x800_desktop.png) | [`docs/screenshots/home_375x812_mobile.png`](docs/screenshots/home_375x812_mobile.png) |
| `/` 전체 페이지 | [`docs/screenshots/home_1280x800_desktop_full.png`](docs/screenshots/home_1280x800_desktop_full.png) | [`docs/screenshots/home_375x812_mobile_full.png`](docs/screenshots/home_375x812_mobile_full.png) |
| ② 30초 블라인드 AI 배틀 | [`docs/screenshots/battle_1280x800_desktop.png`](docs/screenshots/battle_1280x800_desktop.png) | [`docs/screenshots/battle_375x812_mobile.png`](docs/screenshots/battle_375x812_mobile.png) |
| ③ 결과→즉시 실행 4버튼 · ④ 주간 챌린지 | [`docs/screenshots/actions_1280x800_desktop.png`](docs/screenshots/actions_1280x800_desktop.png) | [`docs/screenshots/actions_375x812_mobile.png`](docs/screenshots/actions_375x812_mobile.png) |
| 다른 지역(포항시 · AI 만장일치) | [`docs/screenshots/region_pohang_1280x800_desktop.png`](docs/screenshots/region_pohang_1280x800_desktop.png) | — |
| 두 업체 1초 비교 `/compare` | [`docs/screenshots/compare_1280x800_desktop.png`](docs/screenshots/compare_1280x800_desktop.png) | [`docs/screenshots/compare_375x812_mobile.png`](docs/screenshots/compare_375x812_mobile.png) |
| 검증 리포트 `/audit`(한라전기·포항·지역 1위) | [`docs/screenshots/audit_1280x800_desktop.png`](docs/screenshots/audit_1280x800_desktop.png) | [`docs/screenshots/audit_375x812_mobile.png`](docs/screenshots/audit_375x812_mobile.png) |
| 비교 보드 `/board` | [`docs/screenshots/board_1280x800_desktop.png`](docs/screenshots/board_1280x800_desktop.png) | [`docs/screenshots/board_375x812_mobile.png`](docs/screenshots/board_375x812_mobile.png) |

시각 검수 결과(자동 측정): `/`·`/compare`·`/board`·`/audit`·`/resilience` 모두 `scrollWidth == innerWidth`(1280·375), 375px에서 44px 미만 터치 대상 0건, 콘솔 오류 0건. 상세는 [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

---

## 빠른 시작 (fixture 모드 — 키 없이 1분)

Python 3.11+ 기준입니다.

```bash
cd Batch26_01_GenRank_BlindSpotMap_v6
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python run.py
# 브라우저: http://127.0.0.1:8000 — 배포판: https://genrank-sixtyes.onrender.com
```

- `GENRANK_API_KEY`가 없으면 자동으로 fixture(예시 데이터) 모드로 동작합니다. 첫 화면과 지역 패널에 **예시 데이터 모드** 배지가 붙습니다.
- 기동 시 ① 대표 예시 3건(검증서) ② 전국 교차 통계 ③ **지역 스팟(지도·배틀)**을 한 번 미리 계산해 두므로, 첫 요청에서 추가 API 호출이 늘지 않습니다(한도와 무관하게 저장본으로 열림).
- fixture의 지역 데이터는 **2026-52 표면명 6종**으로 만든 17개 시·도 + 포항시 예시입니다(`fixtures/question_results_services-home-electrical--{slug}.json`, `fixtures/regions.json`). 실제 서버(live)는 `/regions`의 `leaves`에 해당 업종이 published된 지역만 지역 질문을 조회해 같은 지표를 계산합니다.

### 대표 예시 3건 (접수 폼 → `/audit`)

1. **포항시 한라전기 · 전기 공사업체 · 지역 1위** → `조건부` (포항 지역 1위는 사실, 전국 순위에는 없어 전국 1위는 아님)
2. **우일이엔씨 · 전기 공사업체 · 전국 1위** → `뒷받침되지 않음` (전국 3위/188곳, 1위가 아님)
3. **없는 업체 이름** → `확인 불가` + 빈 상태 카드 + 예시 바로가기

---

## 실서버 연결 (환경변수)

`.env.example`을 `.env`로 복사하고 키를 채웁니다. **키는 `.env`나 호스팅 환경변수에만 두고 커밋·공유하지 않습니다.**

```bash
cp .env.example .env
# .env 편집:
#   GENRANK_API_KEY=grk_...     (서버 환경변수로만 주입)
#   GENRANK_MODE=auto           (키가 있으면 live, 없으면 fixture)
GENRANK_API_KEY="$(cat ~/.secrets/genrank_key)" python run.py
# 배포 기동: uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT
```

- `sixeyes/genrank/client.py`가 유일한 HTTP 호출 지점이며 `Authorization: Bearer $GENRANK_API_KEY` 헤더를 서버에서만 붙입니다. 브라우저·정적 파일·HTML·`/api/health`·`/api/map/*.json`·패스포트 JSON에는 키가 나가지 않습니다.
- 자세한 절차는 [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md)를 따릅니다.
- `GENRANK_PUBLIC_URL`로 canonical·sitemap·og:image·`.ics` 링크에 쓰는 공개 주소를 덮어쓸 수 있습니다(기본 `https://genrank-sixtyes.onrender.com`).
- `SIXEYES_PREWARM=0`으로 기동 시 프리워밍을 끌 수 있습니다(기본 켜짐).

### 한도 상수 (API v2.11.2 · v2.12.0, 2026-12-21 기준)

| 구분 | 분당 | 하루(KST) | 한 달(KST) |
|---|---|---|---|
| 개발 트랙 평일 | **30** | **1,000** | **10,000** |
| 개발 트랙 일요일(KST) | 10 | 100 | **10,000 유지** |
| 상향 기한(2027-01-19 KST) 이후 기본 키 | 10 | 100 | 1,000 |

- 개발 트랙 기한: **2027-01-19 KST** — 코드 상수(`sixeyes/config.py: DEV_TRACK_UNTIL`)와 화면·`/api/health`에 표시
- 내부 안전 상한: **평일 분당 28회**, 일요일 8회 / 일요일 새 호출 30회 / 일요일 `/runs` 확인 5분에 1회 / 일·월 한도 잔여 바닥 보호(평일 20, 일요일 25, 월 300)
- 지도 프리워밍: fixture는 18개 지역 전체, live는 최대 10개 지역(지역당 질문 목록+결과 2회, 최대 20회)만 조회해 분당 한도 안에서 동작합니다. 지역 스팟은 (업종, 주) 단위로 캐시하고 partial 실패는 회색으로 둡니다.
- 내부 분당 상한에 걸리면 429 + `Retry-After: 60` + **"잠시 요청이 몰렸습니다 · 잠시 후 1분 뒤 다시 시도해 주세요"**와 `data-state="rate-limit-minute"` 폴백 카드. 오늘·이번 달 한도 소진("오늘 API 한도를 다 썼습니다 · 내일 00:00(KST)")과 문구·헤더·상태가 분리되어 있습니다.

---

## 보안·개인정보

- API 키 리터럴 **0건** — `GENRANK_API_KEY` 환경변수만 읽고 화면·JSON·로그에 넣지 않습니다(회귀 테스트 포함).
- 로그인·회원가입·쿠키·분석 도구 없음. 스트릭·관심 지역(`blindspot.battle.v1`·`blindspot.region.v1`)과 검증 대장·워치리스트는 이 기기 `localStorage`에만 저장합니다.
- 렌더러는 `html.escape`만 사용하고 원시 HTML 주입 경로가 없습니다.
- 외부 지도 직링크(네이버 지도·카카오맵)와 GenRank.com 직링크는 모두 `target="_blank" rel="noopener"`입니다.
- 응답의 원문 필드(`entity.site` 포함)는 가공하지 않고 그대로 보존하며, AI 도구·분석 도구 없이 숫자와 원문만으로 계산합니다.

---

## 문서

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — 구조·데이터 흐름·모듈
- [`docs/VERIFICATION.md`](docs/VERIFICATION.md) — pytest·Playwright·시각 검수 결과
- [`docs/API_QUIRKS.md`](docs/API_QUIRKS.md) — GenRank API v2 응답 구조 주의점 8가지
- [`docs/FIXTURE_NOTES.md`](docs/FIXTURE_NOTES.md) — 2026-52 fixture(지역 포함) 구성
- [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md) — 실서버 연결 절차
- [`FINAL_QA_AUDIT.md`](FINAL_QA_AUDIT.md) — 4대 감사 체크리스트
- [`SUBMISSION_DESCRIPTION_2000.md`](SUBMISSION_DESCRIPTION_2000.md) — 2,000자 이내 제출 설명
- 배포: https://genrank-sixtyes.onrender.com · 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes · 참가번호 0248
