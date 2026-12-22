# SUBMISSION_HANDOFF — v7 「CallSlip 전화 전 10초 확인증」 반영·제출 확인 목록

**버전 v7 · 참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2** — 4차 `43.5 / 80` 뒤 "지도+배틀"을 버리고 **감열지 영수증 · 통화 체크 영수증(CallSlip)**으로 근본 피벗한 패키지입니다.
배포 대상: https://genrank-sixtyes.onrender.com · 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes

> 이 패키지 작업은 외부 git push·Render 재배포·제출을 하지 않았습니다. 소스 검증·패키징까지 완료했고, 반영(push·재배포)과 `0248` 5차 제출은 별도 확인 후 진행합니다.

## 1. 이 패키지(v7)에서 끝난 것

- [x] **장르·UI 전면 전환: CallSlip (전화 전 10초 확인증)** — 감열지 영수증(종이 `#faf9f6` · 잉크 `#111111/#1f1f1f` · 버밀리온 `#c8372d` 1색) · 모노스페이스 영수증 번호 `SLIP-2026W52-BSN-005` · 절취선 SVG · 도장 스탬프 · `@media print` A4 1장(인쇄 미리보기 PDF 1쪽). 지도(SVG)·순위표·대시보드·챗봇·**4타일 KPI 숫자 격자 0건**. 모바일 375~430px 1열, 데스크톱 1280px+는 영수증 용지 + 우측 통화 기록/재확인 패드.
- [x] **고정 1줄 페르소나** — "부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증" (Hero 최상단 · README 첫 문단).
- [x] **여는 순간 3초 동작** — 지역 `부산·대구·대전·광주` 4버튼 × 고장 항목 `전기공사/수리·에어컨·냉난방·보일러·배관·설비/기타` 4버튼 → 첫 GET HTML(SSR)에 완성된 영수증 1장.
- [x] **6표면 합의 체크 줄·도장** — `[■ ■ ■ □ □ □] 3/6 언급 — 전화 확인 권장`. 1~2/6 붉은 도장 `[합의 부족 · 꼭 물어볼 것]`, 3~4/6 `[확인 권장 · 합의 엇갈림]`, 5~6/6 `[다수 일치]`, 0/6 `[AI 언급 없음 · 확인 필수]`. 표면명 6종 정식 유지.
- [x] **전화로 꼭 물어볼 3가지 자동 맞춤** — 항목별 비용 항목·총액 상한 / 해당 지역 당일·야간 대응 / AI 답변 영업시간·시공 범위·세금계산서·하자보증 (체크박스·메모).
- [x] **통화 기록(localStorage) → 재확인** — 통화 여부·견적 금액·응대 만족/불만·재연락·메모를 저장, `/slips` 내 통화 이력 패드에서 `/api/slips/{region}/{job}.json`의 현재 합의 수·에디션과 비교해 `변동 없음`/`달라짐: 2026-52 4/6 → 2026-53 5/6` 표시.
- [x] **실행 액션** — 네이버 지도·카카오맵·GenRank 원문 직링크(`target=_blank rel=noopener`), `window.print()` 인쇄, 문구 복사, 다음 분기 첫 월요일 점검 `.ics`(RFC 5545, `callslip-next-check.ics`). `tel:`는 API 전화번호가 있을 때만 — 없으면 "업체 검색 후 전화" 안내, 가짜 번호 0건.
- [x] **4대 광역시 100% 전용** — 부산·대구·대전·광주 × 4항목 16조합 전수 렌더. 포항·미측정 13개 시·도·회색 빈칸·지도 0건. live에서 추가 광역시가 발행되면 동적 확장(`load_regions_metros(dynamic=True)`). 키 미설정/live 실패 시 `DEMO FALLBACK · GENRANK_API_KEY 미설정` 스냅샷.
- [x] **README 1~40줄 고정** — 정의 1줄 · Quick Start 3줄(`pip install` / `GENRANK_API_KEY=... uvicorn app.main:app --port 8000` / `pytest -q`) · 스크린샷 4장(`desktop_home.png`·`desktop_slip.png`·`mobile_home.png`·`print_slip.png`) · `/api/v2` 호출 경로 표 · `/b/`·`/q/`·`/c/`·`/slip/` SSR 주소표(`<title>`/`meta` 파일:라인) · 빈 결과·느린 응답·429/500/키 미설정 폴백 표(파일:라인).
- [x] **기존 인프라 보존 + 영수증 톤 통일** — `/audit`·`/board`(v7 교차 통계 보드)·`/passport/{doc_id}`·`/compare`·`/b`·`/q`·`/c`·`/about`·`/docket`·`/resilience`·`/api/health` 200, `receipt_skin.css` 스킨. 429 분/일 분리, `entity=None` 실패 번들 캐시 3중 가드, 한글 slug 핫픽스 4건, `.env` 분리, robots/sitemap/og.png/JSON-LD.
- [x] **검증** — `pytest -q` **388 passed**(v7 계약 테스트 `tests/test_v7_callslip.py` 포함), 클린 압축 해제본에서도 388 passed, `compileall` 0, Playwright 3뷰포트 × 11화면 가로 넘침 0·콘솔 오류 0, 인쇄 PDF 1쪽, `docs/screenshots/` 16장.
- [x] API 키 리터럴 0건, 개인정보 0건, `SUBMISSION_DESCRIPTION_2000.md`(1,732자)·`FINAL_QA_AUDIT.md`·`docs/VERIFICATION.md` 포함.

## 2. 반영·제출 전 확인 사항 (외부 반영은 별도 확인 후)

- [ ] (반영 시) 소스 ZIP을 저장소에 올려 커밋·push, Render 재배포 후 `/api/health`에서 `appVersion:"v7"`·`slipCache`·`callslip` 확인
- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] 배포 후 live 확인:
  - [ ] `GET /` 첫 HTML에 `id="callslip-receipt"` 영수증 1장(합의 수·도장·질문 3개)이 live 응답으로 렌더되는지, `DEMO FALLBACK` 배지가 사라지는지
  - [ ] `/regions`가 발행한 4대 광역시(부산·대구·대전·광주)에서 `/questions?region_id=`·`/results?region_id=` live 호출이 성공하는지 — 일부 항목이 미발행이면 그 조합만 DEMO FALLBACK 배지로 표시
  - [ ] `GET /api/slips/busan/electrical.ics` 1쪽 캘린더 · `/slips` 재확인 동작
  - [ ] `GET /og.png` 200 · `robots.txt` · `sitemap.xml`에 `/slips`·`/slip/{region}/{job}` 포함
- [ ] `0248` 5차 제출: 패키지 zip + `SUBMISSION_DESCRIPTION_2000.md` 본문

## 3. 패키징 산출물 (share_packs)

- `Batch26_01_GenRank_CallSlip_v7.zip` (≤15MB) · `.zip.sha256` · `.validation.json` · `.clean_extract.pytest.txt`
- 소스 폴더: `work/contest/submissions_batch26/01_genrank_callslip_v7/Batch26_01_GenRank_CallSlip_v7/`
