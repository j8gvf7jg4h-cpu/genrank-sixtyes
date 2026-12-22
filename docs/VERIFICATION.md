# VERIFICATION — 빌드·테스트·런타임·시각 검수 결과 (v5)

검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · FastAPI 0.168.1 · Pydantic 2.14.4 · httpx 0.29.0 · uvicorn 0.58.0 · Playwright 1.66.0(Chromium headless)
검증 일시: 2026-12-23 KST · API 키 없이 fixture 모드(키 리터럴 0건은 테스트로 확인) · 기반 커밋 `37f5824` + v4 패치 + **v5 패치**

## 1. 자동 테스트 — `pytest -q`

```
342 passed, 1 warning in 2.80s
```

- 수집된 테스트: **342건 전원 통과** = 기존 302건(v3.1 9 + v3 18 + v4 22 + 기존 271) + **v5 신규 40건**
- 경고 1건은 Starlette TestClient가 httpx 대신 httpx2 설치를 권하는 비기능 경고(`StarletteDeprecationWarning`)이며 동작과 무관합니다.
- 실행: `/workspace/.venv/bin/python -m pytest -q -p no:cacheprovider` (Python 3.12.16 · pytest 9.2.0) · 클린 압축 해제본에서도 재실행 확인(§6)

### 파일별 테스트 구성

| 파일 | 무엇을 검증하나 | 건수 |
|---|---|---|
| `tests/test_v5_patch.py` | **v5 회귀 40건**: ① 첫 HTML 3대 대표 제품·실측 맞대결 수치(18/24·2/192·22/192·38/192·D 5.8/21.1/61.3/0.0·구글 AI 개요 0/32)·균열 지수 20.0·경보 2·주의 1·확산 2·교차 통계 타일·스택 바 6개·누락 표 6/10·7/320 ② 인라인 SVG 레이더 6축·게이지·스파크라인 ③ 순수 지표(엔트로피·괴리·분위수·신호 임계값)와 fixture 실측 계산 ④ `/api/insights` ⑤ 패스포트 결정성(조회 시각·입력 표기 무관)·정규 JSON 해시 일치·`h` 일치/불일치/없음·JSON API·404 noindex·`/audit` 봉인 동일 ⑥ RFP md/json Export(|근거표|·봉인 64자·직링크·첨부 파일명·400/404) ⑦ `.ics`(DTSTART `20261226T153000Z`·VALARM·UID·404) ⑧ `/board`·`/resilience`·sitemap ⑨ 빈 상태·429 분당/일일 분리·5xx 재시도 카드·마지막 정상 스냅샷 ⑩ **실패 번들 캐시 방지**(판별·`_remember_example`·프리워밍 0·복구 후 정상·빈 상태 안내) ⑪ 워치리스트·패스포트 JS(외부 통신 0) ⑫ 차트 빌더 순수 SVG·스크립트 0 ⑬ README·제출 설명(≤2,000자) | 40 |
| `tests/test_v4_patch.py` | v4 회귀 22건(첫 HTML 샘플 카드·직링크·2단 배치·후속 조치·375~768 CSS·스크린샷·README·v3.1 한글 slug·`.env` 분리) | 22 |
| `tests/test_v3_1_korean_slugs.py` | v3.1 핫픽스 9건(한글 slug 인코딩·`assume_token`·sound 단일 후보 404) | 9 |
| `tests/test_v3_patch.py` | v3 회귀 18건(`MINUTE_CAP` 429·프리워밍·검색 노출·렌더 버그·디자인·README) | 18 |
| `tests/test_web.py` | 첫 화면·예시 3개·검증서·후보 선택·조건 질문·이카운트·400/404/429/503·XSS·경로 주입·health·대장·원칙·정적·검색 메타 | 24 |
| `tests/test_security.py` | 키 리터럴 0건, 정적 파일 키·Authorization 없음, `.env.example`, `.gitignore`, 개인정보·금지 문구 0건, HTTP 호출은 client.py 한 곳, 렌더러 원시 주입 없음 | 11 |
| `tests/test_docs_and_packaging.py` | 필수 파일·README 요구 내용·한도 표기·`.env.example`·의존성·quirks·실서버 가이드 | 7 |
| (기존) `test_config_quota`·`test_quirks`·`test_live_fixes_v2`·`test_entity_site`·`test_fixture_validation`·`test_verdict`·`test_history_surface_fit`·`test_sources`·`test_cache`·`test_client`·`test_bundle`·`test_live_integration` | 한도·quirks·2026-52 실측·판정·캐시·클라이언트·번들·live 통합 | 211 |

## 2. 빌드·런타임 점검 (fixture 모드, uvicorn)

실행: `uvicorn sixeyes.web.app:app --factory --host 127.0.0.1 --port 8793`

| 점검 | 결과 |
|---|---|
| `python -m compileall -q sixeyes run.py` | 통과(오류 0) |
| `GET /` | `200`, **73,316 B** — 히어로(배지·H1·1줄 설명·**v5 대표 제품 3종** 링크·예시 3버튼) → 2단 `.top-grid`(입력 폼 + **2026-52 / v7.2 실측 샘플 검증서 카드**: 봉인 배지 `4c981c8f06d6f468…5aa5`·근거표·AI 6곳 합의 18/24·합의 6/6·레이더 SVG·RFP/.ics/워치 버튼·후속 조치) → `#diff-board` → `#consensus-radar` → `#data-indices` → `#passport` → `#watchlist` → `#state-fallbacks` → 접이식 차별점. `<svg>` 24개, genrank.com 직링크 **15개**, `data-seal` 64자 해시 |
| `GET /board` | `200`, **46,292 B** — 맞대결 Diff·균열 레이더(상위 10곳 전체 스캔 표)·교차 통계·패스포트 카드·폴백 스트립, canonical `/board` |
| `GET /resilience` | `200`, **8,704 B** — `data-state` 6종(empty·cold-start·rate-limit-minute·rate-limit-day·server-error·cache-guard) |
| `GET /passport/YS-2026-12-20-services-home-electrical-hanra-electric?claim=regional_1st&region=…` | `200`, **9,907 B** — 정규 JSON·다시 계산한 봉인(64자)·`data-verification`(h 없음 → `none`) |
| `GET /audit` 예시 1 (한라전기·포항시·지역 1위) | `200`, **30,132 B** — "조건부", `62.8999`, `18/24`, 근거표, 괴리 지수 `0.0`·누락 표면 없음·분위수 포항 상위 1.9%, 봉인 배지·`/passport` 링크, 후속 조치·`.ics`, RFP Export 버튼, genrank.com 직링크 **25개** |
| `GET /audit` 예시 2 (우일이엔씨·전국 1위) | `200`, **30,934 B** — "뒷받침되지 않음", "전국 3위/188곳", `68.6598`, `7/24`·`합의 4/6곳`, 괴리 지수 `21.1`, 누락 표면 `구글 AI 개요`, 패스포트 `…wool-enc` |
| `GET /audit` 예시 3 (없는 업체) | `200`, **21,797 B** — "확인 불가", `data-state="empty"` 빈 상태 카드 + 예시 1·2 바로가기, 질문 수 0개 |
| `GET /b/services-home-electrical/hanra-electric` | `200`, **10,183 B** — 브랜드 SSR(직링크·canonical 유지) |
| `GET /c/services-home-electrical` · `/q/home-electrical-best-commercial-electrical-2` | `200`, **6,168 B** · **4,366 B** |
| `GET /about` · `/docket` | `200`, **7,246 B** · **3,946 B** — 고유 meta description |
| `GET /robots.txt` | `200` **81 B** — `Allow: /`, `Sitemap: …/sitemap.xml` |
| `GET /sitemap.xml` | `200`, **14,304 B** — **119 URL · 119 `<lastmod>2026-12-20</lastmod>`** (`/board`·`/resilience`·`/passport/…hanra-electric` 추가) |
| `GET /og.png` | `200` image/png, **64,470 B** (`/static/og.png`도 200) |
| `GET /api/health` | `200` JSON **894 B** — `appVersion:"v5"`, `prewarmedExamples:3`, `insightsCache:1`, `passport:{schema,algorithm}`, `calendar:{nextEdition:"2026-53"}`, `edition:"2026-52"`, `methodologyVersion:"7.2"` |
| `GET /api/insights/services-home-electrical.json` | `200` **7,014 B** — `indices:{meanDivergence:15.2, fractureIndex:20.0, fractureCount:2, watchCount:1, risingCount:2, stableCount:5}`, 구글 AI 개요 `zeroCount:6`·`rate:0.0219` |
| `GET /api/passport/…hanra-electric.json?claim=regional_1st&region=…` | `200` **3,294 B** — `seal` 64자, `canonical_json`, `payload`, `verification:"none"` |
| `GET /api/export/rfp?…&format=md` | `200` text/markdown **3,643 B** — `Content-Disposition: attachment; filename="sixeyes-rfp-2026-52-services-home-electrical-hanra-electric.md"`, 봉인·근거 5칸·표면 표·직링크 |
| `GET /api/calendar/2026-53.ics` | `200` text/calendar **815 B** — `DTSTART:20261226T153000Z`, `DTEND:20261226T154500Z`, `SUMMARY:여섯눈 · GenRank 2026-53 에디션 재확인`, `VALARM TRIGGER:-PT15M` |
| `GET /static/style.css` · `/static/app.js` | `200` **24,801 B** · **14,677 B** (외부 통신 없음) |
| `GET /audit?category=없는값` | `404`, `<meta name="robots" content="noindex">`, canonical 없음 |

## 3. 스크린샷 시각 검수 (Playwright 1.66.0 · Chromium headless, 375×812 / 1280×800)

캡처 위치: [`docs/screenshots/`](screenshots/) — **25장 · 합계 약 5.0 MB** (모두 이 패키지의 v5 코드를 직접 캡처)

| 파일 | 크기 | 시각 검수 결과 |
|---|---|---|
| [`home_1280x800_desktop.png`](screenshots/home_1280x800_desktop.png) | 160,468 B | 히어로(배지·H1·1줄 설명·**v5 대표 제품 3종** 링크·예시 3버튼) 아래 왼쪽 입력 폼 + 오른쪽 샘플 검증서 카드(판정 배지 "조건부"·**SHA-256 봉인 배지**·주장 vs 실측 근거표 첫 행)가 above the fold. 가로 넘침 없음(`scrollWidth 1280 = innerWidth 1280`) |
| [`home_375x812_mobile.png`](screenshots/home_375x812_mobile.png) | 66,330 B | 375px에서 헤더·히어로·대표 제품 링크·예시 3버튼·업체 이름 입력 정상. 가로 넘침 0, 터치 대상 44px 미만 **0건** |
| [`home_1280x800_desktop_full.png`](screenshots/home_1280x800_desktop_full.png) · [`home_375x812_mobile_full.png`](screenshots/home_375x812_mobile_full.png) | 1,053,505 B · 918,318 B | 전체 페이지 — 3대 제품 섹션·교차 통계·패스포트·워치리스트·폴백 스트립·푸터까지 정상 |
| [`diff_board_1280x800_desktop.png`](screenshots/diff_board_1280x800_desktop.png) · [`diff_board_375x812_mobile.png`](screenshots/diff_board_375x812_mobile.png) | 120,696 B · 87,097 B | 4계열 육각 레이더(한라전기 포항 `3/4`×6 바깥, 한라전기 전국·우일이엔씨 전국·숨고 기준선 안쪽)와 6행 Diff 표(18/24·2/192·22/192·38/192·D·누락 표면) 정렬 정상. 모바일은 표가 `.table-wrap`에서 가로 스크롤, 페이지 넘침 0 |
| [`consensus_radar_1280x800_desktop.png`](screenshots/consensus_radar_1280x800_desktop.png) · [`consensus_radar_375x812_mobile.png`](screenshots/consensus_radar_375x812_mobile.png) | 88,420 B · 85,881 B | 반원 게이지 `20.0`·균열 지수 문구, 신호 5건(전기삼촌·KESCO 경보, 하은전기공사 주의, 당근·에디슨이앤씨 확산)과 4주 스파크라인. 하락선(빨강/주황)과 상승선(초록) 구분 읽힘 |
| [`data_indices_1280x800_desktop.png`](screenshots/data_indices_1280x800_desktop.png) · [`data_indices_375x812_mobile.png`](screenshots/data_indices_375x812_mobile.png) | 134,979 B · 117,600 B | 통계 타일 3개(평균 D 15.2·구글 AI 개요 6/10·포항 상위 1.9%), 스택 바 6줄(상위 5곳+한라전기 전국 핀)과 6색 범례, 누락 편향 표 6행. 모바일 1열 스택·막대 가독 양호 |
| [`passport_card_1280x800_desktop.png`](screenshots/passport_card_1280x800_desktop.png) · [`passport_1280x800_desktop.png`](screenshots/passport_1280x800_desktop.png) | 70,358 B · 138,529 B | 봉인 배지·64자 해시·봉인 대상/제외 설명. 패스포트 페이지에 봉인 일치 박스·정규 JSON·재계산 버튼 |
| [`watchlist_1280x800_desktop.png`](screenshots/watchlist_1280x800_desktop.png) | 67,607 B | 관심 업체 4개 버튼(한라전기·우일이엔씨·숨고·미소 관심 저장), 빈 패널 안내, `.ics` 버튼, RFP Markdown/JSON 버튼 |
| [`state_fallbacks_1280x800_desktop.png`](screenshots/state_fallbacks_1280x800_desktop.png) · [`resilience_1280x800_desktop.png`](screenshots/resilience_1280x800_desktop.png) | 61,523 B · 102,947 B | 폴백 카드 4종(빈 결과·콜드 스타트 스켈레톤·429 분당·5xx 스냅샷)과 `/resilience` 데모 6상태 |
| [`board_1280x800_desktop.png`](screenshots/board_1280x800_desktop.png) · [`board_375x812_mobile.png`](screenshots/board_375x812_mobile.png) | 156,531 B · 80,252 B | `/board` 전체 보드(비압축 스캔 표 포함) 정상, 375px 넘침 0 |
| [`audit_1280x800_desktop.png`](screenshots/audit_1280x800_desktop.png) · [`audit_375x812_mobile.png`](screenshots/audit_375x812_mobile.png) | 101,850 B · 64,212 B | 검증서 헤더에 봉인 배지·패스포트 링크, 접수한 주장·판정 도장. 375px에서 넘침 0 |
| [`audit_ex3_empty_1280x800_desktop.png`](screenshots/audit_ex3_empty_1280x800_desktop.png) | 89,746 B | 없는 업체: **검색 결과 없음** 빈 상태 카드 + 예시 바로가기 + `확인 불가` |
| [`sample_card_1280x800_desktop.png`](screenshots/sample_card_1280x800_desktop.png) · [`sample_card_375x812_mobile.png`](screenshots/sample_card_375x812_mobile.png) | 297,950 B · 248,094 B | 샘플 카드 전체 — 봉인 배지, 근거표 5행, AI 6곳 합의 구조, 레이더, 버튼 행, 후속 조치 3단 |

### 자동 측정·상호작용 검수

| 점검 | 결과 |
|---|---|
| 가로 넘침 (`scrollWidth == innerWidth`) | `/`·`/board`·`/passport/…`·`/resilience`·`/audit`(예시 1·3) 1280·375 모두 **0건** |
| 모바일 375px 터치 대상 44px 미만 | **0건** (데스크톱 상단 내비 링크 4개는 36px — 데스크톱 포인터 대상, 모바일 미디어쿼리에서 44px) |
| 콘솔 오류·pageerror | **0건** (모든 캡처) |
| 워치리스트 클릭 | `localStorage['sixeyes.watchlist.v1']`에 `{key:"services-home-electrical::hanra-electric", entity:"한라전기", slug:"hanra-electric", …, url:"/audit?entity=hanra-electric&…"}` 저장, `#watchlist-items`에 "한라전기 / services-home-electrical · hanra-electric / 빼기" 표시 |
| 패스포트 브라우저 해시 재계산 클릭 | `OK — 브라우저에서 계산한 SHA-256이 서버 봉인과 같습니다: 4c981c8f06d6f468ff0cdec37b59f0bbe78b5dbc8c374993177f56aee75b5aa5` |
| 정적 자산 외부 통신 | `app.js`에 `fetch(`·`genrank.com`·`grk_`·`Authorization` 없음, `<svg>`에 `<script>`·이벤트 핸들러 없음 |

## 4. 실서버(live) 경로·보안

- v5 빌드에서는 실서버 키 호출·배포를 하지 않았습니다(키는 서버 환경변수 보관, 저장소에 없음). live 경로는 `tests/test_live_integration.py`의 `GenRankClient` + `httpx.MockTransport` 하네스와 `FatalClient`(홈 200 유지·샘플 카드·인사이트 폴백)로 검증했습니다.
- v5 교차 통계는 fixture와 같은 모양의 live 응답(`RankingsResponse`·`MatrixResponse`·`HistoryResponse`)을 `load_insights()`가 그대로 받도록 구현했고, `matrix` 핀 행(`rank: null`, `pinned: true`)은 상위 표본에서 제외·별도 핀 행으로 표시합니다.
- 2026-12-21 live 교차 검증(42회)에서 나온 구조·수치 차이 4건은 v2 패치 이래 그대로 유지됩니다.
- 보안 점검:
  - 소스·문서·fixture·정적 파일에서 실제 모양 키(`grk_` + 20자 이상) **0건** — 테스트의 가짜 키(`grk_test_…`)만 허용
  - `.env.example`은 `GENRANK_API_KEY=` 빈 값, `.gitignore`가 `.env`·`.env.*` 제외(`!.env.example`)
  - 정적 파일(`style.css`, `app.js`)에 `grk_`·`Authorization`·`GENRANK_API_KEY`·`genrank.com/api` 없음
  - 패키지 내 개인정보(학교명·전화번호·이메일·이름) 0건, 평가 대상에게 말을 거는 문구 0건
  - HTTP 호출은 `sixeyes/genrank/client.py` 한 곳, 렌더러(`render.py`)는 `html.escape`만 사용, 원시 HTML 주입·`api_key` 문자열 없음
  - 홈·`/audit`·`/board`·`/resilience`·패스포트 HTML에 `api_key` 문자열 없음

## 5. v3.1 한글 slug 핫픽스·v4 유지 조건 확인

| 항목 | 확인 |
|---|---|
| 한글 `ENTITY_TOKEN_RE` 허용 + `quote` 인코딩 | `endpoints.validate_entity_token("한라전기-pohang")` 통과, `entity_overview` 경로가 `%ED%95%9C…`로 인코딩 |
| `looks_like_entity_token` 한글 slug 인식 | `"한라전기-pohang"`·`"우일이엔씨-주식회사"` True, `"한라전기"`·`"없는업체xyz"` False |
| `/b/` 라우트 `assume_token=True` · sound 단일 후보 404 | 기존 테스트 9건 전원 통과 |
| `.env` 분리 | `GENRANK_API_KEY` 환경변수만 사용, 키 리터럴 0건, 홈·검증서 HTML에 `api_key` 없음 |
| genrank.com 직링크 | 홈 15개·`/audit` 25개 이상, 전부 `target="_blank" rel="noopener"` |
| 검색 노출 | robots.txt·sitemap.xml 119 URL·og.png 200·meta description·canonical·JSON-LD(WebApplication/Article/CollectionPage/QAPage/AboutPage) 유지 |
| 예시 연타 200 | 프리워밍 예시 3건이 분당 상한과 무관하게 200/200/200 (기존 테스트 통과) |

## 6. 패키지 정보

압축 파일과 검증 기록은 `work/contest/share_packs/`에 함께 둡니다:

- `Batch26_01_GenRank_SixEyes_Impl.zip` — v1 구현 — 2026-12-21 21:19 KST
- `Batch26_01_GenRank_SixEyes_Impl_v2.zip` — v2 패치 — 2026-12-21 21:38 KST
- `Batch26_01_GenRank_SixEyes_Impl_v3.zip` — v3 패치(271 passed) — 2026-12-22 KST
- `Batch26_01_GenRank_SixEyes_Impl_v4.zip` — v4 패치(302 passed) — 2026-12-22 KST
- `Batch26_01_GenRank_SixEyes_Impl_v5.zip` — **v5 패치**(zip 최상위 `Batch26_01_GenRank_SixEyes_Impl_v5/`, `__pycache__`·`.pytest_cache`·`.env` 제외, **342 passed**, `docs/screenshots/` 25장, `SUBMISSION_DESCRIPTION_2000.md`·`FINAL_QA_AUDIT.md` 포함, sha256·validation.json·pytest.txt 동봉) — 2026-12-23 KST
