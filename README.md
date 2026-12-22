# 여섯눈 (SixEyes) — AI 추천 주장 검증서

**배포:** https://genrank-sixtyes.onrender.com · **저장소:** https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes · **기반 커밋:** `37f5824` + v4 패치 · **버전:** v4 · **참가번호:** 0248 · **측정 주:** 2026-52 (2026-12-20 에디션) · **방법론:** v7.2 · **출처:** GenRank.com

공장·물류창고·상가 건물의 설비와 계약을 맡은 총무·설비 담당자가, 협력업체에서 "AI 추천 1위"라는 제안서를 받아 계약 품의를 올리기 전에, GenRank.com 한국어 지수의 여섯 개 AI 서비스가 실제로 각각 무엇을 말했는지 대조해 한 장의 검증서로 남기는 웹 서비스입니다.

**v4 패치(1차 AI 심사 36.0/80 대응)** — 첫 화면 `/` 첫 GET 응답 HTML에 **2026-52 / v7.2 실측 샘플 검증서 카드**(판정 배지·주장 vs 실측 근거표·AI 6곳 합의 구조·발급번호)를 JS 없이 바로 그리고, `https://www.genrank.com/...` 직링크를 샘플·검증서·브랜드·근거표 각 행에 붙였습니다. 검증서·샘플 하단에는 **증빙 인쇄(`window.print()`) · 주장 수정 문구 복사 · 다음 에디션(2026-53) 재확인 체크리스트** 후속 조치 블록과 375px~768px 모바일 CSS(`.table-wrap` 가로 스크롤·44px 터치 영역)를 넣었습니다. 스크린샷은 [`docs/screenshots/`](docs/screenshots/)에 있습니다.

지금은 업체가 보낸 ChatGPT 답변 캡처 한 장을 그대로 믿거나 대조를 포기합니다. 여섯눈은 업체 이름·업종·(선택) 지역·(선택) 우리 조건 질문을 넣으면 ① 전국·지역 순위와 4주 추이, ② AI 서비스 6곳의 언급 수, ③ 우리 조건 질문에서의 언급, ④ 답변 인용 출처, ⑤ 함께 언급된 업체를 모아 **확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가**를 결정적 규칙으로 판정하고, 인쇄 가능한 검증서(HTML·PDF 인쇄)로 발급합니다. GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 새 에디션으로 바뀌므로, 같은 주·같은 입력이면 같은 발급번호로 다시 열립니다.

- 배포 URL: **https://genrank-sixtyes.onrender.com** (바로 열 수 있으며, 다시 열어도 같은 주·같은 입력이면 같은 발급번호로 재현됩니다)
- 기준 에디션: **2026-52 (2026-12-20 에디션, 방법론 v7.2)** · 측정 중 주 없음 · 다음 방법론 v7.3(2026-12-27 적용 예고)
- 데이터 출처: **출처: GenRank.com** — GenRank.com API v2 (`/api/v2/`, 한국어 `language=ko`)
- 공모전 제출 마감: **2027-01-11 23:59 KST** · 개발 트랙 API 한도 상향 기한: **2027-01-19 KST**
- 로그인·회원가입·쿠키·분석 도구 없음. 검증 대장은 이 기기의 브라우저 저장소(localStorage)에만 저장됩니다.
- API 키는 코드·저장소·문서·fixture 어디에도 없고 **서버 환경변수 `GENRANK_API_KEY`로만** 주입합니다. 키가 없거나 `GENRANK_MODE=fixture`이면 화면에 **예시 데이터** 배지와 함께 2026-52 실측 요약 수치로 만든 fixture로 전 흐름이 동작합니다. 실서버(live) 연동·실데이터 교차 검증·배포는 완료되어 위 주소에서 운영 중입니다.

---

## 이미 많이 나온 형식과 무엇이 다른가

**결정적 규칙 기반 판정서 + 빈칸 근거 + 업체 확인 체크리스트 + 발급번호**를 내는 검증서입니다. 이미 많이 나온 다음 형식들과는 다릅니다.

- ① 브랜드 이름으로 AI 추천·언급률·인용 출처를 보여 주는 **리포트**가 아닙니다. 업체가 보낸 "AI 추천 1위"라는 **주장을 입력으로 받아**, 결정적 규칙으로 확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가를 계산한 **판정서**입니다.
- ② 순위를 표·차트·대시보드로 다시 보여 주는 화면이 아닙니다. 결과물은 인쇄·PDF가 되는 한 장의 문서이며, 근거 5칸에서 **빈칸 근거**는 숨기지 않고 그대로 드러냅니다.
- ③ AI 서비스별 합의·불일치를 견주는 화면이 아닙니다. 합의 수는 근거 한 칸일 뿐이고, 최종 출력은 **업체에 확인할 것(체크리스트)** 과 **발급번호**입니다.
- ④ API 위에 붙인 챗봇·검색창이 아닙니다. LLM 추측 없이 숫자에서만 판정하고, 같은 주·같은 입력이면 같은 발급번호로 다시 열립니다.

| 구분 | 내용 |
|---|---|
| 쓰는 사람 | 공장·창고·상가의 설비·총무·구매 담당자 |
| 쓰는 순간 | 협력업체 견적·제안서를 받은 뒤 **계약 품의 전**, 그리고 다음 주 에디션이 바뀌었을 때 |
| 다시 여는 이유 | 순위·AI 합의·출처가 주마다 달라지므로 대장이 "지난주와 달라진 점"을 알려 줌 |
| 결과물 | 한 장의 **검증서**(발급번호·측정 주·방법론·판정 도장·근거 5칸 표·근거 표·한계·업체 확인 체크리스트·출처) |
| 판정 | `확인됨` / `조건부` / `뒷받침되지 않음` / `확인 불가` — LLM 추측 없이 숫자에서만 생성 |

### 근거 5칸

| 칸 | 보는 것 | 충분 | 주의 | 빈칸 |
|---|---|---|---|---|
| ① 순위 | 주장한 범위의 순위 일치 | 주장과 정확히 일치 | 범위가 다름(전국↔지역) | 불일치 또는 순위 없음 |
| ② 꾸준함 | 질문 수·4주 순위 폭·신규 여부 | 질문 3개 이상·폭 ≤3·신규 아님 | 질문 2개·폭 4~10·신규 | 질문 1개 이하·폭 >10 |
| ③ AI 합의 | 점수 표면 6곳 중 `mentions > 0` 수 | 5~6곳 | 3~4곳 | 0~2곳 |
| ④ 근거 출처 | 제3자 인용 도메인 수(자사 제외) | 3곳 이상 | 1~2곳 | 0곳 |
| ⑤ 조건 일치 | 우리 조건 질문에서의 순위/언급 | 조건 질문 상위 3위 안 | 답변에서 불림 | 안 불림 |

- 기본 일치 + 빈칸 0 + 주의 ≤1 → **확인됨**
- 기본 일치 + 그 밖(약한 칸 1개 이상 또는 주의 2개 이상) → **조건부** (빈칸 3개 이상이면 "근거가 약함", 핵심 칸 3개가 unknown이면 "판정 보류")
- 기본 불일치 또는 그 범위 순위 없음 → **뒷받침되지 않음**
- 업체 미발견·범위 데이터 없음 → **확인 불가**

임계값은 `sixeyes/audit/rules.py` 한 곳에 모여 있습니다.

---

## 빠른 시작 (fixture 모드 — 키 없이 1분)

Python 3.11+ 기준입니다.

```bash
cd Batch26_01_GenRank_SixEyes_Impl_v4
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python run.py
# 브라우저: http://127.0.0.1:8000 — 배포판: https://genrank-sixtyes.onrender.com
```

- `GENRANK_API_KEY`가 없으면 자동으로 fixture(예시 데이터) 모드로 동작합니다. 첫 화면과 검증서 상단에 **예시 데이터(fixture)** 배지가 붙습니다.
- 대표 예시 3건은 앱이 시작될 때 한 번 미리 계산해 메모리(예시 캐시)에 두므로, 한도(분당 상한 포함)와 무관하게 저장본으로 바로 열립니다.
  1. **포항시 한라전기 · 전기 공사업체 · 지역 1위** → `조건부` ("포항시 지역 1위는 사실, 전국 순위 188곳 안에는 없어 전국 1위는 아님")
  2. **우일이엔씨 · 전기 공사업체 · 전국 1위** → `뒷받침되지 않음` ("전국 3위/188곳, 1위가 아닙니다")
  3. **없는 업체 이름** → `확인 불가` ("찾을 수 없었습니다")

### 화면·경로

| 경로 | 역할 |
|---|---|
| `/` | 주장 접수 — 히어로 1~2줄 + 예시 3개 버튼, **2단(검증 입력 폼 + 2026-52 / v7.2 실측 샘플 검증서 카드)**. 첫 GET 응답 HTML에 판정 배지·주장 vs 실측 근거표(근거 5칸 각 행 원문 직링크)·AI 6곳 합의 구조(6표면 18/24)·발급번호·후속 조치 블록을 JS 없이 렌더. 차별점 4줄은 접이식 `<details>`로 이동 |
| `/audit?...` | 검증서(서버 렌더링). 업체 후보가 여럿이면 후보 선택 화면. 공유 링크이며 canonical·Article JSON-LD를 가짐. 근거 5칸·AI 서비스·근거 출처 표 각 행에 GenRank.com 원문 직링크(`target="_blank" rel="noopener"`), 하단에 **후속 조치 블록**(증빙 인쇄 `window.print()` / 판정별 주장 수정 문구 + 원클릭 복사 / 다음 에디션 2026-53 재확인 체크리스트, 예상 확인 시점 2026-12-27 00:30 KST) |
| `/c/{category}` | 업종 페이지 — 업종 소개·측정 질문 목록·GenRank.com 업종 링크 (SSR, CollectionPage JSON-LD) |
| `/q/{slug}` | 질문 페이지 — 질문 원문·업종·GenRank.com 질문 링크 (SSR, QAPage JSON-LD) |
| `/b/{category}/{entity}` | **업체(브랜드) 전용 200 SSR 페이지**(v3) — 전국 순위·점수, 4주 추이, AI 6곳 언급/측정, 상위 질문, 함께 언급된 업체, "이 업체로 검증서 만들기". canonical은 `/b/{category}/{entity_slug}` |
| `/docket` | 이 기기의 검증 대장(localStorage)과 주간 재검 안내 (고유 meta description) |
| `/about` | 원칙·용어·한도, "무엇이 새로운가" (고유 meta description) |
| `/robots.txt` | `Allow: /` + `Sitemap: …/sitemap.xml` |
| `/sitemap.xml` | 페이지별 `<lastmod>`가 붙은 사이트맵 — `/`, `/about`, `/docket`, `/c/…`, `/q/…`, 대표 브랜드 `/b/{category}/{entity}`(업종마다 상위 5곳) |
| `/og.png` | 공유 그림 1200×630 PNG (`/static/og.png`도 그대로 200). 모든 페이지 `og:image`가 이 경로를 가리킴 |
| `/api/health` | 운영 상태 JSON(주·방법론·남은 한도·내부 분당 상한·프리워밍 예시 수·캐시, 키 없음) |
| `/static/style.css` | v4 375px~768px 모바일·태블릿 미디어쿼리, `.table-wrap` 가로 스크롤, 44px 터치 영역, 2단 `.top-grid`, 후속 조치 `.followup-grid`, A4 `@media print` 스타일 |
| `/static/app.js` | 대장 저장·링크 복사·주장 수정 문구 클립보드 복사(`data-copy-text`)·재확인 체크리스트 저장(localStorage `sixeyes.recheck.v1`)·폼 보조(조회 중 안내, 외부 호출 없음) |
| `docs/screenshots/` | Playwright 헤드리스 캡처 — `home_375x812_mobile.png` · `home_1280x800_desktop.png` · `home_sample_card_*.png` · `audit_*.png` · `audit_followup_*.png` (+ 전체 페이지 `*_full.png`) |

- 오류 페이지(400/404/429/502/503)는 `<meta name="robots" content="noindex">`를 붙이고 canonical을 생략합니다.
- 모든 정상 페이지는 SSR 본문·페이지별 `<title>`·`meta description`·`canonical`·OG 태그·JSON-LD(WebApplication/Article/CollectionPage/QAPage 등)를 갖습니다.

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

- `sixeyes/genrank/client.py`가 유일한 HTTP 호출 지점이며 `Authorization: Bearer $GENRANK_API_KEY` 헤더를 서버에서만 붙입니다. 브라우저·정적 파일·검증서 HTML·`/api/health`에는 키가 나가지 않습니다.
- 자세한 절차(첫 점검, 한도 확인, fixture↔live 전환, 배포)는 [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md)를 따릅니다.
- `GENRANK_PUBLIC_URL`로 canonical·sitemap·og:image에 쓰는 공개 주소를 덮어쓸 수 있습니다(기본 `https://genrank-sixtyes.onrender.com`).
- `SIXEYES_PREWARM=0`으로 기동 시 대표 예시 3건 프리워밍을 끌 수 있습니다(기본 켜짐).

### 한도 상수 (API v2.11.2 · v2.12.0, 2026-12-21 기준)

| 구분 | 분당 | 하루(KST) | 한 달(KST) |
|---|---|---|---|
| 개발 트랙 평일 | **30** | **1,000** | **10,000** |
| 개발 트랙 일요일(KST) | 10 | 100 | **10,000 유지** |
| 상향 기한(2027-01-19 KST) 이후 기본 키 | 10 | 100 | 1,000 |

- 개발 트랙 기한: **2027-01-19 KST** — 코드 상수(`sixeyes/config.py: DEV_TRACK_UNTIL`)와 화면·`/api/health`에 표시
- 내부 안전 상한: **평일 분당 28회**(v3, 공식 30/분 안에서 2회 여유), 일요일 8회 / 일요일 새 호출 30회 / 일요일 `/runs` 확인 5분에 1회 / 일·월 한도 잔여 바닥 보호(평일 20, 일요일 25, 월 300)
- 내부 분당 상한에 걸리면 429 + `Retry-After: 60` 헤더와 **"잠시 요청이 몰렸습니다 · 잠시 후 1분 뒤 다시 시도해 주세요"** 안내를 보냅니다. 오늘·이번 달 한도 소진("오늘 API 한도를 다 썼습니다 · 내일 00:00(KST)")과 문구·헤더가 분리되어 있습니다.
- 대표 예시 3건은 기동 시 한 번만 계산해 예시 캐시에 두며(실패하면 즉시 중단·재시도 없음, 분당 상한에서 8회 여유를 남기고 중단), 요청 시에는 한도와 무관하게 저장본으로 열립니다.
- 주간 캐시: 같은 (주, 경로, 파라미터) 조합은 두 번 부르지 않고, TTL은 다음 일요일 00:00 KST + 30분입니다.

---

## 사용한 GenRank.com API 경로 (`/api/v2/...`)

모든 호출은 `https://www.genrank.com/api/v2` 기준이며 `sixeyes/genrank/endpoints.py`의 빌더를 거치고 `language=ko`를 붙입니다(키는 `Authorization: Bearer` 헤더, 서버에서만). 아래 표는 v4에서 실제로 호출 중인 `/api/v2/...` 엔드포인트와 용도입니다.

| 메서드·경로 (`/api/v2` 기준) | 쓰는 곳 |
|---|---|
| `GET /api/v2/runs?language=ko&scope=national&weeks=4` | 최신 완료 주·측정 중 주 확인 (`/api/health`, 모든 감사) |
| `GET /api/v2/categories?q={key}&limit=10&language=ko` | 업종 key 존재·한글명·전체 질문 수 확인 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=100` | 전국 순위·점수·이전 주 순위, 사이트맵 대표 브랜드 목록 |
| `GET /api/v2/categories/{key}/history?language=ko&weeks=8&top=10&entity={id}` | 주별 순위 추이(4주 표시) |
| `GET /api/v2/categories/{key}/matrix?language=ko&limit=15&pin={id}` | AI 서비스 6곳 언급/측정 표 |
| `GET /api/v2/categories/{key}/questions?language=ko` | 업종 질문 목록(접수 화면·`/c/`·`/q/`·샘플 카드) |
| `GET /api/v2/categories/{key}/questions?language=ko&region_id={region}` | 지역 질문 목록(지역 선택 시) |
| `GET /api/v2/categories/{key}/citations?language=ko&limit=20&urls=3` | 인용 출처 도메인(업체 개요에 출처가 없을 때 보완) |
| `GET /api/v2/questions/{slug}/results?language=ko` | 조건 질문 결과(답변 내 언급 순서·4주 셀 합계) |
| `GET /api/v2/questions/{slug}/results?language=ko&region_id={region}` | 지역 질문 결과 |
| `GET /api/v2/entities/search?language=ko&q={name}&limit=10` | 업체 이름 검색·후보 선택 |
| `GET /api/v2/entities/{id}/overview?language=ko` | 업체 개요(업종별 순위·상위 질문·함께 언급·인용 출처·추이). 한글 slug는 퍼센트 인코딩해 그대로 조회(v3.1) |
| `GET /api/v2/entities/{id}/overview?language=ko&region_id={region}` | 지역 업체 개요(지역 순위·합의 업체 수) |
| `GET /api/v2/regions?language=ko` | 지역 목록(접수 화면 지역 선택·지역명) |
| `GET /api/v2/models?language=ko` | AI 점수 표면 6곳 이름·가중치 |
| `GET /api/v2/methodology?language=ko` | 방법론 버전 확인(순위 응답에 없을 때) |

`GET /api/v2/categories/{key}`(업종 상세)는 클라이언트에 있으나 현재 화면은 `categories?q=`와 `questions`로 같은 정보를 채웁니다.

### 직링크 대상 `https://www.genrank.com/ko-kr/...`

| 화면 링크 | 어디에 붙나 |
|---|---|
| `/ko-kr/e/{slug}` | 샘플 카드·검증서 근거 5칸 각 행(순위·꾸준함·근거 출처), 근거 출처 표 각 행, 함께 언급 업체, `/b/` 브랜드 페이지 |
| `/ko-kr/c/{category}` · `/ko-kr/c/{category}/r/{region}` | AI 합의·조건 일치 행, AI 서비스 표 각 행, 순위 박스, `/c/` 업종 페이지 |
| `/ko-kr/q/{slug}` | 조건 일치 행, 조건 질문·상위 질문 각 행, `/q/` 질문 페이지 |

---

## API 실측 구조 주의점 8가지 반영

실제 응답이 문서와 다른 8가지를 파서·UI·테스트에 모두 반영했습니다. 상세 표는 [`docs/API_QUIRKS.md`](docs/API_QUIRKS.md).

1. `/history`의 `points[]`는 `entities[].points[]`가 아니라 **응답 최상위 배열**
2. `/matrix`의 `window`에 `weeks` 없음(`from_week`/`to_week`로 주 수 계산), `surfaces[].weight`는 **0~100 정수 스케일**(`/models`는 0~1)
3. 질문 결과 `cells_4w`는 **평탄 배열**(각 행에 `entity_id`·`model_id`·`trials`·`mentions`)이고 **8표면**(6 점수 + 은퇴 2표면 과거 주 1 trial) — 합의 수는 점수 표면 6곳만 세고, `entity_id`로 대상 업체 행만 고른다. **지역 질문 `models[].weight`가 전국과 다름**(포항시 Naver AI Briefing 0.33 등)
4. `questions?region_id=`의 `meta.scope`가 `"national"`, `region_id: null` → **쿼리 파라미터 기준으로 scope 구분**
5. 질문 결과 `models[].collection`이 serpapi 표면도 `"api"`(`/models`는 `"serp"`) → 값 그대로 보존·표시
6. `citations[].type`의 `blog.naver.com`은 `"portal"` → 재분류하지 않고 유형 그대로 + "블로그" 표시만
7. `/methodology`의 `question_rank_formula`·`publish_gate`는 `null` → null 안전 처리
8. 국내 질문 `gate`는 전부 `null`(지역 질문 전용 발행 기준) → v7.3(12-27) 합산 목록을 단정하지 않음
- 추가: **v2.12.0 `entity.site`는 `null`일 수 있음**(한라전기 `site: null`) → `website`/`site.host` 둘 다 null 안전 처리
- 추가(v2 실서버 교차 검증): **지역 overview에는 최상위 `models[]`가 없다** → `overview.questions[].models[]`(점수 6표면 + 은퇴 2표면) 또는 지역 질문 결과 `cells_4w.cells`로 대체 집계한다. 지역 합의 업체 수는 지역 질문 `gate.models_agreeing`(8), 지역명 실값은 `포항시`(검색 별칭 `포항` 유지), 지역 엔티티 `/history` points는 비어 있어 개요 `trend`로 대체한다. 조건 질문 예시 slug는 실서버 active 8개에 있는 `home-electrical-best-commercial-electrical-2`이며, 화면의 "답변 내 언급 순서"(개별 답변 내 최소 순위)는 공개 질문 페이지 종합순위(4주 셀 합계 기준)와 구분해 표기한다

### 2026-52 실측 수치 (fixture 기준값)

| 항목 | 값 |
|---|---|
| 전기 `services-home-electrical` | 188곳 · 질문 active 8 / retired 5 · 1 숨고 `200.9959` · 2 미소 `97.8349` · 3 우일이엔씨 `68.6598` · 4 바른전기 `68.4052` · 5 당근 `45.3892` |
| 포항시 `44972680-30c1-4b92-9561-a584159d8a69` (`pohang`, `services-home-electrical--pohang`) | 53곳 · 8곳 합의(`gate.models_agreeing`) · 1위 한라전기 `62.8999` — 지역 overview에는 최상위 `models[]`가 없고 `questions[0].models[]` 6점수 표면 `18/24` + 은퇴 2표면 `1/1`씩(`score_summary` `20/26`) |
| 전기 공장 질문 `home-electrical-best-commercial-electrical-2` | 우일이엔씨 4주 셀 `7/24` · 합의 `4/6`곳 · 은퇴 2곳 `(0/2)` · 공개 질문 페이지 종합순위 1위 vs 응답 `entities[].rank` 최소값(답변 내 언급 순서) 2위 |
| 대표 6 key | `services-home-electrical`, `services-home-plumbing`(190), `services-home-roofing`(182), `services-home-hvac`(208, 신규), `products-home-tools`(438), `software-industry`(859, Q23, 이카운트 ERP `98.5691` 10위) |
| 참고 | `services-home-pest-control`(132) |

fixture의 전체 목록과 "실측값 vs 예시값" 구분은 [`docs/FIXTURE_NOTES.md`](docs/FIXTURE_NOTES.md)에 적었습니다.

---

## v3 패치 요약

1. **429 / 분당 상한**: `sixeyes/genrank/quota.py` 평일 내부 상한 15 → **28** (`INTERNAL_MINUTE_CAP_WEEKDAY`). `sixeyes/web/app.py`에서 `MINUTE_CAP`을 전용 분기로 분리해 **"잠시 요청이 몰렸습니다"** + **"잠시 후 1분 뒤 다시 시도해 주세요"** + **`Retry-After: 60`**을 반환(기존 "오늘 API 한도를 다 썼습니다 · 내일 00:00(KST)" 문구와 분리). `SUNDAY_NEW_CALL_CAP`도 별도 안내. 대표 예시 3건은 기동 시 프리워밍한 예시 캐시로 열어 분당 상한과 무관하게 동작.
2. **검색 노출**: `/og.png` 200 서빙(meta `og:image`도 `/og.png`로 정합), `/b/{category}/{entity}`를 302 리다이렉트에서 **200 SSR 브랜드 페이지**로 전환, `sitemap.xml`에 대표 브랜드 URL(업종마다 상위 5곳)과 모든 URL의 `<lastmod>` 추가, `/about`·`/docket` 고유 meta description, JSON-LD(WebApplication/Article/CollectionPage/AboutPage/QAPage) 추가, 오류 페이지 `noindex`·canonical 생략.
3. **렌더 버그**: 없는 업체 보고서의 "이 업체가 점수를 받은 질문 수: **0개**" (None일 때 숫자 누락 수정), 업종 한글명이 없을 때 key가 중복 표시되던 문제를 대표 업종 표에서 한글명을 찾아 대체. 보고서에 GenRank.com 업체(`/e/{slug}`)·질문(`/q/{slug}`) 딥링크 보강.
4. **README 최신화**: 배포 URL·화면/SEO 경로·사용한 GenRank API 경로 표·v3 요약 정리, 미배포 납품 문구 제거.
5. **독창성·디자인**: 첫 화면·`/about`·README에 차별점(결정적 규칙 기반 판정서 + 빈칸 근거 + 업체 확인 체크리스트 + 발급번호) 명시. `.claim-box` 왼쪽 색 띠 제거, 근거 5칸 숫자 상자 격자를 표(`table.evidence-table`)로 정리.

---

## v4 패치 요약 — 1차 AI 심사(36.0/80) 대응 6가지

| # | 심사 지적 | 이전(v3) | v4 after |
|---|---|---|---|
| 1 | 핵심 가치·증거가 첫 HTML에 안 보임 | `/` 첫 HTML은 접수 폼과 설명만, 샘플 결과는 클릭 후 `/audit`에서 | `/` 첫 GET HTML에 **2026-52 / v7.2 실측 샘플 검증서 카드**를 JS/클릭 없이 렌더 — 판정 배지(조건부), **주장 vs 실측 근거표**(근거 5칸 각 행에 주장·실측·상태·원문), **AI 6곳 합의 구조**(ChatGPT·네이버 AI 브리핑·네이버 AI탭·Claude·Gemini·구글 AI 개요 6표면 합계 **18/24**·합의 **6/6곳**), 발급번호 `YS-2026-12-20-services-home-electrical-hanra-electric`, 배지 "**현재 보고 계신 화면은 2026-52 / v7.2 실측 샘플입니다**". 예시 3건 버튼 유지. 프리워밍 `example_cache` 우선, 비어 있으면 즉석 계산(live 실패 시 500 없이 샘플 카드만 생략) |
| 2 | GenRank 연결 0/5 | 보고서에 업체·질문 딥링크 몇 개만 | 샘플 카드·`/audit`·`/b/`·`/c/`·`/q/`의 각 데이터·업체·카테고리·질문 행 옆에 `https://www.genrank.com/ko-kr/...` 직링크(`target="_blank" rel="noopener"`). `/` HTML **14개**, `/audit` **25개 이상**, `/b/` 5개 이상의 genrank.com 링크 노출 |
| 3 | 첫 화면이 길고 핵심이 fold 아래 | 히어로 + 차별점 4줄 + 폼 세로 나열 | 히어로를 1~2줄로 축소, **폼 + 샘플 카드 2단 `.top-grid`**를 최상단에 배치(1280×800에서 둘 다 above the fold), 차별점 4줄은 접이식 `<details class="diff-card">`로 이동, `/about`에 원칙 유지 |
| 4 | 결과 후속 액션 없음 | 인쇄/링크 복사/대장 저장 버튼만 | `/audit`과 `/` 샘플 카드 하단에 **후속 조치 블록** — ① **증빙 인쇄 / 캡처 저장**(`window.print()` + `@media print`) ② **주장 수정 문구 복사**(판정별 대체 문구 + 원클릭 클립보드 복사 `navigator.clipboard`/폴백) ③ **다음 에디션 2026-53 재확인 체크리스트**(체크박스 5개, 예상 확인 시점 **2026-12-27 00:30 KST** 이후, 브라우저 localStorage 저장) |
| 5 | 모바일 시각 구성 근거 없음 | `max-width: 480px` 표 카드 전환만 | `@media (min-width: 375px) and (max-width: 768px)` 명시, `.table-wrap` 가로 스크롤 래퍼, 버튼·칩·내비 `min-height: 44px`, 481~768px 표 `min-width` + 스크롤, 375px 이하 폰트·패딩 최적화. Playwright 헤드리스로 **375×812 모바일·1280×800 데스크톱 스크린샷** 캡처 → [`docs/screenshots/`](docs/screenshots/) |
| 6 | README API 경로 표기 불명확 | `/runs` 등 상대 경로만 | 실제 호출 중인 **`/api/v2/...` 엔드포인트 표**(16개 경로·용도)와 **`https://www.genrank.com/ko-kr/...` 직링크 표**로 최신화, 버전 **v4**·참가번호 **0248**·기반 커밋 `37f5824` 명시 |

### 스크린샷 (Playwright 헤드리스, fixture 모드 2026-52 실측 데이터)

| 화면 | 1280×800 데스크톱 | 375×812 모바일 |
|---|---|---|
| `/` 첫 화면 | [`docs/screenshots/home_1280x800_desktop.png`](docs/screenshots/home_1280x800_desktop.png) | [`docs/screenshots/home_375x812_mobile.png`](docs/screenshots/home_375x812_mobile.png) |
| `/` 샘플 검증서 카드 | [`docs/screenshots/home_sample_card_1280x800_desktop.png`](docs/screenshots/home_sample_card_1280x800_desktop.png) | [`docs/screenshots/home_sample_card_375x812_mobile.png`](docs/screenshots/home_sample_card_375x812_mobile.png) |
| `/audit` 검증서 | [`docs/screenshots/audit_1280x800_desktop.png`](docs/screenshots/audit_1280x800_desktop.png) | [`docs/screenshots/audit_375x812_mobile.png`](docs/screenshots/audit_375x812_mobile.png) |
| `/audit` 후속 조치 블록 | [`docs/screenshots/audit_followup_1280x800_desktop.png`](docs/screenshots/audit_followup_1280x800_desktop.png) | [`docs/screenshots/audit_followup_375x812_mobile.png`](docs/screenshots/audit_followup_375x812_mobile.png) |
| `/` 전체 페이지(참고) | [`docs/screenshots/home_1280x800_desktop_full.png`](docs/screenshots/home_1280x800_desktop_full.png) | [`docs/screenshots/home_375x812_mobile_full.png`](docs/screenshots/home_375x812_mobile_full.png) |

- 시각 검수 결과: 1280×800에서 히어로·입력 폼·샘플 카드 상단(판정 배지·주장 vs 실측 근거표 첫 행)이 한 화면에 보이고, 375×812에서 가로 페이지 넘침 0건(표는 `.table-wrap` 안에서 가로 스크롤), 터치 대상 높이 44px 이상 100%.

---

## 테스트·검증

```bash
pytest -q                 # 단위·통합 테스트 전체 (302건)
python -m compileall -q sixeyes run.py
python run.py &            # 런타임 점검: /, /audit 예시 3개, /api/health, /og.png, /b/…, /sitemap.xml
```

테스트가 보장하는 것:

- 응답 구조 quirks 8가지 + v2 실서버 교차 검증 수정 4건 + `entity.site: null` (`tests/test_quirks.py`, `tests/test_entity_site.py`, `tests/test_live_fixes_v2.py`)
- 한도 상수 30/1,000/10,000, 일요일 KST 분기(10/100/10,000 유지), 기한 2027-01-19·2027-01-11, 내부 분당 상한 28/8, 가드·롤오버 (`tests/test_config_quota.py`)
- fixture 검증 — 모든 fixture JSON의 타입 파싱과 2026-52 실측 수치 (`tests/test_fixture_validation.py`)
- 판정 엔진 — 주장 4유형 × 근거 5칸 임계값·합성 40건 이상 (`tests/test_verdict.py`)
- 클라이언트 — Bearer 헤더, 200/301/304/400/401/403/404/410/429(두 코드)/500/503/타임아웃/네트워크, Retry-After, stale 헤더, 캐시, 한도 가드 (`tests/test_client.py`, `tests/test_cache.py`)
- 감사 번들 — fixture 전 흐름·부분 실패·측정 안 된 주 대체·은퇴 질문 후속·후보 선택 (`tests/test_bundle.py`)
- 웹 — 화면 문구·이스케이프·400/404/429/503·health·정적 파일·검색 메타 (`tests/test_web.py`)
- **v3 회귀** — `MINUTE_CAP` 전용 429+`Retry-After: 60`(한도 소진·일요일 문구와 분리), 예시 3건 프리워밍/캐시·주 전환 시 폐기·프리워밍 안전 중단, `/og.png` 200, `/b/…` 200 SSR·canonical·JSON-LD·404 noindex, sitemap 브랜드·lastmod, `/about`·`/docket` 고유 설명, 질문 수 `0개`·업종 한글명 수정, GenRank 딥링크, 디자인 금지 패턴 제거, 독창성 문구, README (`tests/test_v3_patch.py`)
- **v4 회귀** — `/` 첫 HTML의 2026-52/v7.2 실측 샘플 카드·주장 vs 실측 근거표·AI 6곳 합의 구조(18/24·6/6)·발급번호, 프리워밍 없이 즉석 계산·live 실패 시 홈 200 유지, genrank.com 직링크 5개 이상·`target="_blank" rel="noopener"`, 2단 above-the-fold 배치·접이식 차별점, 후속 조치 블록(인쇄·수정 문구 복사·2026-53 체크리스트 5개·확인 시점 2026-12-27 00:30 KST), 375px~768px CSS·`.table-wrap`·44px, 스크린샷 파일·문서 링크, README v4·0248·`/api/v2/...` 표, **v3.1 한글 slug 핫픽스 보존**(ENTITY_TOKEN_RE·quote·`looks_like_entity_token`·`/b/` assume_token·sound 단일 후보 404)·`.env` 분리 (`tests/test_v4_patch.py`, `tests/test_v3_1_korean_slugs.py`)
- 보안 — 키 리터럴 0건, `.env.example` 빈 키, 개인정보 0건, 금지 문구 0건, HTTP 호출은 client.py 한 곳 (`tests/test_security.py`, `tests/test_docs_and_packaging.py`)

실행 결과 요약은 [`docs/VERIFICATION.md`](docs/VERIFICATION.md)에 있습니다.

---

## 원칙·한계·정직한 표기

- **원자료 불변**: 순위·점수·횟수는 GenRank.com API v2 응답 값을 그대로 표시합니다. 비율·근거 5칸·판정만 "자체 계산/여섯눈 판정"이며 GenRank.com 공식 견해가 아닙니다.
- **지역 ≠ 전국**: 지역 지수는 전국 순위에 더하지 않는 별개 지수이며 화면에 항상 분리 표기합니다.
- **품질 아님**: GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다.
- **주간 갱신**: 에디션은 일요일 00:00 KST에 바뀝니다. 지연 대체 응답(`X-GenRank-Stale`), 이번 주 측정 중, 지난 주 기준 검증서는 배지·문구로 표시합니다.
- **v7.3 주의**: 2026-12-27 적용 예고된 질문 합산 방식은 API에 단정할 필드가 없어 조건 질문 판정은 질문별 결과만 사용합니다.
- **개인정보 최소**: 로그인·쿠키·분석 도구 없음. 대장은 localStorage에만 저장하며 서버로 보내지 않습니다. 공유 링크에는 공개 항목만 담고 메모는 링크에 넣지 않습니다.

---

## AI 도구 사용

이 구현의 설계 문서 정리, 코드·테스트·문서 초안 작성에 AI 코딩 비서(Claude 계열 모델 기반)를 사용했습니다. 2026-12-21 실측 API 응답 요약(2026-52)을 기준으로 fixture를 만들었고, 실서버 키 연동·실데이터 교차 검증·Render 배포는 완료했습니다. 외부 코드·음악·그림을 출처 없이 사용하지 않았습니다.

---

## 파일 구성

```
Batch26_01_GenRank_SixEyes_Impl_v4/
├─ README.md · .env.example · .gitignore · requirements.txt · run.py
├─ sixeyes/
│  ├─ config.py                  한도·기한·대표 업종·다음 에디션(2026-53) 상수, 환경변수 Settings(프리워밍 포함)
│  ├─ genrank/
│  │  ├─ types.py                API v2 응답 타입(quirks·entity.site null 포함)
│  │  ├─ endpoints.py            경로·쿼리 빌더(화이트리스트 검증, v3.1 한글 slug quote 인코딩)
│  │  ├─ errors.py               GenRankError(코드·상태·대기시간만)
│  │  ├─ client.py               유일한 HTTP 호출 지점(재시도·301·304·stale)
│  │  ├─ cache.py                L1 주간 캐시(다음 일요일 +30분 TTL, ETag)
│  │  ├─ quota.py                헤더 기반 한도 추적·가드·일요일 모드(내부 분 상한 28/8)
│  │  └─ fixture_client.py       오프라인 fixture 클라이언트
│  ├─ audit/
│  │  ├─ input.py                질의 검증(v3.1 한글 slug 인식)
│  │  ├─ rules.py                판정 임계값 상수 표
│  │  ├─ history.py              최상위 points·방법론 끊김
│  │  ├─ surface.py              AI 표면 집계·cells_4w 8표면 처리
│  │  ├─ fit.py                  조건 질문 일치·은퇴 질문 후속
│  │  ├─ sources.py              출처 유형·자사 도메인·제3자 수
│  │  ├─ bundle.py               감사 번들 조립(병렬·부분 실패·v3.1 sound 단일 후보 가드)
│  │  ├─ verdict.py              판정 엔진(순수 함수)
│  │  ├─ format.py · docid.py    표기·발급번호
│  └─ web/
│     ├─ app.py                  FastAPI 라우트(예시 프리워밍·첫 화면 샘플 카드·브랜드 페이지·sitemap·og.png)
│     ├─ render.py               HTML 서버 렌더링(html.escape, JSON-LD, v4 샘플 카드·후속 조치·genrank 직링크)
│     └─ static/{style.css,app.js}  v4 375~768px CSS·복사/재확인 JS
├─ fixtures/                     2026-52 실측 요약 기반 JSON 35개
├─ tests/                        pytest 302건 전원 통과 (v3.1 9건·v4 22건 포함)
└─ docs/                         API_QUIRKS · ARCHITECTURE · LIVE_SERVER_GUIDE · FIXTURE_NOTES · VERIFICATION · screenshots/
```

---

## 배포·제출 현황

- 배포: **https://genrank-sixtyes.onrender.com** — `uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT`, 환경변수 `GENRANK_API_KEY`·`GENRANK_MODE=live`(키는 저장소에 없음)
- GitHub 공개 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes (`37f5824` 위에 v4 패치 — 이 패키지는 v4 소스이며, 외부 push·재배포는 별도 확인 후 진행)
- 공모전: GenRank 2027 개발 트랙 「여섯눈(SixEyes)」 · **참가번호 0248** · **버전 v4** · 1차 최종 제출 `#0248` 완료(1차 AI 심사 36.0/80 → v4 재심사 대응)
- 제출 마감: **2027-01-11 23:59 KST** — 제출물: 배포 주소, GitHub 커밋 주소, 공개 시연 영상 주소, 작품 이름·설명
- 체크리스트는 [`SUBMISSION_HANDOFF.md`](SUBMISSION_HANDOFF.md)와 공모전 페이지 기준을 따릅니다.
