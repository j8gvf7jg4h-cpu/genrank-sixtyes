# VERIFICATION — 빌드·테스트 실행 결과 (v4)

검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · FastAPI 0.168.1 · Pydantic 2.14.4 · httpx 0.29.0 · uvicorn 0.58.0 · Playwright 1.66.0(Chromium headless)
검증 일시: 2026-12-22 KST · API 키 없이 fixture 모드(키 리터럴 0건은 테스트로 확인) · 기반 커밋 `37f5824` + v4 패치

## 1. 자동 테스트 — `pytest -q`

```
302 passed, 1 warning in 2.06s
```

- 수집된 테스트: **302건 전원 통과** (v3.1 9건 + v4 회귀 22건 포함, 기존 280건)
- 경고 1건은 Starlette TestClient가 httpx 대신 httpx2 설치를 권하는 비기능 경고(`StarletteDeprecationWarning`)이며 동작과 무관합니다.
- 실행: `/workspace/.venv/bin/python -m pytest -q -p no:cacheprovider` (Python 3.12.16 · pytest 9.2.0)

### 파일별 테스트 구성 (v4에서 추가·변경된 부분)

| 파일 | 무엇을 검증하나 | 주요 건수 |
|---|---|---|
| `tests/test_v4_patch.py` | **v4 회귀 22건**: ① `/` 첫 GET HTML의 2026-52 / v7.2 실측 샘플 카드(배지·판정 조건부·주장 vs 실측 근거표·AI 6곳 합의 구조 18/24·합의 6/6곳·발급번호 `YS-2026-12-20-services-home-electrical-hanra-electric`) ② 프리워밍 없이 즉석 계산·live 실패 시 홈 200 유지·캐시 사용 시 홈 추가 호출 최소 ③ genrank.com 직링크 5개 이상·`target="_blank" rel="noopener"`(샘플 14개·`/audit` 10개 이상·`/b/`·`/c/`·`/q/`), 근거표 각 행 원문 열 ④ 히어로 압축·`.top-grid` 2단 above-the-fold·차별점 접이식 ⑤ 후속 조치 블록(`window.print()`·주장 수정 문구 `data-copy-text`·2026-53 체크박스 5개·2026-12-27 00:30 KST·app.js 클립보드/재확인 저장, 외부 통신 없음) ⑥ 375px~768px 미디어쿼리·`.table-wrap`·44px·`@media print`, 스크린샷 PNG 존재·문서 링크 ⑦ README v4·0248·`37f5824`·`/api/v2/...` 표·스크린샷 ⑧ **v3.1 한글 slug 핫픽스 보존**(ENTITY_TOKEN_RE·quote 인코딩·`looks_like_entity_token`·`/b/` assume_token·sound 단일 후보 404)·`.env` 분리 | 22 |
| `tests/test_v3_1_korean_slugs.py` | **v3.1 핫픽스 9건**: 한글 slug `ENTITY_TOKEN_RE`·`quote` 퍼센트 인코딩·`looks_like_entity_token`·`/b/` 라우트 `assume_token=True`·sound 후보 1건 가드 | 9 |
| `tests/test_v3_patch.py` | **v3 회귀 18건**: `MINUTE_CAP` 전용 429(`Retry-After: 60`), 분당 상한 28/8, 예시 3건 프리워밍·캐시, `/og.png`, `/b/…` 200 SSR, sitemap, 메타 설명, 렌더 버그, 딥링크, 디자인 금지 패턴, 독창성 문구, README | 18 |
| `tests/test_web.py` | 첫 화면·예시 3개·검증서 문구·후보 선택·조건 질문·이카운트·400/404/429/503·XSS·경로 주입·메모 절단·health(평일/일요일)·대장·원칙·정적 파일·검색 메타 | 24 |
| `tests/test_security.py` | 실제 모양 키 리터럴 0건, 정적 파일에 키·Authorization 없음, `.env.example` 빈 키, `.gitignore`, 개인정보·금지 문구 0건, HTTP 호출은 `client.py` 한 곳, 렌더러 원시 주입 없음 | 11 |
| `tests/test_docs_and_packaging.py` | 필수 파일, README 요구 내용, 한도·기한 표기, `.env.example`, 의존성, quirks 문서, 실서버 가이드 | 7 |
| (기존) `test_config_quota`·`test_quirks`·`test_live_fixes_v2`·`test_entity_site`·`test_fixture_validation`·`test_verdict`·`test_history_surface_fit`·`test_sources`·`test_cache`·`test_client`·`test_bundle`·`test_live_integration` | 한도·quirks·2026-52 실측·판정·캐시·클라이언트·번들·live 통합 | 211 |

## 2. 빌드·런타임 점검 (fixture 모드, uvicorn)

실행: `uvicorn sixeyes.web.app:app --factory --host 127.0.0.1 --port 8792`

| 점검 | 결과 |
|---|---|
| `python -m compileall -q sixeyes run.py` | 통과(오류 0) |
| `GET /` | `200` text/html, **21,528 B** — 히어로 1~2줄 + 예시 3개 버튼, 2단 `.top-grid`(입력 폼 + **2026-52 / v7.2 실측 샘플 검증서 카드**), 샘플 배지 "현재 보고 계신 화면은 2026-52 / v7.2 실측 샘플입니다", `근거 5칸` **주장 vs 실측 근거표**, **AI 6곳 합의 구조(합계 18/24·합의 6/6곳)**, 발급번호, 후속 조치 블록(체크박스 5개), genrank.com 직링크 **14개**, 차별점 4줄은 접이식 `<details>` |
| `GET /audit` 예시 1 (한라전기·포항시·지역 1위) | `200`, **25,473 B** — "조건부", `62.8999`, `18/24`, 근거표 `evidence-table`(원문 열 5행 직링크), genrank.com 직링크 **25개**, 후속 조치 블록(`data-copy-text`, `2026-53`, `2026-12-27 00:30 KST`) |
| `GET /audit` 예시 2 (우일이엔씨·전국 1위·조건 질문) | `200`, **26,811 B** — "뒷받침되지 않음", "전국 3위/188곳", `7/24`·`합의 4/6곳`, genrank.com 직링크 **28개**, 수정 문구 "전국 3위/188곳(점수 68.6598)입니다. 전국 1위는 아닙니다." |
| `GET /audit` 예시 3 (없는 업체) | `200`, **16,620 B** — "확인 불가", "이 업체가 점수를 받은 질문 수: 0개", 후속 조치 체크박스 5개 |
| `GET /audit?category=없는값` | `404`, 2,323 B — `<meta name="robots" content="noindex">`, canonical 없음 |
| `GET /og.png` | `200` image/png, 64,470 B (`/static/og.png`도 200) |
| `GET /b/services-home-electrical/hanra-electric` · `/b/services-home-electrical/한라전기` | `200`, 10,149 B — 브랜드 SSR 페이지(canonical 유지), genrank.com 직링크 **13개** |
| `GET /b/services-home-electrical/wool-enc` | `200`, 12,643 B — 전국 3위/188곳, 68.6598, genrank.com 직링크 **19개** |
| `GET /about` · `GET /docket` | `200` 7,212 B · 3,912 B — 고유 meta description 유지 |
| `GET /c/services-home-electrical` | `200`, 6,134 B — 질문 행마다 GenRank.com 질문 직링크(5개 이상) |
| `GET /q/home-electrical-best-commercial-electrical-2` | `200`, 4,332 B — QAPage JSON-LD, GenRank.com 질문 링크 |
| `GET /robots.txt` | `200` 81 B — `Allow: /`, `Sitemap: …/sitemap.xml` |
| `GET /sitemap.xml` | `200` application/xml, 13,954 B — **116 URL, 116 `<lastmod>2026-12-20</lastmod>`** |
| `GET /api/health` | `200` JSON — `mode:"fixture"`, `edition:"2026-52"`, `methodologyVersion:"7.2"`, `prewarmedExamples:3` |
| `GET /static/style.css` · `/static/app.js` | `200` 13,938 B · 9,079 B (외부 통신 없음) |

## 3. 스크린샷 시각 검수 (Playwright 1.66.0 · Chromium headless, 375×812 / 1280×800)

캡처 위치: [`docs/screenshots/`](screenshots/)

| 파일 | 크기 | 시각 검수 결과 |
|---|---|---|
| [`home_1280x800_desktop.png`](screenshots/home_1280x800_desktop.png) | 153,839 B | 히어로(배지·H1·1줄 설명·예시 3버튼) 아래 **왼쪽 입력 폼 + 오른쪽 샘플 검증서 카드**가 나란히 above the fold에 보임. 샘플 카드에 판정 배지 "조건부"·실측 샘플 배지·접수한 주장·"주장 vs 실측 근거표" 헤더와 첫 행이 첫 화면 안에 들어옴. 가로 넘침 없음(`scrollWidth 1280 = innerWidth 1280`) |
| [`home_375x812_mobile.png`](screenshots/home_375x812_mobile.png) | 59,637 B | 375px에서 헤더·히어로·예시 3버튼·업체 이름 입력·업종 칩이 한 화면에 정상 배치. 가로 페이지 넘침 0(`scrollWidth 375 = innerWidth 375`), 터치 대상(`button`·`.button`·`.chip`·`select`·`input`·`.nav a`) 높이 44px 미만 0건 |
| [`home_sample_card_1280x800_desktop.png`](screenshots/home_sample_card_1280x800_desktop.png) | 238,952 B | 샘플 카드 전체(주장 vs 실측 근거표 5행·AI 6곳 합의 구조 6행·원문 직링크·후속 조치 3단)가 깨짐 없이 표시. 근거 칸·상태 열 줄바꿈 없음 |
| [`home_sample_card_375x812_mobile.png`](screenshots/home_sample_card_375x812_mobile.png) | 195,468 B | 모바일에서 표가 `.table-wrap` 안에서 가로 스크롤(표 너비 500px > 래퍼 325px), 페이지 자체 넘침 0. 후속 조치 카드는 1열로 쌓임 |
| [`audit_1280x800_desktop.png`](screenshots/audit_1280x800_desktop.png) | 95,116 B | 검증서 헤더·발급번호·접수한 주장(원문 직링크 2개)·판정 도장 "조건부"가 첫 화면에 깔끔히 표시 |
| [`audit_375x812_mobile.png`](screenshots/audit_375x812_mobile.png) | 63,533 B | 375px에서 문서 헤더·주장 상자·판정 도장 정상 배치, 가로 넘침 0. 표 5개 모두 `.table-wrap`에서 가로 스크롤(560px > 325px) |
| [`audit_followup_1280x800_desktop.png`](screenshots/audit_followup_1280x800_desktop.png) | 79,455 B | 후속 조치 3열(증빙 인쇄 버튼·주장 수정 문구 전체+복사 버튼·2026-53 체크리스트 5개+확인 시점) 정렬 정상 |
| [`audit_followup_375x812_mobile.png`](screenshots/audit_followup_375x812_mobile.png) | 72,128 B | 모바일 1열 스택, 체크박스 18px·라벨 읽힘, 버튼 44px 이상 |
| [`home_1280x800_desktop_full.png`](screenshots/home_1280x800_desktop_full.png) · [`home_375x812_mobile_full.png`](screenshots/home_375x812_mobile_full.png) | 418,297 B · 353,239 B | 전체 페이지(참고용). 푸터 출처·한도 표기까지 정상 |

- 콘솔 오류 0건(모든 캡처에서 `console error`·`pageerror` 없음).
- 검수 중 발견해 고친 사항: ① 375px에서 `.top-grid` 자식의 `min-width:auto` 때문에 표 너비(500px)가 그리드를 밀어 페이지 가로 넘침이 생기던 문제 → `.top-grid > * { min-width: 0 }`·`minmax(0, 1fr)`로 수정. ② 모바일 480px 이하에서 표를 카드로 펼치던 규칙이 긴 셀을 세로로 찢던 문제 → `.table-wrap` 가로 스크롤 방식으로 통일.

## 4. 실서버(live) 경로·보안

- v4는 이 빌드에서 실서버 키 호출을 새로 하지 않았습니다(키는 서버 환경변수 보관, 저장소에 없음). live 경로는 `tests/test_live_integration.py`의 `GenRankClient` + `httpx.MockTransport` 하네스와 `FatalClient`(홈 200 유지·샘플 카드만 생략)로 검증했습니다.
- 2026-12-21 live 교차 검증(42회)에서 나온 구조·수치 차이 4건(지역 overview `18/24`·`6/6`, 평탄 `cells_4w` 우일이엔씨 `7/24`·`4/6`·은퇴 `0/2`, 공장 질문 slug, 답변 내 언급 순서)은 v2 패치 이래 그대로 유지됩니다.
- 실제 키로의 최종 확인 절차는 `docs/LIVE_SERVER_GUIDE.md` §2~§3을 따릅니다.
- 보안 점검:
  - 소스·문서·fixture·정적 파일에서 실제 모양 키(`grk_` + 20자 이상) **0건** — 테스트의 가짜 키(`grk_test_…`)만 허용
  - `.env.example`은 `GENRANK_API_KEY=` 빈 값, `.gitignore`가 `.env`·`.env.*` 제외(`!.env.example`)
  - 정적 파일(`style.css`, `app.js`)에 `grk_`·`Authorization`·`GENRANK_API_KEY`·`genrank.com/api` 없음
  - 패키지 내 개인정보(학교명·전화번호·이메일·이름) 0건, 평가 대상에게 말을 거는 문구 0건
  - HTTP 호출은 `sixeyes/genrank/client.py` 한 곳, 로그에는 경로·상태·ms만 기록
  - 렌더러(`render.py`)는 `html.escape`만 사용, 원시 HTML 주입·`api_key` 문자열 없음

## 5. v3.1 한글 slug 핫픽스 보존 확인

| 항목 | 확인 |
|---|---|
| 한글 `ENTITY_TOKEN_RE` 허용 + `quote` 인코딩 | `endpoints.validate_entity_token("한라전기-pohang")` 통과, `entity_overview` 경로가 `%ED%95%9C…`로 인코딩(`tests/test_v3_1_korean_slugs.py`, `tests/test_v4_patch.py`) |
| `looks_like_entity_token` 한글 slug 인식 | `"한라전기-pohang"`·`"우일이엔씨-주식회사"` True, `"한라전기"`·`"없는업체xyz"` False |
| `/b/` 라우트 `assume_token=True` | `/b/services-home-electrical/한라전기-pohang` → `entity_overview("한라전기-pohang")` 호출, `entity_search` 미호출 |
| sound 단일 후보 오표시 가드 | `assume_token` 경로에서 sound 후보 1건만 오면 404·noindex, 다른 업체 이름 미노출 |
| `.env` 분리 | `GENRANK_API_KEY` 환경변수만 사용, 키 리터럴 0건, 홈·검증서 HTML에 `api_key` 문자열 없음 |

## 6. 패키지 정보

압축 파일과 검증 기록은 `work/contest/share_packs/`에 함께 둡니다:

- `Batch26_01_GenRank_SixEyes_Impl.zip` — v1 구현 — 2026-12-21 21:19 KST
- `Batch26_01_GenRank_SixEyes_Impl_v2.zip` — v2 패치 — 2026-12-21 21:38 KST
- `Batch26_01_GenRank_SixEyes_Impl_v3.zip` — v3 패치(271 passed) — 2026-12-22 KST
- `Batch26_01_GenRank_SixEyes_Impl_v4.zip` — **v4 패치**(zip 최상위 `Batch26_01_GenRank_SixEyes_Impl_v4/`, `__pycache__`·`.pytest_cache`·`.env` 제외, 302 passed, `docs/screenshots/` 포함, sha256·validation.json·pytest.txt 동봉) — 2026-12-22 KST
