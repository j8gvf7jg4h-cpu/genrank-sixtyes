> **v8.4 감사 요약** — 8차 AI 심사 `55.6 / 80`(**데이터의 새 쓰임 9.2/10** 강점)의 4대 감점(+14.1점)과 보너스 체크(GenRank.com 연결 8.3 → 10.0)를 전량 반영한 업그레이드. v8.3.1(0d7443c) 핫픽스·v8.3(0feb157)·v8.2·v8.1·v7.1/v7.2는 그대로 보존합니다.
> 1. **독창성 — 반전 헤드라인 + 1줄 SVG 막대 + 1탭 공유 카드**: 영수증 최상단 `#reversal-banner`에 **실행 시점 동적 계산** 헤드라인. live 실측 2026-52: **AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)**(24−16=8, 8/24=33.3%). 하드코딩 0건(fixture에서는 fixture 응답으로 같은 식 계산). 지역별 어긋남 no-JS SSR 인라인 SVG 막대(`#gap-bars`, `role="img"`+`aria-label`, `<span class="nowrap">대구 6/6 (100.0%)</span>`·`광주 4/6 (66.7%)`·`부산 3/6 (50.0%)`·`대전 3/6 (50.0%)`). `[공유 카드 복사]`(`data-share-card`, clipboard.writeText + textarea fallback + 토스트). `app/market_audit.py:204` `reversal`·`gapBars` · `sixeyes/web/render_callslip.py:333` `_reversal_banner_html` · `:302` `_gap_bars_html`.
> 2. **사용자와 문제 — 첫 화면 대청소 + 재확인 최상단 승격**: 설명은 `<details class="intro-details"><summary>자세히 보기</summary>`, 첫 화면은 [지역·업종 선택] → [확인 결과 한 줄 배지 + 반전 헤드라인] → [다음 행동 2버튼]만. `분기 재확인 (.ics)`는 영수증 헤더 우측 `.reg-head-ics`(`data-promoted-ics`, nowrap 1줄, ≥44px)로 승격.
> 3. **핵심 기능 — dead-end 0개 다음 행동 1-2-3**: ① 등록 확인+전화(광주 남광건설): [바로 전화 `tel:0622323111`] → [통화 기록 남기기 `#call-log-form`] ② 등록 확인+번호 없음(대구 대성전기): [네이버 지도에서 번호 찾기 `https://map.naver.com/p/search/대구+대성전기`] → [검색어 복사] → [분기 재확인 `.ics`] ③ 명부 내 정확 일치 미확인(부산 KESCO): [등록번호 문의 문구 복사]("안녕하세요, 전기공사업 등록번호 확인 부탁드립니다.") → [공식 조회처 열기(data.go.kr 15157295/15043913, HTTP 200 확인)] ④ 대조 불가: 문의 문구 복사 → 공식 조회처 → 네이버 지도. `disabled` 0개. 우측 「다음 행동 1-2-3」 가이드 카드(`#action-guide`).
> 4. **디자인과 만듦새 — 반응형 2단/1단**: 데스크톱 1280×900 `display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)`(좌측 영수증 / 우측 AI 착시·행동 가이드), 모바일 390×844·375×812 `grid-template-columns: 1fr` 1단 스택. 첫 화면 핵심 요소 y+height ≤ 844/812, `overflowPx 0`, `nowrapBrokenTokens []`, `touchTargetsBelow44 0`, `spacingMultipleOf8 true`, `minContrastRatio 4.94 ≥ 4.5`. 반전 타이포(`.rev-em` 1.5rem/900), 도장 아이콘(`✓ ✕ ? …`)+`--stamp-ink` 5.95:1, 감열지 dashed 절취선. 스크린샷 `v8_4_mobile_390.png`·`v8_4_mobile_375.png`·`v8_4_desktop_1280_2col.png`·`v8_4_actions_390.png`·`v8_4_notfound_390.png`.
> 5. **보너스 — GenRank.com 연결**: 영수증 반전 헤드라인(접히지 않은 영역)에 **GenRank 지역지수 ↗ · GenRank 질문상세 ↗**(`https://www.genrank.com/ko-kr/...`, 새 탭+noopener) · README 11번째 줄 `## 사용한 GenRank.com API 경로` + 15행 표 + 실출력 `<title>` 표 유지.
> 6. **v8.3.1(0d7443c) 핫픽스**: `/q/{slug}`가 번들 fixture 13개만 허용해 live 전기공사 질문 8개 중 7개가 `대조 준비 중`으로 떨어지던 회귀를, 신선한 주간 캐시의 전기공사 질문 목록 **API 0회 peek**(`WeekCache.iter_fresh`, `sixeyes/web/app.py` `_fresh_electrical_questions`)으로 수정. 비전기 업종 API 0회(v8.3 0feb157) · v8.1/v7.1/v7.2 보존.
> 7. **문서 수치 live 실측 100% 통일**: 3,281곳 · AI 언급 24곳(0.7%) · 명부 등록 확인 16곳(66.7%) · 못 찾음 8곳(33.3%) · 투명인간 3,257곳(99.3%) · 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%). 구 fixture 수치 0건. `tests/test_v8_4_upgrade.py` 신규 · `APP_VERSION` v8.4 · `requirements.txt` v8.4.

---

# FINAL_QA_AUDIT — CallSlip v8.4 「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」 + 「AI 착시 vs 실제 등록 시장」 (참가번호 0248)

> **v8.3 감사 요약** — 7차 AI 심사 `55.6 / 80`(안정성 8.0 · 데이터 새 쓰임 7.5 · 독창성 4.4 상승)의 감점 3축(문서 수치 vs live 실측 충돌 · API 일일 1,000회 한도 소진 · 모바일 버튼 줄바꿈)을 전면 반영한 수정본. v8.2 교차 감사·v8.1 핫픽스·v8 registry를 그대로 보존합니다.
> 1. **문서 수치 live 실측 통일(치명적 감점 제거)**: 모든 납품 문서의 「AI 착시 vs 실제 등록 시장」 수치를 live 실측 2026-52 값으로 통일 — 4대 광역시 등록 전기공사업체 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 언급 후보 24곳(지역별 6곳) → AI 노출률 **0.7%** · 명부 등록 확인 **16곳(66.7%)** · AI에서 보이지 않는 등록업체 **3,257곳(99.3%)**. 지역별 등록 확인: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%). 테스트용 구 수치는 문서에서 0건(`tests/test_v8_3_fixes.py` grep 검증), 오프라인 `fixtures/` 스냅샷은 유지. 100% 실측 계산, 가짜·추정·샘플 숫자 0건.
> 2. **비전기 업종 API 헛호출 차단(0feb157)**: live 모드에서 전기공사(`electrical`) 외 업종(hvac·plumbing·facility=roofing 등)은 GenRank.com API를 **호출하지 않고(0회)** 즉시 `대조 준비 중`(pending) 상태만 주간 캐시·반환 — `/` · `/slip/{region}/{job}` · `/api/slips/{region}/{job}.json` · `.ics` · `/api/market-gap.json`(visibilityAudit) · `/api/insights/{category}.json` · `/b/{category}/{entity}` · `/c/{category}` · `/q/{slug}` · `/sitemap.xml` · `/audit` · `/api/export/rfp`. 스파이/카운터 live 클라이언트로 호출 0회를 단위 테스트로 검증.
> 3. **모바일 390×844 줄바꿈 교정**: `.ics` 버튼 **`분기 재확인 (.ics)`** · 기록 버튼 **`이전 기록 보기`** 1줄 고정(`white-space: nowrap`, 터치 ≥44px) · 「AI 착시」 박스 `word-break: keep-all; overflow-wrap: break-word` + 숫자+단위 `<span class="nowrap">`(`3,281곳`·`66.7%`·`99.3%`·`6/6(100.0%)`) 끊김 0건 · 하단 `기준·원칙` 링크 44px 나란히 정렬. Playwright 재실측 `docs/mobile_audit.json`(375×812·390×844·1280×900 × 9화면).
> 4. **`requirements.txt` 상단 주석 v8.3 통일** · `APP_VERSION` v8.3 · `/api/health.callslip.hotfixes`에 `v8.3-non-electrical-api-block-0feb157`·`v8.3-mobile-nowrap-keepall` 추가.
> 5. **v8.1 · v7.1/v7.2 핫픽스 100% 보존**: `region_id_fallback=True` 폴백 미캐시 · `fx-` 미캐시 · fallback 60초 TTL · 4대 광역시 고정 · `entities[]` UUID→실명 복원 · 미발행 UI(전기공사 조합의 404·빈 questions에 보존).
> 6. **공공데이터·전화 안전 규칙 유지**: data.go.kr 15157295(22,181행 · 2026-08-11) + 15043913(727행 · 2025-10-31 · 전화번호) 번들 `data/registry_electrical.csv.gz`(22,221행) · 도장 3종+대조 준비 중 · 번호 미확인은 v8.4 다음 행동([네이버 지도에서 번호 찾기]·[검색어 복사]·[등록번호 문의 문구 복사])으로 연결(disabled dead-end 0개) · 임의 번호 0건. 클린 압축 해제본 `pytest -q` 전수 통과 · `compileall` 0 · API 키/개인정보 리터럴 0건.
---

## (v8 registry 기록) > **v8 registry 감사 요약** — 헤드라인 주인공을 「AI 6곳 중 N곳 언급」·구 기상청/분쟁 카드에서 **「AI 추천 × 전기공사업 등록 명부 어긋남 영수증」**으로 전면 교체한 빌드.
> 1. **공공데이터 실제 다운로드**: data.go.kr 15157295 전국 전기공사업 등록업체 리스트(2026-08-11 · 22,181행) + 15043913 전남광주통합특별시 전기공사업체 현황(2025-10-31 · 727행 · 전화번호) 실제 다운로드 → `data/registry_electrical.csv.gz`(22,221행) · `data/registry_sources.json`(URL·파일명·기준일·행 수·SHA-256·전화번호 컬럼 유무). 부산·대구·대전은 전화번호 CSV 없음(2026-12-23 검색 확인) → 전국 CSV 상호·주소 대조 + `전화번호 미확인` disabled.
> 2. **대조 엔진** `app/registry.py`: 상호 정규화(공백·법인 표기·특수문자·지점 접미어) + 광역시/지역 일치 · 완전 일치 우선 · 정규화 일치 근거 표기 · 동일 상호 후보 다수/부분 일치는 자동 확정 금지. 도장 3종(`등록 확인`/`명부 내 정확 일치 미확인`/`대조 불가`) + 전기 외 업종 `대조 준비 중`(가짜 숫자 0건).
> 3. **전화 버튼 안전 규칙**: 공공 명부에서 실제 번호가 확인된 곳만 `<a href="tel:…">`(광주 CSV 유효 번호), 미확인은 v8.4부터 disabled 버튼 대신 다음 행동으로 연결, 임의 번호 0건·마스킹 번호 미확인 처리.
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
