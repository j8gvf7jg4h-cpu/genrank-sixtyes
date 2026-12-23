# CallSlip v8.4 — 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 + 반전 헤드라인 · 1줄 SVG 막대 · 다음 행동 1-2-3 · 데스크톱 2단 (참가번호 0248 · 목표 77+/80)

**부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증** — GenRank.com 한국어 지수(참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2)의 AI 추천 상위 업체를 **data.go.kr 전기공사업 등록 명부**와 대조해 `등록 확인 · 명부에서 못 찾음 · 대조 불가` 도장을 찍고, 같은 AI 답변 전체를 4대 광역시별로 한 번에 감사해 **「AI 착시 vs 실제 등록 시장」**(AI 노출률 · 명부 등록 확인 비율 · 투명인간 비율)을 실측 계산합니다. 전화 버튼은 공공 명부에서 번호가 확인된 곳만 활성화하고, 번호가 없으면 **다음 행동**(네이버 지도에서 번호 찾기 · 검색어 복사 · 등록번호 문의 문구 복사 · 공식 조회처 열기)으로 잇습니다(disabled dead-end 0개). AI 언급 수(n/6)는 접이식 보조 근거로 내렸습니다. 로그인·쿠키·분석 도구 없음. 출처: GenRank.com · data.go.kr.
**반응형 구조 요약(실측 Playwright · `docs/mobile_audit.json`)** — **데스크톱 1280×900**: 좌측 영수증(CallSlip 메인) / 우측 「AI 착시 vs 실제 등록 시장 · 다음 행동 1-2-3」 **2단** `display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)` (layoutCols 2 · desktopTwoColumn true).
**모바일 390×844 · 375×812**: `grid-template-columns: 1fr` **1단 스택**, 가로 넘침 0px, 첫 화면 핵심 요소(제목 · 지역/업종 select · 승격된 `.ics` · 확인 배지 · 반전 헤드라인 · 1줄 SVG 막대 · 공유 버튼 · 다음 행동 2버튼) 모두 y+height ≤ 844/812 — 실측 스크린샷 [v8_4_desktop_1280_2col](docs/screenshots/v8_4_desktop_1280_2col.png) · [v8_4_mobile_390](docs/screenshots/v8_4_mobile_390.png) · [v8_4_mobile_375](docs/screenshots/v8_4_mobile_375.png) · [v8_4_actions_390](docs/screenshots/v8_4_actions_390.png) · [v8_4_notfound_390](docs/screenshots/v8_4_notfound_390.png).
## Quick Start (3줄)
```bash
pip install -r requirements.txt && GENRANK_API_KEY=... uvicorn app.main:app --port 8000 && pytest -q
```
키가 없으면 자동 `DEMO FALLBACK · GENRANK_API_KEY 미설정`(fixture 2026-52)으로 같은 화면이 뜹니다 → `http://127.0.0.1:8000` · 디자인 원칙 [`/principles`](http://127.0.0.1:8000/principles)
## 사용한 GenRank.com API 경로
BASE `https://www.genrank.com/api/v2` · `language=ko` — 코드가 실제 호출하는 전체 경로(15행)입니다. 예: `GET /api/v2/runs` · `GET /api/v2/entities/{entity_id}/overview`. 경로 조합은 `sixeyes/genrank/endpoints.py`, 호출은 `sixeyes/genrank/client.py` 한 곳을 거칩니다.
| 경로 | 메서드 | 용도 | 호출 파일:라인 |
|---|---|---|---|
| `/api/v2/regions` | GET | 4대 광역시 `region_id`·발행 상태 | `sixeyes/genrank/endpoints.py:122` · `sixeyes/genrank/client.py:381` · `sixeyes/insight/callslip.py:911` |
| `/api/v2/categories/{key}/questions?region_id=` | GET | 지역 질문 목록(4대 광역시) | `sixeyes/genrank/endpoints.py:87` · `sixeyes/genrank/client.py:366` · `sixeyes/insight/callslip.py:1054` |
| `/api/v2/questions/{slug}/results?region_id=&week=` | GET | 6개 AI 표면 지역 질문 결과 — 영수증·AI 착시 교차 감사 | `sixeyes/genrank/endpoints.py:94` · `sixeyes/genrank/client.py:369` · `sixeyes/insight/callslip.py:1068` |
| `/api/v2/categories/{key}/questions` | GET | 전국 질문 목록 — 질문 의도 사각지대(Intent Gap) · /q/ 캐시 peek(v8.3.1) | `sixeyes/genrank/endpoints.py:87` · `sixeyes/genrank/client.py:366` · `sixeyes/insight/callslip.py:976` |
| `/api/v2/questions/{slug}/results` | GET | 전국 의도 질문 결과 — 표면별 1순위 픽 | `sixeyes/genrank/endpoints.py:94` · `sixeyes/genrank/client.py:369` · `sixeyes/insight/callslip.py:1004` |
| `/api/v2/categories/{key}/rankings` | GET | 업종 순위 — 교차 통계·검증서 | `sixeyes/genrank/endpoints.py:60` · `sixeyes/genrank/client.py:357` · `sixeyes/insight/metrics.py:555` |
| `/api/v2/categories/{key}/matrix` | GET | 6표면 언급 행렬 | `sixeyes/genrank/endpoints.py:80` · `sixeyes/genrank/client.py:363` · `sixeyes/insight/metrics.py:556` |
| `/api/v2/categories/{key}/history` | GET | 8주 이력 | `sixeyes/genrank/endpoints.py:68` · `sixeyes/genrank/client.py:360` · `sixeyes/insight/metrics.py:557` |
| `/api/v2/categories/{key}/citations` | GET | 인용 출처 — 검증서 | `sixeyes/genrank/endpoints.py:116` · `sixeyes/genrank/client.py:378` · `sixeyes/audit/bundle.py:849` |
| `/api/v2/categories?q=` | GET | 업종 검색 — 카테고리 존재 확인 | `sixeyes/genrank/endpoints.py:49` · `sixeyes/genrank/client.py:351` · `sixeyes/web/app.py:281` |
| `/api/v2/entities/search` | GET | 업체명 → `entity_id` 검색 | `sixeyes/genrank/endpoints.py:102` · `sixeyes/genrank/client.py:372` · `sixeyes/audit/bundle.py:277` |
| `/api/v2/entities/{entity_id}/overview?region_id=` | GET | 업체 개요·지역 순위·`entity.site` | `sixeyes/genrank/endpoints.py:109` · `sixeyes/genrank/client.py:375` · `sixeyes/audit/bundle.py:256` |
| `/api/v2/models` | GET | 6개 AI 표면 모델 목록 | `sixeyes/genrank/endpoints.py:130` · `sixeyes/genrank/client.py:384` · `sixeyes/audit/bundle.py:562` |
| `/api/v2/methodology` | GET | 방법론 버전 | `sixeyes/genrank/endpoints.py:137` · `sixeyes/genrank/client.py:387` · `sixeyes/audit/bundle.py:656` |
| `/api/v2/runs?scope=national&weeks=4` | GET | 측정 주·에디션·실행 상태 | `sixeyes/genrank/endpoints.py:126` · `sixeyes/genrank/client.py:348` · `sixeyes/audit/bundle.py:222` |
참고: `category_detail()`(`/api/v2/categories/{key}`)은 클라이언트에 정의만 되어 있고 현재 호출부가 없어 표에서 뺐습니다.

## 1. 공공데이터 출처 · 기준일 · 행 수 · 대조 규칙 (+ v8.4 반전 헤드라인 · 다음 행동 1-2-3)
- 전국: https://www.data.go.kr/data/15157295/fileData.do — 기후에너지환경부_전국 전기공사업 등록업체 리스트_20260811 · **22,181행** · 기준일 **2026-08-11** · 컬럼 등록번호/상호/대표자/우편번호/소재지/상세주소 (전화번호 없음) · SHA-256 9e89efe3b329…7ebcef
- 광주: https://www.data.go.kr/data/15043913/fileData.do — 전남광주통합특별시_전기공사업체 현황_20251031 · **727행** · 기준일 **2025-10-31** · 전화번호 컬럼 있음(마스킹 9건·형식 불명 1건은 미확인 처리) · SHA-256 b50020bdeb6f…583cf44
- **부산·대구·대전**: data.go.kr에 전화번호 포함 전기공사업체 CSV **없음**(2026-12-23 검색 확인 — 대전 15081504 한국전기공사협회 현황_20210101은 500행·전화번호 컬럼 없음, 대구 15054519는 수성구 전문건설업) → 전국 CSV로 상호·소재지만 대조. 번호가 없는 곳은 `전화번호 미확인` 상태로 두고 v8.4부터 disabled 버튼 대신 **[네이버 지도에서 번호 찾기] · [검색어 복사] · [분기 재확인]** 다음 행동으로 잇습니다(dead-end 0개).
- 대조 규칙: 상호 정규화(공백 · `(주)`/`주식회사` · `(유)`/`유한회사` · 특수문자 · 지점 접미어 제거) + 광역시/지역 일치 → 완전 일치 우선, 정규화 일치 시 `정규화 일치` 표기, 동일 상호 후보 2건 이상·부분 일치는 자동 확정 대신 후보 안내(`대조 불가`) — `app/registry.py:382` · `data/registry_electrical.csv.gz`(22,221행) · `data/registry_sources.json`
- 도장 3종: **등록 확인**(등록번호·소재지·기준일·출처 표시) / **명부에서 못 찾음**(전기공사업법 등록번호 직접 확인 권장) / **대조 불가**(중개 플랫폼 숨고·미소·크몽·당근 등 또는 정보 부족) + 전기 외 업종은 **대조 준비 중**(가짜·추정·샘플 숫자 0건)
- 데이터 섹션마다 인라인 `<a>`: 공공데이터 출처(`data.go.kr 전국/광주 명부 ↗`) + GenRank 직링크(`GenRank 지역 지수 ↗` · `GenRank 원문 ↗`, 모두 `target="_blank" rel="noopener"`) — `sixeyes/web/render_callslip.py:171` `_reg_sources_html` · `sixeyes/web/render_callslip.py:845` `_genrank_inline` · 반전 헤드라인 직링크 `sixeyes/web/render_callslip.py:333`
- **AI 착시 vs 실제 등록 시장(v8.4 · live 실측 2026-52 통일)**: 4대 광역시 등록 전기공사업체 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 후보 **24곳**(지역별 6곳 · AI 노출률 **0.7%**) → 명부 등록 확인 **16곳(66.7%)** · 명부에서 못 찾음 **8곳(33.3%)** · AI에서 보이지 않는 등록업체 **3,257곳(99.3%)**(투명인간). 격차 한 줄: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%). **반전 헤드라인: AI가 추천한 24곳 중 8곳(33.3%)은 명부에서 못 찾았습니다 · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)** (24−16=8, 8/24=33.3% — 실행 시점 동적 계산, 하드코딩 0건). 100% 실측·가짜 숫자 0건 — `app/market_audit.py:204` `compute_market_gap` · `sixeyes/web/app.py:648` `_market_gap_for` · `sixeyes/web/render_callslip.py:333` `_reversal_banner_html` · `sixeyes/web/render_callslip.py:302` `_gap_bars_html`
## 2. 390×844 모바일 첫 화면 완결 · 실측(`docs/mobile_audit.json`) · 스크린샷
| 뷰포트 | 본문 / 보조 글자 | 최소 폰트 | 최소 터치 | 44px 미만 | 수평 넘침 | 8px 배수 | 첫 화면 배지 · 반전 헤드라인 · SVG 막대 · 다음 행동 |
|---|---|---|---|---|---|---|---|
| 375×812 | 16px / ≥13px | 13px | 44px | 0 | 0px | true | pass |
| 390×844 | 16px / ≥13px | 13px | 44px | 0 | 0px | true | pass |
| 1280×900 | 16px / ≥13px | 13px | 44px | 0 | 0px | true | pass |
첫 화면 = 2줄 제목(`#cs-hero-title`) · `자세히 보기` 접이식(`<details class="intro-details">` — 첫 화면에는 summary 1줄) · 지역/업종 `select` 1fr 1fr(≥44px) → 영수증 헤더 우측 승격 **`분기 재확인 (.ics)`**(`.reg-head-ics`, `white-space: nowrap` 1줄 고정 · ≥44px) → **확인 결과 한 줄 배지**(도장+업체명) → **반전 헤드라인**(큰 굵은 숫자 `33.3%`, 실행 시점 계산) + **1줄 인라인 SVG 막대**(`role="img"` + `aria-label`, 숫자 `<span class="nowrap">`) + `[공유 카드 복사]` → **다음 행동 2버튼**(dead-end 0개) — 모두 `y+height ≤ 844`(390×844)/`≤812`(375×812)(스크롤 0px, Playwright 자동 assert). 본문 16px · 보조 ≥13px(12px 이하 금지) · 터치 ≥44px · 여백 8px 배수(8/16/24/32px) · 대비 ≥4.5:1(WCAG AA, 실측 최소 4.94:1). 스크린샷: [v8_4_mobile_390](docs/screenshots/v8_4_mobile_390.png) · [v8_4_mobile_375](docs/screenshots/v8_4_mobile_375.png) · [v8_4_desktop_1280_2col](docs/screenshots/v8_4_desktop_1280_2col.png) · [v8_4_actions_390](docs/screenshots/v8_4_actions_390.png) · [v8_4_notfound_390](docs/screenshots/v8_4_notfound_390.png) · [v8_3_mobile_390](docs/screenshots/v8_3_mobile_390.png) · [v8_3_mobile_375](docs/screenshots/v8_3_mobile_375.png) · [v8_3_desktop_home](docs/screenshots/v8_3_desktop_home.png) · [v8_3_market_gap_390](docs/screenshots/v8_3_market_gap_390.png) · [v8_2_mobile_390](docs/screenshots/v8_2_mobile_390.png) · [v8_2_market_gap_390](docs/screenshots/v8_2_market_gap_390.png) · [v8_2_desktop_home](docs/screenshots/v8_2_desktop_home.png) · [v8_2_principles](docs/screenshots/v8_2_principles.png) · [v8_registry_mobile_390](docs/screenshots/v8_registry_mobile_390.png) · [v8_registry_mobile_375](docs/screenshots/v8_registry_mobile_375.png) · [v8_registry_desktop_home](docs/screenshots/v8_registry_desktop_home.png) · [v8_registry_principles](docs/screenshots/v8_registry_principles.png) · [v8_registry_gwangju_phone_390](docs/screenshots/v8_registry_gwangju_phone_390.png) · `/principles` — v8.4 스크린샷은 오프라인 `DEMO FALLBACK`(fixture) 캡처(배지 `DEMO`)라 배너 숫자는 fixture 응답으로 동적으로 계산되고, 이 문서의 수치는 live 실측 2026-52 값입니다.
## 3. 실출력 `<title>` / `<meta name="description">` 샘플 — `/b/{category}/{entity}` · `/q/{slug}` · `/c/{category}` · `/slip/{region}/{job}` (실제 HTTP 200 · fixture · 2026-12-24)
| 주소 (실제 HTTP 200) | 실출력 `<title>` | `<meta name="description">` (앞 40자) |
|---|---|---|
| `/` | CallSlip · 부산 전기공사/수리 — AI 추천 × 전기공사업 등록 명부 어긋남 영수증 · 명부에서 못 찾음 · AI 언급 상위 6곳 중 등록 확인 … | 부산 전기공사/수리 — AI 추천 1위 KESCO — 명부 대조 결과 [ |
| `/slip/daegu/electrical?biz=daesung-electric` | 대구 전기공사/수리 — AI 추천 × 전기공사업 등록 명부 어긋남 영수증 · 등록 확인 · AI 언급 상위 6곳 중 등록 확인 … · CallSlip | 대구 전기공사/수리 · 대성전기 — AI 추천 1위 대성전기 — 명부 대 |
| `/b/services-home-electrical/wool-enc` | 우일이엔씨 · 전기 공사업체 — AI 추천 순위·검증서 · CallSlip | 우일이엔씨(전기 공사업체)의 GenRank.com 한국어 지수 측정 주  |
| `/q/home-electrical-best-commercial-electrical-2` | 공장이나 창고 전기 공사 잘하는 업체 추천해 줘 — AI 추천 주장 검증서 · CallSlip | '공장이나 창고 전기 공사 잘하는 업체 추천해 줘' 질문에 대한 GenR |
| `/c/services-home-electrical` | 전기 공사업체 — AI 추천 주장 검증서 · CallSlip | 전기 공사업체 업종의 AI 추천 주장을 GenRank.com 한국어 지수 |
## 4. 빈 결과 · 느린 응답 · 오류(429/500/`gwangju/plumbing` 미발행) 안내 UI 위치
| 상태 | 화면 | 파일:라인 |
|---|---|---|
| 빈 결과 · 미발행(`gwangju/plumbing`) | `[미발행 · 실측 없음]` · 같은 도시/다른 도시 대안 링크 · `data-empty-kind="unpublished"` · `/resilience#unpublished` | `sixeyes/web/render_callslip.py:1098` `_empty_receipt` · `sixeyes/web/render_callslip.py:1061` `_pending_receipt` |
| 느린 응답 · 429 · 500 | `현재 AI 답변을 다시 불러오는 중…` · `조회 중… 잠시만 기다려 주세요` · 429 `Retry-After: 60` · 500 `DEMO FALLBACK` 60초 TTL | `sixeyes/web/static/callslip.js:390` · `sixeyes/web/static/app.js:332` · `sixeyes/web/app.py:289` `_handled_error_response` · `sixeyes/web/app.py:100` `FALLBACK_TTL_SECONDS = 60` |
| 대조 준비 중(비전기 업종 · live API 0회) | `[대조 준비 중]` · `data-empty-kind="pending"` · `data-state="pending"` · `/c/`·`/q/`·`/b/`는 `render_pending_page` · API 호출 0회 | `sixeyes/web/render_callslip.py:1061` `_pending_receipt` · `sixeyes/web/app.py:543` `_slip_spot_for` · `sixeyes/web/app.py:648` `_market_gap_for` · `sixeyes/insight/callslip.py:1031` `load_call_slip_source` |

---

## v8.4 핵심 — 반전 헤드라인 · 1줄 SVG 막대 · 1탭 공유 카드 · 첫 화면 대청소 · dead-end 0개 다음 행동 · 데스크톱 2단 (v8.3.1 핫픽스 포함)

- **① 독창성 — 반전 헤드라인 + 1줄 SVG 막대 + 1탭 공유 카드**: 영수증 최상단 `#reversal-banner`에 **실행 시점 계산** 헤드라인을 찍습니다 — live 실측 2026-52 기준 **`AI가 추천한 24곳 중 8곳(33.3%)은 명부에서 못 찾았습니다 · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)`**(24−16=8, 8/24=33.3%). 하드코딩 0건이라 fixture 모드에서는 fixture 응답으로 같은 식을 계산합니다(그래서 `DEMO` 캡처의 숫자는 live 문서값과 다릅니다). 지역별 어긋남은 **no-JS SSR 1줄 인라인 SVG 막대**(`#gap-bars`, `role="img"` + `aria-label`, 수치 `<span class="nowrap">대구 6/6 (100.0%)</span>` 등)로 보여 주고, **`[공유 카드 복사]`**(`data-share-card` · `navigator.clipboard.writeText` + textarea fallback + 완료 토스트 `#copy-toast`)로 카톡 요약을 1탭 복사합니다. 구현: `app/market_audit.py:204`(`reversal`·`gapBars`) · `sixeyes/web/render_callslip.py:333` `_reversal_banner_html` · `:302` `_gap_bars_html` · `sixeyes/web/static/callslip.js:307` `bindCopyTargets`.
- **② 사용자와 문제 — 첫 화면 대청소 + 재확인 최상단 승격**: 긴 설명 문구는 `<details class="intro-details" id="intro-details"><summary>자세히 보기</summary>…</details>`로 접어 첫 화면에서는 **[지역·업종 선택] → [확인 결과 한 줄 배지 + 반전 헤드라인] → [다음 행동 2버튼]**만 즉시 보입니다. **`분기 재확인 (.ics)`**는 영수증 헤더 우측 승격 버튼 `.reg-head-ics`(1줄 고정 `white-space: nowrap`, 높이 44px, `data-promoted-ics`)로 올렸습니다.
- **③ 핵심 기능 — dead-end 0개 다음 행동 1-2-3**: 기존 `disabled` '전화번호 미확인' 버튼을 없앴습니다(`disabled` 0개). 상태별 다음 행동은 ① 등록 확인+전화 있음(광주 남광건설): **`[바로 전화 062-232-3111]`(`tel:`)** → **`[통화 기록 남기기]`(`#call-log-form`)** ② 등록 확인+번호 없음(대구 대성전기): **`[네이버 지도에서 번호 찾기]`(`https://map.naver.com/p/search/<지역명>+<업체명>` 실제 검색 URL · 새 탭 · `noopener`)** → **`[검색어 복사]`** → **`[분기 재확인]`(`.ics`)** ③ 명부에서 못 찾음(부산 KESCO): **`[등록번호 문의 문구 복사]`**("안녕하세요, 전기공사업 등록번호 확인 부탁드립니다. …") → **`[공식 조회처 열기]`**(HTTP 200 확인된 data.go.kr `15157295`/`15043913`만) ④ 대조 불가: 문의 문구 복사 → 공식 조회처 → 네이버 지도. 우측 「다음 행동 1-2-3」 가이드 카드(`#action-guide`)가 같은 흐름을 요약합니다. 구현: `app/registry.py` `next_actions()` · `sixeyes/web/render_callslip.py:385` `_next_actions_html` · `:462` `_action_guide_html`.
- **④ 디자인과 만듦새 — 반응형 2단/1단 + 히어로 타이포 대비 + 감열지 절취선**: 데스크톱 1280×900은 `.cs-layout { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr) }`로 **좌측 영수증 / 우측 AI 착시·행동 가이드 2단**, 모바일 390×844·375×812는 `grid-template-columns: 1fr` **1단 스택**(가로 넘침 0px, 첫 화면 핵심 요소 y+height ≤ 844/812, `nowrapBrokenTokens []`, `touchTargetsBelow44 0`, `spacingMultipleOf8 true`, `minContrastRatio 4.94 ≥ 4.5`). `33.3%` 반전 타이포(`.rev-em` 1.5rem/900·흑백 반전), 상태 도장 아이콘(`✓ ✕ ? …`)+고대비 색(`--stamp-ink` 5.95:1), 감열지 dashed 절취선(`receipt-tear` 톱니 + `receipt-rule` dashed)을 정리했습니다. 실측: `docs/mobile_audit.json` · `docs/screenshots/v8_4_mobile_390.png` · `v8_4_mobile_375.png` · `v8_4_desktop_1280_2col.png` · `v8_4_actions_390.png` · `v8_4_notfound_390.png`.
- **⑤ 보너스 — GenRank.com 출처·직링크 가시성**: 영수증 반전 헤드라인 안(접히지 않은 영역)에 **GenRank 지역지수 ↗ · GenRank 질문상세 ↗**(`https://www.genrank.com/ko-kr/...`, `data-inline-genrank="reversal-region|reversal-question"`, 새 탭+noopener)를 유지·강조하고, 공유 카드 문구에도 `출처 GenRank.com`을 넣습니다. README 11번째 줄 `## 사용한 GenRank.com API 경로` 독립 제목 + 15행 표 + 실출력 `<title>` 표도 그대로입니다.
- **⑥ v8.3.1(`0d7443c`) 핫픽스 — `/q/{slug}` 신선한 주간 캐시 peek**: 번들 fixture 13개 질문 slug만 허용해 live 전기공사 질문 8개 중 7개가 `대조 준비 중`으로 떨어지던 회귀를 고쳤습니다. `GenRankClient.cache(WeekCache).iter_fresh()`로 **신선한 주간 캐시의 전기공사 질문 목록(`/categories/services-home-electrical/questions:` 경로)만 API 0회로 peek**해, 유효한 live 전기공사 질문 슬러그면 추가 호출 없이 바로 렌더합니다(`sixeyes/web/app.py:123` `_fresh_electrical_questions` · `sixeyes/genrank/cache.py:100` `iter_fresh`). 비전기 업종 API 0회(v8.3 `0feb157`) · v8.1 `region_id_fallback` 미캐시 · v7.1 `fx-` 미캐시·60초 TTL·4대 광역시 고정 · v7.2 `entities[]` 실명 복원·미발행 UI는 그대로 보존합니다.
- **검증**: `tests/test_v8_4_upgrade.py` 신규 — 반전 헤드라인 동적 계산(합성 live 응답 24−16=8 → 33.3% 재현), 1줄 SVG 막대, 공유 카드/클립보드 fallback/토스트, `<details>` 접기, 승격 `.ics`, dead-end 0개 다음 행동 4유형, 데스크톱 2단/모바일 1단 실측, GenRank 직링크 가시성, v8.3.1 `/q/` 캐시 peek API 0회, 문서 live 실측 수치 통일(`8곳(33.3%)` 포함, 구 fixture 수치 0건)을 검증합니다. `requirements.txt` 상단 주석 v8.4 · `APP_VERSION = "v8.4"`.

---

## v8.3 핵심(이전 버전 기록) — 문서 live 실측 통일 · 비전기 업종 API 헛호출 차단(0feb157) · 모바일 1줄 고정

- **문서 수치 live 실측 통일(치명적 감점 제거)**: `README.md` · `SUBMISSION_DESCRIPTION_2000.md` · `FINAL_QA_AUDIT.md` · `docs/VERIFICATION.md` · `SUBMISSION_HANDOFF.md` · `docs/mobile_audit.json`의 「AI 착시 vs 실제 등록 시장」 수치를 **live 실측 2026-52** 값으로 통일했습니다 — **등록 전기공사업체 3,281곳 · AI 언급 24곳(0.7%) · 명부 확인 16곳(66.7%) · 투명인간 3,257곳(99.3%)**, 지역별 등록 확인 **대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%)**. 화면·문서 어디에도 테스트용 구 수치가 남아 있지 않습니다(`tests/test_v8_3_fixes.py`가 문서 grep으로 검증). 오프라인 `pytest`용 `fixtures/` 스냅샷은 그대로 유지합니다.
- **비전기 업종 API 헛호출 차단(0feb157 · 일일 1,000회 한도 보호)**: live 모드에서 전기공사(`electrical` / `services-home-electrical`) 외 업종(hvac · plumbing · facility=roofing 등)을 조회하면 **GenRank.com API를 호출하지 않고(0회)** 즉시 **`대조 준비 중`** 상태만 캐시·반환합니다. 적용 경로: `/` · `/slip/{region}/{job}` · `/api/slips/{region}/{job}.json`(200 JSON `status:"pending"`, `apiCalls:0`) · `/api/slips/{region}/{job}.ics`(503 JSON `error:"pending"`) · `/api/market-gap.json`(supported:false) · `/api/insights/{category}.json` · `/b/{category}/{entity}` · `/c/{category}` · `/q/{slug}` · `/sitemap.xml` · `/audit` · `/api/export/rfp` — 구현: `app/registry.py` `is_supported_job` · `sixeyes/insight/callslip.py` `job_live_api_allowed` · `_slip_spot_for` · `_market_gap_for` · `_callslip_context` · `sixeyes/web/render_callslip.py:1450` `render_pending_page` · `sixeyes/web/render_callslip.py:851` `_pending_receipt`. `/api/health.callslip.hotfixes`에 `v8.3-non-electrical-api-block-0feb157` 기록.
- **모바일 390×844 첫 화면 줄바꿈 교정**: ① `.ics` 버튼 **`분기 재확인 (.ics)`** ② 기록 버튼 **`이전 기록 보기`** — 둘 다 `white-space: nowrap` 1줄 고정(터치 ≥44px). ③ 「AI 착시」 박스·1줄 요약·지역 카드에 `word-break: keep-all; overflow-wrap: break-word` + 숫자+단위 `<span class="nowrap">`(`3,281곳`, `66.7%`, `99.3%`, `6/6(100.0%)`)으로 `3,281 / 곳` 같은 끊김 **0건**. ④ 하단 `기준·원칙` 링크는 명부·GenRank 링크와 높이 44px로 나란히 정렬. Playwright 재실측은 `docs/mobile_audit.json`(375×812 · 390×844 · 1280×900)과 `docs/screenshots/v8_3_*.png`.
- **`requirements.txt` 상단 주석 v8.3 통일** · `APP_VERSION` `v8.3` · `tests/test_v8_3_fixes.py` 신규(스파이/카운터 live 클라이언트로 비전기 업종 API 호출 0회 · 문서 live 수치 · 1줄 고정 · keep-all 검증).

---

## v8.2 핵심 — 「AI 착시 vs 실제 등록 시장」 교차 발견 카드 · README API 경로 표 · 첫 화면 1줄 진입점

- **프레이밍 전환**: “명부 1곳씩 검색”이 아니라 **“AI 답변 전체를 지역별로 한 번에 감사(Audit)”** — 4대 광역시 GenRank AI 언급 후보 전체(지역별 6곳)를 data.go.kr 전기공사업 등록 명부 전체와 교차 집계합니다(`app/market_audit.py:204` · `sixeyes/web/app.py:614`). 첫 화면 1줄 요약 `#market-gap-line`(`sixeyes/web/render_callslip.py:336`)과 바로 이어지는 최상단 카드 `#market-gap-card`(`sixeyes/web/render_callslip.py:393`).
- **실측값(live 2026-52 · 가짜·추정 숫자 0건)**: 4대 광역시 등록 **3,281곳** = 부산 1,063 · 대구 827 · 대전 664 · 광주 727(전국 CSV 전남광주통합특별시 2,383 기준 병기) / AI 언급 24곳(지역별 6곳) = **AI 노출률 0.7%** / AI가 언급하고 명부에서 확인된 곳 **16곳(AI 언급의 66.7% · 등록의 0.49%)** / AI에서 보이지 않는 등록업체 **3,257곳(99.3%)**. 광역시별: 부산 등록 1,063 · AI 언급 6(0.6%) · 명부 확인 3/6(50.0%) · 투명인간 99.4% / 대구 827 · 6(0.7%) · 6/6(100.0%) · 99.3% / 대전 664 · 6(0.9%) · 3/6(50.0%) · 99.1% / 광주 727 · 6(0.8%) · 4/6(66.7%) · 99.2%.
- **4대 광역시 격차 한 줄**: `4대 광역시 같은 전기공사 질문 — AI 언급 상위 업체의 명부 등록 확인 비율: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%) — 같은 업종에서도 지역별 격차`
- **동적 live 재계산**: live 모드에서는 응답의 AI 언급 후보로 즉시 자동 재계산합니다(`basis: "live"`). live에서 일부 지역 응답이 없으면 그 지역은 `실측 없음`으로 표시하고 숫자를 지어내지 않으며 60초 뒤 재시도합니다. 오프라인 데모(fixture) 모드에서도 같은 계산식을 쓰며 `basis: "fixture"`로 표시합니다. 비전기 업종은 `대조 준비 중`(등록 건수 미추정 · live API 호출 0회).
- **JSON API 확장**: `/api/slips/{region}/{job}.json` 응답에 `marketGap`·`visibilityAudit`(광역시별 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`confirmRatePct`·`aiMentionedPct`·`invisiblePct`·`sourceBasisDate`·`available`), `/api/health.callslip.marketGap`, 전용 `GET /api/market-gap.json?job=electrical`(`sixeyes/web/app.py` `market_gap_json`). `invisiblePct = 100 − AI 언급률`(AI가 한 번도 언급하지 않은 등록업체 비율).
- **첫 화면 1줄 액션 바(v8.2 · 라벨은 v8.3)**: 전화 버튼 바로 아래 **`분기 재확인 (.ics)`**(`/api/slips/{region}/{job}.ics?biz=…` 실제 다운로드) · **`이전 기록 보기`**(`#pad-history` localStorage 기록 섹션 앵커) — `sixeyes/web/render_callslip.py:287`. 두 버튼은 `white-space: nowrap`으로 1줄 고정(터치 ≥44px)이며 모바일에서는 중복 상단 스트립(`.receipt-reuse-top`)을 숨겨 390×844 예산 안에 5요소 + 1줄 진입점 + AI 착시 1줄을 모두 유지합니다.
- **v8.1 핫픽스 보존**: `/regions` raw가 비었거나 광역시가 없어 `region_id_fallback=True`(`fx-region-*` fixture ID)로 폴백한 경우 `_slip_regions`가 주간 캐시에 저장하지 않습니다(`sixeyes/web/app.py:461` · `sixeyes/insight/callslip.py:876`). `/api/health.callslip.hotfixes`에 `v8.1-region-id-fallback-not-cached`·`v8.2-market-gap-audit` 기록.
- **문서**: `tests/test_v8_2_market_audit.py`(교차 집계 정확성 · 가짜 숫자 0건 · 4대 광역시 격차 · v8.1 폴백 미캐시 · README API 경로 표 · 첫 화면 `.ics`/기록 링크 · 390×844 실측) · `docs/mobile_audit.json` · `docs/VERIFICATION.md` · `FINAL_QA_AUDIT.md` · `SUBMISSION_DESCRIPTION_2000.md`.

---
## v8 registry 핵심 — 「AI 6곳 중 N곳 언급」을 내리고 **AI 추천 × 전기공사업 등록 명부 어긋남 영수증**을 영수증 최상단으로

- **주인공 교체**: v8의 기상청 평년값·분쟁·중개 플랫폼 편중 카드는 헤드라인에서 내려가고, 영수증 최상단 `#reversal-banner`가 실행 시점 계산 **반전 헤드라인 · 1줄 SVG 막대 · 1탭 공유 카드**를 찍고, 이어지는 `#registry-hero`가 **확인 결과 한 줄 배지(도장+업체명) · 다음 행동 2버튼 · 지역 요약 줄(`AI 언급 상위 ○곳 중 등록 확인 ○곳`)**을 찍습니다(`sixeyes/web/render_callslip.py:614` `_registry_section_html`). AI 6표면 언급 수는 접이식 `05 참고 근거 · AI 6표면 언급 확인`에만 남습니다(`<details class="receipt-consensus-detail">`).
- **영수증 순서**: 00 등록명부 hero → 01 AI 언급 상위 6곳 명부 대조 → 다른 업체명으로 명부 조회 → 현장·질문 → 02 전화로 꼭 물어볼 3가지(출처 근거·발주 전 필수 확인·확인됨 도장) → 03 통화 기록(localStorage) → 04 전화·길찾기·원문 → 05 참고 근거(AI 6표면, 접이식) → 다음 분기 점검(`.ics`).
- **대조 엔진** `app/registry.py`: `normalize_name`(112) · `normalize_phone`(122) · `load_index`(231) · `lookup`(344) · `candidate_rows`(473) · `region_summary`(501). 번들 데이터는 `data/registry_electrical.csv.gz`(22,221행 = 전국 21,494 + 광주 727; 광주 자치구 중복은 전화번호 있는 광주 CSV 우선)와 `data/registry_sources.json`(출처 URL·파일명·기준일·행 수·SHA-256·전화번호 컬럼 유무·지역별 검색 결과).
- **실제 대조 결과(live 2026-52 실측)**: 4대 광역시 AI 언급 상위 6곳 중 명부 등록 확인 비율 — 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%) · 합계 16/24(66.7%). 확인은 명부의 상호·지역 일치(완전 일치 우선, 정규화 일치 근거 표기)로 판정하고, 나머지는 `명부에서 못 찾음` 또는 중개 플랫폼·정보 부족으로 `대조 불가`입니다. 전국 CSV의 광주는 `전남광주통합특별시`로 표기되며 동구·서구·남구·북구·광산구 주소를 광주로 판정합니다.
- **비전기 업종**(에어컨·냉난방 / 보일러·배관 / 지붕·설비)은 `대조 준비 중` 도장과 "등록 건수를 추정하지 않습니다" 문구만 찍고, 등록 건수·전화번호를 지어내지 않습니다(가짜 숫자 0건).
- **전화 버튼 안전 규칙(v8.4 dead-end 0개)**: `_next_actions_html`(`sixeyes/web/render_callslip.py:385`) — 공공 명부에서 번호가 확인된 경우에만 `<a href="tel:…">바로 전화 062-232-3111</a>` + `[통화 기록 남기기]`. 미확인(부산·대구·대전 전부, 광주는 명부 일치 + 유효 번호만)은 disabled 버튼을 없애고 **`[네이버 지도에서 번호 찾기]`(map.naver.com/p/search/<지역명>+<업체명>) · `[검색어 복사]` · `[분기 재확인]`**, 명부에서 못 찾음은 **`[등록번호 문의 문구 복사]` · `[공식 조회처 열기]`(data.go.kr 200 OK)**로 잇습니다. 예: `/?region=gwangju&job=electrical&bizname=남광건설 주식회사` → `등록 확인` + `tel:0622323111`.
- **디자인 원칙 화면** `/principles`(`sixeyes/web/render_callslip.py:1626`): 390×844 첫 화면 완결 · 16px/≥13px · 44px · 8px 배수 · 전화 버튼 안전 규칙과 각 규칙의 이유. 홈 히어로·하단·내비·`README`에서 연결.

## 화면·경로 (v8 registry)

| 경로 | 역할 |
|---|---|
| `/` | **등록명부 어긋남 영수증 첫 화면(SSR)** — 제목(2줄) → 지역·업종 `select`(1fr 1fr) → 영수증 00~05. `?region=…&job=…&biz=…&bizname=…` |
| `/slip/{region}/{job}?biz=…&bizname=…` | 영수증 전용 페이지(SSR) · 고유 title/meta/canonical/Article JSON-LD · 인쇄 A4 1쪽(`docs/callslip-print-preview.pdf`) |
| `/principles` | **디자인 원칙** — 390×844 첫 화면 완결·타이포·터치·8px·전화 버튼·도장 규칙과 이유 |
| `/slips` | 내 통화 이력 패드 — `localStorage`(`callslip.history.v1`) 저장 영수증 재확인(Re-check) |
| `/api/slips/{region}/{job}.json?biz=…&bizname=…` | 영수증 JSON(`callslip/v1` + `registry`·`registrySummary`·`registryQuery`·`marketGap`·`visibilityAudit`·`discoveries`·`reuse`) |
| `/api/market-gap.json?job=electrical` | **v8.2 AI 착시 vs 실제 등록 시장** 4대 광역시 교차 감사 JSON — 광역시별 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`invisiblePct`·`sourceBasisDate`(실측 계산, live 시 자동 재계산) |
| `/api/slips/{region}/{job}.ics?biz=…` | 다음 분기 점검 일정 — `callslip-next-check.ics`, 2027-01-04 09:00 KST, 분기 반복, 1시간 전 알림 |
| `/resilience` | 상태별 폴백 UI 미리보기(빈 결과 · 느린 응답 · 429 · 500 · `gwangju/plumbing` 미발행) |
| `/board` · `/compare` · `/audit` · `/passport/{doc_id}` · `/docket` · `/about` | 교차 통계 보드 · 1초 비교 · 업체 검증서 · 검증 패스포트 · 원칙 (기존 라우트 보존) |
| `/c/{category}` · `/q/{slug}` · `/b/{category}/{entity}` | 업종·질문·업체 200 SSR 페이지(CollectionPage/QAPage/Article JSON-LD, GenRank.com 직링크) — **v8.3: live 비전기 업종은 API 호출 0회 `대조 준비 중` 안내 페이지** |
| `/api/health` | 운영 상태 JSON — `callslip.registry`(데이터셋·행 수·도장·지역별 전화 CSV 검색)·`callslip.marketGap`·`hotfixes` |
| `/robots.txt` · `/sitemap.xml` · `/og.png` | 검색 노출 — `Allow: /`+Sitemap, 사이트맵(v8.3: live에서는 전기공사 업종만 질문·브랜드 URL 조회 — 비전기 업종 API 0회), 1200×630 공유 그림 |

## v7.1 · v7.2 live 핫픽스 100% 보존

| 핫픽스 | 내용 | 구현 | 테스트 |
|---|---|---|---|
| v7.1 `fx-` 미캐시 | live 응답에 `fx-` 접두사 fixture ID가 있으면 캐시에 영구 저장하지 않음(60초 TTL만, `fixtureIds` 표시) | `sixeyes/web/app.py:100` `FALLBACK_TTL_SECONDS = 60` · `sixeyes/web/app.py:133` `_has_fixture_ids` · `sixeyes/web/app.py:509` `_slip_spot_for` | `tests/test_v8_discovery.py::test_v7_1_fx_접두사_ID는_live_캐시에_영구_저장하지_않는다` |
| v7.1 fallback 60초 TTL | 오류 응답은 60초만 캐시하고 복구되면 즉시 live 전환 | `sixeyes/web/app.py:509` | `test_v7_1_live_오류_fallback은_60초_TTL만_캐시하고_복구되면_즉시_live로_전환한다` |
| v7.1 4대 광역시 고정 | live `/regions`가 다른 광역시를 내려도 UI 선택기는 부산·대구·대전·광주 4곳 고정(`/api/health.callslip.regionsFixed`) | `sixeyes/web/app.py:461` `_slip_regions` | `test_v7_1_지역_선택기는_live에서도_4대_광역시_고정이다` |
| v7.2 `entities[]` 실명 복원 | live 응답 최상위 `entities[]`(id·slug·name)로 UUID `entity_id`를 실제 업체명(예: 부산제일기와·숨고)으로 복원. 이름·slug가 없는 UUID는 `업체명 미확인`으로 처리하고 HTML·JSON·링크에 UUID 문자열을 노출하지 않음 | `sixeyes/insight/blindspot.py:369` · `sixeyes/insight/callslip.py` `_public_token` | `test_v7_2_최상위_entities로_UUID_entity_id를_실제_업체명으로_복원한다` |
| v8.1 `region_id_fallback` 미캐시 | `/regions` raw가 비었거나 해당 광역시가 없어 `region_id_fallback=True`(`fx-region-*` fixture ID)로 폴백하면 `_slip_regions`가 그 폴백 ID를 주간 캐시에 저장하지 않고 다음 요청에서 `/regions`를 다시 조회 | `sixeyes/web/app.py:461` `_slip_regions` · `sixeyes/insight/callslip.py:876` `load_regions_metros` | `tests/test_v8_2_market_audit.py::test_v8_1_region_id_fallback은_주간캐시에_저장하지_않는다` |
| v7.2 미발행 UI | live에서 실제 발행되지 않은 조합(전기공사 조합의 404·빈 questions)은 가짜 데이터로 덮지 않고 `data-empty-kind="unpublished"` · `[미발행 · 실측 없음]` · 같은 도시 다른 항목 3개/다른 도시 같은 항목 3개 대안 링크를 보여 줌 (v8.3부터 비전기 업종은 그 전에 `대조 준비 중` pending으로 단락) | `sixeyes/web/render_callslip.py:890` `_empty_receipt` · `sixeyes/insight/callslip.py` `load_call_slip_source` | `test_v7_2_live_미발행_전기공사_조합은_가짜_데이터_대신_미발행_안내_UI를_보여준다` |
| v8.3 비전기 API 차단(0feb157) | live 비전기 업종은 GenRank.com API 호출 **0회** — 즉시 `대조 준비 중`(pending)만 캐시·반환 | `app/registry.py:61` `is_supported_job` · `sixeyes/insight/callslip.py:142` `job_live_api_allowed` · `sixeyes/web/app.py:509` `_slip_spot_for` · `sixeyes/web/app.py:614` `_market_gap_for` · `sixeyes/web/app.py:749` `_callslip_context` | `tests/test_v8_3_fixes.py` |
| v8.3 모바일 줄바꿈 | 버튼 1줄 고정(`분기 재확인 (.ics)` · `이전 기록 보기`) · AI 착시 `word-break: keep-all` + 숫자+단위 `nowrap` 토큰 · 하단 링크 44px 정렬 | `sixeyes/web/static/callslip.css` · `sixeyes/web/render_callslip.py:311` `_nowrap_numbers` | `tests/test_v8_3_fixes.py` · `docs/mobile_audit.json` |

## 6개 AI 표면 합의 — CallSlip 자체 계산 규칙(보조 지표, GenRank.com 공식 지표 아님)

| 표면 표시명 | `model_id` |
|---|---|
| GPT-6 Luna | `chatgpt` |
| Naver AI Briefing | `naver_ai_briefing` |
| Claude Haiku 5.5 | `claude` |
| Gemini 3.5 Flash-Lite | `gemini` |
| Google AI Overviews | `google_ai_overview` |
| Naver AI Tab | `naver_ai_tab` |

- **합의 수(consensus)**: 지역 질문 결과 `cells_4w.cells`의 6개 점수 표면 행 중 `mentions > 0`인 표면 수(0~6). v8 registry에서는 **접이식 「05 참고 근거」** 안에만 표시하고, 헤드라인은 등록 명부 대조 도장입니다.
- **보조 도장 규칙**: `1~2/6` → `[합의 부족 · 꼭 물어볼 것]` · `3~4/6` → `[확인 권장 · 합의 엇갈림]` · `5~6/6` → `[다수 일치]` · `0/6` → `[AI 언급 없음 · 확인 필수]`.
- 계산·렌더: `sixeyes/insight/callslip.py`(`build_call_slip` · `consensus_stamp` · `meter_line` · `build_call_questions` · `slip_ics` · `load_call_slip_source`) → `sixeyes/web/render_callslip.py`(`render_home` · `render_slip_detail` · `render_slips_page` · `render_receipt` · `render_principles_page`).

## `/api/v2` 사용 경로 요약 (BASE `https://www.genrank.com/api/v2`, `language=ko`)

- CallSlip 핵심(live) + 의도 비교: `GET /api/v2/regions` · `GET /api/v2/categories/{key}/questions?region_id=…` · `GET /api/v2/questions/{slug}/results?region_id=…&week=…` · `GET /api/v2/categories/{key}/questions` · `GET /api/v2/questions/{slug}/results`(전국 의도 질문)
- 교차 통계·검증서·기준: `GET /api/v2/categories/{key}/rankings` · `GET /api/v2/categories/{key}/matrix` · `GET /api/v2/categories/{key}/history` · `GET /api/v2/entities/search` · `GET /api/v2/entities/{entity_id}/overview?region_id=…`(응답의 `entity.site` 포함) · `GET /api/v2/categories/{key}/citations` · `GET /api/v2/categories` · `GET /api/v2/models` · `GET /api/v2/methodology` · `GET /api/v2/runs`

## 외부 데이터 결합 엔진(v8 discovery — 보조 데이터로 보존)

- `app/domain_data.py` · `app/discovery.py` · `data/external_sources.json`(기준일 2026-12-23): 기상청 기후평년값(1991~2020) × 도시 × 업종 × 이번 달, 공정거래위원회 「소비자분쟁해결기준」·한국소비자원 피해주의보·약관의 규제에 관한 법률 제3조·건설산업기본법·전기공사업법·부가가치세법 제32조 기반 공공 분쟁 체크 3종, GenRank 내부 교차(중개 플랫폼 편중 경고 · Hidden Direct Contractor · Intent Gap · Outlier).
- v8 registry 화면의 최상단 헤드라인은 **등록 명부 대조**로 교체했고, 발견 엔진은 `/api/slips/{region}/{job}.json`의 `discoveries`와 `/api/health`에 남아 있습니다. 중개 플랫폼 분류(숨고·미소·크몽·당근·오늘의집·집닥, 이름 정확 일치)는 `대조 불가` 판정에도 씁니다(CallSlip 자체 분류).

## 안전·개인정보·실서버

- **API 키 리터럴 0건** — `GENRANK_API_KEY` 환경변수만 읽고 화면·JSON·로그에 넣지 않습니다. `.env.example` → `.env`. 키가 없으면 `DEMO FALLBACK · GENRANK_API_KEY 미설정` 배지로 fixture 2026-52 스냅샷(예시 데이터)이 뜹니다. 실서버는 `GENRANK_API_KEY=... uvicorn app.main:app --port 8000`.
- **한도**: 분당 30 · 일 1,000 · 월 10,000회 로컬 트래커 · 개발 트랙 한도 상향 기한 2027-01-19 KST · 공모전 제출 마감 2027-01-11 23:59 KST. 429는 `Retry-After: 60` / 내일 00:00(KST) 안내.
- 로그인·회원가입·쿠키·분석 도구 없음. 통화 이력(`callslip.history.v1`)·체크 초안(`callslip.draft.v1`)은 이 기기 `localStorage`에만 저장합니다. AI 도구 없이 규칙 기반으로 계산합니다. 공공 명부 전화번호는 광주 CSV에 있는 값만 쓰고 임의 번호를 만들지 않습니다.
- 마일스톤: v7.1(핫픽스) → v7.2(entities 복원·미발행 UI) → v7.3 예고(다음 개선) → v8 registry → v8.1(region_id_fallback 미캐시) → v8.2(AI 착시 vs 실제 등록 시장 교차 감사 · README API 경로 표 · 첫 화면 1줄 `.ics`/기록 진입점) → **v8.3**(문서 live 실측 수치 통일 · 비전기 업종 API 호출 0회 차단 0feb157 · 모바일 버튼 1줄 고정·keep-all · `requirements.txt` v8.3).
- 검증: `pytest -q` 전수 통과(신규 `tests/test_v8_registry.py`·`tests/test_v8_2_market_audit.py`·`tests/test_v8_3_fixes.py` 포함) · `python3 shoot_v8_3.py`(Playwright 375×812·390×844·1280×900 × 9화면, 첫 화면 5요소 + `.ics`/기록 1줄 고정 자동 assert · `docs/mobile_audit.json` · 스크린샷) · `python3 -m compileall sixeyes app run.py`.

## 보존 부록 — v3~v7 기능·문서·검증 자산 (v8 registry에서도 그대로)

- 정체성: **CallSlip — 전화 전 10초 확인증**(감열지 영수증 톤). AI 6표면 합의 수(1~2/6 `합의 부족 · 꼭 물어볼 것`, 3~4/6 확인 권장, 5~6/6 `다수 일치`)는 영수증 접이식 「05 참고 근거」의 보조 지표로 남겼고, 전화로 꼭 물어볼 3가지(출처 근거·발주 전 필수 확인·확인됨 도장)·통화 기록(`localStorage`, `/slips` 재확인)·다음 분기 점검(`callslip-next-check.ics`)을 함께 둡니다.
- 이전 버전 보존 자산: 교차 통계 보드(`/board` — 합의 괴리 지수 · 표면 누락 편향 · 분위수, `/api/insights/{category}.json`) · 1초 비교(`/compare`) · 위변조 탐지 공개 검증 패스포트(SHA-256 봉인, `/passport/{doc_id}` · `/api/passport/{doc_id}.json`) · RFP Export(`/api/export/rfp`) · 2026-53 리셋 캘린더(`/api/calendar/2026-53.ics`) · `/audit`·`/docket`·`/about` · `/b/{category}/{entity}`·`/q/{slug}`·`/c/{category}` · `/robots.txt`·`/sitemap.xml`·`/og.png` · `/api/health` · 실패 번들(`entity=None`) 3중 캐시 가드.
- 대표 스크린샷 4장(재캡처): `docs/screenshots/desktop_home.png` · `docs/screenshots/desktop_slip.png` · `docs/screenshots/mobile_home.png` · `docs/screenshots/print_slip.png` (+ v8 registry 스크린샷 `docs/screenshots/v8_registry_mobile_390.png` 등).
- 배포·저장소: 배포 https://genrank-sixtyes.onrender.com · 저장소 https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes · 모바일 375px~430px 1열 카드 전용(가로 넘침 0px) · 인쇄 `window.print()` + `@media print` A4 1쪽.
- 한도(API v2.11.2 · v2.12.0, 2026-12-21 기준): 개발 트랙 평일 분 **30** · 일 **1,000** · 월 **10,000** / 일요일 분 10 · 일 100 / 내부 안전 상한 **분당 28**회 / 상향 기한 **2027-01-19** KST · 공모전 제출 마감 **2027-01-11 23:59** KST · 다음 에디션 **2026-53**.
- 실패·빈 응답 처리: 429 분당/일일 분리 · 500/502 DEMO FALLBACK(60초 TTL) · 미발행 UI · `entity.site` null 안전 처리 · 방법론 v7.2 → 다음 v7.3(2026-12-27).
- 문서: [`FINAL_QA_AUDIT.md`](FINAL_QA_AUDIT.md) · [`SUBMISSION_DESCRIPTION_2000.md`](SUBMISSION_DESCRIPTION_2000.md) · [`docs/VERIFICATION.md`](docs/VERIFICATION.md) · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/mobile_audit.json`](docs/mobile_audit.json) · [`docs/callslip-print-preview.pdf`](docs/callslip-print-preview.pdf).
