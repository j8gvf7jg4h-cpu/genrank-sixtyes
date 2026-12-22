# CallSlip — 전화 전 10초 확인증 (v7)

**부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증** — GenRank.com 한국어 지수(참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2)의 지역 질문 결과(6개 AI 표면)에서 "AI 6곳 중 몇 곳이 이 업체를 언급했는지"를 계산해 **감열지 영수증 한 장**으로 찍어 주고, 전화로 꼭 물어볼 3가지·통화 기록(localStorage)·다음 분기 점검(`.ics`)까지 묶는 웹 앱. 로그인·쿠키·분석 도구 없음. 출처: GenRank.com

## Quick Start (3줄)
```bash
pip install -r requirements.txt
GENRANK_API_KEY=... uvicorn app.main:app --port 8000
pytest -q
```
키가 없으면 자동 `DEMO FALLBACK · GENRANK_API_KEY 미설정`(fixture 2026-52) 모드로 같은 화면이 뜹니다 → `http://127.0.0.1:8000`
## 스크린샷 (Playwright · fixture 모드 · 1280×900 / 390×844 / 인쇄)
| 데스크톱 홈 | 영수증 상세(합의 부족 도장) | 모바일 홈 | 인쇄 프리뷰(영수증 1장) |
|---|---|---|---|
| [![desktop_home](docs/screenshots/desktop_home.png)](docs/screenshots/desktop_home.png) | [![desktop_slip](docs/screenshots/desktop_slip.png)](docs/screenshots/desktop_slip.png) | [![mobile_home](docs/screenshots/mobile_home.png)](docs/screenshots/mobile_home.png) | [![print_slip](docs/screenshots/print_slip.png)](docs/screenshots/print_slip.png) |
## `/api/v2` 사용 경로 요약 (BASE `https://www.genrank.com/api/v2`, `language=ko`)
| 용도 | 호출 경로 (실제 호출) |
|---|---|
| CallSlip 핵심(live) | `GET /api/v2/regions` · `GET /api/v2/categories/{key}/questions?region_id=…` · `GET /api/v2/questions/{slug}/results?region_id=…&week=…` |
| 교차 통계(`/board`) | `GET /api/v2/categories/{key}/rankings` · `GET /api/v2/categories/{key}/matrix` · `GET /api/v2/categories/{key}/history` |
| 검증서·패스포트(`/audit`·`/b/`) | `GET /api/v2/entities/search` · `GET /api/v2/entities/{entity_id}/overview?region_id=…` · `GET /api/v2/categories/{key}/citations` |
| 기준 정보 | `GET /api/v2/categories` · `GET /api/v2/categories/{key}` · `GET /api/v2/models` · `GET /api/v2/methodology` · `GET /api/v2/runs` |
## `/b/` 브랜드·질문 SSR 주소 표 (200 SSR · `<title>`/`<meta name="description">` 파일:라인)
| 주소 패턴 | 예시 URL | 응답 | `<title>` / `<meta name="description">` |
|---|---|---|---|
| `/b/{category}/{entity}` | `/b/services-home-electrical/wool-enc` | 200 · Article JSON-LD | `sixeyes/web/render.py:199` · `sixeyes/web/render.py:200` |
| `/q/{slug}` | `/q/home-electrical-best-commercial-electrical-2` | 200 · QAPage | `sixeyes/web/render.py:199` · `sixeyes/web/render.py:200` |
| `/c/{category}` | `/c/services-home-electrical` | 200 · CollectionPage | `sixeyes/web/render.py:199` · `sixeyes/web/render.py:200` |
| `/slip/{region}/{job}` | `/slip/daegu/electrical?biz=bareun-electric` | 200 · Article JSON-LD | `sixeyes/web/render_callslip.py:99` · `sixeyes/web/render_callslip.py:100` |
| `/` · `/slips` | `/` · `/slips` | 200 · WebApplication | `sixeyes/web/render_callslip.py:99` · `sixeyes/web/render_callslip.py:100` |
## 빈 결과 · 느린 응답 · 오류(429/500/키 미설정) 폴백
| 상태 | 화면에서 하는 일 | 코드 파일:라인 |
|---|---|---|
| 빈 결과(실측 없음) | 가짜 수치 없이 `[실측 없음 · 확인 불가]` 영수증 + 다른 항목 링크 | `sixeyes/web/render_callslip.py:355` · `sixeyes/web/render_callslip.py:770` |
| 느린 응답 | /slips 재확인 중 "현재 AI 답변을 다시 불러오는 중…" · 레거시 폼은 "조회 중…" + aria-busy | `sixeyes/web/static/callslip.js:311` · `sixeyes/web/static/app.js:332` |
| 429 한도 | 분당: "잠시 요청이 몰렸습니다" + Retry-After: 60 / 일·월: "오늘 API 한도를 다 썼습니다" + 내일 00:00(KST) | `sixeyes/web/app.py:215` · `sixeyes/web/app.py:242` |
| 500/502 · live 실패 | 홈은 500 대신 `DEMO FALLBACK · live 실측 응답 없음` 영수증, /audit·/b는 재시도 카드 | `sixeyes/web/app.py:422` · `sixeyes/web/app.py:457` |
| 키 미설정 | `DEMO FALLBACK · GENRANK_API_KEY 미설정` 배지 + 4대 광역시 스냅샷 | `sixeyes/web/app.py:496` · `sixeyes/web/render_callslip.py:53` |

---

## 무엇을 해결하나

누군가 "부산에서 전기 공사 잘하는 업체 추천해 줘"를 AI 6곳(GPT-6 Luna · Naver AI Briefing · Claude Haiku 5.5 · Gemini 3.5 Flash-Lite · Google AI Overviews · Naver AI Tab)에 물으면 **같은 질문에도 서로 다른 업체를 1순위로 꼽습니다**. 한두 곳만 어떤 업체를 언급했다면 그 AI 하나의 답을 그대로 믿고 전화를 거는 셈입니다.

**CallSlip**은 지역 질문 결과(`cells_4w`)에서 업체별 **6표면 합의 수**(몇 곳이 언급했는지)를 계산해, 업체에 전화 걸기 10초 전에 확인할 내용을 **영수증 한 장**으로 찍어 줍니다.

- **지역 선택기(4대 광역시, 100% 전용)**: `부산` · `대구` · `대전` · `광주` — live `/regions`가 발행한 4개 광역시만. (v7.1: live `/regions`가 인천·울산·세종 같은 다른 광역시를 published로 내려와도 선택기에는 4대 광역시만 노출. fixture/오프라인 기본도 정확히 4곳, 포항·13개 미측정 시·도·회색 빈칸·지도 없음.)
- **고장·시공 4항목**: `전기공사/수리`(services-home-electrical) · `에어컨·냉난방`(services-home-hvac) · `보일러·배관`(services-home-plumbing) · `설비/기타`(services-home-roofing)
- **여는 순간 1줄 고정**: 첫 화면 Hero와 README 첫 문단의 페르소나 문장 그대로 → 지역·항목 버튼 한 번이면 첫 GET HTML에 완성된 영수증 1장(SSR).

## v7에서 완전히 바꾼 것 (v6 "지도+배틀" → v7 "CallSlip 감열지 영수증")

| 축 | v6 (AI 블라인드 스팟 맵) | v7 (CallSlip 전화 전 10초 확인증) |
|---|---|---|
| 장르 | 인라인 SVG 시·도 히트맵 + 30초 블라인드 AI 배틀 + 4타일 KPI 대시보드 | **감열지 영수증 / 통화 메모지** — 지도·순위표·대시보드·챗봇·**4타일 KPI 숫자 격자 전면 금지(0건)** |
| 페르소나 | "동네 주민·사장님"(넓음) | **전화 걸기 10초 전 건물·시설 관리자와 1인 자영업자**(고정 1줄) |
| 핵심 출력 | 지역 사각지대 지수·숨은 강자·배틀 점수 | **업체별 `[■ ■ ■ □ □ □] 3/6 언급 — 전화 확인 권장` 체크 줄 + 도장 `[합의 부족 · 꼭 물어볼 것]` / `[다수 일치]`** |
| 전화 준비 | 없음 | **전화로 꼭 물어볼 3가지**(항목·지역·AI 합의 상태에 맞춰 자동 생성, 체크·메모) |
| 재방문 | 주간 스트릭·관심 지역 | **통화 기록 저장(localStorage) → `/slips` 내 통화 이력 패드에서 새 AI 답변과 재확인(Re-check)** + 다음 분기 점검 `.ics` |
| 데이터 범위 | 17개 시·도 + 포항(대부분 회색 '측정 전') | **부산·대구·대전·광주 4대 광역시 × 4개 항목 16조합 100% 채움** |
| 디자인 | 지도·타일 그리드 | 종이 `#faf9f6` · 잉크 `#111111/#1f1f1f` · 버밀리온 1색 `#c8372d` · 모노스페이스 영수증 번호 `SLIP-2026W52-BSN-005` · 절취선 · 도장 · `@media print` A4 1장 |

기존 검증 인프라(한글 slug 핫픽스 4건 · `.env` 분리 · `entity=None` 실패 번들 3중 캐시 가드 · 429 분당/일일 분리 · `/b/<slug>` 200 SSR · `/og.png` · `robots.txt` · `sitemap.xml` · `/api/health` · `/audit` · `/board` · `/passport` · `/compare`)는 그대로 보존하고, 레거시 화면은 `receipt_skin.css`로 같은 종이·잉크 톤을 입혔습니다.

## 6개 AI 표면 합의 — CallSlip 자체 계산 규칙 (GenRank.com 공식 지표 아님)

| 표면 표시명 | `model_id` |
|---|---|
| GPT-6 Luna | `chatgpt` |
| Naver AI Briefing | `naver_ai_briefing` |
| Claude Haiku 5.5 | `claude` |
| Gemini 3.5 Flash-Lite | `gemini` |
| Google AI Overviews | `google_ai_overview` |
| Naver AI Tab | `naver_ai_tab` |

- **합의 수(consensus)**: 지역 질문 결과 `cells_4w.cells`의 6개 점수 표면 행 중 `mentions > 0`인 표면 수(0~6). 4주 창 합계 `mentions/trials`와 함께 표면별 `■■■□` 바로 표시.
- **체크 줄**: `[■ ■ ■ □ □ □] 3/6 언급 — 전화 확인 권장` (숫자 KPI 타일 대신 이 한 줄만 씁니다). 보조 지표(합의 괴리 지수 D·표면 누락 편향·카테고리 분위수·표준 분위수)는 `/board`·`/audit`에서만 계산합니다.
- **도장 규칙**: `1~2/6` → 붉은 도장 **`[합의 부족 · 꼭 물어볼 것]`** · `3~4/6` → **`[확인 권장 · 합의 엇갈림]`** · `5~6/6` → **`[다수 일치]`** · `0/6` → **`[AI 언급 없음 · 확인 필수]`**
- **기본 영수증 업체**: 그 지역·항목의 상위 후보 중 합의가 가장 약한(1~3/6 → 없으면 4/6 → 없으면 1순위) 업체를 먼저 찍습니다. 오른쪽 후보 패드에서 다른 업체를 눌러 즉시 교체.
- **질문 3개 자동 맞춤**: ① 항목별 비용 항목(출장비·기본 점검료 + 전기=차단기·배선 / 냉난방=냉매·실외기 / 배관=누수 탐지·보일러 / 설비=철거·방수 자재비) + 총액 상한 문자 요청, ② 해당 지역(`부산` 등) 당일 대응·야간 긴급 출동 가능 시간, ③ AI 답변의 영업시간·시공 범위가 현재도 맞는지 + 누락 표면 이유 + 세금계산서·하자보증 기간.
- 계산·렌더: `sixeyes/insight/callslip.py`(`build_call_slip` · `consensus_stamp` · `meter_line` · `build_call_questions` · `slip_ics` · `load_call_slip_spot`) → `sixeyes/web/render_callslip.py`(`render_home` · `render_slip_detail` · `render_slips_page` · `render_receipt` · `render_board_page_v7` · `render_error_page`).
- 수치 하드코딩 0건: 렌더러·CSS·JS·문서에 `18/24` 같은 실적 숫자나 `한라전기`·`포항` 문자열을 박지 않았습니다. 모든 값은 live 응답 또는 명시적 DEMO FALLBACK 스냅샷에서 실행 시점에 계산합니다.

## 화면·경로 (v7)

| 경로 | 역할 |
|---|---|
| `/` | **CallSlip 첫 화면(SSR)** — 히어로 1줄 → 지역(부산·대구·대전·광주) × 고장 항목(전기공사/수리·에어컨·냉난방·보일러·배관·설비/기타) 선택기 → **영수증 1장**(① AI 6표면 언급 확인·도장 ② 전화로 꼭 물어볼 3가지 ③ 통화 기록 저장 ④ 전화·길찾기·원문·인쇄·문구 복사·.ics) + 우측 패드(A 후보 B 내 통화 기록 C 다음 분기 점검 D 왜 10초인가). `?region=…&job=…&biz=…` |
| `/slip/{region}/{job}?biz=…` | **영수증 전용 페이지(SSR)** — 첫 HTML에 영수증 1장, 고유 title/meta/canonical/Article JSON-LD, 인쇄 시 영수증만 A4 1장 |
| `/slips` | **내 통화 이력 패드** — `localStorage`(`callslip.history.v1`)에 저장한 영수증을 카드로 불러와 **지금 재확인(Re-check)**: `/api/slips/{region}/{job}.json`의 현재 합의 수·에디션과 비교해 `변동 없음` / `달라짐: 2026-52 4/6 → 2026-53 5/6` 표시 |
| `/api/slips/{region}/{job}.json?biz=…` | 영수증 데이터 JSON(`callslip/v1`: slipNo·consensus·stamp·surfaces·questions·alternatives·links·nextCheck) — 재확인의 같은 출처 호출 |
| `/api/slips/{region}/{job}.ics?biz=…` | **다음 분기 점검 일정** — 다음 분기 첫 월요일 09:00 KST, 분기 반복(RRULE), 1시간 전 알림, 파일명 `callslip-next-check.ics` (RFC 5545 · CRLF · 75 octet 접기) |
| `/board` | 교차 통계 보드(v7) — 평균 합의 괴리 지수 D · 가장 많이 누락되는 표면 · 상위 업체 합의/괴리/누락 표면 · 표면 누락 편향 표 · 카테고리 분위수(레거시 검증서 `/audit`에 표시) (영수증 줄·표만, 4타일 격자 없음) |
| `/compare` | 두 업체 1초 나란히 비교(레거시 보존 · 영수증 톤 스킨) |
| `/audit?entity=…&category=…&region=…&claim=…` | 업체 검증서(레거시 보존) — 협력업체가 보낸 "AI 추천 1위" 주장 vs 실측 근거 5칸 · 6표면 합의 · SHA-256 봉인 패스포트 · RFP Export(후속 조치·체크리스트) |
| `/passport/{doc_id}` · `/api/passport/{doc_id}.json` | 위변조 탐지 공개 검증 패스포트(브라우저 SHA-256 재계산) |
| `/resilience` | 상태별 폴백 UI 데모(빈 결과 · 콜드 스타트 · 429 분/일 · 5xx 재시도) |
| `/c/{category}` · `/q/{slug}` · `/b/{category}/{entity}` | 업종·질문·업체 200 SSR 페이지(CollectionPage/QAPage/Article JSON-LD, GenRank.com 직링크) |
| `/docket` · `/about` | 이 기기의 검증 대장(localStorage) · 원칙·용어 |
| `/api/insights/{category}.json` | 교차 통계 JSON(`indices`·`omissionBias`·`brands`·`definitions`) |
| `/api/export/rfp?…&format=md|json` | RFP 제출용 검증 첨부 Export |
| `/api/calendar/2026-53.ics` | 2026-53 리셋 캘린더 — 2026-12-27 00:30 KST + 15분 전 알림 |
| `/api/health` | 운영 상태 JSON(주·방법론·한도·`slipCache`·`callslip`·`appVersion: v7`·passport·calendar, 키 없음) |
| `/robots.txt` · `/sitemap.xml` · `/og.png` | 검색 노출 — `Allow: /`+Sitemap, 사이트맵(`/`·`/slips`·`/slip/{4대 광역시×4항목}`·`/board`·`/compare`·`/passport/…`·`/audit`·`/c/…`·`/q/…`·`/b/…`), 1200×630 공유 그림 |

- 오류 페이지(400/404/429/502/503)는 `<meta name="robots" content="noindex">`를 붙이고 canonical을 생략합니다.
- 모든 정상 페이지는 SSR 본문·페이지별 `<title>`·`meta description`·`canonical`·OG 태그·JSON-LD를 갖습니다.
- 모든 GenRank.com·네이버 지도·카카오맵 직링크는 `target="_blank" rel="noopener"`로 새 탭에서 열립니다. 한글 검색어는 퍼센트 인코딩됩니다.

## 실행 액션과 안전 원칙

- **전화(`tel:`)**: GenRank.com API v2 응답에 전화번호 필드가 있을 때만 `tel:` 실링크를 만들고, 없으면 **"전화번호는 GenRank.com 응답에 포함되지 않습니다 — 업체 검색 후 전화"** 안내와 네이버 지도 검색 링크만 둡니다. **가짜 전화번호 0건**(테스트 `PHONE_PATTERN` 검사).
- **길찾기 직링크**: 네이버 지도 `https://map.naver.com/p/search/{지역 업체 항목}`, 카카오맵 `https://map.kakao.com/?q={…}`.
- **원문 출처**: `https://www.genrank.com/ko-kr/q/{question_slug}` · `/c/{category}` · `/c/{category}/r/{region}` · `/e/{brand_slug}`.
- **인쇄**: `window.print()` + `@media print` — 상단 바·선택기·패드를 숨기고 영수증 1장만 A4(영수증 폭 194mm)에 출력. 인쇄본에는 원문 URL이 함께 찍힙니다.
- **문구 복사**: 업체·현장 단톡방 공유용 짧은 텍스트(`#slip-copy-text`)를 `navigator.clipboard`(실패 시 `execCommand` 폴백)로 복사.
- **다음 분기 점검 `.ics`**: `callslip-next-check.ics` — 다음 분기 첫 월요일 09:00 KST, `RRULE:FREQ=MONTHLY;INTERVAL=3;COUNT=4`, `VALARM TRIGGER:-PT60M`.

## 안정성 — 상태별 폴백 UI

| 상태 | 실제 동작 | 증빙 |
|---|---|---|
| ① 실측 결과 없음 | 가짜 수치를 만들지 않고 `[실측 없음 · 확인 불가]` 영수증 + 다른 항목 링크 | `render_callslip.py:355` `_empty_receipt` · `render_error_page` |
| ② 느린 응답 | 첫 HTML은 SSR로 즉시(영수증 전체 포함). `/slips` 재확인은 "현재 AI 답변을 다시 불러오는 중…" 상태, 레거시 폼은 "조회 중…" + `aria-busy` | `callslip.js:311` · `app.js:332` |
| ③ API `429` 분리 | **분당**: "잠시 요청이 몰렸습니다" + `Retry-After: 60` + `data-state="rate-limit-minute"` / **일·월**: "오늘 API 한도를 다 썼습니다" + 내일 00:00(KST) + `data-state="rate-limit-day"` | `app.py:215` · `app.py:242` · `/resilience` |
| ④ API `5xx`·live 실패 | 홈은 500 대신 **DEMO FALLBACK** 영수증(사유 배지), `/audit`·`/b`는 재시도 카드 + **마지막 정상 스냅샷** | `app.py:418` · `app.py:446` · `render_error` |
| ⑤ 실패 번들 캐시 방지 | `entity=None` 일시 실패(`SEARCH_FAILED`) 번들은 예시·인사이트 캐시에 **저장하지 않음**. 진짜 `ENTITY_NOT_FOUND`만 캐시 | `is_failure_bundle()` · 캐시 3중 가드 · 회귀 테스트 |
| ⑥ 키 미설정 | `DEMO FALLBACK · GENRANK_API_KEY 미설정` 배지 · 4대 광역시 × 4항목 fixture 스냅샷 16조합 | `app.py:496` · `render_callslip.py:53` |

## 스크린샷 전체 (Playwright · Chromium headless · fixture 모드)

| 파일 | 내용 |
|---|---|
| `docs/screenshots/desktop_home.png` · `desktop_home_full.png` | 데스크톱 1280×900 홈(히어로 + 선택기 + 영수증 + 통화 패드) |
| `docs/screenshots/desktop_slip.png` · `desktop_receipt_closeup.png` | 영수증 상세 `/slip/daegu/electrical?biz=bareun-electric` — `[합의 부족 · 꼭 물어볼 것]` 도장 |
| `docs/screenshots/desktop_home_hvac.png` | 에어컨·냉난방 항목 영수증 |
| `docs/screenshots/mobile_home.png` · `mobile_home_full.png` · `mobile_slip.png` | 모바일 390×844 1열 카드(가로 넘침 0) |
| `docs/screenshots/print_slip.png` · `print_slip_closeup.png` | 인쇄 미디어(`emulate_media('print')`) — 영수증 1장 |
| `docs/screenshots/desktop_slips_pad.png` · `desktop_slips_recheck.png` · `mobile_slips_recheck.png` | `/slips` 통화 이력 패드 · 재확인 결과 |
| `docs/screenshots/desktop_board.png` · `desktop_compare.png` · `desktop_about.png` | 교차 통계 보드 · 1초 비교 · 원칙(영수증 톤 스킨) |

자동 검수 결과는 [`docs/VERIFICATION.md`](docs/VERIFICATION.md) 참고: 3개 뷰포트(1280×900 · 390×844 · 375px 폭 375×812) × 11개 화면 **가로 넘침 0px · 콘솔 오류 0건**. 모바일은 375px~430px 1열 카드 전용 레이아웃.

## 빠른 시작 상세 (fixture 모드 — 키 없이 1분)

Python 3.11+ 기준입니다.

```bash
pip install -r requirements.txt
pytest -q                                   # 87+ 테스트 (v7 CallSlip 계약 포함)
GENRANK_API_KEY=... uvicorn app.main:app --port 8000
#   또는: GENRANK_API_KEY=... python run.py    (sixeyes.web.app:app --factory)
# 브라우저: http://127.0.0.1:8000 — 배포판: https://genrank-sixtyes.onrender.com
```

- `GENRANK_API_KEY`가 없으면 자동으로 **DEMO FALLBACK** 모드로 동작합니다(첫 화면·영수증에 `DEMO FALLBACK · GENRANK_API_KEY 미설정` 배지, fixture 예시 데이터 모드).
- 기동 시 대표 예시 3건(`/audit` 접수 예시: 우일이엔씨·숨고·없는 업체) ② 전국 교차 통계 ③ **16개 영수증 조합(4대 광역시 × 4항목)**을 한 번 미리 계산해 두므로 첫 요청에서 추가 API 호출이 늘지 않습니다(fixture 모드). live는 부산·전기공사/수리 기본 1조합만 데웁니다.
- fixture의 지역 데이터는 2026-52 표면명 6종으로 만든 스냅샷입니다. 신규 3개 업종(냉난방·배관·지붕) × 4대 광역시는 `DEMO FALLBACK` 전용 예시값이며 `docs/FIXTURE_NOTES.md`에 실측값과 구분해 적었습니다.

### 대표 예시 3건 (`/audit` 접수 예시)

1. **우일이엔씨 · 전기 공사업체 · 전국 1위 주장** → `뒷받침되지 않음` (전국 3위/188곳 — 1위가 아님)
2. **숨고 · 전기 공사업체 · 전국 1위 주장** → `확인됨` (전국 1위/188곳)
3. **없는 업체 이름** → `확인 불가` + 빈 상태 카드 + 예시 바로가기

## 실서버 연결 (환경변수)

`.env.example`을 `.env`로 복사하고 키를 채웁니다. **키는 `.env`나 호스팅 환경변수에만 두고 커밋·공유하지 않습니다.**

```bash
cp .env.example .env
# .env 편집:
#   GENRANK_API_KEY=grk_...     (서버 환경변수로만 주입)
#   GENRANK_MODE=auto           (키가 있으면 live, 없으면 fixture)
GENRANK_API_KEY="$(cat ~/.secrets/genrank_key)" uvicorn app.main:app --port 8000
# 배포 기동: uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT
```

- `sixeyes/genrank/client.py`가 유일한 HTTP 호출 지점이며 `Authorization: Bearer $GENRANK_API_KEY` 헤더를 서버에서만 붙입니다. 브라우저·정적 파일·HTML·`/api/health`·`/api/slips/*.json`·패스포트 JSON에는 키가 나가지 않습니다.
- v7.1: live `/regions`가 인천·울산·세종 같은 다른 광역시를 published로 내려와도 CallSlip 선택기·영수증은 **4대 광역시(부산·대구·대전·광주)만** 노출합니다(`load_regions_metros(dynamic=False)`). live `/regions` 호출이 일시 실패하면 `fx-…` 가짜 region_id를 캐시하지 않고 다음 요청에서 재시도하며, live DEMO FALLBACK은 60초만 재사용해 일시 429가 세션 내내 굳지 않게 합니다.
- 자세한 절차는 [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md) · `GENRANK_PUBLIC_URL`로 canonical·sitemap·og:image·`.ics` 링크의 공개 주소를 덮어쓸 수 있습니다 · `SIXEYES_PREWARM=0`으로 프리워밍을 끕니다.

### 한도 상수 (API v2.11.2 · v2.12.0, 2026-12-21 기준)

| 구분 | 분당 | 하루(KST) | 한 달(KST) |
|---|---|---|---|
| 개발 트랙 평일 | **30** | **1,000** | **10,000** |
| 개발 트랙 일요일(KST) | 10 | 100 | **10,000 유지** |
| 상향 기한(2027-01-19 KST) 이후 기본 키 | 10 | 100 | 1,000 |

- 개발 트랙 기한: **2027-01-19 KST** — 코드 상수(`sixeyes/config.py: DEV_TRACK_UNTIL`)와 화면·`/api/health`에 표시
- 내부 안전 상한: **평일 분당 28회**, 일요일 8회 / 일요일 새 호출 30회 / 일요일 `/runs` 확인 5분에 1회 / 일·월 한도 잔여 바닥 보호
- CallSlip은 한 요청에 `/questions` + `/results` 2회만 호출하고 (업종, 지역, 주) 단위로 캐시합니다. 내부 분당 상한에 걸리면 429 + `Retry-After: 60` + "잠시 요청이 몰렸습니다 · 잠시 후 1분 뒤 다시 시도해 주세요"와 `data-state="rate-limit-minute"` 폴백 카드, 오늘·이번 달 한도 소진("오늘 API 한도를 다 썼습니다 · 내일 00:00(KST)")과 문구·헤더·상태가 분리되어 있습니다.

## 보안·개인정보

- API 키 리터럴 **0건** — `GENRANK_API_KEY` 환경변수만 읽고 화면·JSON·로그에 넣지 않습니다(회귀 테스트 포함). 화면의 `DEMO FALLBACK · GENRANK_API_KEY 미설정`은 변수 이름뿐 값이 없습니다.
- 로그인·회원가입·쿠키·분석 도구 없음. 통화 이력(`callslip.history.v1`)·영수증 체크 초안(`callslip.draft.v1`)과 검증 대장·워치리스트는 이 기기 `localStorage`에만 저장합니다.
- 렌더러는 `html.escape`만 사용하고 원시 HTML 주입 경로가 없습니다. `callslip.js`는 `textContent`만 쓰고 저장 메모를 그대로 HTML로 넣지 않습니다.
- `callslip.js`는 **같은 출처의 `/api/slips/…json`만** 호출합니다. 외부 도메인·`Authorization`·키 문자열 0건(테스트로 고정).
- 응답의 원문 필드(`entity.site` 포함)는 가공하지 않고 그대로 보존하며, AI 도구·분석 도구 없이 숫자와 원문만으로 계산합니다.

## 문서

- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — 구조·데이터 흐름·모듈
- [`docs/VERIFICATION.md`](docs/VERIFICATION.md) — pytest·Playwright·시각 검수 결과
- [`docs/API_QUIRKS.md`](docs/API_QUIRKS.md) — GenRank API v2 응답 구조 주의점 8가지
- [`docs/FIXTURE_NOTES.md`](docs/FIXTURE_NOTES.md) — 2026-52 fixture 구성(v7 4대 광역시 × 4항목 포함)
- [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md) — 실서버 연결 절차
- [`FINAL_QA_AUDIT.md`](FINAL_QA_AUDIT.md) — 감사 체크리스트(4대 축)
- [`SUBMISSION_DESCRIPTION_2000.md`](SUBMISSION_DESCRIPTION_2000.md) — 2,000자 이내 제출 설명
- 기준 에디션 **2026-52**(측정 주 2026-12-20, 방법론 v7.2) · 다음 방법론 **v7.3**(2026-12-27 적용 예고) · 다음 에디션 **2026-53** · 공모전 제출 마감 **2027-01-11 23:59 KST** · 개발 트랙 한도 상향 기한 **2027-01-19 KST**
- 배포: https://genrank-sixtyes.onrender.com · 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes · 참가번호 0248
