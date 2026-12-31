# SUBMISSION_HANDOFF — v8.4 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 + 「AI 착시 vs 실제 등록 시장」 업그레이드·제출 확인 목록

**버전 v8.4 · 참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2** — 8차 AI 심사 `55.6 / 80`(데이터의 새 쓰임 9.2/10)의 4대 감점(독창성 1.7 · 사용자와 문제 0.8 · 핵심 기능 1.7 · 디자인과 만듦새 1.7)과 보너스 체크(GenRank.com 연결 8.3 → 10.0)를 전량 반영한 `v8.4` 업그레이드 패키지입니다. v8.3.1(0d7443c) 핫픽스 · v8.3(0feb157) · v8.2 · v8.1 · v7.1/v7.2를 그대로 보존합니다.
배포 대상: https://genrank-sixtyes.onrender.com · 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes

> 이 패키지 작업은 외부 git push·Render 재배포·제출을 하지 않았습니다. 소스 검증·패키징까지 완료했고, 반영(push·재배포)과 `0248` 재제출은 별도 확인 후 진행합니다.

## 1. 이 패키지(v8.3)에서 끝난 것

- [x] **문서 수치 live 실측 통일(치명적 감점 제거)** — `README.md`·`SUBMISSION_DESCRIPTION_2000.md`·`FINAL_QA_AUDIT.md`·`docs/VERIFICATION.md`·`SUBMISSION_HANDOFF.md`·`docs/mobile_audit.json`의 「AI 착시 vs 실제 등록 시장」 수치를 live 실측 2026-52 값으로 통일: 4대 광역시 등록 전기공사업체 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 후보 24곳(지역별 6곳) → AI 노출률 **0.7%** · 명부 등록 확인 **16곳(66.7%)** · AI에서 보이지 않는 등록업체 **3,257곳(99.3%)**. 지역별 등록 확인: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%). 테스트용 구 수치는 문서 0건(`tests/test_v8_3_fixes.py` grep 검증), 오프라인 `fixtures/` 스냅샷은 유지. 100% 실측 계산, 가짜·추정·샘플 숫자 0건.
- [x] **비전기 업종 API 헛호출 차단(0feb157 · 일일 1,000회 한도 보호)** — live 모드에서 전기공사(`electrical`) 외 업종(hvac·plumbing·facility=roofing 등)은 GenRank.com API를 **호출하지 않고(0회)** 즉시 `대조 준비 중`(pending) 상태만 주간 캐시·반환: `/` · `/slip/{region}/{job}` · `/api/slips/{region}/{job}.json`(200 JSON `status:"pending"`·`apiCalls:0`) · `.ics`(503 JSON `error:"pending"`) · `/api/market-gap.json`·`visibilityAudit`(supported:false) · `/api/insights/{category}.json` · `/b/{category}/{entity}` · `/c/{category}` · `/q/{slug}` · `/sitemap.xml` · `/audit` · `/api/export/rfp`. 구현: `app/registry.py:61` `is_supported_job` · `sixeyes/insight/callslip.py:142` `job_live_api_allowed` · `sixeyes/web/app.py:509` `_slip_spot_for` · `sixeyes/web/app.py:614` `_market_gap_for` · `sixeyes/web/app.py:749` `_callslip_context` · `sixeyes/web/render_callslip.py:851` `_pending_receipt` · `sixeyes/web/render_callslip.py:1450` `render_pending_page`.
- [x] **모바일 390×844 첫 화면 줄바꿈 교정** — `.ics` 버튼 **`분기 재확인 (.ics)`** · 기록 버튼 **`이전 기록 보기`** (`white-space: nowrap` 1줄 고정, 터치 ≥44px) · 「AI 착시」 박스 `word-break: keep-all; overflow-wrap: break-word` + 숫자+단위 `<span class="nowrap">`(`3,281곳`·`66.7%`·`99.3%`·`6/6(100.0%)`)로 `3,281 / 곳` 끊김 0건 · 하단 `기준·원칙` 링크 44px 나란히 정렬.
- [x] **`requirements.txt` 상단 주석 v8.3 통일** · `APP_VERSION` `v8.3` · `/api/health.callslip.hotfixes`에 `v8.3-non-electrical-api-block-0feb157`·`v8.3-mobile-nowrap-keepall` 추가.
- [x] **v8.1 · v7.1/v7.2 핫픽스 100% 보존** — `region_id_fallback=True` 폴백 미캐시 · `fx-` 미캐시 · fallback 60초 TTL · 4대 광역시 고정 · `entities[]` UUID→실명 복원 · 미발행 UI(전기공사 조합의 404·빈 questions에 보존; 비전기 업종은 v8.3부터 pending으로 먼저 단락).
- [x] **공공데이터·전화 안전 규칙 유지** — data.go.kr 15157295(22,181행 · 2026-08-11) + 15043913(727행 · 2025-10-31 · 전화번호) 번들 `data/registry_electrical.csv.gz`(22,221행) · 도장 3종+대조 준비 중 · 번호 미확인은 disabled 버튼 대신 v8.4 다음 행동(네이버 지도에서 번호 찾기·검색어 복사·등록번호 문의 문구 복사·공식 조회처 열기)으로 연결(dead-end 0개) · 임의 번호 0건.
- [x] **검증** — `pytest -q` **458 passed**(신규 `tests/test_v8_3_fixes.py` 17건 포함), 클린 압축 해제본 동일 통과, `compileall` 0, Playwright 3뷰포트 × 9화면 가로 넘침 0·콘솔 오류 0·44px 미만 0·8px 배수 true·대비 4.94:1, 인쇄 PDF 1쪽, API 키/개인정보 리터럴 0건, `SUBMISSION_DESCRIPTION_2000.md`(≤2,000자).

## 0. v8.4에서 끝난 것 (8차 심사 감점 전량 반영)

- [x] **반전 헤드라인(동적 계산 · 하드코딩 0건)**: `AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)` — live 실측 2026-52(24−16=8). fixture에서는 fixture 응답으로 같은 식을 계산. `#reversal-banner` · `app/market_audit.py:204` `reversal`.
- [x] **1줄 인라인 SVG 막대**: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%) — `#gap-bars` `role="img"` + `aria-label` + `<span class="nowrap">`.
- [x] **1탭 공유/카톡 복사 카드**: `[공유 카드 복사]`(`data-share-card`) — `navigator.clipboard.writeText` + textarea fallback + 완료 토스트.
- [x] **첫 화면 대청소**: 설명은 `<details class="intro-details"><summary>자세히 보기</summary>`, `분기 재확인 (.ics)`는 영수증 헤더 우측 `.reg-head-ics`로 승격.
- [x] **dead-end 0개 다음 행동 1-2-3**: 등록 확인+전화 [바로 전화]→[통화 기록 남기기] / 번호 없음 [네이버 지도에서 번호 찾기]→[검색어 복사]→[분기 재확인] / 못 찾음 [등록번호 문의 문구 복사]→[공식 조회처 열기]. `disabled` 0개.
- [x] **데스크톱 2단 / 모바일 1단**: `grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)` / `1fr`. Playwright 390×844·375×812·1280×900 실측 `docs/mobile_audit.json` · 스크린샷 `v8_4_mobile_390.png`·`v8_4_mobile_375.png`·`v8_4_desktop_1280_2col.png`·`v8_4_actions_390.png`·`v8_4_notfound_390.png`.
- [x] **v8.3.1(0d7443c) 핫픽스**: `/q/{slug}` 신선한 주간 캐시 전기공사 질문 목록 API 0회 peek(`WeekCache.iter_fresh`) — live 전기공사 질문 8개 중 7개 `대조 준비 중` 회귀 수정.
- [x] **보너스**: 영수증 반전 헤드라인(접히지 않은 영역)에 GenRank 지역지수·질문상세 직링크 + README 11번째 줄 API 표(15행) 유지.
- [x] **문서 수치 통일**: 3,281 / 24 / 16(66.7%) / 8(33.3%) / 3,257(99.3%) / 대구 6/6 · 광주 4/6 · 부산 3/6 · 대전 3/6 · 구 fixture 수치 0건.

## 2. 반영·제출 전 확인 사항 (외부 반영은 별도 확인 후)

- [ ] (반영 시) 소스 ZIP을 저장소에 올려 커밋·push, Render 재배포 후 `/api/health`에서 `appVersion:"v8.3"`·`callslip.marketGap`·`slipCache`·`callslip.hotfixes`(`v8.3-non-electrical-api-block-0feb157`) 확인
- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] 배포 후 live 확인:
  - [ ] `GET /` 첫 HTML: `id="callslip-receipt"` · `#market-gap-line`(live 실측 16곳·66.7%·대구 6/6) · `#market-gap-card`(basis="live") · `[data-quick-ics]` `분기 재확인 (.ics)` · `[data-quick-history]` `이전 기록 보기` · `DEMO FALLBACK` 배지 사라짐
  - [ ] `GET /api/market-gap.json?job=hvac` → `supported:false` · `대조 준비 중`, GenRank 호출 0회
  - [ ] `GET /api/slips/busan/hvac.json` → 200 · `status:"pending"` · `apiCalls:0`
  - [ ] `GET /api/market-gap.json`의 4대 광역시 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`invisiblePct`·`sourceBasisDate`
  - [ ] `GET /api/slips/busan/electrical.ics` 200(캘린더) · `/slips` 재확인 · `/api/health.callslip.marketGap.computed=true`
  - [ ] `GET /og.png` 200 · `robots.txt` · `sitemap.xml`에 `/slips`·`/slip/{region}/{job}` 포함
- [ ] `0248` 재제출: 패키지 zip + `SUBMISSION_DESCRIPTION_2000.md` 본문

## 3. 패키징 산출물 (share_packs)

- `Batch26_01_GenRank_CallSlip_v8_4.zip` (≤15MB) · `.zip.sha256` · `.validation.json` · `.pytest.txt` · `.clean_extract.pytest.txt`
- 소스 폴더: `work/contest/submissions_batch26/01_genrank_callslip_v8_4/Batch26_01_GenRank_CallSlip_v8_4/`
- 기존 `Batch26_01_GenRank_CallSlip_v8_3.zip`(v8.3.1) · `Batch26_01_GenRank_CallSlip_v8_2.zip`(v8.2) · `Batch26_01_GenRank_CallSlip_v8_registry.zip`(v8) · v8 · v7 zip은 변경 없이 보존.
