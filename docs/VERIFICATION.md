# VERIFICATION — 빌드·테스트 실행 결과

검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · FastAPI 0.168.1 · Pydantic 2.14.4 · httpx 0.29.0 · uvicorn 0.58.0
검증 일시: 2026-12-22 KST · API 키 없이 fixture 모드(키 리터럴 0건은 테스트로 확인)

## 1. 자동 테스트 — `pytest -q`

```
271 passed, 1 warning in 1.69s
```

- 수집된 테스트: **271건 전원 통과** (기존 253건 + v3 회귀 18건)
- 경고 1건은 Starlette TestClient가 httpx 대신 httpx2 설치를 권하는 비기능 경고(`StarletteDeprecationWarning`)이며 동작과 무관합니다.
- 실행: `/workspace/.venv/bin/python -m pytest -q -p no:cacheprovider` (Python 3.12.16 · pytest 9.2.0)

### 파일별 테스트 구성

| 파일 | 무엇을 검증하나 | 주요 건수 |
|---|---|---|
| `tests/test_v3_patch.py` | **v3 회귀 18건**: `MINUTE_CAP` 전용 429+`Retry-After: 60`(한도 소진·일요일 문구와 분리), 분당 상한 28/8, 예시 3건 프리워밍·캐시(한도 차단 후에도 200)·주 전환 폐기·안전 중단·비활성화, `/og.png` 200·meta 정합, `/b/…` 200 SSR·canonical·JSON-LD·404 noindex, sitemap 대표 브랜드·lastmod, `/about`·`/docket` 고유 설명, 질문 수 `0개`·업종 한글명 수정, GenRank 브랜드/질문 딥링크, 디자인 금지 패턴 제거·근거표, 독창성 문구, README | 18 |
| `tests/test_config_quota.py` | 한도 상수 30/1,000/10,000, 일요일 KST 10/100/10,000 유지, 2027-01-19 기한·2027-01-11 마감, 기본 키 복귀, 헤더 추적, 가드(20/25/300), 일요일 30회 상한·5분 스로틀·분 상한 **28**/8, 롤오버 | 17 |
| `tests/test_quirks.py` | 실측 구조 quirks 8가지 (history 최상위 points, matrix window/weight, cells_4w 평탄 배열·8표면·지역 가중치, meta.scope, collection, blog.naver.com portal, methodology null, 국내 gate null·v7.3 단정 금지) | 20 |
| `tests/test_live_fixes_v2.py` | 2026-12-21 live 교차 검증(42회) 수정 v2 회귀: 지역 overview `questions[].models[]` 대체 집계(한라전기 18/24·6/6), 평탄 `cells_4w` `entity_id` 필터(우일이엔씨 7/24·4/6·은퇴 0/2), 공장 질문 slug, 답변 내 언급 순서 vs 종합순위, `포항시`·`gate.models_agreeing`·지역 `/history` 빈 points | 12 |
| `tests/test_entity_site.py` | v2.12.0 `entity.site` null 안전(한라전기 site null, website/site.host 판별, 하위 도메인, 화면 안내) | 10 |
| `tests/test_fixture_validation.py` | fixture 35개 JSON 파싱·타입 검증 + 2026-52 실측 수치 | 13 |
| `tests/test_verdict.py` | 주장 4유형 × 근거 5칸 임계값·합성·부분 실패·금지 표현 | 33 함수·케이스 다수 |
| `tests/test_history_surface_fit.py` | 이력 파싱·방법론 끊김·표면 집계·은퇴 표면 분리·조건 질문/후속/정렬 | 16 |
| `tests/test_sources.py` | 출처 유형 9종·자사 도메인·제3자 수·citations 보완·질문 citations 집계 | 9 |
| `tests/test_cache.py` | 주간 TTL(다음 일요일+30분, 1h~7d), 종류별 TTL, 키 형식, 적중/미스, 304 refresh, LRU 삭제 | 7 |
| `tests/test_client.py` | Bearer 헤더, 로그 비노출, 캐시, 304 재사용, 301 병합, 4xx 매핑, 429 두 코드, 503·타임아웃 재시도, stale 헤더, stale-if-error, 헤더 한도 갱신, 경로 주입 차단, 11개 경로 쿼리 | 27 |
| `tests/test_bundle.py` | fixture 전 흐름(한라전기·우일이엔씨·숨고·이카운트 ERP), 조건 질문·지역 가중치, 후보 선택, 없는 업체, 은퇴 질문 후속, 지역 미측정, 측정 안 된 주 대체, 부분 실패 5종 | 19 |
| `tests/test_live_integration.py` | GenRankClient(live 경로) + 번들 + 앱 통합 — MockTransport가 실서버처럼 fixture 응답, 한도 헤더 반영·캐시 적중·503 재시도 회복·health live | 4 |
| `tests/test_web.py` | 첫 화면·예시 3개·검증서 문구·후보 선택·조건 질문·은퇴 안내·이카운트·400/404/429/503·XSS 이스케이프·경로 주입·메모 절단·health(평일/일요일)·대장·원칙·정적 파일·검색 메타(`/b/` 200) | 24 |
| `tests/test_security.py` | 실제 모양 키 리터럴 0건, 정적 파일에 키·Authorization 없음, `.env.example` 빈 키, `.gitignore`, 개인정보·금지 문구 0건, HTTP 호출은 `client.py` 한 곳, 렌더러 원시 주입 없음 | 10 |
| `tests/test_docs_and_packaging.py` | 필수 파일, README 요구 내용, 한도·기한 표기, `.env.example`, 의존성, quirks 문서, 실서버 가이드 | 6 |

## 2. 빌드·런타임 점검 (fixture 모드, uvicorn)

실행: `uvicorn sixeyes.web.app:app --factory --host 127.0.0.1 --port 8765`

| 점검 | 결과 |
|---|---|
| `python -m compileall -q sixeyes run.py` | 통과(오류 0) |
| `GET /` | `200` text/html, 10,401 B — H1 "협력업체가 보낸 \"AI 추천 1위\", 사실일까요?", 차별점 4줄(결정적 규칙 기반 판정서·빈칸 근거·업체 확인 체크리스트·발급번호), `og:image` = `https://genrank-sixtyes.onrender.com/og.png`, JSON-LD `WebApplication` |
| `GET /audit` 예시 1 (한라전기·포항시·지역 1위) | `200`, 19,318 B — "조건부", `62.8999`, `18/24`, `근거 5칸` 표(`table.evidence-table`), "접수한 주장" |
| `GET /audit` 예시 2 (우일이엔씨·전국 1위·조건 질문) | `200`, 20,726 B — "뒷받침되지 않음", "전국 3위/188곳", `https://www.genrank.com/ko-kr/e/wool-enc`, `https://www.genrank.com/ko-kr/q/home-electrical-best-commercial-electrical-2` |
| `GET /audit` 예시 3 (없는 업체) | `200`, 12,871 B — "확인 불가", "이 업체가 점수를 받은 질문 수: **0개**", 업종 "전기 공사업체 (services-home-electrical)" (key 중복 없음) |
| `GET /audit?category=없는값` | `404`, 3,146 B — `<meta name="robots" content="noindex">`, canonical 없음, JSON-LD 없음, `<title>업종을 찾을 수 없습니다 · 여섯눈</title>` |
| `GET /og.png` | `200` image/png, 64,470 B (`/static/og.png`도 200) |
| `GET /b/services-home-electrical/hanra-electric` · `/b/services-home-electrical/한라전기` | `200`, 8,922 B — 브랜드 SSR 페이지, canonical `…/b/services-home-electrical/hanra-electric`, JSON-LD `Article`, "이 업체로 검증서 만들기", GenRank 업체 링크, noindex 없음 |
| `GET /b/services-home-electrical/wool-enc` | `200`, 11,196 B — 전국 3위/188곳, 68.6598, 4주 추이, AI 6곳 표, 함께 언급 업체 |
| `GET /about` · `GET /docket` | `200` 7,196 B · 3,896 B — 홈과 서로 다른 meta description, 차별점 절("무엇이 새로운가") |
| `GET /c/services-home-electrical` · `/q/home-electrical-best-commercial-electrical-2` | `200` 4,802 B · 4,300 B — CollectionPage / QAPage JSON-LD |
| `GET /robots.txt` | `200` 81 B — `Allow: /`, `Sitemap: …/sitemap.xml` |
| `GET /sitemap.xml` | `200` application/xml, 13,954 B — **116 URL, 116 `<lastmod>2026-12-20</lastmod>`**, 대표 브랜드 `/b/` 35개(업종 7×상위 5) |
| `GET /api/health` | `200` JSON — `mode:"fixture"`, `week:"2026-12-20"`, `edition:"2026-52"`, `methodologyVersion:"7.2"`, `quota.limits:{30,1000,10000}`, `internalMinuteCap:{weekday:28,sunday:8}`, `prewarmedExamples:3` |
| `GET /static/style.css` · `/static/app.js` | `200` 9,931 B · 6,420 B (외부 통신 없음) |

### `MINUTE_CAP` 429 런타임 점검 (별도 가짜 클라이언트 + uvicorn, 포트 8766)

- `GET /api/health` → `prewarmedExamples: 0`(프리워밍 실패 시 앱은 정상 기동)
- `GET /audit` → **`429`**, 3,265 B, 응답 헤더 **`retry-after: 60`**, `<title>잠시 요청이 몰렸습니다 · 여섯눈</title>`, 본문 "잠시 후 1분 뒤 다시 시도해 주세요", `<meta name="robots" content="noindex">`, "오늘 API 한도를 다 썼습니다" 0건

### 프리워밍 호출량 실측 (live 경로 하네스, httpx MockTransport)

- 기동 시 예시 3건(없는 업체 → 한라전기 → 우일이엔씨) 순서로 계산: 총 HTTP 요청 **16회**, `quota.minute_calls` 16, `prewarmedExamples: 3`
- 기동 직후 예시 3건 재조회: 추가 HTTP 요청 0회(전부 예시 캐시), 모두 200
- 같은 분에 새 감사 1건(숨고): 추가 4회(공유 캐시 적중), 총 20회 < 28 — 통과

## 3. 실서버(live) 경로 검증 범위

- 2026-12-21 인수 측(성장친구)이 실서버 개발 트랙 키로 **live 모드 42회 교차 검증**을 수행했고, 그 결과 드러난 구조·수치 차이 4건(+부수 참고)을 v2 패치에 반영했습니다:
  1. 지역 overview 최상위 `models[]` 없음 → `overview.questions[].models[]`/지역 질문 결과 `cells_4w` 대체 집계(한라전기 6표면 `18/24`·합의 `6/6`)
  2. 평탄 `cells_4w.cells`의 `entity_id` 필터 누락 → 대상 업체 행만 집계(우일이엔씨 `7/24`·합의 `4/6`·은퇴 2곳 `0/2`)
  3. 공장 질문 예시 slug 정정(`home-electrical-best-commercial-electrical-2`)
  4. 조건 질문 순위를 "답변 내 언급 순서"로 표기하고 종합순위 기준(4주 셀 합계)과 구분
  5. 부수 참고: 지역명 `포항시`(별칭 `포항`), `gate.models_agreeing: 8`, 지역 `/history` 빈 points → `overview.trend` 대체
- v3는 이 빌드에서 실서버 키 호출을 새로 하지 않았습니다(키는 서버 환경변수 보관). 대신 `tests/test_live_integration.py`의 `GenRankClient` + `httpx.MockTransport` 하네스로 프리워밍 호출량(16회)·예시 캐시·429 분기를 검증했습니다.
- 실제 키로의 최종 확인 절차는 `docs/LIVE_SERVER_GUIDE.md` §2~§3을 따릅니다.

## 4. 보안 점검

- 소스·문서·fixture·정적 파일에서 실제 모양 키(`grk_` + 20자 이상) **0건** — 테스트의 가짜 키(`grk_test_…`)만 허용
- `.env.example`은 `GENRANK_API_KEY=` 빈 값, `.gitignore`가 `.env`·`.env.*` 제외(`!.env.example`)
- 정적 파일(`style.css`, `app.js`)에 `grk_`·`Authorization`·`GENRANK_API_KEY`·`genrank.com/api` 없음
- 패키지 내 개인정보(학교명·전화번호·이메일·이름) 0건, 평가 대상에게 말을 거는 문구 0건
- HTTP 호출은 `sixeyes/genrank/client.py` 한 곳, 로그에는 경로·상태·ms만 기록

## 5. 패키지 정보

압축 파일과 검증 기록은 `work/contest/share_packs/`에 함께 둡니다:

- `Batch26_01_GenRank_SixEyes_Impl.zip` — v1 구현 — 2026-12-21 21:19 KST
- `Batch26_01_GenRank_SixEyes_Impl_v2.zip` — v2 패치 — 2026-12-21 21:38 KST
- `Batch26_01_GenRank_SixEyes_Impl_v3.zip` — **v3 패치**(zip 최상위 `Batch26_01_GenRank_SixEyes_Impl_v3/`, `__pycache__`·`.pytest_cache`·`.env` 제외, 271 passed, sha256·validation.json 동봉) — 2026-12-22 KST
