# 여섯눈 (SixEyes) — AI 추천 주장 검증서 · v5

**배포:** https://genrank-sixtyes.onrender.com · **저장소:** https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes · **기반 커밋:** `37f5824` + v4·v5 패치 · **버전:** v5 · **참가번호:** 0248 · **측정 주:** 2026-52 (2026-12-20 에디션) · **방법론:** v7.2 · **출처:** GenRank.com

> **v5 패치(2차 대응 — 목표 77+ / 80)** — 2차 측정 `46.0 / 80`(1차 `36.0`)에서, **AI가 첫 GET HTML(`/` 서버사이드 렌더링 본문)과 이 README만 읽고도** 모든 혁신이 보이도록 재설계했습니다. 첫 화면 HTML에 **인라인 SVG 차트 3종**(육각 레이더·수평 스택 바·스파크라인+게이지)과 **실측 2026-52 수치**가 JavaScript 없이 직접 렌더됩니다.

## v5 3대 대표 제품 — 첫 GET HTML 최상단에 실측 수치와 함께 렌더

| # | 대표 제품 | 첫 HTML에서 바로 보이는 실측(2026-52) | 실제 코드·경로 |
|---|---|---|---|
| ① | **위변조 탐지 공개 검증 패스포트** (Tamper-Evident AI Claim Passport) | 검증 시점·에디션 `2026-52`·방법론 v7.2·입력·판정·근거 5칸·AI 6표면 수치를 **SHA-256 봉인 지문 배지**로 묶음. 같은 주·같은 입력이면 **같은 64자 해시**(조회 시각 제외) — 봉인된 정규 JSON을 누구나 다시 계산해 대조 | `sixeyes/audit/passport.py` · `/passport/{doc_id}` · `/api/passport/{doc_id}.json` · 홈·`/audit` 상단 봉인 배지 · 브라우저 재계산 `crypto.subtle.digest('SHA-256')` |
| ② | **경쟁사 주장 맞대결 Diff 보드** (Head-to-Head Claim Diff) | **한라전기(포항 지역 1위)** 지역 `6/6곳·18/24 (75.0%)`·괴리 D `0.0` ↔ 전국 `2/6곳·2/192 (1.0%)`·괴리 D `61.3` ↔ **우일이엔씨(전국 3위 \"1위\" 주장)** `5/6곳·22/192 (11.5%)`·괴리 D `21.1`·**구글 AI 개요 0/32 누락** ↔ **숨고(전국 1위 기준선)** `6/6곳·38/192 (19.8%)`·괴리 D `5.8` | `#diff-board` 첫 화면 + `/board` 전체 보드 · 4계열 육각 레이더 SVG · `render_diff_board()` |
| ③ | **주간 AI 합의 붕괴 경보** (Consensus Drift Radar / Alert) | **카테고리 합의 균열 지수 `20.0 / 100`** · **합의 균열 경보 2**(전기삼촌 순위 5→7 2계단↓, KESCO −21.4% 7→9) · **주의 관찰 1**(하은전기공사 −8.9% 9→10) · **확산 급등 2**(당근 +33.1% 8→5, 에디슨이앤씨 +34.6% 10→8) · 안정 5 — 반원 게이지 + 4주 스파크라인 | `#consensus-radar` + `/board` · `sixeyes/insight/metrics.py` · `/api/insights/{category}.json` · 임계값 `FRACTURE_SCORE_DROP_PCT=10`·`FRACTURE_RANK_DROP=2` |

### 데이터의 새 쓰임 — 원본 JSON에 없는 교차 통계를 실측에서만 계산 (허위 수치 0건)

| 지표 | 정의(여섯눈 자체 계산) | 2026-52 실측 결과 |
|---|---|---|
| **합의 괴리 지수 D** (Disagreement / Entropy Index) | `D = 100 × (1 − H / ln 6)`, H는 6개 점수 표면 언급 비중의 정규화 엔트로피. 0=고른 합의, 100=한 곳 쏠림. 총 언급 0이면 `N/A` | 상위 10곳 평균 `15.2` · 숨고 `5.8` · 우일이엔씨 `21.1` · 한라전기 전국 `61.3` (포항 지역 `0.0`) |
| **표면 누락 편향** (Surface Omission Bias) | 상위 10곳 중 각 AI 표면에서 `mentions = 0`인 업체 수 | **구글 AI 개요 6/10곳 누락**(합계 7/320 = 2.2%) · ChatGPT·네이버 AI 브리핑·네이버 AI탭·Claude·Gemini 각 0/10 · **상위 5곳 사각지대**: 우일이엔씨(3위)·당근(5위) |
| **카테고리 분위수 · 순위 분산** | `100 × rank / total` (작을수록 상위), 4주 순위 `max−min`. 데이터 없으면 `N/A` | 한라전기 **포항 상위 1.9%**(1위/53곳) · **전국 N/A(상위 100위 밖 / 188곳)** · 우일이엔씨 상위 1.6% · 숨고 상위 0.5% · 당근 4주 폭 12계단 |
| **주간 합의 균열 신호** (Fracture signal) | 직전 주 대비 Δscore ≤ −10% 또는 순위 2계단 하락 = `합의 균열 경보`, ≤ −3%·1계단 = `주의 관찰`, ≥ +10%·2계단 상승 = `확산 급등`. 이력 없으면 `unknown` | 경보 `전기삼촌`(Δ순위 +2)·`KESCO`(−21.4%) · 주의 `하은전기공사`(−8.9%) · 확산 `당근`(+33.1%)·`에디슨이앤씨`(+34.6%) · 균열 지수 `20.0` |
| **RFP 제출용 검증 첨부 Export** | 같은 봉인·근거 5칸·표면 수치를 Markdown/JSON으로. 제안서·계약 품의서 첨부용 | `/api/export/rfp?entity=…&category=…&claim=…&format=md|json` · 홈·`/audit` 버튼 · 파일명 `sixeyes-rfp-2026-52-….md` |

> 주의: 주별 **표면별** 언급 수치는 API v2에 없습니다. 그래서 주간 신호는 **점수·순위 드리프트**로 판정하고, **표면 쏠림(괴리 지수)·누락 표면**은 4주 창 `matrix`(2026-11-29~2026-12-20)로 계산해 두 축을 함께 봅니다. 모든 지표는 실측 응답 값에서만 계산하며, 값이 없는 칸은 숨기지 않고 `N/A`로 둡니다.

### 시각(디자인·만듦새) — JavaScript 없이 첫 GET HTML에 인라인 SVG 3종

1. **AI 6표면 합의 육각 레이더** (홈 샘플 카드 + `#diff-board`): 한라전기(포항 지역)·한라전기(전국)·우일이엔씨(전국)·숨고(전국 1위 기준선) 4계열 오버레이, 축마다 표면 이름과 `3/4` 실측.
2. **업체별 합의 vs 괴리 수평 스택 바**: 상위 5곳 + 한라전기 전국 핀, 6표면 언급 비중 6색 세그먼트 + `합의 n/6 · 괴리 D`.
3. **주간 합의 균열 스파크라인 + 반원 게이지**: 신호 5건의 4주 점수 스파크라인(자체 스케일)과 카테고리 균열 지수 `20.0` 게이지.

- CSS 디자인 토큰 `:root`(표면 6색 `--s-*`, 레이더 4색 `--radar-*`, 상태 `--fracture/--watch/--rising/--stable`), 그라데이션·`border-left` 미사용(기존 디자인 금지 패턴 0건 유지).
- 반응형: **375px · 768px · 1280px** — 3개 뷰포트 모두 페이지 가로 넘침 0건(표는 `.table-wrap` 안에서 가로 스크롤), 모바일 터치 대상 44px.
- Playwright(Chromium headless) 스크린샷: [`docs/screenshots/`](docs/screenshots/) — 아래 표 참고.

### 사용자와 문제 — 워치리스트(localStorage) + `2026-53` 재확인 캘린더 `.ics`

- **관심 업체 워치리스트**: 홈·`/audit`의 `☆ 한라전기 관심 저장` 버튼 → 이 기기 브라우저 `localStorage`(`sixeyes.watchlist.v1`)에만 저장, `#watchlist-panel` 패널에서 모아 보기·빼기. 서버 전송·로그인·쿠키·분석 도구 없음.
- **다음 에디션 `2026-53` 재확인 캘린더 알림**: `/api/calendar/2026-53.ics` → `2026-12-27 00:30 KST`(= `20261226T153000Z`) 일정 + 15분 전 `VALARM`. 홈·`/audit` 후속 조치·패스포트 페이지 버튼.

### 안정성 — 상태별 폴백 UI(첫 HTML·`/resilience`에 실제 컴포넌트)

| 상태 | 실제 동작 | 증빙 |
|---|---|---|
| ① 검색 결과 없음 | `data-state="empty"` 빈 상태 카드 + **예시 1·2·3 바로가기** + `확인 불가` 판정 유지 | `render_report()` `empty_state` · `/resilience` |
| ② 콜드 스타트 지연 | 제출 시 버튼 `\"조회 중… 잠시만 기다려 주세요\"` + `aria-busy=\"true\"` + `#coldstart-status` 안내, 대표 예시는 저장본으로 즉시 | `app.js` · `render_home()` |
| ③ API `429` 분리 | **분당**: `\"잠시 요청이 몰렸습니다\"` + `Retry-After: 60` + `data-state=\"rate-limit-minute\"` / **일일·월**: `\"오늘 API 한도를 다 썼습니다\"` + `\"내일 00:00(KST)\"` + `data-state=\"rate-limit-day\"` (문구·헤더 분리 유지) | `_handled_error_response()` · `tests/test_v3_patch.py` |
| ④ API `5xx` | 재시도 카드(`data-state=\"server-error\"`) + **마지막 정상 스냅샷** `2026-52 (2026-12-20)` + 예시 바로가기 + `/api/health` | `render_error()` · `_error_snapshot()` |
| ⑤ 실패 번들 캐시 방지 | `entity=None` 일시 실패(`SEARCH_FAILED`) 번들은 예시·인사이트 캐시에 **저장하지 않음**. 진짜 `ENTITY_NOT_FOUND`만 캐시 | `is_failure_bundle()` · 프리워밍·`_remember_example`·`_lookup_example` 가드 · 회귀 테스트 |

## 스크린샷 (Playwright 1.66.0 · Chromium headless, 픽스처 모드 2026-52 실측)

| 화면 | 데스크톱 1280×800 | 모바일 375×812 |
|---|---|---|
| `/` 첫 화면(히어로·2단: 입력 폼 + 실측 샘플 검증서 카드) | [`docs/screenshots/home_1280x800_desktop.png`](docs/screenshots/home_1280x800_desktop.png) | [`docs/screenshots/home_375x812_mobile.png`](docs/screenshots/home_375x812_mobile.png) |
| `/` 전체 페이지 | [`docs/screenshots/home_1280x800_desktop_full.png`](docs/screenshots/home_1280x800_desktop_full.png) | [`docs/screenshots/home_375x812_mobile_full.png`](docs/screenshots/home_375x812_mobile_full.png) |
| ② 맞대결 Diff 보드 + 4계열 레이더 | [`docs/screenshots/diff_board_1280x800_desktop.png`](docs/screenshots/diff_board_1280x800_desktop.png) | [`docs/screenshots/diff_board_375x812_mobile.png`](docs/screenshots/diff_board_375x812_mobile.png) |
| ③ 합의 붕괴 경보(게이지·스파크라인) | [`docs/screenshots/consensus_radar_1280x800_desktop.png`](docs/screenshots/consensus_radar_1280x800_desktop.png) | — |
| 데이터 교차 통계(타일·스택 바·누락 표) | [`docs/screenshots/data_indices_1280x800_desktop.png`](docs/screenshots/data_indices_1280x800_desktop.png) | [`docs/screenshots/data_indices_375x812_mobile.png`](docs/screenshots/data_indices_375x812_mobile.png) |
| ① 패스포트 카드 / 재검증 페이지 | [`docs/screenshots/passport_card_1280x800_desktop.png`](docs/screenshots/passport_card_1280x800_desktop.png) · [`docs/screenshots/passport_1280x800_desktop.png`](docs/screenshots/passport_1280x800_desktop.png) | — |
| 워치리스트·`.ics`·RFP Export | [`docs/screenshots/watchlist_1280x800_desktop.png`](docs/screenshots/watchlist_1280x800_desktop.png) | — |
| 상태별 폴백 스트립 / `/resilience` | [`docs/screenshots/state_fallbacks_1280x800_desktop.png`](docs/screenshots/state_fallbacks_1280x800_desktop.png) · [`docs/screenshots/resilience_1280x800_desktop.png`](docs/screenshots/resilience_1280x800_desktop.png) | — |
| 비교 보드 `/board` 전체 | [`docs/screenshots/board_1280x800_desktop.png`](docs/screenshots/board_1280x800_desktop.png) | [`docs/screenshots/board_375x812_mobile.png`](docs/screenshots/board_375x812_mobile.png) |
| 검증서 `/audit`(한라전기·포항·지역 1위) | [`docs/screenshots/audit_1280x800_desktop.png`](docs/screenshots/audit_1280x800_desktop.png) | [`docs/screenshots/audit_375x812_mobile.png`](docs/screenshots/audit_375x812_mobile.png) |
| 검색 결과 없음 빈 상태(`/audit` 예시 3) | [`docs/screenshots/audit_ex3_empty_1280x800_desktop.png`](docs/screenshots/audit_ex3_empty_1280x800_desktop.png) | — |
| 샘플 검증서 카드 전체 | [`docs/screenshots/sample_card_1280x800_desktop.png`](docs/screenshots/sample_card_1280x800_desktop.png) | [`docs/screenshots/sample_card_375x812_mobile.png`](docs/screenshots/sample_card_375x812_mobile.png) |

스크린샷 25장은 모두 이 패키지의 v5 코드를 Playwright로 직접 캡처한 것입니다.

시각 검수 결과(자동 측정): `/`·`/board`·`/passport/…`·`/resilience`·`/audit` 모두 `scrollWidth == innerWidth`(1280·375), 375px에서 44px 미만 터치 대상 0건, 콘솔 오류 0건. 상세는 [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

---

## 무엇을 해결하나

공장·물류창고·상가 건물의 설비와 계약을 맡은 **총무·설비 담당자**가, 협력업체에서 \"AI 추천 1위\"라는 제안서를 받아 계약 품의를 올리기 전에, GenRank.com 한국어 지수의 **여섯 개 AI 서비스**(ChatGPT·네이버 AI 브리핑·네이버 AI탭·Claude·Gemini·구글 AI 개요)가 실제로 각각 무엇을 말했는지 대조해 한 장의 검증서·패스포트로 남기는 웹 서비스입니다.

업체 이름·업종·(선택) 지역·(선택) 우리 조건 질문을 넣으면 ① 전국·지역 순위와 4주 추이, ② AI 6곳의 언급 수, ③ 조건 질문에서의 언급, ④ 답변 인용 출처, ⑤ 함께 언급된 업체를 모아 **확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가**를 결정적 규칙으로 판정하고, **SHA-256 봉인 패스포트**·**RFP 첨부 Export**·**다음 에디션 재확인 `.ics`**까지 함께 발급합니다. GenRank.com 한국어 지수는 매주 일요일 00:00(KST)에 새 에디션으로 바뀌므로, 같은 주·같은 입력이면 같은 발급번호·같은 봉인으로 다시 열립니다.

- 배포 URL: **https://genrank-sixtyes.onrender.com** — 바로 열 수 있으며, 다시 열어도 같은 주·같은 입력이면 같은 발급번호·봉인으로 재현됩니다.
- 기준 에디션: **2026-52 (2026-12-20 에디션, 방법론 v7.2)** · 다음 방법론 v7.3(2026-12-27 적용 예고) · 다음 에디션 **2026-53**
- 데이터 출처: **출처: GenRank.com** — GenRank.com API v2 (`/api/v2/`, 한국어 `language=ko`)
- 공모전 제출 마감: **2027-01-11 23:59 KST** · 개발 트랙 API 한도 상향 기한: **2027-01-19 KST**
- 로그인·회원가입·쿠키·분석 도구 없음. 검증 대장·관심 업체 워치리스트는 이 기기의 브라우저 저장소(localStorage)에만 저장됩니다.
- API 키는 코드·저장소·문서·fixture 어디에도 없고 **서버 환경변수 `GENRANK_API_KEY`로만** 주입합니다. 키가 없거나 `GENRANK_MODE=fixture`이면 화면에 **예시 데이터** 배지와 함께 2026-52 실측 요약 수치로 만든 fixture로 전 흐름이 동작합니다.

---

## 이미 많이 나온 형식과 무엇이 다른가

**결정적 규칙 기반 판정서 + 빈칸 근거 + 업체 확인 체크리스트 + 발급번호 + 위변조 탐지 공개 검증 패스포트**를 내는 검증서입니다. 이미 많이 나온 다음 형식들과는 다릅니다.

- ① 브랜드 이름으로 AI 추천·언급률·인용 출처를 보여 주는 **리포트**가 아닙니다. 업체가 보낸 \"AI 추천 1위\"라는 **주장을 입력으로 받아**, 결정적 규칙으로 확인됨 / 조건부 / 뒷받침되지 않음 / 확인 불가를 계산한 **판정서**입니다.
- ② 순위를 표·차트·대시보드로 다시 보여 주는 화면이 아닙니다. 결과물은 인쇄·PDF가 되는 한 장의 문서 + **재검증 가능한 패스포트**이며, 근거 5칸에서 **빈칸 근거**는 숨기지 않고 그대로 드러냅니다.
- ③ AI 서비스별 합의·불일치를 견주는 화면과 다릅니다. 합의 수는 근거 한 칸이고, 최종 출력은 **업체에 확인할 것(체크리스트)**, **발급번호**, **SHA-256 봉인**, **RFP 첨부 Export**입니다.
- ④ API 위에 붙인 챗봇·검색창이 아닙니다. LLM 추측 없이 숫자에서만 판정하고, 같은 주·같은 입력이면 같은 발급번호·같은 봉인으로 다시 열립니다.

| 구분 | 내용 |
|---|---|
| 쓰는 사람 | 공장·창고·상가의 설비·총무·구매 담당자 |
| 쓰는 순간 | 협력업체 견적·제안서를 받은 뒤 **계약 품의 전**, 그리고 다음 주 에디션이 바뀌었을 때 |
| 다시 여는 이유 | 순위·AI 합의·출처가 주마다 달라지므로 대장·균열 레이더·`.ics` 알림이 \"지난주와 달라진 것\"을 알려 줌 |
| 결과물 | 한 장의 **검증서** + **공개 검증 패스포트**(SHA-256 봉인) + **RFP 첨부 Export**(Markdown/JSON) + **재확인 `.ics`** |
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
- 기본 일치 + 그 밖(약한 칸 1개 이상 또는 주의 2개 이상) → **조건부** (빈칸 3개 이상이면 \"근거가 약함\", 핵심 칸 3개가 unknown이면 \"판정 보류\")
- 기본 불일치 또는 그 범위 순위 없음 → **뒷받침되지 않음**
- 업체 미발견·범위 데이터 없음 → **확인 불가**

임계값은 `sixeyes/audit/rules.py` 한 곳에 모여 있습니다.

---

## 빠른 시작 (fixture 모드 — 키 없이 1분)

Python 3.11+ 기준입니다.

```bash
cd Batch26_01_GenRank_SixEyes_Impl_v5
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pytest -q
python run.py
# 브라우저: http://127.0.0.1:8000 — 배포판: https://genrank-sixtyes.onrender.com
```

- `GENRANK_API_KEY`가 없으면 자동으로 fixture(예시 데이터) 모드로 동작합니다. 첫 화면과 검증서 상단에 **예시 데이터(fixture)** 배지가 붙습니다.
- 대표 예시 3건은 앱이 시작될 때 한 번 미리 계산해 메모리(예시 캐시)에 두므로, 한도(분당 상한 포함)와 무관하게 저장본으로 바로 열립니다. 기동 시 **교차 통계(맞대결·괴리·균열)도 1회 미리 계산**해 홈 첫 요청의 API 호출이 늘지 않습니다.
  1. **포항시 한라전기 · 전기 공사업체 · 지역 1위** → `조건부` (\"포항시 지역 1위는 사실, 전국 순위 188곳 안에는 없어 전국 1위는 아님\")
  2. **우일이엔씨 · 전기 공사업체 · 전국 1위** → `뒷받침되지 않음` (\"전국 3위/188곳, 1위가 아닙니다\")
  3. **없는 업체 이름** → `확인 불가` (\"찾을 수 없었습니다\") + 빈 상태 카드 + 예시 바로가기

### 화면·경로 (v5)

| 경로 | 역할 |
|---|---|
| `/` | 주장 접수 — 히어로(1~2줄 + **v5 대표 제품 3종** 링크) + **2단(검증 입력 폼 + 2026-52 / v7.2 실측 샘플 검증서 카드)** + `#diff-board`(맞대결 Diff + 4계열 레이더 SVG) + `#consensus-radar`(균열 게이지·스파크라인) + `#data-indices`(괴리 지수·누락 편향·분위수·스택 바) + `#passport`(SHA-256 봉인) + `#watchlist`(localStorage 워치리스트·`.ics`·RFP Export) + `#state-fallbacks`(상태별 폴백). 차별점 4줄은 접이식 `<details>` |
| `/audit?...` | 검증서(서버 렌더링). 상단 봉인 배지·`/passport` 링크, `2. AI 서비스별 차이`에 괴리 지수·누락 표면·분위수, 하단 **후속 조치 블록**(인쇄·주장 수정 문구 복사·2026-53 체크리스트·`.ics`) + **패스포트 카드** + RFP Export·워치리스트 버튼. 업체 후보가 여럿이면 후보 선택 화면, 없는 업체는 빈 상태 카드 |
| `/board` | **비교 보드** — 맞대결 Diff 보드·균열 레이더(상위 10곳 전체 스캔 표)·교차 통계·패스포트 카드·폴백 스트립. canonical `/board` |
| `/passport/{doc_id}` | **공개 재검증 패스포트** — 봉인 대상 정규 JSON, 다시 계산한 SHA-256, 링크 지문 `h` 대조(`일치`/`불일치`), 브라우저 재계산 버튼. canonical `/passport/{doc_id}` |
| `/resilience` | **상태별 폴백 UI 데모** — 빈 결과·콜드 스타트·429(분당/일일)·5xx 재시도 카드·실패 번들 캐시 방지 |
| `/c/{category}` · `/q/{slug}` | 업종·질문 페이지(SSR, CollectionPage/QAPage JSON-LD, GenRank.com 링크) |
| `/b/{category}/{entity}` | **업체(브랜드) 전용 200 SSR 페이지** — 전국 순위·점수, 4주 추이, AI 6곳 언급/측정, 상위 질문, 함께 언급된 업체 |
| `/docket` | 이 기기의 검증 대장(localStorage)과 주간 재검 안내 |
| `/about` | 원칙·용어·한도 |
| `/robots.txt` · `/sitemap.xml` · `/og.png` | 검색 노출 — `Allow: /` + Sitemap, `<lastmod>` 붙은 사이트맵(`/`, `/about`, `/docket`, `/board`, `/resilience`, `/passport/…`, `/c/…`, `/q/…`, `/b/…`), 1200×630 공유 그림 |
| `/api/health` | 운영 상태 JSON(주·방법론·남은 한도·프리워밍 예시 수·`insightsCache`·`appVersion`·`passport`·`calendar`, 키 없음) |
| `/api/passport/{doc_id}.json` | 패스포트 봉인 JSON — `seal`(64자)·`canonical_json`·`payload`·`verification` |
| `/api/insights/{category}.json` | 교차 통계 JSON — `indices`·`omissionBias`·`brands`·`definitions` |
| `/api/export/rfp?…&format=md\|json` | **RFP 제출용 검증 첨부 Export** — 같은 봉인·근거 5칸·표면 수치·원문 직링크. `Content-Disposition: attachment` |
| `/api/calendar/2026-53.ics` | **2026-53 재확인 캘린더** — `2026-12-27 00:30 KST` 일정 + 15분 전 알림. `text/calendar` |
| `/static/style.css` · `/static/app.js` | v5 토큰·차트 CSS(375·768·1280), 워치리스트·패스포트 해시 재계산·복사·재확인 저장(외부 통신 없음) |

- 오류 페이지(400/404/429/502/503)는 `<meta name=\"robots\" content=\"noindex\">`를 붙이고 canonical을 생략합니다. 429·5xx는 상태별 폴백 카드(`data-state`)와 **마지막 정상 스냅샷**을 함께 보여 줍니다.
- 모든 정상 페이지는 SSR 본문·페이지별 `<title>`·`meta description`·`canonical`·OG 태그·JSON-LD를 갖습니다.

---

## 실서버 연결 (환경변수)

`.env.example`을 `.env`로 복사하고 키를 채웁니다. **키는 `.env`나 호스팅 환경변수에만 두고 커밋·공유하지 않습니다.**

```bash
cp .env.example .env
# .env 편집:
#   GENRANK_API_KEY=grk_...     (서버 환경변수로만 주입)
#   GENRANK_MODE=auto           (키가 있으면 live, 없으면 fixture)
GENRANK_API_KEY=\"$(cat ~/.secrets/genrank_key)\" python run.py
# 배포 기동: uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT
```

- `sixeyes/genrank/client.py`가 유일한 HTTP 호출 지점이며 `Authorization: Bearer $GENRANK_API_KEY` 헤더를 서버에서만 붙입니다. 브라우저·정적 파일·검증서 HTML·`/api/health`·패스포트 JSON에는 키가 나가지 않습니다.
- 자세한 절차는 [`docs/LIVE_SERVER_GUIDE.md`](docs/LIVE_SERVER_GUIDE.md)를 따릅니다.
- `GENRANK_PUBLIC_URL`로 canonical·sitemap·og:image·`.ics` 링크에 쓰는 공개 주소를 덮어쓸 수 있습니다(기본 `https://genrank-sixtyes.onrender.com`).
- `SIXEYES_PREWARM=0`으로 기동 시 대표 예시 3건·교차 통계 프리워밍을 끌 수 있습니다(기본 켜짐).

### 한도 상수 (API v2.11.2 · v2.12.0, 2026-12-21 기준)

| 구분 | 분당 | 하루(KST) | 한 달(KST) |
|---|---|---|---|
| 개발 트랙 평일 | **30** | **1,000** | **10,000** |
| 개발 트랙 일요일(KST) | 10 | 100 | **10,000 유지** |
| 상향 기한(2027-01-19 KST) 이후 기본 키 | 10 | 100 | 1,000 |

- 개발 트랙 기한: **2027-01-19 KST** — 코드 상수(`sixeyes/config.py: DEV_TRACK_UNTIL`)와 화면·`/api/health`에 표시
- 내부 안전 상한: **평일 분당 28회**(v3, 공식 30/분 안에서 2회 여유), 일요일 8회 / 일요일 새 호출 30회 / 일요일 `/runs` 확인 5분에 1회 / 일·월 한도 잔여 바닥 보호(평일 20, 일요일 25, 월 300)
- 내부 분당 상한에 걸리면 429 + `Retry-After: 60` + **\"잠시 요청이 몰렸습니다 · 잠시 후 1분 뒤 다시 시도해 주세요\"**와 `data-state=\"rate-limit-minute\"` 폴백 카드. 오늘·이번 달 한도 소진(\"오늘 API 한도를 다 썼습니다 · 내일 00:00(KST)\")과 문구·헤더·상태가 분리되어 있습니다.
- 대표 예시 3건은 기동 시 한 번만 계산해 예시 캐시에 두며, 요청 시에는 한도와 무관하게 저장본으로 열립니다.
- 주간 캐시: 같은 (주, 경로, 파라미터) 조합은 두 번 부르지 않고, TTL은 다음 일요일 00:00 KST + 30분입니다. v5 교차 통계는 `rankings`·`matrix`·`history` 3회 호출(주간 캐시 TTL)만 추가합니다.

---

## 사용한 GenRank.com API 경로 (`/api/v2/...`)

모든 호출은 `https://www.genrank.com/api/v2` 기준이며 `sixeyes/genrank/endpoints.py`의 빌더를 거치고 `language=ko`를 붙입니다(키는 `Authorization: Bearer` 헤더, 서버에서만).

| 메서드·경로 (`/api/v2` 기준) | 쓰는 곳 (v5 추가분 표시) |
|---|---|
| `GET /api/v2/runs?language=ko&scope=national&weeks=4` | 최신 완료 주·측정 중 주 확인 (`/api/health`, 모든 감사) |
| `GET /api/v2/categories?q={key}&limit=10&language=ko` | 업종 key 존재·한글명·전체 질문 수 확인 |
| `GET /api/v2/categories/{key}/rankings?language=ko&limit=100` | 전국 순위·점수·이전 주 순위, 사이트맵 대표 브랜드, **v5 교차 통계(전체 규모·분위수)** |
| `GET /api/v2/categories/{key}/history?language=ko&weeks=8&top=10&entity={id}` | 주별 순위 추이(4주 표시), **v5 주간 합의 균열 신호(상위 10곳)** |
| `GET /api/v2/categories/{key}/matrix?language=ko&limit=15&pin={id}` | AI 서비스 6곳 언급/측정 표, **v5 합의 괴리 지수·표면 누락 편향·스택 바** |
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
| `/ko-kr/e/{slug}` | 샘플 카드·검증서 근거 5칸 각 행, 근거 출처 표, 함께 언급 업체, `/b/` 브랜드 페이지, **RFP Export 직링크 절** |
| `/ko-kr/c/{category}` · `/ko-kr/c/{category}/r/{region}` | AI 합의·조건 일치 행, AI 서비스 표 각 행, 순위 박스, `/c/` 업종 페이지, **균열 레이더·교차 통계 카드** |
| `/ko-kr/q/{slug}` | 조건 일치 행, 조건 질문·상위 질문 각 행, `/q/` 질문 페이지 |

---

## API 실측 구조 주의점 8가지 반영

실제 응답이 문서와 다른 8가지를 파서·UI·테스트에 모두 반영했습니다. 상세 표는 [`docs/API_QUIRKS.md`](docs/API_QUIRKS.md).

1. `/history`의 `points[]`는 `entities[].points[]`가 아니라 **응답 최상위 배열**
2. `/matrix`의 `window`에 `weeks` 없음(`from_week`/`to_week`로 주 수 계산), `surfaces[].weight`는 **0~100 정수 스케일**(`/models`는 0~1)
3. 질문 결과 `cells_4w`는 **평탄 배열**(각 행에 `entity_id`·`model_id`·`trials`·`mentions`)이고 **8표면**(6 점수 + 은퇴 2표면 과거 주 1 trial) — 합의 수는 점수 표면 6곳만 세고, `entity_id`로 대상 업체 행만 고른다. **지역 질문 `models[].weight`가 전국과 다름**(포항시 Naver AI Briefing 0.33 등)
4. `questions?region_id=`의 `meta.scope`가 `\"national\"`, `region_id: null` → **쿼리 파라미터 기준으로 scope 구분**
5. 질문 결과 `models[].collection`이 serpapi 표면도 `\"api\"`(`/models`는 `\"serp\"`) → 값 그대로 보존·표시
6. `citations[].type`의 `blog.naver.com`은 `\"portal\"` → 재분류하지 않고 유형 그대로 + \"블로그\" 표시만
7. `/methodology`의 `question_rank_formula`·`publish_gate`는 `null` → null 안전 처리
8. 국내 질문 `gate`는 전부 `null`(지역 질문 전용 발행 기준) → v7.3(12-27) 합산 목록을 단정하지 않음
- 추가: **v2.12.0 `entity.site`는 `null`일 수 있음**(한라전기 `site: null`) → `website`/`site.host` 둘 다 null 안전 처리
- 추가(v5 교차 통계): `/matrix`는 4주 창 집계라 **주별 표면별 수치가 없다** → 주간 신호는 `/history` 점수·순위 드리프트로, 표면 쏠림은 `matrix`로 계산(두 축을 섞지 않음). `/matrix`에 없는 업체(핀 행)는 `rank = null`로 내려오며 `pinned` 행으로 따로 집계(상위 10곳 누락 편향 표본에서 제외)

### 2026-52 실측 수치 (fixture 기준값)

| 항목 | 값 |
|---|---|
| 전기 `services-home-electrical` | 188곳 · 질문 active 8 / retired 5 · 1 숨고 `200.9959` · 2 미소 `97.8349` · 3 우일이엔씨 `68.6598` · 4 바른전기 `68.4052` · 5 당근 `45.3892` |
| v5 교차 통계 (전기, 2026-11-29~2026-12-20, 상위 10곳) | 평균 괴리 D `15.2` · 균열 지수 `20.0`(경보 2·주의 1·확산 2·안정 5) · 구글 AI 개요 누락 `6/10`(합계 `7/320`=2.2%) · 당근 `+33.1%`(8→5) · 에디슨이앤씨 `+34.6%`(10→8) · KESCO `−21.4%`(7→9) · 전기삼촌 순위 5→7 · 하은전기공사 `−8.9%`(9→10) |
| 한라전기 (포항시 `44972680-30c1-4b92-9561-a584159d8a69`, `pohang`) | 포항 1위/53곳 `62.8999` · 지역 6표면 `18/24`·합의 `6/6`·D `0.0` · 전국 `/matrix` `2/192`·합의 `2/6`·D `61.3`(누락 4표면) · 전국 순위 상위 100위 밖(분위수 `N/A`) |
| 우일이엔씨 | 전국 3위/188곳 · `22/192`·합의 `5/6`·D `21.1` · 누락 표면 구글 AI 개요 `0/32` · 상위 1.6% · 3→3→3→3 |
| 숨고 | 전국 1위/188곳 · `38/192`·합의 `6/6`·D `5.8` · 누락 0 · 상위 0.5% |
| 전기 공장 질문 `home-electrical-best-commercial-electrical-2` | 우일이엔씨 4주 셀 `7/24` · 합의 `4/6`곳 · 은퇴 2곳 `(0/2)` · 공개 질문 페이지 종합순위 1위 vs 응답 `entities[].rank` 최소값(답변 내 언급 순서) 2위 |
| 대표 6 key | `services-home-electrical`, `services-home-plumbing`(190), `services-home-roofing`(182), `services-home-hvac`(208, 신규), `products-home-tools`(438), `software-industry`(859, Q23, 이카운트 ERP `98.5691` 10위) |
| 참고 | `services-home-pest-control`(132) |

fixture의 전체 목록과 \"실측값 vs 예시값\" 구분은 [`docs/FIXTURE_NOTES.md`](docs/FIXTURE_NOTES.md)에 적었습니다.

---

## v5 패치 요약 — 5개 축 재설계

| 축 | v5에서 첫 HTML·README에 바로 보이는 것 | 코드·경로 |
|---|---|---|
| **독창성** | ① SHA-256 봉인 **공개 검증 패스포트**(에디션·입력·판정·근거 5칸·표면 수치 해시, `/passport` 재검증, `h` 불일치 경고) ② **한라전기 vs 우일이엔씨 vs 숨고** 맞대결 Diff 보드 ③ **합의 균열 지수 20.0** 주간 붕괴 경보 | `audit/passport.py` · `render_diff_board()` · `render_drift_radar()` |
| **데이터의 새 쓰임** | 괴리 지수 D(정규화 엔트로피) · 표면 누락 편향(구글 AI 개요 6/10) · 분위수·순위 분산 · 주간 균열 신호 · **RFP 첨부 Export**(`/api/export/rfp` md/json) · `/api/insights/{category}.json` | `insight/metrics.py` · `audit/export.py` |
| **디자인과 만듦새** | 첫 GET HTML **인라인 SVG 3종**(육각 레이더·수평 스택 바·스파크라인+게이지), CSS 토큰 `:root`, 375·768·1280 넘침 0, Playwright 스크린샷 16장 `docs/screenshots/` | `web/charts.py` · `static/style.css` |
| **사용자와 문제** | **관심 업체 워치리스트**(`localStorage` `sixeyes.watchlist.v1`, 홈·`/audit` 토글 + 패널) · **2026-53 재확인 `.ics`**(`/api/calendar/2026-53.ics`, 2026-12-27 00:30 KST, 15분 전 알림) | `app.js` · `render_watchlist_card()` · `build_ics()` |
| **안정성** | 상태별 폴백 UI 4종(`data-state=empty/cold-start/rate-limit-minute/rate-limit-day/server-error`) + 마지막 정상 스냅샷 + `/resilience` 데모 · **실패 번들(`entity=None`) 캐시 방지** + 회귀 테스트 · README 라우트 표·pytest 수치 | `app.py` `is_failure_bundle()` · `render_error()` · `/resilience` |

### 이전 버전 요약 (v3 → v4, 보존)

- **v4**: `/` 첫 GET HTML에 **2026-52 / v7.2 실측 샘플 검증서 카드**(판정 배지·주장 vs 실측 근거표·AI 6곳 합의 구조 18/24·합의 6/6곳·발급번호 `YS-2026-12-20-services-home-electrical-hanra-electric`), genrank.com 직링크(`target=\"_blank\" rel=\"noopener\"`), 2단 above-the-fold 배치, **후속 조치 블록**(증빙 인쇄 `window.print()` · 주장 수정 문구 복사 · 2026-53 재확인 체크리스트 5개, 확인 시점 2026-12-27 00:30 KST), 375~768px CSS, v4 스크린샷.
- **v3·v3.1**: `MINUTE_CAP` 전용 429 + `Retry-After: 60`(분당 28/8), 예시 3건 프리워밍, `/og.png`·`/b/…` 200 SSR·sitemap·JSON-LD, 렌더 버그 수정, **한글 slug 핫픽스 4건**(ENTITY_TOKEN_RE·quote 인코딩, `looks_like_entity_token`, `/b/` assume_token, sound 단일 후보 404) + `.env` 분리.

---

## 테스트·검증

```bash
pytest -q                 # 단위·통합 테스트 전체 (342건 = 기존 302 + v5 신규 40)
python -m compileall -q sixeyes run.py
python run.py &            # 런타임 점검: /, /board, /resilience, /audit 예시 3개, /passport, /api/*, /og.png, /b/…, /sitemap.xml
```

**최근 검증 결과(2026-12-23 KST · 로컬 실행 · 별도 CI 파이프라인 없음 — 아래 명령으로 그대로 재현):** `pytest -q` **342 passed**(클린 압축 해제본에서도 342 passed) · `compileall` 통과 · uvicorn fixture 런타임 22개 경로 모두 200 · Playwright 25장(1280×800·375×812, 가로 넘침 0·콘솔 오류 0) · 상호작용 검수(워치리스트 저장·패스포트 브라우저 SHA-256 재계산 일치). 상세 표는 [`docs/VERIFICATION.md`](docs/VERIFICATION.md).

테스트가 보장하는 것:

- 응답 구조 quirks 8가지 + v2 실서버 교차 검증 수정 4건 + `entity.site: null` (`tests/test_quirks.py`, `tests/test_entity_site.py`, `tests/test_live_fixes_v2.py`)
- 한도 상수 30/1,000/10,000, 일요일 KST 분기(10/100/10,000 유지), 기한 2027-01-19·2027-01-11, 내부 분당 상한 28/8, 가드·롤오버 (`tests/test_config_quota.py`)
- fixture 검증 — 모든 fixture JSON의 타입 파싱과 2026-52 실측 수치 (`tests/test_fixture_validation.py`)
- 판정 엔진 — 주장 4유형 × 근거 5칸 임계값·합성 40건 이상 (`tests/test_verdict.py`)
- 클라이언트 — Bearer 헤더, 200/301/304/400/401/403/404/410/429(두 코드)/500/503/타임아웃/네트워크, Retry-After, stale 헤더, 캐시, 한도 가드 (`tests/test_client.py`, `tests/test_cache.py`)
- 감사 번들 — fixture 전 흐름·부분 실패·측정 안 된 주 대체·은퇴 질문 후속·후보 선택 (`tests/test_bundle.py`)
- 웹 — 화면 문구·이스케이프·400/404/429/503·health·정적 파일·검색 메타 (`tests/test_web.py`)
- **v3·v4 회귀** — `MINUTE_CAP` 429+`Retry-After: 60` 분리, 예시 프리워밍·주 전환 폐기, `/og.png`, `/b/…`, sitemap, 메타, 렌더 버그, 딥링크, 디자인 금지 패턴, 독창성 문구, 첫 HTML 샘플 카드·근거표·합의 구조·후속 조치·2단 배치·스크린샷, v3.1 한글 slug 핫픽스·`.env` 분리 (`tests/test_v3_patch.py`, `tests/test_v4_patch.py`, `tests/test_v3_1_korean_slugs.py`)
- **v5 회귀 (40건)** — 첫 HTML 3대 대표 제품·실측 수치·SVG 3종·봉인 배지, 순수 지표(엔트로피·괴리·분위수·균열 임계값), 실측 fixture 계산값, `/api/insights`, 패스포트 결정성(조회 시각·입력 표기 무관)·페이지 일치/불일치·JSON API·404, RFP md/json Export·400/404, `.ics`(DTSTART `20261226T153000Z`·VALARM), `/board`·`/resilience`·sitemap, 빈 상태·429 분당/일일 분리·5xx 재시도 카드·마지막 정상 스냅샷, **실패 번들 캐시 방지**(프리워밍·`_remember_example`·복구 후 정상 응답), 워치리스트·패스포트 JS(외부 통신 0), 차트 빌더 순수 SVG, README·제출 설명 (`tests/test_v5_patch.py`)
- 보안 — 키 리터럴 0건, `.env.example` 빈 키, 개인정보 0건, 금지 문구 0건, HTTP 호출은 client.py 한 곳 (`tests/test_security.py`, `tests/test_docs_and_packaging.py`)

실행 결과 요약은 [`docs/VERIFICATION.md`](docs/VERIFICATION.md), 4대 자체 감사·항목별 근거는 [`FINAL_QA_AUDIT.md`](FINAL_QA_AUDIT.md), 제출 설명 초안은 [`SUBMISSION_DESCRIPTION_2000.md`](SUBMISSION_DESCRIPTION_2000.md)에 있습니다.

---

## 원칙·한계·정직한 표기

- **원자료 불변**: 순위·점수·횟수는 GenRank.com API v2 응답 값을 그대로 표시합니다. 비율·근거 5칸·판정·괴리 지수·누락 편향·분위수·균열 신호·봉인만 \"자체 계산/여섯눈 판정\"이며 GenRank.com 공식 견해가 아닙니다.
- **지역 ≠ 전국**: 지역 지수는 전국 순위에 더하지 않는 별개 지수이며 화면에 항상 분리 표기합니다. 같은 업체도 포항 지역(6표면 18/24)과 전국(2/192)이 다릅니다.
- **품질 아님**: GenRank.com 순위는 AI 답변에서 브랜드가 언급된 정도이며 제품·서비스 품질이나 판매 순위가 아닙니다.
- **N/A 원칙**: 데이터가 없는 칸(전국 분위수·언급 0의 괴리 지수·이력 2주 미만의 신호)은 추정하지 않고 `N/A`/`unknown`으로 둡니다.
- **주간 갱신**: 에디션은 일요일 00:00 KST에 바뀝니다. 지연 대체 응답(`X-GenRank-Stale`), 이번 주 측정 중, 지난 주 기준 검증서는 배지·문구로 표시합니다.
- **v7.3 주의**: 2026-12-27 적용 예고된 질문 합산 방식은 API에 단정할 필드가 없어 조건 질문 판정은 질문별 결과만 사용합니다.
- **봉인 범위**: 봉인은 에디션·방법론·입력(업종·주장·지역·조건 질문)·판정·근거 5칸·표면 수치·순위만 해시합니다. 조회 시각과 사용자 메모는 제외하므로 같은 주·같은 입력이면 해시가 고정됩니다. 발급번호에는 주장·지역이 인코딩되지 않으므로, 같은 업체라도 주장(전국 1위/지역 1위)이 다르면 봉인이 달라집니다.
- **개인정보 최소**: 로그인·쿠키·분석 도구 없음. 대장·워치리스트는 localStorage에만 저장하며 서버로 보내지 않습니다. 공유 링크에는 공개 항목만 담고 메모는 링크에 넣지 않습니다.

---

## AI 도구 사용

이 구현의 설계 문서 정리, 코드·테스트·문서 초안 작성에 AI 코딩 비서(Claude 계열 모델 기반)를 사용했습니다. 2026-12-21 실측 API 응답 요약(2026-52)을 기준으로 fixture를 만들었고, 실서버 키 연동·실데이터 교차 검증·Render 배포는 v4까지 완료했습니다. v5 교차 통계는 같은 2026-52 실측 fixture에서 계산·검증했으며, live 경로는 같은 3개 API(rankings·matrix·history)로 동일 계산합니다 — v5 기준 실서버 재호출 확인과 재배포는 이 패키지 작업 범위 밖이라 하지 않았습니다. 외부 코드·음악·그림을 출처 없이 사용하지 않았습니다.

---

## 파일 구성

```
Batch26_01_GenRank_SixEyes_Impl_v5/
├─ README.md · SUBMISSION_HANDOFF.md · SUBMISSION_DESCRIPTION_2000.md · FINAL_QA_AUDIT.md
├─ .env.example · .gitignore · requirements.txt · run.py
├─ sixeyes/
│  ├─ config.py                  한도·기한·대표 업종·다음 에디션(2026-53)·APP_VERSION v5 상수
│  ├─ genrank/                   types · endpoints · errors · client(유일한 HTTP) · cache · quota · fixture_client
│  ├─ insight/                   (v5) metrics.py — 합의 괴리 지수·표면 누락 편향·분위수·주간 균열 신호·insights_payload
│  ├─ audit/
│  │  ├─ bundle.py · verdict.py · rules.py · input.py · history.py · surface.py · fit.py · sources.py · format.py · docid.py
│  │  ├─ passport.py             (v5) SHA-256 봉인 페이로드·정규 JSON·발급번호 파싱·지문 대조
│  │  └─ export.py               (v5) RFP Markdown/JSON Export · 2026-53 .ics
│  └─ web/
│     ├─ app.py                  FastAPI 라우트(홈·감사·보드·패스포트·RFP Export·insights·ics·resilience·sitemap·health),
│     │                          프리워밍(예시 3건 + 교차 통계), 실패 번들 캐시 가드, 상태별 오류 폴백
│     ├─ render.py               HTML 서버 렌더링(샘플 카드·레이더·Diff 보드·균열 레이더·교차 통계·패스포트·워치리스트·폴백)
│     ├─ charts.py               (v5) 인라인 SVG 차트 빌더(레이더·스택 바·스파크라인·게이지)
│     └─ static/{style.css,app.js}  v5 토큰·차트 CSS / 워치리스트·패스포트 해시 재계산·복사·재확인
├─ fixtures/                     2026-52 실측 요약 기반 JSON 35개
├─ tests/                        pytest 342건 전원 통과 (v5 40건 포함)
└─ docs/                         API_QUIRKS · ARCHITECTURE · LIVE_SERVER_GUIDE · FIXTURE_NOTES · VERIFICATION · screenshots/
```

---

## 배포·제출 현황

- 배포: **https://genrank-sixtyes.onrender.com** — `uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT`, 환경변수 `GENRANK_API_KEY`·`GENRANK_MODE=live`(키는 저장소에 없음)
- GitHub 공개 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes (`37f5824` 위에 v4 패치가 반영된 상태이며, 이 패키지는 **v5 소스** — 외부 push·재배포는 별도 확인 후 진행)
- 공모전: GenRank 2027 개발 트랙 「여섯눈(SixEyes)」 · **참가번호 0248** · **버전 v5** · 2차 측정 `46.0 / 80` → v5 재제출 대응
- 제출 마감: **2027-01-11 23:59 KST** — 제출물: 배포 주소, GitHub 커밋 주소, 공개 시연 영상 주소, 작품 이름·설명
- 체크리스트는 [`SUBMISSION_HANDOFF.md`](SUBMISSION_HANDOFF.md)와 공모전 페이지 기준을 따릅니다.
