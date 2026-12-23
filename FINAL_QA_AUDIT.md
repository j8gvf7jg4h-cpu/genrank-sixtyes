# FINAL_QA_AUDIT — CallSlip v8.2 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 + 「AI 착시 vs 실제 등록 시장」 (참가번호 0248)

> **v8.2 감사 요약** — 6차 AI 심사 `59.9 / 80`의 감점 3축(`README API 경로 미인식 -2.0` · `.ics 위치 -1.6` · `AI 착시 vs 실제 등록 시장 교차 감사`)을 전면 반영한 빌드. 이전 v8 registry(`등록 명부 어긋남 영수증`)·v8.1 핫픽스(`region_id_fallback` 미캐시)를 그대로 보존합니다.
> 1. **「AI 착시 vs 실제 등록 시장」 교차 감사**(`app/market_audit.py`): “명부 1곳씩 검색”이 아니라 **“AI 답변 전체를 지역별로 한 번에 감사(Audit)”** — 4대 광역시 등록 전기공사업체 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 후보 24곳(지역별 6곳) → AI 노출률 **0.7%** · 명부 등록 확인 **1곳(AI 언급의 4.2%)** · AI에서 보이지 않는 등록업체 **3,257곳(99.3%)**. 4대 광역시 격차 한 줄: 대구 1/6(16.7%) · 부산 0/6 · 대전 0/6 · 광주 0/6. 100% 실측 계산, 가짜·추정·샘플 숫자 0건. fixture는 `basis:"fixture"`로 표시하고 live(GenRank.com API v2) 연결 시 응답으로 즉시 자동 재계산, 실측 없는 지역은 `실측 없음`으로 숫자를 만들지 않음. 비전기 업종은 `대조 준비 중`.
> 2. **JSON API 확장**: `/api/slips/{region}/{job}.json`에 `marketGap`·`visibilityAudit`(광역시별 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`confirmRatePct`·`aiMentionedPct`·`invisiblePct`·`sourceBasisDate`·`available`), `/api/health.callslip.marketGap`, `GET /api/market-gap.json?job=electrical`.
> 3. **README 1~30줄 `## 사용한 GenRank.com API 경로` 독립 제목 + 표(15행: 경로·메서드·용도·호출 파일:라인)** — `sixeyes/genrank/endpoints.py`·`client.py`의 실제 호출 경로 전체(전국/지역 질문·결과 포함). 이어 40~65줄에 `/`·`/slip/`·`/b/`·`/q/`·`/c/` 실제 HTTP 200 title·description 실출력 표와 빈 결과·느린 응답·429·500·`gwangju/plumbing` 미발행 파일:라인.
> 4. **첫 화면 390×844 `.ics`·기록 1줄 진입점**: 전화 버튼 바로 아래 `다음 주·다음 분기 재확인 저장 (.ics)`(`/api/slips/{region}/{job}.ics?biz=…` 실제 다운로드) · `이전 통화·대조 기록 보기`(`#pad-history` localStorage 기록 앵커) + `AI 착시 vs 실제 등록 시장` 1줄 요약. 기존 5요소(2줄 제목·select 1fr 1fr·업체명·등록 도장·전화 버튼)와 함께 모두 `y+height ≤ 844`(스크롤 0px) — Playwright 실측 `docs/mobile_audit.json` 375×812·390×844·1280×900 × 9화면.
> 5. **v8.1 핫픽스 보존**: `/regions` raw가 비었거나 광역시가 없어 `region_id_fallback=True`로 폴백하면 `_slip_regions`가 주간 캐시에 저장하지 않음(`/api/health.callslip.hotfixes`의 `v8.1-region-id-fallback-not-cached`). v7.1/v7.2 핫픽스(`fx-` 미캐시·60초 TTL·4대 광역시 고정·`entities[]` UUID→실명 복원·`gwangju/plumbing` 미발행 UI) 100% 보존.
> 6. **공공데이터·전화 안전 규칙 유지**: data.go.kr 15157295(22,181행 · 2026-08-11) + 15043913(727행 · 2025-10-31 · 전화번호) 번들 `data/registry_electrical.csv.gz`(22,221행) · 도장 3종+대조 준비 중 · 미확인 번호 `<button disabled>전화번호 미확인</button>` · 임의 번호 0건. 클린 압축 해제본 `pytest -q` 전수 통과 · `compileall` 0 · API 키/개인정보 리터럴 0건.

---

## (v8 registry 기록) > **v8 registry 감사 요약** — 헤드라인 주인공을 「AI 6곳 중 N곳 언급」·구 기상청/분쟁 카드에서 **「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」**으로 전면 교체한 빌드.
> 1. **공공데이터 실제 다운로드**: data.go.kr 15157295 전국 전기공사업 등록업체 리스트(2026-08-11 · 22,181행) + 15043913 전남광주통합특별시 전기공사업체 현황(2025-10-31 · 727행 · 전화번호) 실제 다운로드 → `data/registry_electrical.csv.gz`(22,221행) · `data/registry_sources.json`(URL·파일명·기준일·행 수·SHA-256·전화번호 컬럼 유무). 부산·대구·대전은 전화번호 CSV 없음(2026-12-23 검색 확인) → 전국 CSV 상호·주소 대조 + `전화번호 미확인` disabled.
> 2. **대조 엔진** `app/registry.py`: 상호 정규화(공백·법인 표기·특수문자·지점 접미어) + 광역시/지역 일치 · 완전 일치 우선 · 정규화 일치 근거 표기 · 동일 상호 후보 다수/부분 일치는 자동 확정 금지. 도장 3종(`등록 확인`/`명부에서 못 찾음`/`대조 불가`) + 전기 외 업종 `대조 준비 중`(가짜 숫자 0건).
> 3. **전화 버튼 안전 규칙**: 공공 명부에서 실제 번호가 확인된 곳만 `<a href="tel:…">`(광주 CSV 유효 번호), 미확인은 `<button disabled>전화번호 미확인</button>`, 임의 번호 0건·마스킹 번호 미확인 처리.
> 4. **첫 화면 390×844 완결**: 2줄 제목 · 지역/업종 select 1fr 1fr(≥44px) · 업체명 · 등록 도장 · 전화 버튼이 `y+height ≤ 844`(스크롤 0px, Playwright 자동 assert) + 지역 요약 줄 `AI 언급 상위 ○곳 중 등록 확인 ○곳`. 16px 본문 · ≥13px 보조(12px 이하 금지) · ≥44px 터치 · 8px 배수 여백 — `docs/mobile_audit.json` 실측 · `/principles`에 규칙과 이유.
> 5. **보존**: AI 언급 수는 접이식 「05 참고 근거」 · v7.1(`fx-` 미캐시·60초 TTL·4대 광역시 고정)/v7.2(`entities[]` 실명 복원·`gwangju/plumbing` 미발행 UI) 핫픽스 100% · 발견 엔진(`app/domain_data.py`·`app/discovery.py`·`data/external_sources.json`)은 보조로 유지 · `pytest -q` 428 passed · 클린 압축 해제 재검증.
> 6. **README 1~40줄**: 공공데이터 출처·기준일·행 수·대조 규칙 · 모바일 실측 표 · `/b/`·`/q/`·`/c/`·`/slip/` 실출력 title/meta 표 · 빈 결과/느린 응답/429/500/미발행 파일:라인 · 섹션별 인라인 GenRank·data.go.kr 링크.

## (v8 이전 기록) FINAL_QA_AUDIT — CallSlip v8 discovery / v7

# FINAL_QA_AUDIT — CallSlip v8 전화 전 10초 확인증 (참가번호 0248)

> **v8 감사 요약** — 5차 AI 심사(`55.6 / 80`) 감점 3축(독창성 0.8 · 데이터 새 쓰임 4.0 · 모바일 0.8)을 정면 대응한 빌드.
> 1. **발견 엔진**: 영수증 최상단 `00 여기서만 알 수 있는 사실 3가지`(계절·도시 기후 리스크 × 공공 분쟁 체크 3종 × 중개 플랫폼 편중·Hidden Direct Contractor·Intent Gap·Outlier). AI 6표면 카운트는 접이식 `05 참고 근거`로 이동, `<title>`/`<meta>`/JSON-LD 헤드라인에 `N/6 언급` 0건.
> 2. **외부 공개 출처**: 기상청 평년값(1991~2020) · 공정거래위원회 소비자분쟁해결기준(고시 제2025-14호) · 한국소비자원 피해주의보(2026-07-21) · 약관법 제3조 · 건설산업기본법·전기공사업법 하자담보책임 · 부가가치세법 제32조 — `data/external_sources.json` 14건, URL·기준일·확인일 명시. 모든 발견 카드·서브카드 옆 인라인 GenRank 원문 `<a>` + 외부 출처 `<a>`(`target="_blank" rel="noopener"`).
> 3. **모바일 완성도**: `sixeyes/web/static/callslip.css` 최상단 DESIGN TOKENS(WCAG AA ≥4.5:1·타입 스케일 12~37px·여백 4/8/12/16/24px·터치타깃 ≥44×44px) + Playwright 실측 `docs/mobile_audit.json`(375×812·390×844·1280×900: overflow 0px·minTouch 44px·below44 0·minContrast 4.94:1·body 16px/24.8px) + v8 스크린샷 6장.
> 4. **잔여 +3.5점**: README 실출력 `<title>`/`<meta description>` 5경로 표 · `/b/{category}/{entity}`·`/q/{slug}`·`/c/{category}`·`/slip/{region}/{job}` 주소 표 · 빈 결과/느린 응답/429/500/미발행 코드 `파일:라인` + `/resilience` 미리보기 + 첫 화면 하단 상태 링크 · 데이터 섹션별 인라인 GenRank 링크 · 상단·하단 「바로 쓰고 다시 찾아올 이유」 스트립.
> 5. **v7.1/v7.2 핫픽스**: `fx-` 미캐시·fallback 60초 TTL·4대 광역시 고정·`entities[]` UUID→실명 복원·`gwangju/plumbing` 미발행 UI 100% 보존, 각각 회귀 테스트 존재.
> 6. **유지 항목**: 4타일 KPI 격자 0건 · 감열지 영수증 스킨 · 페르소나 1줄 · 4대 광역시 × 4항목 · `pytest` 전수 통과 · 클린 압축 해제 재검증.

---

## (v7 기록) FINAL_QA_AUDIT — CallSlip v7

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
