# CallSlip v12.0 — DESIGN.md

## v12.0 — 「AI 추천 정전: 출처 플러그를 뽑아보세요」

- **첫 화면**: H1(2줄 이내) + 카운터(뽑은 출처/뺀 답/꺼진 전구) + 전구 24곳(도시 4 × 6) 판. 390×844 에서 제목·카운터·전구판 24곳이 모두 화면 안(첫 화면 통과), 멀티탭은 바로 아래.
- **전구 3상태**: 켜짐(따뜻한 호박색 발광 `radial-gradient` 1곳) · 꺼짐(회색 유리, 회색 배경) · 처음부터 꺼짐(점선 테두리 + `0회` 라벨). 아이콘은 24×22 SVG 한 벌(외부 이미지 0).
- **멀티탭**: 플러그 8개(효과 큰 순) + 「출처 35개 전체」 접힘 + 묶음 3버튼. 플러그를 뽑으면 아이콘이 위로 빠지고 점선·취소선으로 상태를 보인다(`aria-pressed`).
- **카운터**: `role="status" aria-live="polite"` — 뽑은 출처 N/35 · 뺀 답 N/24 · 꺼진 전구 N/23. 모바일에서는 상단 고정(sticky)으로 플러그를 뽑는 동안 결과가 보인다.
- **드로어**: 전구를 누르면 그 업체를 부른 답변 원문·인용 출처 링크·상태(유지/빠짐)가 열린다. Esc·닫기 버튼, 좌우 방향키로 이웃 전구 이동.
- **접근성·모션**: 본문 16px / 보조 13px / 터치 44px / 여백 8px 배수 / 대비 5.52:1. 애니메이션은 상태 전환 180ms 만, `prefers-reduced-motion` 에서 끔(과한 지터 0).
- **기존 자산 보존**: 명부 대조 영수증·가상 두꺼비집(차단기)·AI 착시 통계는 첫 화면에서 접힘(`#receipt-fold`)으로 내리고, `/b/` 24링크·`sitemap.xml`·API 경로·CSV/RSS/ICS 는 그대로 둔다.
- **정직 문구**: ① 뽑은 출처로 답을 빼고 다시 센 결과라는 설명 ② 출처는 답변 전체에 연결 ③ AI 언급 횟수이며 품질·순위가 아님 ④ 자격·품질을 단정하지 않음. 홈 가시 문구에서 「투명인간」·「99.3%」는 쓰지 않고 "AI 답변에 한 번도 나오지 않은 등록업체 3,257곳"으로 적는다.

> 왜 이렇게 배치했는가: 감열지 영수증(thermal receipt) 한 장의 문법으로
> 「AI 추천 1위가 정말 전기공사업 등록업체인가」를 **전화 걸기 10초 전**에 읽고 누르게 만드는 화면 설계.
> 실측 근거: `docs/mobile_audit.json` (schema `callslip.mobile_audit/v2`, v11.0 · 375×812 · 390×844 · 1280×800) ·
> `playwright_report_v10.json` · 스크린샷 `docs/screenshots/v10_*.png` (이전 `v9_*.png` 보존) · 자동 검증 `tests/test_v10_breaker.py` · `tests/test_v9_p1.py`.
> 원칙 화면 `/principles` 와 같은 내용을 화면 밖(문서)에서도 읽히게 정리한 판본이다.

---

## 1. 정체성 — 흔한 AI 디자인이 아닌 이유

| 흔한 AI 디자인 | CallSlip v9.0 | 근거 화면 |
|---|---|---|
| 보라·파랑 그라디언트 히어로, 유리 카드 | 종이 `#faf9f6` 바탕 · 먹 `#111` · 도장 빨강 `#c8372d` 단색 3색. CSS에 `linear-gradient`/`radial-gradient` **0건** | `v9_mobile_home.png` |
| 4타일 KPI 숫자 격자 · 대시보드 | 감열지 영수증: 절취선(`.receipt-tear` 톱니 SVG + dashed `.receipt-rule`), 등폭(mono) 영수증 번호 `SLIP-2026W53-BSN-001`, 바코드 줄, 확인 도장(`.reg-stamp`) | 모든 화면 |
| 챗봇 말풍선·아이콘 세트 | 도장 3종은 회전(−1.5°)한 테두리 상자 + 아이콘 `✓ ✕ ? …` 뿐 | `v9_receipt.png` |
| 지도·순위표 대시보드 | 지도 없음 · 순위표 없음 · 숫자는 영수증 줄과 1줄 SVG 막대로만 | `#gap-bars` |
| 밝은 카드에 작은 회색 글씨 | 본문 16px 고정 · 보조 ≥13px(0.8125rem) · 대비 WCAG AA ≥4.5:1(실측 최소 5.52:1) | `mobile_audit.json` |

디자인 토큰(전체 표는 `README.md` 상단과 `/principles`):

| 토큰 | 값 | 대비(종이 대비) |
|---|---|---|
| `--paper` / `--paper-2` | `#faf9f6` / `#fffdf8` | 바탕 |
| `--desk` | `#e9e5d9` | 영수증 바깥 책상 |
| `--ink` / `--ink-2` | `#111111` / `#1f1f1f` | 17.94:1 / 15.66:1 |
| `--stamp` / `--stamp-ink` | `#c8372d` / `#a82a22` | 5.52:1 이상 (v11.0에서 `--stamp-ink`를 `#b32f26 → #a82a22`로 어둡게) |
| `--muted` | `#5c5951` | 6.64:1 |
| `--font-sans` / `--font-mono` | Noto Sans KR 계열 / IBM Plex Mono 계열(fallback) | — |

타입 스케일: 13(최소) / 14 / 15 / 16(본문 고정) / 18 / 22 / `clamp(1.25rem, 5.4vw, 2.05rem)`(H1).
여백: 8px 배수(8/16/24/32)만 사용(Playwright가 첫 화면 margin/padding/gap을 자동 검사).
터치: 모든 링크·버튼·select·후보 행·`summary` ≥44px, 주 버튼(`.reg-primary-cta`) 48px.

---

## 2. 첫 화면 5요소 — 9요소에서 줄인 이유

390×844 한 화면(스크롤 0px)에 **다섯 요소만** 남긴다.

1. **H1 — 상황 한 문장**: 「AI가 1위로 추천한 전기업체, 등록 명부에 없었습니다」
   (같은 페이지 `<title>` 첫 문장 · meta description 첫 줄과 동일. 상태가 다르면 「…확인했습니다 / …대조할 수 없었습니다 / …대조는 준비 중입니다」로 바뀐다 — 거짓 문장 0건. `situation_headline()`, `render_callslip.py:66`.)
   부제 한 줄 「CallSlip — 전화 전 10초 확인증」.
2. **지역·업종 select 두 개 (한 줄, 1fr 1fr, ≥44px)** — 바꾸면 폼이 바로 제출된다(JS `bindRegistryForm`), JS가 없으면 `<noscript>` 버튼.
3. **확인 배지 + 업체명** — 도장(`[명부 내 정확 일치 미확인]` 등) + 업체명 + GenRank `/e/` 직링크(`GenRank /e/ ↗`). 업체명 옆에서 바로 GenRank 원문으로 갈 수 있다.
4. **반전 헤드라인 + 1줄 SVG 막대** — 「AI가 추천한 24곳 중 **8곳(33.3%)**은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)」.
   큰 숫자 하나(`.rev-em` 1.5rem/900 반전 블록)와 지역별 막대 4개(`role="img"` + `aria-label`). 숫자는 실행 시점 계산(하드코딩 0건). 하단에 `GenRank 지역지수 ↗` · `GenRank 질문상세 ↗`.
5. **주 버튼 1개** — 「이 업체에게 물어볼 3가지 보기」(`#primary-cta` → `#receipt-questions` 앵커).

그 밖의 것은 모두 **접힘 밖(보조 영역)** 으로 내렸다.
- 02 질문 섹션 아래 `#next-actions-section`(02+ 전화 전 다음 행동: 문의 문구 복사 · 공식 조회처 · 번호 찾기 · tel:)과
- `#secondary-actions`(공유 카드 복사 · 분기 재확인 `.ics` · 이전 기록 보기 · `자세히 보기` 접이식 설명).
- v8.4의 9요소(긴 설명 · 자세히 보기 · 승격 `.ics` · 공유 버튼 · 다음 행동 2버튼 · 요약 줄 · 인라인 링크)를 첫 화면에서 제거해, 시선이 「제목 → 선택 → 결과 → 사실 → 한 가지 동작」 한 줄로 흐른다.

Playwright 검수(`shoot_v9.py` · `mobile_audit.json`):
- 390×844: 핵심 7박스(제목·select 2·배지·반전 헤드라인·막대·주 버튼) 모두 `bottom ≤ 844` (`coreMaxBottom` ≈ 708).
- 375×812: 동일하게 `≤ 812`.
- 보조 5요소(`share` · `ics` · `history` · `intro` · `nextActions`)의 최소 `top ≥ 3800px` → `secondaryBelowFold: true`.
- H1 줄 수 ≤ 2 · 주 버튼 1줄 · select 나란히 · nowrap 토큰 끊김 0.

---

## 3. 영수증의 순서 — 왜 이 순서인가

| 순서 | 섹션 | 왜 여기인가 |
|---|---|---|
| 헤더 | CALLSLIP · LIVE/DEMO · NO. · 에디션 · 측정 주 | 영수증임을 1초에 알린다. 모바일에서는 로고+모드만 남긴다 |
| 00 | `registry-hero` (배지 · 반전 헤드라인 · 주 버튼 · 요약 · AI별 1순위 · 전주 대비 · 출처 링크) | **한 입에 물었을 때의 결론** |
| 00-상세 | `registry-detail` (등록번호·소재지·기준일 / 못 찾음 사유·타지역 동일 상호 / 분류) | 결론의 근거와 한계 |
| 01 | `registry-candidates` (AI 언급 상위 6곳 각각의 도장 + `/e/` 링크) | 「1곳만 본 게 아니라 6곳을 다 봤다」 — 눌러서 업체 교체 |
| — | 다른 업체명으로 명부 조회 | AI가 추천하지 않은 이름도 명부에서 찾아볼 수 있다 |
| — | 현장과 질문(지역·업종·업체명·AI 질문 원문) | 영수증의 「품목」 |
| 02 | 전화로 꼭 물어볼 3가지(체크박스·확인 도장·출처 근거·발주 전 필수 확인·답 메모) | 주 버튼이 도착하는 곳 — 통화 10초를 이 3문장으로 쓴다 |
| 02+ | 전화 전 다음 행동(상태별 1-2-3, dead-end 0개) | 질문을 읽은 직후 할 수 있는 복사·링크·전화 |
| 보조 | 공유 카드 · 분기 재확인 `.ics` · 이전 기록 보기 · 자세히 보기 | 통화 전후의 보조 동작 |
| 03 | 통화 기록(localStorage 전용) | 통화 결과를 남겨 다음 분기·다음 고장 때 재확인 |
| 04 | 전화·길찾기·원문(네이버 지도·카카오맵·GenRank 원문·업종/지역 지수·인쇄·복사·.ics·tel:) | 인쇄·공유용 전체 동작 |
| 05 | 참고 근거(AI 6표면 언급 수 — 접이식) | 주인공은 「명부 대조」이므로 언급 수는 보조 |
| 푸터 | 영수증 번호 · 출처 · 명부 기준일 · 공식 견해 아님 · 로그인·쿠키 없음 | 신뢰의 경계 |

데스크톱(≥980px)은 좌측 영수증 / 우측 「다음 행동 1-2-3 · AI 착시 vs 실제 등록 시장 · 후보 · 통화 기록 · 다음 분기 · 왜 10초인가」 2단(`minmax(0, 1.15fr) minmax(320px, 0.85fr)`), 모바일은 1단(`1fr`).

---

## 4. 상태는 「문구」가 아니라 「화면」으로 — `?simulate=`

「안내 문구가 코드에 있다」로는 부족하다. 세 상태를 **같은 영수증 틀** 안에서 실제 화면으로 보여 준다(`render_simulate_page`, `render_callslip.py:1955` · 모두 HTTP 200 · noindex).

| URL | 도장/제목 | 내용 | 동작 |
|---|---|---|---|
| `/?simulate=slow` | `[명부 대조 중…]` · 「명부 대조 중… 보통 1~3초 걸립니다」 | 스켈레톤 3줄(1.2초 펄스) → JS가 1.2초 뒤 최종 문구로 교체(`initSimulateSlow`, `callslip.js:552`) | `[다시 불러오기]` |
| `/?simulate=empty` | `[결과 없음]` · 「이 조건의 결과 없음 — 전기공사만 지원합니다」 | 숫자·업체명을 지어내지 않는다는 안내 | `[부산 전기공사/수리 확인증 보기]` |
| `/?simulate=error` | `[일시 오류 · 502]` · 「지금 GenRank.com 데이터를 불러오지 못했습니다」 | `/api/health` 안내 | `[다시 시도]` |

`/resilience` 의 「실제 상태 데모」 절에 세 링크가 있고, `/resilience?simulate=...` 도 같은 화면을 돌려준다.
D. 실제 서비스 상태:
- **미발행** `[미발행 · 실측 없음]`(예: live `gwangju/plumbing`) — 같은 도시 다른 항목 · 다른 도시 같은 항목 대안 링크(`_empty_receipt`).
- **대조 준비 중** `[대조 준비 중]` — 비전기 업종은 API 호출 0회(`_pending_receipt` · `v9_pending.png`).
- **DEMO FALLBACK** — live 응답 실패 시 60초 TTL 스냅샷(배지 `DEMO`).
- **429/5xx** — 분당/일·월 한도 분리 안내(`_handled_error_response`).

---

## 5. 데이터 정직성 — 디자인의 일부

- **하드코딩 숫자 0건**: 반전 헤드라인 · 막대 · bySurface · weekDelta · 요약 줄은 모두 실행 시점 응답으로 계산한다. fixture 캡처(숫자 다름)와 live 문서 수치를 섞어 쓰지 않는다.
- **상태별 문장 분기**: H1 상황 문장은 선택 업체의 실제 도장(`stampCode`)을 따른다. 「없었습니다」는 정말 `not_found`일 때만 나온다.
- **전화번호는 공공 명부에서 확인된 곳만 `tel:`**: 확인 불가는 번호를 지어내지 않고 [네이버 지도에서 번호 찾기]·[검색어 복사]·[분기 재확인]으로 잇는다(dead-end 0개).
- **전주 변동**: `data/week_baseline.json`(2026-52 live 실측) 또는 직전 주 live 조회가 있을 때만 숫자를 만들고, 없으면 안내만 남긴다.
- **면책**: 「AI 언급 수는 품질·시공 순위가 아닙니다」 · 「명부 대조는 CallSlip 자체 값, GenRank.com·정부의 공식 견해가 아닙니다」를 푸터에 상시 표시.
- **개인정보**: 로그인·쿠키·분석 도구 없음. 통화 기록은 이 브라우저 localStorage에만. API 키는 서버 환경변수로만 읽고 화면·JSON·로그에 넣지 않는다.

---

## 6. 접근성·반응형 실측 요약 (`docs/mobile_audit.json`)

| 항목 | 375×812 | 390×844 | 1280×900 |
|---|---:|---:|---:|
| 가로 넘침 | 0px | 0px | 0px |
| 최소 터치 높이 | 44px | 44px | 44px |
| 44px 미만 터치 | 0 | 0 | 0 |
| 최소 글자 | 13px | 13px | 13px |
| 본문 | 16px / 줄높이 24.8px | 16px | 16px |
| 최소 대비 | 5.52:1 | 5.52:1 | 5.52:1 |
| 8px 배수 | true | true | true |
| 첫 화면 5요소 | pass | pass | 2단(데스크톱) |
| 보조 동작 below-fold | true | true | — |

- 콘솔 오류 0 · 4xx/5xx 리소스 0 (10페이지 × 3뷰포트).
- 키보드: `.cs-skip`(영수증으로 건너뛰기) · `:focus-visible` 2px dashed 도장 빨강 · `aria-current="page"` 내비.
- `prefers-reduced-motion: reduce`에서 스켈레톤 애니메이션 정지.
- 인쇄(`@media print`): 영수증 1장 A4 1쪽(`docs/callslip-print-preview.pdf`), 내비·가이드·보조 버튼 숨김.

---

## 7. critical CSS — 외부 CSS를 못 받아도 첫 화면은 선다

첫 HTML `<head>`에 `<style id="cs-critical">`(약 4KB)를 넣고 `/static/callslip.css`를 뒤에 둔다(`CRITICAL_CSS`, `render_callslip.py:100` · `layout()` `:179`).
포함: 토큰 변수 · body · 상단 잉크 바 · H1/부제 · select 2개 · 영수증 카드 · 도장(`.reg-stamp*`) · 반전 배너(`.reversal-banner` · `.rev-em` · `.gap-bars` · `.gap-bar-*`) · 주 버튼(`.btn-ink` · `.reg-primary-cta`) · 모바일 요약 규칙.
Playwright가 `**/static/callslip.css` 를 차단(abort)하고 다시 열어 확인한 값(`playwright_report_v9.json → criticalCssBlocked`):

- `body` 배경 `rgb(233,229,217)` · 글자 16px
- 도장 테두리 `rgb(179,47,38) 2px` · 반전 배너 `border 2px` + `box-shadow 4px 4px 0 rgb(17,17,17)`
- 주 버튼 배경 `rgb(17,17,17)` · 높이 48px · H1 21px
- 외부 시트 로드 여부 `false` · `criticalPresent true` · 스크린샷 `v9_nocss_390.png`

---

## 8. 검색·공유를 위한 화면 밖 설계

- **상황 한 문장 제목**: `<title>` = `{H1} — CallSlip · {지역} {업종} · {도장} · 요약`(156자 이내), `meta description` 첫 문장 = H1.
- **페이지별 og:image** `/og/{type}/{slug}.png` — 1200×630 PNG(Pillow + 번들 NanumGothic). 종이 배경 · 잉크 바 · 제목 2줄 · 부제 · 출처 줄. 종류 `slip`(지역-업종) · `q`(질문) · `b`(업체) · `c`(업종) · `home`. 생성 실패 시 `/og.png` 폴백.
- **sitemap 120+**: `/` 계열 8 · `/slip/` 16 · `/c/` 7 · `/q/` 전기공사(live 8 + 번들 13) + 번들 비전기 63 · `/b/` live 상위 35 + 번들 50 · passport 1.
- **첫 HTML 본문**: 영수증 1장 전체가 SSR(JS 없이도 읽힌다). 하단에 상태 안내 링크(`/resilience#…`).
- **캐시 미스 최소화**: `/q/{slug}` 가 주간 캐시에 없으면 전기공사 질문 목록 1회 조회(주간 캐시 TTL) 후 렌더. 번들 비전기 slug는 API 0회.

---

## 9. 속도 — 첫인상이 로딩 화면이면 디자인이 아니다

| | 개선 전 | 개선 후 |
|---|---|---|
| 첫 요청 | 15.4초(2026-12-30 23:19) · 24.14초(23:40 재실측) — Render 무료 슬립 | `<2초` (keepalive 2~5분 cron) |
| 정적 미러 | 없음 | GitHub Pages 단일 HTML(CSS 인라인) — 즉시 표시 + 「실시간 앱 열기」 |
| 외부 CSS | 66KB 단일 파일(첫 화면 깨질 수 있음) | critical CSS ~4KB 인라인 + 나머지 CSS |
| JSON API | `/api/market-gap.json` 22필드 | + `bySurface[]` · `bySurfaceByRegion` · `bySurfaceSummary` · `weekDelta` |

- `.github/workflows/keepalive.yml`: `*/5 * * * *` + `2-59/5 * * * *` + `workflow_dispatch`, `/api/health`(최대 4회 재시도) → `/` → `/api/market-gap.json?job=electrical` → `/sitemap.xml`.
- `scripts/build_static_snapshot.py`: 배포 첫 HTML을 받아 CSS 인라인 · 상대 링크 절대화 · 하단 「실시간 앱 열기」 배너를 넣어 `docs/index.html` 생성.

---

## 10. 파일 지도

| 관심사 | 파일 |
|---|---|
| H1 상황 문장 · critical CSS · v9 렌더 | `sixeyes/web/render_callslip.py` (`situation_headline` `:66`, `CRITICAL_CSS` `:100`, `_registry_section_html` `:808`, `_by_surface_line_html` `:726`, `_week_delta_line_html` `:755`, `render_simulate_page` `:1951`) |
| 라우트 · sitemap · og · simulate · weekDelta | `sixeyes/web/app.py` (`home` `:1404`, `question_page` `:1886`, `sitemap` `:2014`, `_og_content` `:1284`, `og_page_image` `:1846`, `_week_delta_for` `:497`) |
| bySurface · weekDelta 계산 | `app/market_audit.py` (`_by_surface_block` `:117`, `compute_week_delta` `:148`) |
| og:image 생성 | `sixeyes/web/og.py` (`render_og_png` `:66`) · 글꼴 `sixeyes/web/static/fonts/NanumGothic-*.ttf` |
| 스타일 | `sixeyes/web/static/callslip.css` (v9 블록은 파일 끝 「v9.0 — 상황 한 문장 제목 …」) |
| 스크립트 | `sixeyes/web/static/callslip.js` (`initSimulateSlow` `:552`) |
| keepalive | `.github/workflows/keepalive.yml` |
| 정적 스냅샷 | `scripts/build_static_snapshot.py` → `docs/index.html` |
| 실측·캡처 | `shoot_v9.py` → `docs/mobile_audit.json` · `playwright_report_v9.json` · `docs/screenshots/v9_*.png` |
| 테스트 | `tests/test_v9_p1.py` (v9 계약) + 기존 `tests/` 전체 |

---

## 11. 하지 않은 것 / 한계

- Render 무료 플랜 자체를 유료로 바꾸지 않았다 — keepalive cron은 GitHub Actions 스케줄 지연(수 분)이 있을 수 있어, 15분 유휴 직전 간격(2~5분)으로 이중 cron을 둔다. 그래도 잠들면 정적 스냅샷(GitHub Pages)이 즉시 첫 화면을 보여 준다.
- 2026-53 live 수치는 배포 후 실측으로 확인했고(`README.md` 「응답 시간 실측」 · `docs/mobile_audit.json` `liveReference`), fixture 스냅샷(2026-52 예시)은 오프라인 테스트용으로 그대로 둔다.
- weekDelta 전주 기준선은 2026-52 1주 분량만 번들(`data/week_baseline.json`)이며, 그 이후 주는 직전 주 live 조회로 계산하고 실패하면 숫자를 만들지 않는다.
- 움직임(애니메이션)은 스켈레톤 펄스와 도장 회전뿐이다 — `zoompan`·캔번즈 같은 흔들림은 쓰지 않는다.


---

## 12. v10.0 — 가상 두꺼비집(분전함) 차단기 체험 (첫 화면의 주인공)

> 「AI가 추천한 전기공사업체 24곳을 가상 두꺼비집(분전함)에 올려, 명부에서 확인되지 않은 8곳(33.3%)이 그 자리에서 `틱!` 하고 차단기가 떨어지는 체험」

### 12-1. 왜 첫 화면을 "차단기"로 바꿨나
v9.0까지 첫 화면은 영수증이었다. 9차 심사는 핵심 기능 항목은 만점을 줬지만 독창성은 10점 만점에 3.0이었다("등록 명부 대조는 참가작 가운데 흔한 발상")이었다. 보고서 틀을 유지한 채 문장만 바꾸는 것으로는 오르지 않는다. 같은 실측 데이터(24곳 · 등록 확인 16곳 · 명부 내 정확 일치 미확인 8곳)를 **손으로 만지는 3초 체험**으로 바꿨다 — 집 분전함의 차단기가 떨어지는 그 장면에 "명부 내 정확 일치 미확인"을 겹쳤다.

### 12-2. 첫 화면 예산 (390×844 / 375×812 / 1280×800, 실측 `docs/mobile_audit.json → viewports.*.firstScreen`)
| 요소 | 선택자 | 390×844 bottom | 375×812 bottom | 1280×800 bottom |
|---|---|---|---|---|
| 상황 한 문장 H1(2줄) | `#cs-hero-title` | 119 | 119 | 1줄 |
| 메인 차단기 스위치 | `[data-breaker-main]` | ~360 | ~360 | — |
| 큰 숫자 / 안내 | `[data-breaker-big]` | ~360 | ~360 | — |
| 4도시 탭 5개 | `.brk-tabs` | ~415 | ~415 | — |
| 4도시 24칸 그리드 | `.brk-grid` | **791.3** | **789.3** | **658.8** |
| 이전 확인증 접힘 | `#receipt-fold` | below-fold(닫힘) | below-fold | below-fold |

- 핵심 5요소(`coreElements = title · mainSwitch · bigResult · tabs · grid`)가 모두 fold 안(`allInFold true`). 24칸 중 어느 칸도 스크롤 없이 보인다(390·375 모두 `coreMaxBottom ≤ 844/812`).
- `#receipt-fold`(이전 v9.0 영수증·AI 착시 통계·simulate 데모)는 첫 화면에서는 닫혀 있고, 열면 1280×800에서 좌우 2단(`minmax(0, 1.15fr) minmax(320px, 0.85fr)`), 모바일에서 1단으로 돌아온다(`audit.receiptOpen.*.layoutCols`).

### 12-3. 상태와 색 — "어둠 → 켜짐 → 떨어짐"
| 상태 | 트리거 | 차단기 칸(`data-state`) | 태그(13px) | 색 |
|---|---|---|---|---|
| 초기 | 페이지 로드 | `off` — 레버 아래(`translateY(12px)`) | 번호 1–6 | 종이 `#faf9f6` · 먹 `#111` |
| 켜짐 | 메인 스위치 ON → 60ms 간격 | `on` — 레버 위 | `ON` | 먹 레버 |
| 등록 확인 | 순서 완료 | `confirmed` | `확인` | 먹 `#111` 테두리 |
| **떨어짐** | 순서 완료 → 110ms 간격 | `tripped` — 레버 아래 + 0.24s 흔들림 | **`틱!`** | 도장 빨강 `#c8372d`(실측 `rgb(200, 55, 45)`) · 배경 `#fdeeec` |

- 큰 숫자: 초기에는 안내 문장(`[data-breaker-hint]`), 트립 후 `[data-breaker-result]`가 열리며 **「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」** — 비율은 기약분수(`Fraction(8,24) = 1/3` → "3곳 중 1곳"), 100% 실행 시점 계산(하드코딩 0건).
- 도시 탭(전체·부산·대구·대전·광주)을 고르면 `data-view`가 바뀌어 선택 도시 6칸을 3열로 크게(업체명 `.brk-name` 표시) 보여 주고, 큰 숫자도 도시 비율(예: 부산 「2곳 중 1곳 (3/6 · 50.0%) 명부 미확인」)로 바뀐다.
- 메인 스위치(`aria-pressed`)는 ON 뒤 다시 누르면 리셋(24칸 OFF · 결과 숨김). 진행 중에는 무시한다.

### 12-4. 오디오 — 외부 파일 0 · Web Audio 합성
- `playBreakerTick(kind)`(`sixeyes/web/static/callslip.js:589`): `AudioContext` + `OscillatorNode`(square) + `GainNode` 지수 감쇠 — `tick`(560→300Hz · 45ms) · `main`(240→80Hz · 110ms) · `trip`(150→55Hz · 160ms, `틱!`).
- 사용자가 메인 스위치를 누른 뒤(제스처)에만 `AudioContext`를 만든다. 오디오가 막힌 브라우저에서도 체험은 그대로 동작(try/catch).
- `[data-breaker-mute]` 버튼(44px, `aria-pressed`) — 「소리 켜짐」 ↔ 「음소거됨」, `localStorage`(`callslip.breaker.muted.v1`)에 기억. `prefers-reduced-motion: reduce`에서 레버 전환·흔들림 제거.

### 12-5. 근거 카드(`#breaker-card`) — 떨어진 칸을 누르면
| 줄 | 내용 | 출처 |
|---|---|---|
| 도장 | `[명부 내 정확 일치 미확인]` (등록 확인이면 `[등록 확인]`) | `sixeyes/web/breaker.py:23` |
| 업체명·메타 | 마린전기 · 부산광역시 · 명부 내 정확 일치 미확인 · 기준일 2026-08-11 | `lookup` |
| **명부 미확인 근거** | 「부산광역시 전기공사업 등록 명부에서 '마린전기'와 일치하는 등록업체를 찾지 못했습니다. 타 지역 동일 상호 1건 — 이 지역(부산광역시) 등록은 없음」 | `registry.lookup.reason` |
| **확인 기준** | 상호 정규화(공백·(주)·주식회사·유한회사·특수문자·지점 표기 제거) + 광역시 일치 · 완전 일치 우선 · 부분 일치·동일 상호 2건 이상은 자동 확정하지 않음 | `breaker.CHECK_BASIS` |
| **원자료** | GenRank `/e/{slug}` 원문 ↗ · data.go.kr 전기공사업 등록 명부 ↗ (새 탭 + `noopener`) | `market_gap.items[].entityUrl` |
| **전화 첫 질문** | 「안녕하세요, 전기공사업 등록번호 확인 부탁드립니다. (부산 마린전기)」 + [전화 첫 질문 복사] | `breaker.PHONE_FIRST_LINE` |
| 바닥 | 「AI 언급 횟수이며 품질·시공 순위가 아닙니다 · 출처 GenRank.com (2026-53) · data.go.kr (2026-08-11)」 | `breaker.SAFE_NOTICE` |

- 등록 확인 칸을 누르면 같은 카드가 「명부 확인 근거 · 일치 근거(정규화 일치) · 소재지」로 바뀐다(카드 하나).
- 카드는 `hidden`으로 SSR되고 JS가 `textContent`/`createElement`로만 채운다(HTML 주입 없음). `aria-live="polite"` · 포커스 이동 · [닫기] 44px.

### 12-6. 법적 안전 표현 (고정 카피)
- 쓰지 않는 단정 표현(금지어 목록은 `tests/test_v10_breaker.py`) — 화면·JSON·문서·코드 주석 0건.
- 쓰는 문장: 「**명부 내 정확 일치 미확인**」 · 「**전화로 등록번호 확인**」 · 「**AI 언급 횟수이며 품질·시공 순위가 아닙니다**」 · 「**GenRank.com (2026-53) · data.go.kr (2026-08-11)**」.
- 「명부 내 정확 일치 미확인」은 이름·지역이 명부와 일치하지 않았다는 사실만 말한다. "등록이 없다"거나 "잘못된 업체"라는 뜻이 아니며, 확인은 전화로 등록번호를 묻는 다음 행동으로 잇는다(카드의 「전화 첫 질문」).

### 12-7. 접근성·성능
- 24칸 버튼 각각 `aria-label`(도시·번호·업체명·상태) · `aria-pressed`(켜짐 여부) · `aria-expanded`(카드 열림). 탭은 `role="tablist"`/`role="tab"` + `aria-selected`. 결과는 `aria-live="polite"`.
- critical CSS(`<style id="cs-critical">`)에 분전함 패널 핵심 규칙을 추가 — 외부 CSS를 차단해도 패널 테두리 2px, 메인 스위치 `rgb(17,17,17)`, 6열 그리드, 24칸이 유지된다(`v10_nocss_390.png` · `playwright_report_v10.json → criticalCssBlocked`).
- 정적 스냅샷(`docs/index.html`): CSS 인라인 + `callslip.js` 인라인 + `cs-breaker-data` 24곳 JSON 인라인 — 네트워크 없이 차단기 체험이 그대로 동작하고 <1초에 뜬다(GitHub Pages).
- 실측(v10.0): 375×812 · 390×844 · 1280×800 — 넘침 0px · 터치 44px 미만 0 · 최소 글자 13px · 8px 배수 true · 최소 대비 5.52:1(fixture) / 5.55:1(live) · 콘솔 오류 0.

---

## 13. v11.0 — 개별 페이지 직링크(검색 노출) · 다음 행동 3가지 · 데이터 내려받기 · 디자인 마감

### 13-1. 업체별 개별 페이지 — 첫 화면에서 `/b/` · `/e/` 직링크
- 첫 화면 `#breaker-index` **업체별 개별 페이지 24곳**: 각 행 = `부산 1위` · 업체명 · 상태 도장 · **`부산 1위 {업체} 상세 페이지 →`**(`/b/services-home-electrical/{slug}`) · **`GenRank /e/ 원문 ↗`**(`https://www.genrank.com/ko-kr/e/{slug}`, 새 탭 + `noopener`) · **[비교함 담기]**.
- 차단기 근거 카드(`#breaker-card`) **최상단**(`p.brk-card-toplinks`)에 같은 두 직링크를 연다 — JS `openCard()`가 `data-card-local-link` / `data-card-e-link`의 `href`를 채운다.
- `nav.brk-pages` — 도시별 `/slip/{city}/electrical` 4개 · 업종 `/c/services-home-electrical` · 질문 `/q/{slug}` 4개 · `/sitemap.xml`. 모두 44px 터치.
- 개별 페이지 메타: `render_brand_page`(`sixeyes/web/render.py:2183`) → 고유 `<title>` · `<meta name="description">` · `<meta property="og:image" content="…/og/b/{slug}.png">` · `<meta name="twitter:title|description|image">` · `<link rel="canonical">` · JSON-LD `Article`(og:type `article`). `/q/` 는 `QAPage`(`render.py:2153`), `/c/` 는 `CollectionPage`(`render.py:2109`), `/slip/` 는 `render_slip_detail`(`render_callslip.py`)의 `Article`.
- 페이지별 `og:image` 는 `/og/{kind}/{slug}.png`(`sixeyes/web/app.py:2108`) → `render_og_png`(`sixeyes/web/og.py:66`), 1200×630 PNG. 모르는 slug는 `/og.png` 폴백.
- URL 구조(실측): `/b/{slug}` 85 · `/q/{query}` 104 · `/slip/{id}` 16 · `/c/{category}` 7 · 고정 8 · `/passport/…` 1 = **`sitemap.xml` 221 URL**.

### 13-2. 다음 행동 3가지 (`#breaker-next`)
| 카드 | 동작 | 저장·끝점 |
|---|---|---|
| ① 업체 비교함 | [비교함 담기] 최대 4곳 → [비교표 열기] 카드 나란히(상태·등록번호·기준일·근거·상세 링크) · [비교 결과 복사] · [비우기] · 카드에서도 담기 | `localStorage callslip.compare.v1` |
| ② 전화 확인 체크리스트 | 5항목 체크(등록번호·상호/소재지·요금·범위/보증·영수증) · [체크리스트 복사] · [인쇄] · [초기화] | `localStorage callslip.callcheck.v1` |
| ③ 다음 주 변화 알림 | [이번 측정 주 상태 저장] → 다음 방문 때 측정 주가 바뀌면 달라진 업체 문장 표시 · [다음 측정 주 재확인 .ics] `/api/recheck.ics` · [변화 알림 RSS] `/api/changes.xml` · [대조 24행 CSV] `/api/market-gap.csv` · [JSON] `/api/market-gap.json` | `localStorage callslip.snapshot.v1` |

- JS `initBreakerNext(root, data, items)`(`sixeyes/web/static/callslip.js:931`) — 모든 텍스트는 `textContent`/`createElement`로만 채운다(HTML 주입 0).
- 검수 노출: `window.CallSlip.breakerState()`에 `compareCount · compareOpen · callcheckCount · snapshotSaved` 추가.

### 13-3. 데이터 내려받기·재현 (데이터의 새 쓰임 10/10)
| 경로 | 내용 | 구현 |
|---|---|---|
| `/api/market-gap.json` | 교차 감사 전체(`formula · reversal · weekDelta · bySurface · items`) | `market_gap_json` `app.py:1680` |
| `/api/market-gap.csv` | 24행 + 계산식·방법·출처 헤더 · UTF-8 BOM | `_market_gap_csv_text` `app.py:1390` · `market_gap_csv` `app.py:1690` |
| `/api/changes.xml` | RSS 2.0 — 이번 주 결론 · 전주 대비 · 도시 4 · 업체 24 (29 items) | `_changes_rss_xml` `app.py:1432` · `changes_rss` `app.py:1708` |
| `/api/recheck.ics` | 다음 측정 주 일요일 00:30 KST 재확인 · 15분 전 알림 | `_recheck_ics` `app.py:1519` · `recheck_ics` `app.py:1720` |

### 13-4. 디자인 마감 — 대비 5.52:1 · 반응형 실측 · 비교 이미지
- `--stamp-ink` `#b32f26 → #a82a22`: 데스크 위 4.98:1 → **5.52:1**. `--stamp`로 글자에 쓰던 `.genrank-inline` · `.reg-cand-stamp` · `.reg-cand-phone` · `.reg-stamp`도 `--stamp-ink`로 통일 → 전 페이지 실측 최소 대비 **5.52:1**(live 5.55:1), WCAG AA 초과.
- 새 블록(개별 페이지 목록 · 페이지 내비 · 다음 행동 3가지)은 기존 토큰(종이 `#faf9f6` · 먹 `#111111` · 도장 `#c8372d`)과 8px 배수만 사용 — 그라디언트 0, 4타일 KPI 0.
- 실측(`docs/mobile_audit.json` · v11.0 · `playwright_report_v11.json`):

| 뷰포트 | 가로 넘침 | 터치 44px 미만 | 최소 글자 | 최소 대비 | 8px 배수 | 첫 화면 coreMaxBottom |
|---|---:|---:|---:|---:|---|---:|
| 375×812 | 0px | 0 | 13px | 5.52:1 | true | 789.3 ≤ 812 |
| 390×844 | 0px | 0 | 13px | 5.52:1 | true | 791.3 ≤ 844 |
| 1280×800 | 0px | 0 | 13px | 5.52:1 | true | 658.8 ≤ 800 |

- 나란히 비교 이미지: `docs/screenshots/v11_responsive_pair.png`(좌 390×844 · 우 1280×800, live 2026-53) · 단독 `v11_live_switch_off_390.png` · `v11_live_trip_8red_390.png` · `v11_live_card_open_390.png` · `v11_live_next_actions_390.png` · `v11_live_desktop_1280.png` · `v11_live_mobile_375.png` · `v11_live_next_actions_390.png`.
- live 실측: firstScreen `coreMaxBottom 791.3`(390×844) · desktop `658.8`(1280×800) · overflow 0 · touch<44 0 · contrast 5.55 · 콘솔 오류 0.
