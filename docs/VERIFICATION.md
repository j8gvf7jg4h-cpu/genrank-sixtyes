# VERIFICATION — 빌드·테스트 실행 결과

검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · FastAPI 0.168.1 · Pydantic 2.14.4 · httpx 0.29.0 · uvicorn 0.58.0
검증 일시: 2026-12-21 KST · API 키 없이 fixture 모드(키 리터럴 0건은 테스트로 확인)

## 1. 자동 테스트 — `pytest -q`

```
252 passed, 1 warning in 1.27s
```

- 수집된 테스트: **252건 전원 통과** (기본 240건 + 실서버 교차 검증 v2 회귀 12건)
- 경고 1건은 Starlette TestClient가 httpx 대신 httpx2 설치를 권하는 비기능 경고(`StarletteDeprecationWarning`)이며 동작과 무관합니다.
- 실행: `/workspace/.venv/bin/python -m pytest -q -p no:cacheprovider` (Python 3.12.16 · pytest 9.2.0)

### 파일별 테스트 구성

| 파일 | 무엇을 검증하나 | 주요 건수 |
|---|---|---|
| `tests/test_config_quota.py` | 한도 상수 30/1,000/10,000, 일요일 KST 10/100/10,000 유지, 2027-01-19 기한·2027-01-11 마감, 기본 키 복귀, 헤더 추적, 가드(20/25/300), 일요일 30회 상한·5분 스로틀·분 상한 15/8, 롤오버 | 17 |
| `tests/test_quirks.py` | 실측 구조 quirks 8가지 (history 최상위 points, matrix window/weight, cells_4w 평탄 배열·8표면·지역 가중치, meta.scope, collection, blog.naver.com portal, methodology null, 국내 gate null·v7.3 단정 금지) | 20 |
| `tests/test_live_fixes_v2.py` | **2026-12-21 실서버 live 교차 검증(42회) 수정 v2 회귀**: 지역 overview `questions[].models[]` 대체 집계(한라전기 18/24·6/6), 평탄 `cells_4w` `entity_id` 필터(우일이엔씨 7/24·4/6·은퇴 0/2), 공장 질문 slug, 답변 내 언급 순서 vs 종합순위, `포항시`·`gate.models_agreeing`·지역 `/history` 빈 points | 12 |
| `tests/test_entity_site.py` | v2.12.0 `entity.site` null 안전(한라전기 site null, website/site.host 판별, 하위 도메인, 화면 안내) | 10 |
| `tests/test_fixture_validation.py` | fixture 35개 JSON 파싱·타입 검증 + 2026-52 실측 수치(188곳, 200.9959/97.8349/68.6598/68.4052/45.3892, 포항시 53곳·62.8999·questions[].models 18/24·20/26·8곳 합의, 공장 질문 7/24·4/6·은퇴 0/2, 대표 6 key, 이카운트 98.5691 10위·Q23 등) | 13 |
| `tests/test_verdict.py` | 주장 4유형 × 근거 5칸 임계값·합성·부분 실패·금지 표현 (파라미터 포함 40건 이상 실행) | 33 함수·케이스 다수 |
| `tests/test_history_surface_fit.py` | 이력 파싱·방법론 끊김·표면 집계·은퇴 표면 분리·조건 질문/후속/정렬 | 16 |
| `tests/test_sources.py` | 출처 유형 9종·자사 도메인·제3자 수·citations 보완·질문 citations 집계 | 9 |
| `tests/test_cache.py` | 주간 TTL(다음 일요일+30분, 1h~7d), 종류별 TTL, 키 형식, 적중/미스, 304 refresh, LRU 삭제 | 7 |
| `tests/test_client.py` | Bearer 헤더, 로그 비노출, 캐시, 304 재사용, 301 병합, 4xx 매핑, 429 두 코드, 503·타임아웃 재시도, stale 헤더, stale-if-error, 헤더 한도 갱신, 경로 주입 차단, 11개 경로 쿼리 | 27 |
| `tests/test_bundle.py` | fixture 전 흐름(한라전기·우일이엔씨·숨고·이카운트 ERP), 조건 질문·지역 가중치, 후보 선택, 없는 업체, 은퇴 질문 후속, 지역 미측정, 측정 안 된 주 대체, 부분 실패 5종 | 19 |
| `tests/test_live_integration.py` | **GenRankClient(live 경로) + 번들 + 앱 통합** — MockTransport가 실서버처럼 fixture 응답, 한도 헤더 반영·캐시 적중·503 재시도 회복·health live | 4 |
| `tests/test_web.py` | 첫 화면·예시 3개·검증서 문구·후보 선택·조건 질문·은퇴 안내·이카운트·400/404/429/503·XSS 이스케이프·경로 주입·메모 절단·health(평일/일요일)·대장·원칙·정적 파일 | 24 |
| `tests/test_security.py` | 실제 모양 키 리터럴 0건, 정적 파일에 키·Authorization 없음, `.env.example` 빈 키, `.gitignore`, 개인정보·금지 문구 0건, HTTP 호출은 `client.py` 한 곳, 렌더러 원시 주입 없음 | 10 |
| `tests/test_docs_and_packaging.py` | 필수 파일, README 요구 내용, 한도·기한 표기, `.env.example`, 의존성, quirks 문서, 실서버 가이드 | 6 |

## 2. 빌드·런타임 점검

| 점검 | 명령 | 결과 |
|---|---|---|
| 바이트코드 컴파일 | `python -m compileall -q sixeyes run.py` | 통과(오류 0) |
| 서버 기동 | `uvicorn sixeyes.web.app:app --factory --host 127.0.0.1 --port 8765` (fixture 모드) | 정상 기동·정상 종료(lifespan shutdown) |
| `GET /` | `curl` | `200`, 7,736 bytes — H1 "협력업체가 보낸 \"AI 추천 1위\", 사실일까요?" 확인 |
| `GET /audit` (한라전기·포항시·지역 1위) | `curl --get --data-urlencode …` | `200`, 15,313 bytes — "포항시 지역 1위는 사실입니다", "합의 6/6곳", "합계 18/24", "AI 6/6곳 언급", "AI 2곳 이상 합의 업체 8곳", 0/32 없음, 발급번호 `YS-2026-12-20-services-home-electrical-hanra-electric` 확인 |
| `GET /audit` (우일이엔씨·전국 1위·조건 질문 `home-electrical-best-commercial-electrical-2`) | `curl --get --data-urlencode …` | `200`, 16,545 bytes — "답변 내 언급 순서 2위", "4주 셀(cells_4w) 종합순위 기준: 점수 표면 6곳 합계 7/24 · 합의 4/6곳", "은퇴 표면 2곳(0/2)은 합의 수에서 제외했습니다", "전국 3위/188곳" 확인(합계 1/24·은퇴 72곳·조건 질문 내 순위 없음) |
| `GET /static/style.css` | `curl` | `200`, 9,806 bytes (`@media print`, 480px 카드 전환 포함) |
| `GET /static/app.js` | `curl` | `200`, 5,890 bytes (외부 통신 없음) |
| `GET /api/health` | `curl` | `200` JSON — `configured:false`, `mode:"fixture"`, `week:"2026-12-20"`, `edition:"2026-52"`, `methodologyVersion:"7.2"`, `quota.limits:{30,1000,10000}`, `devTrackUntil:"2027-01-19"`, `contestDeadline:"2027-01-11T23:59:00+09:00"` |

## 3. 실서버(live) 경로 검증 범위

- 2026-12-21 인수 측(성장친구)이 실서버 개발 트랙 키로 **live 모드 42회 교차 검증**을 수행했습니다. 그 결과 드러난 구조·수치 차이 4건(+부수 참고)을 v2 패치에 반영했습니다:
  1. 지역 overview 최상위 `models[]` 없음 → `overview.questions[].models[]`/지역 질문 결과 `cells_4w` 대체 집계(한라전기 6표면 `18/24`·합의 `6/6`)
  2. 평탄 `cells_4w.cells`의 `entity_id` 필터 누락 → 대상 업체 행만 집계(우일이엔씨 `7/24`·합의 `4/6`·은퇴 2곳 `0/2`)
  3. 공장 질문 예시 slug 정정(`home-electrical-best-commercial-electrical-2`)
  4. 조건 질문 순위를 "답변 내 언급 순서"로 표기하고 종합순위 기준(4주 셀 합계)과 구분
  5. 부수 참고: 지역명 `포항시`(별칭 `포항`), `gate.models_agreeing: 8`, 지역 `/history` 빈 points → `overview.trend` 대체
- 이 빌드에서의 실서버 키 호출은 수행하지 않았습니다(키는 인수 측 보관).
- 대신 `tests/test_live_integration.py`에서 `GenRankClient`(실서버용 클래스) + `httpx.MockTransport`로 다음을 확인했습니다:
  - `/runs`, `/regions`, `/entities/search`, `/categories/{key}/rankings|history|matrix|questions|citations`, `/entities/{id}/overview?region_id=`, `/questions/{slug}/results`, `/models`, `/categories` 경로 호출과 쿼리
  - 응답 헤더 `X-Quota-Remaining: 900` 등이 `QuotaTracker`에 기록됨
  - 같은 입력 두 번째 실행 시 HTTP 0회 추가(캐시 적중), `day_calls` 증가 없음
  - 첫 `/runs` 503 → 1회 백오프 후 회복, 최종 판정 `확인됨`
  - live 앱 `/audit`에서 "예시 데이터(fixture)" 배지가 없고, 응답·health에 키 문자열(`grk_`)이 나오지 않음
- 실제 키로의 최종 확인 절차는 `docs/LIVE_SERVER_GUIDE.md` §2~§3을 따릅니다.

## 4. 보안 점검

- 소스·문서·fixture·정적 파일에서 실제 모양 키(`grk_` + 20자 이상) **0건** — 테스트의 가짜 키(`grk_test_…`)만 허용
- `.env.example`은 `GENRANK_API_KEY=` 빈 값, `.gitignore`가 `.env`·`.env.*` 제외(`!.env.example`)
- 정적 파일(`style.css`, `app.js`)에 `grk_`·`Authorization`·`GENRANK_API_KEY`·`genrank.com/api` 없음
- 패키지 내 개인정보(학교명·전화번호·이메일·이름) 0건, 평가 대상에게 말을 거는 문구 0건
- HTTP 호출은 `sixeyes/genrank/client.py` 한 곳, 로그에는 경로·상태·ms만 기록

## 5. 패키지 정보

압축 파일과 검증 기록은 `work/contest/share_packs/`에 함께 둡니다:

- `Batch26_01_GenRank_SixEyes_Impl.zip` — v1 구현(zip 최상위 `Batch26_01_GenRank_SixEyes_Impl/`) — 2026-12-21 21:19 KST
- `Batch26_01_GenRank_SixEyes_Impl.zip.sha256`, `Batch26_01_GenRank_SixEyes_Impl.validation.json`
- `Batch26_01_GenRank_SixEyes_Impl_v2.zip` — **v2 패치**(zip 최상위 `Batch26_01_GenRank_SixEyes_Impl_v2/`, `__pycache__`·`.pytest_cache`·`.env` 제외, 252 passed)
- `Batch26_01_GenRank_SixEyes_Impl_v2.zip.sha256`, `Batch26_01_GenRank_SixEyes_Impl_v2.validation.json`
