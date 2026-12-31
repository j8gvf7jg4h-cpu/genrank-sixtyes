# LIVE_SERVER_GUIDE — 실서버 키 연결·교차 검증 가이드

이 문서는 발급받은 개발 트랙 키로 블라인드 스팟 맵을 **실서버(live)** 로 전환해 확인하는 절차입니다. API 키 값은 문서·코드·저장소·채팅에 남기지 않습니다.

## 1. 준비

```bash
cd Batch26_01_GenRank_BlindSpotMap_Impl_v3
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q                     # fixture 모드 테스트 전체 통과 확인
cp .env.example .env          # .env 은 .gitignore 로 제외되어 있다
```

`.env`에 키를 넣습니다(또는 셸 환경변수로 주입):

```dotenv
GENRANK_API_KEY=grk_여기에_발급받은_키
GENRANK_MODE=live
GENRANK_BASE_URL=https://www.genrank.com/api/v2
GENRANK_DEV_TRACK=1
```

키는 발급 화면에서 한 번만 보이므로 비밀 관리자에 보관하고 `.env`에도 같은 값을 둡니다. 새 키를 재발급하면 이전 키는 1분 안에 정지되고 일·월 카운트는 승계됩니다.

## 2. 첫 점검 (live, 호출 6~8회 이내)

```bash
# 서버 기동
uvicorn sixeyes.web.app:app --factory --host 127.0.0.1 --port 8000
# 또는
python run.py

# 다른 터미널에서
curl -s http://127.0.0.1:8000/api/health | python -m json.tool
```

`/api/health`에서 확인할 것:

- `configured: true`, `mode: "live"`, `fixtureMode: false`
- `devTrackActive: true`, `devTrackUntil: "2027-01-19"`
- `quota.limits` → 평일 `{perMinute: 30, perDay: 1000, perMonth: 10000}` (일요일 KST이면 `{10, 100, 10000}`) — 화면·문서에는 분 30 · 일 1,000 · 월 10,000으로 적는다.
- `week: "2026-12-20"`, `edition: "2026-52"`, `methodologyVersion: "7.2"` (첫 감사 이후 갱신)

직접 API 응답 헤더를 확인하려면(키는 환경변수로만):

```bash
curl -s -D - -o /dev/null \
  -H "Authorization: Bearer ${GENRANK_API_KEY}" \
  "https://www.genrank.com/api/v2/runs?language=ko&scope=national&weeks=4"
```

- `X-RateLimit-Limit: 30`, `X-Quota-Limit: 1000`, `X-Quota-Month-Limit: 10000` 인지 확인(일요일 KST는 10/100, 월 10000).
- `/runs`에 `week_start 2026-12-20`, `status completed`가 있고 측정 중(`running`) 주가 없는지 확인.
- 응답 본문·헤더 전체를 로그·문서에 남기지 않습니다(키가 들어가지 않더라도 불필요한 원문 저장 금지).

## 3. 실서버 검증 시나리오

브라우저에서 `http://127.0.0.1:8000`:

1. **예시 1** 포항시 한라전기 · 전기 공사업체 · 지역 1위
   - 기대: `조건부`, "포항시 지역 1위는 사실입니다. 다만 전국 순위 188곳 안에 이 업체가 없어 전국 기준으로는 1위가 아닙니다."
   - 지역 순위 1위/53곳 · 점수 `62.8999` · AI 합의 `6/6곳` · 점수 표면 6곳 합계 `18/24`(지역 overview `questions[0].models[]` 대체 — 최상위 `models[]` 없음) · `score_summary` 20/26 안내 · `entity.site가 null` 안내 · 합의 업체 8곳(`gate.models_agreeing`)
   - 4주 추이: 지역 엔티티 `/history` points가 비어 `overview.trend` 4주로 대체(오류·빈 표 아님)
2. **예시 2** 우일이엔씨 · 전기 공사업체 · 전국 1위 (+ 조건 질문 `home-electrical-best-commercial-electrical-2`)
   - 기대: `뒷받침되지 않음`, "전국 3위/188곳, 1위가 아닙니다."
   - 조건 질문 화면: 질문 "공장이나 창고 전기 공사 잘하는 업체 추천해 줘" · **답변 내 언급 순서 2위**(응답 `entities[].rank` 최소값) · 4주 셀 `점수 표면 6곳 합계 7/24 · 합의 4/6곳 · 은퇴 표면 2곳(0/2)`(화면의 종합순위 기준 수치이며 공개 질문 페이지 1위(`7/24`, `24.6`)와 구분 표기)
3. **예시 3** 없는 업체 이름
   - 기대: `확인 불가` ("찾을 수 없었습니다") — 검색 호출 1회만 사용
4. 숨고 · 전기 공사업체 · 전국 1위 → `확인됨` 쪽으로 5칸 계산
5. 이카운트 ERP · 산업별 전문 소프트웨어 · 상위 10위 안 → 10위/859곳, 점수 `98.5691`, 질문 23개 롤업 안내
6. 같은 주 공개 화면 수치와 대조:
   - `https://www.genrank.com/ko-kr/c/services-home-electrical`
   - `https://www.genrank.com/ko-kr/c/services-home-electrical/r/pohang`
   - 검증서의 측정 주 `2026-52`, 방법론 `v7.2`, 출처: GenRank.com 표시 확인
   - 2026-12-21 실서버 교차 검증 정정: 지역명 `포항시`, 공장 질문 slug `home-electrical-best-commercial-electrical-2`, 평탄 `cells_4w.cells` + `entity_id` 필터(`docs/API_QUIRKS.md` 표의 `+ (v2)` 항목)
7. `/api/health`의 `cache.hits/misses`, `quota.remaining`, `prewarmedExamples`(기동 직후 3), `internalMinuteCap`(`{weekday:28,sunday:8}`) 확인
8. 검색 노출 점검: `/og.png`(200, image/png), `/b/services-home-electrical/hanra-electric`(200 브랜드 페이지), `/sitemap.xml`(`<lastmod>`·`/b/` 포함), `/about`·`/docket` meta description이 홈과 다른지 확인

## 4. 모드 전환과 안전장치

- `GENRANK_MODE=auto`(기본): `GENRANK_API_KEY`가 있으면 live, 없으면 fixture. `fixture`로 강제하면 키가 있어도 외부 호출 없이 예시 데이터로 동작합니다.
- fixture와 live는 화면 배지로 구분됩니다: fixture는 "예시 데이터(fixture) — 실제 API 응답이 아닙니다", live는 배지 없음.
- 실패 대응:
  - `401 UNAUTHORIZED`/`403 FORBIDDEN` → "GenRank 연결 설정을 확인해 주세요" 화면(키 값 비노출)
  - `MINUTE_CAP`(내부 평일 분당 28회) → 429 + `Retry-After: 60`, "잠시 요청이 몰렸습니다 · 잠시 후 1분 뒤 다시 시도해 주세요" 화면(대표 예시 3건은 프리워밍 저장본으로 계속 열림)
  - `429 QUOTA_EXCEEDED` 또는 가드 → "오늘 API 한도를 다 썼습니다" 화면. 캐시가 있으면 캐시로 제공
  - `SUNDAY_NEW_CALL_CAP` → 429 + `Retry-After: 60`, "일요일은 주간 측정일이라 새 호출을 줄입니다" 화면
  - `503 UNAVAILABLE`·타임아웃 → 1회 재시도 후 부분 결과(`limits[]`에 표시)
  - `X-GenRank-Stale` → "지연 대체 응답" 배지와 시각 표시
- 한도 보호: 평일 일 잔여 ≤20, 일요일 ≤25, 월 잔여 ≤300이면 새 호출 중단. 평일 분당 내부 상한 28회, 일요일(KST)은 새 호출 30회 상한·`/runs` 5분 스로틀·분당 내부 상한 8회.
- 프리워밍: 기동 시 대표 예시 3건을 한 번만 계산해 `example_cache`에 둡니다(분당 상한에서 8회 여유를 남기고 중단, 실패 시 즉시 중단·재시도 없음). `SIXEYES_PREWARM=0`으로 끕니다. live에서는 업종 공유 호출 캐시 적중으로 총 16회 안팎의 호출만 씁니다.
- **2027-01-19 KST** 이후에는 개발 트랙 한도 상향이 끝나 기본 키 한도(분 10 · 일 100 · 월 1,000)로 자동 전환됩니다(`DEV_TRACK_UNTIL`). `GENRANK_DEV_TRACK=0`으로 미리 기본 한도 동작을 시험할 수 있습니다.
- 공모전 제출 마감: **2027-01-11 23:59 KST**.

## 5. fixture 갱신(에디션이 바뀌었을 때)

fixture는 2026-52 실측 요약으로 고정되어 있습니다. 새 주 기준 예시를 갱신하려면 live 모드로 같은 시나리오를 호출해 `fixtures/*.json`의 해당 파일을 같은 모양으로 갱신하면 됩니다(전체 인덱스 덤프 저장 금지 — 화면에 필요한 업체·카테고리 단위 최소 표본만). 수치를 바꾼 뒤에는 `pytest -q tests/test_fixture_validation.py`로 기준값도 함께 갱신합니다.

## 6. 배포 메모

- 실행: `uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT`
- 환경변수: 호스팅 콘솔에 `GENRANK_API_KEY`를 서버 전용으로 등록(브라우저 노출 변수 금지). `.env`는 커밋하지 않습니다.
- 상태 확인: `GET /api/health`
- 정적 파일은 패키지 내부 `sixeyes/web/static`에서 제공합니다(외부 CDN 없음).
- 저장소에 키가 없는지 확인: `grep -rnE "grk_[A-Za-z0-9_]{20,}" .` → 테스트의 가짜 키(`grk_test_…`) 외 0건.


## v6 지도·배틀 live 확인

- `GET /api/health` → `appVersion: "v6"`, `mapCache: [{"category": "services-home-electrical", "week": "2026-12-20", "regions": 17, "measured": N}]`.
- `GET /api/map/services-home-electrical.json` → `/regions`의 `leaves[].published` 지역만 `measured: true`이고 나머지는 회색('측정 전')입니다. live는 한 번에 최대 10개 지역(질문 목록+결과 2회 = 20회)만 조회합니다.
- `GET /` 첫 HTML → 인라인 SVG 지도(`class="chart korea-map"`), `#region-panel`, `#blind-battle`(6카드), `#action-board`(4버튼), `#weekly-challenge`.

## v8.3 live 확인 포인트 — 비전기 업종 API 호출 0회(0feb157) · AI 착시 live 실측

- live 모드에서 전기공사(`electrical` / `services-home-electrical`) 외 업종(`hvac`·`plumbing`·`facility`)을 조회하면 GenRank.com API 호출은 **0회**여야 합니다. 응답은 즉시 `대조 준비 중`입니다.
  - `GET /api/slips/busan/hvac.json` → 200 JSON `status:"pending"`, `apiCalls:0`, `message:"대조 준비 중 — …"`
  - `GET /api/market-gap.json?job=hvac` → `supported:false`, `regions:[]`, `headline`에 `대조 준비 중`
  - `GET /b/services-home-hvac/…` · `/c/services-home-hvac` · `/q/…`(비전기 질문 slug) → 200 `대조 준비 중` 안내(`render_pending_page`), API 호출 0회
  - `GET /sitemap.xml` → live에서는 전기공사 업종만 질문·브랜드 URL을 조회(비전기 업종 0회)
- `GET /api/health.callslip.hotfixes`에 `v8.3-non-electrical-api-block-0feb157`이 있어야 합니다.
- `GET /api/market-gap.json`(job=electrical)이 live 실측값(2026-52 기준: 등록 3,281곳 · AI 언급 24곳(0.7%) · 명부 확인 16곳(66.7%) · 투명인간 3,257곳(99.3%) · 대구 6/6 · 광주 4/6 · 부산 3/6 · 대전 3/6)과 일치하는지 확인합니다.


---

## v8.4 live 확인 포인트 (2026-12-24)

- `GET /` 첫 HTML: `#reversal-banner`(live 실측 2026-52 — `AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)`, `data-market-basis="live"`) · `#gap-bars`(`대구 6/6 (100.0%)`·`광주 4/6 (66.7%)`·`부산 3/6 (50.0%)`·`대전 3/6 (50.0%)`) · `[data-share-card]` · `[data-promoted-ics]` · `[data-next-actions]`(`data-next-kind="not_found"` → `[등록번호 문의 문구 복사]`·`[공식 조회처 열기]`) · `DEMO FALLBACK` 배지 사라짐.
- `GET /?region=gwangju&job=electrical&bizname=남광건설 주식회사` → `data-next-kind="call"` · `href="tel:0622323111"` · `[통화 기록 남기기]`.
- `GET /?region=daegu&job=electrical&biz=daesung-electric` → `data-next-kind="find_number"` · `https://map.naver.com/p/search/...` · `[검색어 복사]` · `[분기 재확인]`.
- `GET /api/market-gap.json?job=electrical` → `reversal{unconfirmedCount:8, unconfirmedPct:33.3, headline}` · `gapBars[4]`. 비전기 업종은 `supported:false`(`대조 준비 중`)·API 0회.
- `GET /q/{live 전기공사 질문 slug}` → 신선한 주간 캐시 peek(API 0회)으로 200 정상 렌더(번들 fixture 13개 밖의 live 질문도).
- `GET /api/health` → `appVersion:"v8.4"` · `callslip.hotfixes`에 `v8.3.1-q-slug-weekly-cache-peek-0d7443c`·`v8.4-reversal-headline-svg-share`·`v8.4-deadend-zero-next-actions`·`v8.4-responsive-2col-mobile-1col`.
