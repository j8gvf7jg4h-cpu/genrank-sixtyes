# FINAL_QA_AUDIT — 여섯눈 v5 (참가번호 0248)

작성: 2026-12-23 KST · 기준 패키지: `Batch26_01_GenRank_SixEyes_Impl_v5.zip` · 검증 환경: Linux · Python 3.12.16 · pytest 9.2.0 · Playwright 1.66.0(Chromium headless) · fixture 모드(2026-52 실측 요약)

> 이 문서는 자체 감사 기록입니다. 점수는 **예상 근거**이며 결과를 보장하지 않습니다.

## 1. 브리프 대비 체크리스트 (요구 → 결과 → 증빙)

| 브리프 요구 | 결과 | 증빙 |
|---|---|---|
| ① SHA-256 봉인 **공개 검증 패스포트** | ✅ 봉인 배지·지문(64자)·`/passport/{doc_id}`·`/api/passport/{doc_id}.json`·정규 JSON·브라우저 재계산·`h` 불일치 경고 | `tests/test_v5_patch.py::test_공개_패스포트_페이지가_봉인을_재검증한다`, `test_패스포트_링크의_h가_다르면_봉인_불일치를_표시한다`, `test_봉인_페이로드는_조회시각과_입력표기를_제외해_결정적이다` · Playwright 재계산 결과 `OK — … 4c981c8f…aa5` |
| ② **경쟁사 주장 맞대결 Diff 보드** | ✅ 첫 화면 `#diff-board` + `/board`. 한라전기(포항 1위) vs 우일이엔씨(전국 3위) vs 숨고(전국 1위 기준선), 4계열 육각 레이더 + 6행 Diff 표 | `test_첫_HTML에_실측_맞대결_Diff_보드_수치가_있다` · 스크린샷 `diff_board_1280x800_desktop.png` |
| ③ **주간 AI 합의 붕괴 경보** | ✅ `#consensus-radar`. 합의 균열 지수 20.0 게이지, 신호 5건(경보 2·주의 1·확산 2) 스파크라인, 상위 10곳 표 | `test_첫_HTML에_합의_균열_레이더_게이지_스파크라인이_있다`, `test_실측_fixture에서_교차통계가_정확히_계산된다` |
| ④ 합의 괴리 지수·표면 누락 편향·분위수 (실측만, 허위 0) | ✅ D=15.2 평균, 구글 AI 개요 6/10 누락(7/320=2.2%), 포항 상위 1.9%·전국 N/A. `N/A` 규칙 고정 | `test_엔트로피와_합의_괴리_지수_계산`, `test_분위수와_순위_분산`, `test_교차통계_API가_실측_수치를_돌려준다` |
| ⑤ **RFP 제출용 검증 첨부 Export** | ✅ `/api/export/rfp?format=md|json`, 첨부 파일명, 같은 봉인 포함, 홈·검증서 버튼 | `test_RFP_Markdown_내보내기가_판정_근거_봉인을_담는다`, `test_RFP_JSON_내보내기가_패스포트와_같은_봉인을_담는다`, `test_RFP_내보내기_입력_오류는_400과_404다` |
| ⑥ 첫 GET HTML **인라인 SVG 차트 2~3종** | ✅ 레이더·수평 스택 바(6개 막대)·스파크라인 5건+게이지. 첫 HTML에 `<svg>` 24개, `<script>` 없이 렌더 | `test_첫_HTML에_인라인_SVG_레이더와_축_6표면_라벨이_있다`, `test_차트_SVG는_스크립트나_이벤트_핸들러를_포함하지_않는다`, `test_차트_빌더는_순수_SVG를_만든다` |
| ⑦ CSS 토큰·375/768/1280 넘침 0·스크린샷 | ✅ `:root` 토큰(표면 6색·레이더 4색·상태 4색), 넘침 0건(1280·375), 375px 터치 44px, 스크린샷 25장 | `docs/VERIFICATION.md` §3 · `docs/screenshots/` |
| ⑧ 워치리스트(localStorage) + 2026-53 `.ics` | ✅ `sixeyes.watchlist.v1`, 홈·검증서 토글 + `#watchlist-panel`, `/api/calendar/2026-53.ics`(DTSTART `20261226T153000Z`, VALARM −15분) | `test_첫_화면_워치리스트와_ICS_RFP_버튼`, `test_2026_53_재확인_캘린더_ICS를_내려준다`, Playwright 저장 확인 |
| ⑨ 상태별 폴백 UI(빈 결과·콜드 스타트·429 분리·5xx) | ✅ `data-state` 5종 + `/resilience` + 마지막 정상 스냅샷. 429 분당(`Retry-After: 60`, 일일 문구 없음) vs 일일(`내일 00:00(KST)`) 분리 유지 | `test_검색_결과_없음_빈상태와_예시_바로가기`, `test_분당_429는_재시도카드와_마지막_스냅샷을_보여주고_일일문구가_없다`, `test_일일_한도_429는_일일문구와_별도_상태다`, `test_5xx는_재시도카드와_마지막_정상_스냅샷을_보여준다` |
| ⑩ **실패 번들(entity=None) 캐시 방지** + 회귀 테스트 | ✅ `is_failure_bundle` + 프리워밍·`_remember_example`·`_lookup_example` 3중 가드. 일시 실패 후 복구 시 정상 응답 | `test_실패_번들_판별과_예시_캐시_방지`, `test_일시_검색_실패는_프리워밍에_저장되지_않고_복구_후_정상_응답한다`, `test_검색_일시실패_응답은_빈상태로_안내한다` |
| ⑪ README 최상단 재작성 + 라우트·`/api/v2/...` 표 + pytest 수치 | ✅ 첫 화면이 3대 제품·실측 수치·스크린샷 링크. 전체 라우트 표, `/api/v2/...` 16경로 표, `342 passed` | `test_README와_문서가_v5_핵심_요소를_설명한다` · 기존 README 테스트(v3·v4) 전원 통과 |
| ⑫ 제출 설명 ≤ 2,000자 | ✅ `SUBMISSION_DESCRIPTION_2000.md` **1,407자**(공백 포함) | `test_제출설명은_2000자_이내이고_금지문구가_없다` |
| ⑬ 절대 유지 조건 | ✅ genrank.com 직링크(홈 15개·`/audit` 25개, 전부 `target="_blank" rel="noopener"`), robots·sitemap(119 URL·119 lastmod)·og.png·meta·canonical·JSON-LD, 한글 slug 핫픽스 4건, 예시 3건 프리워밍 200, 키 리터럴 0건, 개인정보 0건 | 기존 테스트 302건 전원 통과 (`test_v4_patch`, `test_v3_1_korean_slugs`, `test_v3_patch`, `test_web`, `test_security`, `test_docs_and_packaging` 등) |

## 2. 4대 자체 감사

### ① 정직성(데이터·수치) — 통과
- 화면에 나오는 모든 수치를 raw fixture에서 독립 계산해 대조했습니다(숨고 38/192·D 5.8, 우일이엔씨 22/192·D 21.1·구글 AI 개요 0/32, 숨고 기준선, 한라전기 포항 18/24·D 0.0·전국 2/192·D 61.3, KESCO −21.4%, 전기삼촌 순위 5→7, 하은 −8.9%, 당근 +33.1%, 에디슨 +34.6%). 계산식·임계값은 `sixeyes/insight/metrics.py` 한 곳에 문서화했고, 데이터가 없으면 `N/A`/`unknown`입니다.
- 주별 **표면별** 수치가 API에 없다는 한계를 숨기지 않고 화면·README·문서에 명시했습니다(주간 신호 = 점수·순위 드리프트, 표면 쏠림 = 4주 창 matrix). 두 축을 섞어 단정하지 않았습니다.
- 봉인은 조회 시각을 제외하고 발급번호·에디션·판정·근거·표면 수치만 해시하도록 문서화했습니다. 같은 업체라도 주장이 다르면 봉인이 다르다는 한계도 README에 적었습니다.

### ② 차별성(독창성) — 통과
- "리포트/대시보드"가 아니라 **주장 판정서 + 변조 탐지 패스포트 + 맞대결 Diff + 합의 균열 레이더 + RFP 첨부 Export**로 제품 구조를 3중으로 세웠습니다. 셋 다 실제 엔드포인트·실측 수치·테스트로 연결되어 있어 "설계도만 있는 기능"이 없습니다.
- 첫 GET HTML에 3대 제품 제목·실측 수치·SVG가 모두 있고, README 첫 화면에도 같은 순서로 노출됩니다(HTML 73KB, `/board` 46KB).

### ③ 만듦새·사용성 — 통과
- 디자인 토큰 `:root`, 그라데이션·`border-left` 미사용(기존 금지 패턴 0건 유지), 375·768·1280에서 넘침 0건, 모바일 44px 터치.
- 워치리스트 저장/빼기와 패스포트 브라우저 해시 재계산을 Playwright로 실제 클릭해 확인했습니다(저장 JSON, "OK — 브라우저에서 계산한 SHA-256이 서버 봉인과 같습니다").
- 콘솔 오류 0건, 외부 통신 0건(app.js·SVG·CSS에 `fetch(`·외부 URL 없음).

### ④ 안정성·보안·유지 조건 — 통과
- pytest **342 passed**(기존 302 + v5 40). `compileall` 통과. uvicorn fixture 런타임 22개 경로 전부 200.
- 보안: 실제 모양 API 키 0건, `.env.example` 빈 키, `.gitignore` `.env` 제외, 개인정보 0건, 평가 대상에게 말을 거는 문구 0건. 정적 파일에 `Authorization`·키 문자열 없음. 홈·`/audit`·`/board`·`/resilience` HTML에 `api_key` 문자열 없음.
- 유지 조건: genrank.com 직링크 수·속성, sitemap 119 URL·119 lastmod, 한글 slug 35/35(기존 테스트), 예시 연타 200(예시 캐시), 프리워밍 후 홈 추가 API 호출 ≤ 2 유지.

## 3. 항목별 예상 점수 근거 (참고 — 보장 아님)

| 항목 | 2차 실측 | v5 예상 근거 |
|---|---|---|
| 독창성 | 0.4 | 3대 대표 제품(봉인 패스포트·맞대결 Diff·균열 레이더)이 첫 HTML·README 최상단에 실측 수치와 함께 동작. `sha256(payload)` 재검증·`h` 불일치 경고까지 구현 |
| 데이터의 새 쓰임 | 2.8 | 정규화 엔트로피 기반 괴리 지수, 표면 누락 편향(6/10), 분위수·순위 분산, 주간 균열 신호, `/api/insights` JSON, RFP Export(md/json). 전부 실측에서만 계산·`N/A` 규칙 |
| 디자인과 만듦새 | 3.8 | 첫 GET HTML 인라인 SVG 3종(`<svg>` 24개), CSS 토큰, 375/768/1280 넘침 0, 스크린샷 25장·문서 링크, 콘솔 오류 0 |
| 사용자와 문제 | 7.0 | 워치리스트(localStorage) 실동작 확인, 2026-53 `.ics`(VALID VCALENDAR·VALARM), RFP Export, 빈 상태·콜드 스타트 안내 |
| 안정성 | 6.4 | 상태별 폴백 UI 5종 + `/resilience` 데모, 마지막 정상 스냅샷, 실패 번들 캐시 방지 + 회귀 3건, pytest 342, 라우트·API 표 |

## 4. 미확인·한계 (정직하게 남김)
- **v5 기준 실서버(live) 재호출·재배포는 하지 않았습니다.** 이 패키지 작업은 외부 배포·제출·Git push를 허용하지 않습니다. v5 교차 통계는 2026-52 실측 fixture에서 검증했고, live 경로는 같은 3개 API(`rankings`·`matrix`·`history`)로 같은 계산을 합니다. live에서 `matrix` 핀 행 구조(`pinned: true`, `rank: null`)는 fixture와 같은 모양으로 처리하지만, 실제 키로의 최종 확인은 배포 후 `/board`·`/api/insights/services-home-electrical.json`에서 해야 합니다.
- v5 실서버 실호출 시 `history` 상위 10곳에 없는 업체(핀 업체)의 주간 이력은 `unknown`(이력 부족)으로 표시됩니다(정직 표기).
- `divergence` 지수는 언급 수가 적은 업체(예: 전국 2건)에서 값이 크게 흔들릴 수 있어, 화면에서도 괴리 D 단독이 아니라 합의 수·누락 표면과 함께 제시합니다.
- 스크린샷은 이 빌드 환경의 Chromium headless(로컬 라이브러리 보강)로 캡처했습니다. 시각 결과는 `docs/screenshots/`의 실제 파일 기준입니다.
