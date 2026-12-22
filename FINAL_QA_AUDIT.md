# FINAL_QA_AUDIT — CallSlip v7 전화 전 10초 확인증 (참가번호 0248)

> v6 「AI 블라인드 스팟 맵(지도+배틀)」에서 **v7 「CallSlip(전화 전 10초 확인증)」**으로 근본 피벗한 빌드의 자동 감사 체크리스트.
> 감사 대상: `Batch26_01_GenRank_CallSlip_v7` zip · 첫 GET HTML(`/`) · `README.md` 1~40줄 · `pytest -q` · Playwright 스크린샷 · 클린 압축 해제 재검증.

## 1. 장르·UI 전환 — 감열지 영수증 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 1.1 | 첫 화면 최상단 고정 1줄 페르소나 문장 | ✅ | `render_callslip.HERO_SENTENCE` · `test_첫_GET_HTML에_영수증_1장이_통째로_들어있다` |
| 1.2 | 지도(SVG)·순위표·대시보드·챗봇·**4타일 KPI 숫자 격자 0건** | ✅ | `test_4타일_KPI_격자와_지도_배틀_자산이_홈_정적파일에_없다` · CSS `repeat(4` 0건 |
| 1.3 | 감열지 팔레트(종이 `#faf9f6` · 잉크 `#111111` · 버밀리온 `#c8372d` 1색) · 모노 영수증 번호 · 절취선 · 도장 | ✅ | `callslip.css` · `render_receipt()` · 스크린샷 `desktop_home.png` |
| 1.4 | 모바일 375~430px 1열 카드 전용 — 가로 넘침 0px | ✅ | Playwright 1280×900 · 390×844 · 375×812 × 11화면 `overflow: {}` |
| 1.5 | 데스크톱 1280px+ — 영수증 용지 + 우측 통화 기록/재확인 패드 | ✅ | `desktop_home.png` · `.cs-desk` 2단 |
| 1.6 | `@media print` A4 영수증 1장 | ✅ | `docs/callslip-print-preview.pdf` **1페이지** · `print_slip.png` |

## 2. 핵심 기능·재방문 루프 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 2.1 | 6개 AI 표면 정식 표면명 유지 | ✅ | `GPT-6 Luna` · `Naver AI Briefing` · `Claude Haiku 5.5` · `Gemini 3.5 Flash-Lite` · `Google AI Overviews` · `Naver AI Tab` (`test_첫_GET_HTML에_영수증_1장이…`) |
| 2.2 | 합의 수를 **체크 줄**로 표시 `[■ ■ ■ □ □ □] 3/6 언급 — 전화 확인 권장` | ✅ | `meter_line()` · `test_합의_체크_줄과_도장_규칙` |
| 2.3 | 1~2/6 → 붉은 도장 `[합의 부족 · 꼭 물어볼 것]` / 5~6/6 → `[다수 일치]` / 3~4/6 → `[확인 권장 · 합의 엇갈림]` | ✅ | `consensus_stamp()` · `/slip/daegu/electrical?biz=bareun-electric` (`data-stamp="low"`) · `/slip/busan/electrical?biz=kesco` (`high`) |
| 2.4 | 전화로 꼭 물어볼 3가지 자동 맞춤(항목·지역·합의 상태) + 체크·메모 | ✅ | `build_call_questions()` · `test_전화로_꼭_물어볼_3가지가_자동_생성된다` · `test_질문은_업체_항목_합의_상태에_따라_달라진다` |
| 2.5 | 통화 여부·견적 금액·응대 만족/불만·재연락·메모 → `localStorage` 저장 | ✅ | `callslip.js` `callslip.history.v1` · Playwright 상호작용 `historyLen: 1` |
| 2.6 | `/slips` 내 통화 이력 패드 — 새 AI 답변과 **재확인(Re-check)** `변동 없음`/`달라짐` | ✅ | `render_slips_page()` · `recheckEntry()` · Playwright `recheckState: same` |
| 2.7 | `tel:` 는 API 전화번호가 있을 때만 · 없으면 "업체 검색 후 전화" · **가짜 번호 0건** | ✅ | `test_가짜_전화번호_0건이고_전화는_업체_검색_후_전화로_안내한다` |
| 2.8 | 네이버 지도·카카오맵·GenRank.com 직링크(`target="_blank" rel="noopener"`, 퍼센트 인코딩) · 인쇄 · 문구 복사 · 다음 분기 점검 `.ics` | ✅ | `test_실행_액션과_외부_직링크는_새_탭과_인코딩을_지킨다` · `test_다음_분기_점검_ics가_RFC_5545_유효하다` |

## 3. 4대 광역시 전용 · 정합성 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 3.1 | 지역 선택기 정확히 `부산`·`대구`·`대전`·`광주` 4곳 | ✅ | `test_지역_선택기는_부산_대구_대전_광주_4곳만_노출한다` (`data-pick="region"` 4개) |
| 3.2 | 포항·13개 미측정 시·도·회색 빈칸·korea-map 0건 | ✅ | 4대 광역시·4항목 16조합 전수 + 홈·보드에서 `포항/제주/서울/korea-map` 0건 |
| 3.3 | 4대 광역시 × 4항목 16조합 모두 SSR 영수증 렌더 | ✅ | `test_4대_광역시_4개_항목_16조합_영수증이_모두_렌더된다` (16×2 페이지) |
| 3.4 | live 응답 있으면 live 수치만 렌더 · 없으면 `DEMO FALLBACK · GENRANK_API_KEY 미설정` | ✅ | `test_live_응답이_있으면_LIVE_배지와_live_수치만_렌더한다` · `test_live_응답이_없으면_DEMO_FALLBACK으로_떨어진다` |
| 3.5 | 하드코딩된 수치 문장 0건(18/24·한라전기·포항 등) | ✅ | 홈·상세·보드·슬립 HTML 검사 + 코드 grep |
| 3.6 | 영수증 번호 `SLIP-{에디션}W{주}-{지역코드}-{순위:03d}` | ✅ | `SLIP-2026W52-BSN-005` · `test_영수증_번호_형식` |
| 3.7 | README 1~40줄 필수 6항목(정의·Quick Start 3줄·스크린샷 4장·`/api/v2` 표·`/b/` 표·폴백 표) + 파일:라인 실재 | ✅ | `test_README_1_40줄에_필수_항목이_모두_있다` · `test_README의_파일_라인_참조가_실제_코드와_맞는다` |

## 4. 안정성·보안·보존 (25/25)

| # | 점검 | 결과 | 증빙 |
|---|---|---|---|
| 4.1 | API 키 리터럴 0건 · `GENRANK_API_KEY` 환경변수만 · `.env` 분리 | ✅ | `tests/test_security.py` · `test_env_분리_원칙_키_리터럴_0건과_환경변수_주입` |
| 4.2 | `entity=None` 실패 번들 캐시 3중 가드 | ✅ | `is_failure_bundle()` · `tests/test_v5_patch.py` |
| 4.3 | 429 분당/일일 분리 · 5xx 재시도 카드 · 마지막 정상 스냅샷 | ✅ | `_handled_error_response()` · `/resilience` |
| 4.4 | 한글 slug 핫픽스 4건 · `/b/<slug>` 200 SSR | ✅ | `tests/test_v3_1_korean_slugs.py` |
| 4.5 | `/api/health` · `/audit` · `/board` · `/passport` · `/compare` · `/og.png` · `/robots.txt` · `/sitemap.xml` 전부 200 | ✅ | `test_기존_핵심_라우트가_모두_살아있다` · `test_브랜드_질문_SSR_주소가_200과_고유_메타를_돌려준다` |
| 4.6 | 레거시 화면 영수증 톤 스킨(`receipt_skin.css`) · 4타일 KPI 격자 제거 | ✅ | `test_기존_핵심_라우트가_모두_살아있다` · `render.py` `stat-tiles` 제거 |
| 4.7 | `callslip.js` 같은 출처 `/api/slips/…json`만 호출 · 외부 통신·시크릿 0건 | ✅ | `test_slips_패드와_callslip_js가_localStorage_이력과_재확인을_처리한다` · `test_4타일_KPI_격자와_지도_배틀_자산이_홈_정적파일에_없다` |
| 4.8 | 클린 압축 해제 `pytest -q` 통과 · ≤15MB · SHA-256 동봉 | ✅ | `Batch26_01_GenRank_CallSlip_v7.validation.json` · `.sha256` |
