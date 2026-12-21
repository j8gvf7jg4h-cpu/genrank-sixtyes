# 여섯눈 (SixEyes) — AI 추천 주장 검증서

공장·물류창고·상가 건물의 설비와 계약을 맡은 총무·설비 담당자가, 협력업체에서 "AI 추천 1위"라는 제안서를 받아 계약 품의를 올리기 전에, GenRank.com 한국어 지수의 여섯 개 AI 서비스가 실제로 각각 무엇을 말했는지 대조해 한 장의 검증서로 남기는 웹 서비스입니다.

지금은 업체가 보낸 ChatGPT 답변 캡처 한 장을 그대로 믿거나 대조를 포기합니다. 여섯눈은 업체 이름·업종·(선택) 지역·(선택) 우리 조건 질문을 넣으면 ① 전국·지역 순위와 4주 추이, ② AI 서비스 6곳의 언급 수, ③ 우리 조건 질문에서의 언급, ④ 답변 인용 출처, ⑤ 함께 언급된 업체를 모아 **확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가**를 결정적 규칙으로 판정하고, 인쇄 가능한 검증서(HTML·PDF 인쇄)로 발급합니다. GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 새 에디션으로 바뀌므로, 같은 주·같은 입력이면 같은 발급번호로 다시 열립니다.

- 기준 에디션: **2026-52 (2026-12-20 에디션, 방법론 v7.2)** · 측정 중 주 없음 · 다음 방법론 v7.3(2026-12-27 적용 예고)
- 데이터 출처: **출처: GenRank.com** — GenRank.com API v2 (`/api/v2/`, 한국어 `language=ko`)
- 공모전 제출 마감: **2027-01-11 23:59 KST** · 개발 트랙 API 한도 상향 기한: **2027-01-19 KST**
- 로그인·회원가입·쿠키·분석 도구 없음. 검증 대장은 이 기기의 브라우저 저장소(localStorage)에만 저장됩니다.

> 이 패키지는 **구현·테스트 빌드**입니다. API 키는 코드·레포·문서·fixture 어디에도 들어 있지 않으며, 실서버 키 연동·교차 검증·배포·최종 제출은 인수 측에서 `.env`의 `GENRANK_API_KEY`로 진행합니다. 키가 없거나 `GENRANK_MODE=fixture`이면 화면에 **예시 데이터** 배지와 함께 2026-52 실측 요약 수치로 만든 fixture로 전 흐름이 동작합니다.

---

## 1. 무엇을 바꾸는가

| 구분 | 내용 |
|---|---|
| 쓰는 사람 | 공장·창고·상가의 설비·총무·구매 담당자 |
| 쓰는 순간 | 협력업체 견적·제안서를 받은 뒤 **계약 품의 전**, 그리고 다음 주 에디션이 바뀌었을 때 |
| 다시 여는 이유 | 순위·AI 합의·출처가 주마다 달라지므로 대장이 "지난주와 달라진 점"을 알려 줌 |
| 결과물 | 한 장의 **검증서**(발급번호·측정 주·방법론·판정 도장·근거 5칸·근거 표·한계·출처) |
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

## 2. 빠른 시작 (fixture 모드 — 키 없이 1분)

Python 3.11+ 기준입니다.

```bash
cd Batch26_01_GenRank_SixEyes_Impl
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python run.py
# 브라우저: http://127.0.0.1:8000
```

- `GENRANK_API_KEY`가 없으면 자동으로 fixture(예시 데이터) 모드로 동작합니다. 첫 화면과 검증서 상단에 **예시 데이터(fixture)** 배지가 붙습니다.
- 예시 버튼 3개로 바로 확인할 수 있습니다.
  1. **포항시 한라전기 · 전기 공사업체 · 지역 1위** → `조건부` ("포항시 지역 1위는 사실, 전국 순위 188곳 안에는 없어 전국 1위는 아님")
  2. **우일이엔씨 · 전기 공사업체 · 전국 1위** → `뒷받침되지 않음` ("전국 3위/188곳, 1위가 아닙니다")
  3. **없는 업체 이름** → `확인 불가` ("찾을 수 없었습니다")

### 화면·경로

| 경로 | 역할 |
|---|---|
| `/` | 주장 접수 — 업체 이름·업종(대표 6개)·지역·우리 조건 질문·주장 유형·메모, 예시 3개 |
| `/audit?...` | 검증서(서버 렌더링). 업체 후보가 여럿이면 후보 선택 화면 |
| `/docket` | 이 기기의 검증 대장(localStorage)과 주간 재검 안내 |
| `/api/health` | 운영 상태 JSON(주·방법론·남은 한도·캐시·일요일 모드, 키 없음) |
| `/about` | 원칙·용어·한도 |
| `/static/style.css` | 모바일 360px 카드 전환·A4 `@media print` 스타일 |
| `/static/app.js` | 대장 저장·링크 복사·폼 보조(외부 호출 없음) |

---

## 3. 실서버 연결 (환경변수)

`.env.example`을 `.env`로 복사하고 키를 채웁니다. **키는 `.env`에만 두고 커밋·공유하지 않습니다.**

```bash
cp .env.example .env
# .env 편집:
#   GENRANK_API_KEY=grk_...     (서버 환경변수로만 주입)
#   GENRANK_MODE=auto           (키가 있으면 live, 없으면 fixture)
GENRANK_API_KEY="$(cat ~/.secrets/genrank_key)" python run.py
```

- `sixeyes/genrank/client.py`가 유일한 HTTP 호출 지점이며 `Authorization: Bearer $GENRANK_API_KEY` 헤더를 서버에서만 붙입니다. 브라우저·정적 파일·검증서 HTML·`/api/health`에는 키가 나가지 않습니다.
- 자세한 절차(첫 점검, 한도 확인, fixture↔live 전환, 배포)는 [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md)를 따릅니다.

### 한도 상수 (API v2.11.2 · v2.12.0, 2026-12-21 기준)

| 구분 | 분당 | 하루(KST) | 한 달(KST) |
|---|---|---|---|
| 개발 트랙 평일 | **30** | **1,000** | **10,000** |
| 개발 트랙 일요일(KST) | 10 | 100 | **10,000 유지** |
| 상향 기한(2027-01-19 KST) 이후 기본 키 | 10 | 100 | 1,000 |

- 개발 트랙 기한: **2027-01-19 KST** — 코드 상수(`sixeyes/config.py: DEV_TRACK_UNTIL`)와 화면·`/api/health`에 표시
- 내부 안전 상한: 평일 분당 15회, 일요일 8회 / 일요일 새 호출 30회 / 일요일 `/runs` 확인 5분에 1회 / 일·월 한도 잔여 바닥 보호(평일 20, 일요일 25, 월 300)
- 주간 캐시: 같은 (주, 경로, 파라미터) 조합은 두 번 부르지 않고, TTL은 다음 일요일 00:00 KST + 30분입니다.

---

## 4. API 실측 구조 주의점 8가지 반영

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

## 5. 테스트·검증

```bash
pytest -q                 # 단위·통합 테스트 전체
python -m compileall -q sixeyes run.py
python run.py &            # 런타임 점검: /, /audit 예시 3개, /api/health, /static/style.css
```

테스트가 보장하는 것:

- 응답 구조 quirks 8가지 + v2 실서버 교차 검증 수정 4건 + `entity.site: null` (`tests/test_quirks.py`, `tests/test_entity_site.py`, `tests/test_live_fixes_v2.py`)
- 한도 상수 30/1,000/10,000, 일요일 KST 분기(10/100/10,000 유지), 기한 2027-01-19·2027-01-11, 가드·롤오버 (`tests/test_config_quota.py`)
- fixture 검증 — 모든 fixture JSON의 타입 파싱과 2026-52 실측 수치 (`tests/test_fixture_validation.py`)
- 판정 엔진 — 주장 4유형 × 근거 5칸 임계값·합성 40건 이상 (`tests/test_verdict.py`)
- 클라이언트 — Bearer 헤더, 200/301/304/400/401/403/404/410/429(두 코드)/500/503/타임아웃/네트워크, Retry-After, stale 헤더, 캐시, 한도 가드 (`tests/test_client.py`, `tests/test_cache.py`)
- 감사 번들 — fixture 전 흐름·부분 실패·측정 안 된 주 대체·은퇴 질문 후속·후보 선택 (`tests/test_bundle.py`)
- 웹 — 화면 문구·이스케이프·400/404/429/503·health·정적 파일 (`tests/test_web.py`)
- 보안 — 키 리터럴 0건, `.env.example` 빈 키, 개인정보 0건, 금지 문구 0건, HTTP 호출은 client.py 한 곳 (`tests/test_security.py`, `tests/test_docs_and_packaging.py`)

실행 결과 요약은 [`docs/VERIFICATION.md`](docs/VERIFICATION.md)에 있습니다.

---

## 6. 원칙·한계·정직한 표기

- **원자료 불변**: 순위·점수·횟수는 GenRank.com API v2 응답 값을 그대로 표시합니다. 비율·근거 5칸·판정만 "자체 계산/여섯눈 판정"이며 GenRank.com 공식 견해가 아닙니다.
- **지역 ≠ 전국**: 지역 지수는 전국 순위에 더하지 않는 별개 지수이며 화면에 항상 분리 표기합니다.
- **품질 아님**: GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다.
- **주간 갱신**: 에디션은 일요일 00:00 KST에 바뀝니다. 지연 대체 응답(`X-GenRank-Stale`), 이번 주 측정 중, 지난 주 기준 검증서는 배지·문구로 표시합니다.
- **v7.3 주의**: 2026-12-27 적용 예고된 질문 합산 방식은 API에 단정할 필드가 없어 조건 질문 판정은 질문별 결과만 사용합니다.
- **개인정보 최소**: 로그인·쿠키·분석 도구 없음. 대장은 localStorage에만 저장하며 서버로 보내지 않습니다. 공유 링크에는 공개 항목만 담고 메모는 링크에 넣지 않습니다.

---

## 7. AI 도구 사용

이 구현의 설계 문서 정리, 코드·테스트·문서 초안 작성에 AI 코딩 비서(Claude 계열 모델 기반)를 사용했습니다. 2026-12-21 실측 API 응답 요약(2026-52)을 기준으로 fixture를 만들었고, 실서버 키 연동·실데이터 교차 검증·배포·제출은 인수 측에서 진행합니다. 외부 코드·음악·그림을 출처 없이 사용하지 않았습니다.

---

## 8. 파일 구성

```
Batch26_01_GenRank_SixEyes_Impl/
├─ README.md · .env.example · .gitignore · requirements.txt · run.py
├─ sixeyes/
│  ├─ config.py                  한도·기한·대표 업종 상수, 환경변수 Settings
│  ├─ genrank/
│  │  ├─ types.py                API v2 응답 타입(quirks·entity.site null 포함)
│  │  ├─ endpoints.py            경로·쿼리 빌더(화이트리스트 검증)
│  │  ├─ errors.py               GenRankError(코드·상태·대기시간만)
│  │  ├─ client.py               유일한 HTTP 호출 지점(재시도·301·304·stale)
│  │  ├─ cache.py                L1 주간 캐시(다음 일요일 +30분 TTL, ETag)
│  │  ├─ quota.py                헤더 기반 한도 추적·가드·일요일 모드
│  │  └─ fixture_client.py       오프라인 fixture 클라이언트
│  ├─ audit/
│  │  ├─ input.py                질의 검증
│  │  ├─ rules.py                판정 임계값 상수 표
│  │  ├─ history.py              최상위 points·방법론 끊김
│  │  ├─ surface.py              AI 표면 집계·cells_4w 8표면 처리
│  │  ├─ fit.py                  조건 질문 일치·은퇴 질문 후속
│  │  ├─ sources.py              출처 유형·자사 도메인·제3자 수
│  │  ├─ bundle.py               감사 번들 조립(병렬·부분 실패)
│  │  ├─ verdict.py              판정 엔진(순수 함수)
│  │  ├─ format.py · docid.py    표기·발급번호
│  └─ web/
│     ├─ app.py                  FastAPI 라우트
│     ├─ render.py               HTML 서버 렌더링(html.escape)
│     └─ static/{style.css,app.js}
├─ fixtures/                     2026-52 실측 요약 기반 JSON 35개
├─ tests/                        pytest 252건 전원 통과
└─ docs/                         API_QUIRKS · ARCHITECTURE · LIVE_SERVER_GUIDE · FIXTURE_NOTES · VERIFICATION
```

---

## 9. 다음 단계 (인수 측)

1. `.env`에 발급받은 `GENRANK_API_KEY`를 넣고 `GENRANK_MODE=live`로 `python run.py` → `/api/health`가 `configured: true`, `week: 2026-12-20`, 한도 30/1,000/10,000인지 확인
2. 예시 3개 + 직접 입력 2건으로 실서버 교차 확인(같은 주 공개 페이지 수치와 대조)
3. GitHub 공개 저장소로 옮겨 대회 기간 커밋 이력으로 남기고 배포(Vercel/Render/Fly 등, `uvicorn sixeyes.web.app:app --factory`)
4. 2027-01-11 23:59 KST 전 제출 — 체크리스트는 [`SUBMISSION_HANDOFF.md`](SUBMISSION_HANDOFF.md)
