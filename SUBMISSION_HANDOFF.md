# SUBMISSION_HANDOFF — v8.2 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 + 「AI 착시 vs 실제 등록 시장」 반영·제출 확인 목록

**버전 v8.2 · 참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2** — 6차 AI 심사 `59.9 / 80`의 감점 3축(`README API 경로 미인식 -2.0` · `.ics 위치 -1.6` · `AI 착시 vs 실제 등록 시장 교차 감사`)을 반영한 마지막 7차 재제출용 패키지입니다. v8 registry(등록 명부 어긋남 영수증)와 v8.1 핫픽스(`region_id_fallback` 미캐시)를 그대로 보존합니다.
배포 대상: https://genrank-sixtyes.onrender.com · 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes

> 이 패키지 작업은 외부 git push·Render 재배포·제출을 하지 않았습니다. 소스 검증·패키징까지 완료했고, 반영(push·재배포)과 `0248` 7차 제출은 별도 확인 후 진행합니다.

## 1. 이 패키지(v8.2)에서 끝난 것

- [x] **「AI 착시 vs 실제 등록 시장」 교차 감사(`app/market_audit.py`)** — “명부 1곳씩 검색”이 아니라 “AI 답변 전체를 지역별로 한 번에 감사(Audit)”. 4대 광역시 등록 전기공사업체 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 후보 24곳(지역별 6곳) → AI 노출률 **0.7%** · 명부 등록 확인 **1곳(4.2%)** · AI에서 보이지 않는 등록업체 **99.3%**(3,257곳). 격차 한 줄: 대구 1/6(16.7%) · 부산 0/6 · 대전 0/6 · 광주 0/6. 100% 실측 계산, 가짜·추정·샘플 숫자 0건. fixture는 `basis:"fixture"`, live(GenRank.com API v2) 연결 시 즉시 자동 재계산, 실측 없는 지역은 `실측 없음`, 비전기 업종은 `대조 준비 중`.
- [x] **JSON API 확장** — `/api/slips/{region}/{job}.json`의 `marketGap`·`visibilityAudit`(광역시별 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`confirmRatePct`·`aiMentionedPct`·`invisiblePct`·`sourceBasisDate`·`available`), `/api/health.callslip.marketGap`, `GET /api/market-gap.json?job=electrical`.
- [x] **README 상단 재구성** — 1~30줄 `## 사용한 GenRank.com API 경로` 독립 제목 + 15행 표(경로·메서드·용도·호출 파일:라인, `sixeyes/genrank/endpoints.py`·`client.py` 실제 호출 전체) · 40~65줄 `/`·`/slip/`·`/b/`·`/q/`·`/c/` 실제 HTTP 200 title·description 실출력 표 + 빈 결과·느린 응답·429·500·`gwangju/plumbing` 미발행 파일:라인.
- [x] **첫 화면 390×844 `.ics`·기록 1줄 진입점** — 전화 버튼 바로 아래 `다음 주·다음 분기 재확인 저장 (.ics)`(실제 `/api/slips/{region}/{job}.ics?biz=…` 다운로드) · `이전 통화·대조 기록 보기`(`#pad-history` localStorage 기록 앵커) + `AI 착시 vs 실제 등록 시장` 1줄 요약. 기존 5요소(2줄 제목·select 1fr 1fr·업체명·등록 도장·전화 버튼)와 함께 모두 `y+height ≤ 844`, 스크롤 0px(Playwright 실측 `docs/mobile_audit.json` 375×812·390×844·1280×900 × 9화면).
- [x] **최상단 카드 `#market-gap-card`** — 4대 광역시별 등록 수·AI 언급률·명부 확인 비율·투명인간 비율을 실측값 그대로 비교 + data.go.kr·GenRank 인라인 출처 링크.
- [x] **v8.1 핫픽스 보존** — `/regions` raw가 비었거나 광역시가 없어 `region_id_fallback=True`로 폴백하면 `_slip_regions`가 주간 캐시에 저장하지 않음(`/api/health.callslip.hotfixes`에 `v8.1-region-id-fallback-not-cached`). v7.1/v7.2 핫픽스(`fx-` 미캐시·60초 TTL·4대 광역시 고정·`entities[]` UUID→실명 복원·`gwangju/plumbing` 미발행 UI) 100% 보존.
- [x] **공공데이터·전화 안전 규칙 유지** — data.go.kr 15157295(22,181행 · 2026-08-11) + 15043913(727행 · 2025-10-31 · 전화번호) 번들 `data/registry_electrical.csv.gz`(22,221행) · 도장 3종+대조 준비 중 · 미확인 번호 `<button disabled>전화번호 미확인</button>` · 임의 번호 0건 · 비전기 업종 `대조 준비 중`(가짜 숫자 0건).
- [x] **검증** — `pytest -q` **441 passed**(신규 `tests/test_v8_2_market_audit.py` 포함), 클린 압축 해제본 441 passed, `compileall` 0, Playwright 3뷰포트 × 9화면 가로 넘침 0·콘솔 오류 0·44px 미만 0·8px 배수 true·대비 4.94:1, 인쇄 PDF 1쪽, API 키/개인정보 리터럴 0건, `SUBMISSION_DESCRIPTION_2000.md`(1,863자 이내)·`FINAL_QA_AUDIT.md`·`docs/VERIFICATION.md` 갱신.

## 2. 반영·제출 전 확인 사항 (외부 반영은 별도 확인 후)

- [ ] (반영 시) 소스 ZIP을 저장소에 올려 커밋·push, Render 재배포 후 `/api/health`에서 `appVersion:"v8.2"`·`callslip.marketGap`·`slipCache`·`callslip.hotfixes` 확인
- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] 배포 후 live 확인:
  - [ ] `GET /` 첫 HTML: `id="callslip-receipt"` · `#market-gap-line` · `#market-gap-card`(basis="live") · `[data-quick-ics]` · `[data-quick-history]` · `DEMO FALLBACK` 배지 사라짐
  - [ ] `GET /api/market-gap.json`의 4대 광역시 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`invisiblePct`·`sourceBasisDate`
  - [ ] `GET /api/slips/busan/electrical.ics` 200(캘린더) · `/slips` 재확인 · `/api/health.callslip.marketGap.computed=true`
  - [ ] `GET /og.png` 200 · `robots.txt` · `sitemap.xml`에 `/slips`·`/slip/{region}/{job}` 포함
- [ ] `0248` 7차 제출: 패키지 zip + `SUBMISSION_DESCRIPTION_2000.md` 본문

## 3. 패키징 산출물 (share_packs)

- `Batch26_01_GenRank_CallSlip_v8_2.zip` (≤15MB) · `.zip.sha256` · `.validation.json` · `.pytest.txt` · `.clean_extract.pytest.txt`
- 소스 폴더: `work/contest/submissions_batch26/01_genrank_callslip_v8_2/Batch26_01_GenRank_CallSlip_v8_2/`
- 기존 `Batch26_01_GenRank_CallSlip_v8_registry.zip`(v8) · `Batch26_01_GenRank_CallSlip_v8.zip` · v7 zip은 변경 없이 보존.
