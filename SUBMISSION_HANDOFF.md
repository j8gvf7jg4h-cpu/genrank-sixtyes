# SUBMISSION_HANDOFF — v5 패치 반영·제출 확인 목록

여섯눈(SixEyes)은 **https://genrank-sixtyes.onrender.com** 에 배포되어 있고, GitHub 공개 저장소(https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes, 기반 커밋 `37f5824`) 위에 v4 패치가 반영된 상태입니다. 이 패키지는 그 위에 **v5 패치**를 얹은 소스입니다. **버전 v5 · 참가번호 0248** · 1차 `36.0 / 80` → 2차 `46.0 / 80` → v5 재제출 대응.

> 이 패키지 작업은 외부 git push·Render 재배포·제출을 하지 않았습니다. 소스 검증·패키징까지 완료했고, 반영(push·재배포)과 `0248` 재제출은 별도 확인 후 진행합니다.

## 1. 이 패키지(v5)에서 끝난 것

- [x] **v5 3대 대표 제품 — 첫 GET HTML·README 최상단에 실측 수치와 함께**
  1. **위변조 탐지 공개 검증 패스포트**(`/passport/{doc_id}`, `/api/passport/{doc_id}.json`): 에디션·입력·판정·근거 5칸·AI 6표면 수치의 SHA-256 봉인(64자), 조회 시각 제외로 결정적, 링크 지문 `h` 불일치 경고, 브라우저 재계산(`crypto.subtle.digest`)
  2. **경쟁사 주장 맞대결 Diff 보드**(`#diff-board`, `/board`): 한라전기(포항 1위) vs 우일이엔씨(전국 3위) vs 숨고(전국 1위 기준선) — 18/24·2/192·22/192·38/192, 괴리 D 0.0/61.3/21.1/5.8, 구글 AI 개요 0/32 누락, 4계열 육각 레이더 SVG
  3. **주간 AI 합의 붕괴 경보**(`#consensus-radar`): 합의 균열 지수 20.0 게이지, 경보 2(전기삼촌·KESCO)·주의 1(하은전기공사)·확산 2(당근·에디슨이앤씨) 스파크라인, 상위 10곳 스캔 표
- [x] **데이터의 새 쓰임**: 합의 괴리 지수(정규화 엔트로피, 평균 15.2), 표면 누락 편향(구글 AI 개요 6/10·7/320=2.2%), 분위수(포항 상위 1.9%·전국 N/A), 순위 분산, `/api/insights/{category}.json`, **RFP 제출용 검증 첨부 Export**(`/api/export/rfp?format=md|json`)
- [x] **디자인·만듦새**: 첫 HTML 인라인 SVG 3종(레이더·수평 스택 바·스파크라인+게이지, `<svg>` 24개·`<script>` 없음), CSS 토큰 `:root`, 375·768·1280 넘침 0, Playwright 스크린샷 25장 `docs/screenshots/`
- [x] **사용자와 문제**: 관심 업체 워치리스트(`localStorage` `sixeyes.watchlist.v1`, 토글·패널), `2026-53` 재확인 캘린더 `.ics`(`/api/calendar/2026-53.ics` → `20261226T153000Z`, `VALARM -PT15M`)
- [x] **안정성**: 상태별 폴백 UI(`data-state` empty·cold-start·rate-limit-minute·rate-limit-day·server-error·cache-guard) + `/resilience` 데모 + 마지막 정상 스냅샷, **실패 번들(`entity=None`) 캐시 방지**(프리워밍·`_remember_example`·`_lookup_example` 가드 + 회귀 3건), README 라우트 표·`/api/v2/...` 표·pytest 수치
- [x] **v4·v3.1 유지 조건**: 첫 HTML 샘플 카드·근거표·후속 조치·2단 배치, genrank.com 직링크(홈 15·`/audit` 25+), 한글 slug 핫픽스 4건, `.env` 분리, robots·sitemap(119 URL)·og.png·JSON-LD, 예시 3건 프리워밍 200
- [x] `pytest -q` **342 passed**(기존 302 + v5 40), `compileall` 통과, uvicorn fixture 런타임 22개 경로 200, Playwright 시각 검수·상호작용 검수 (`docs/VERIFICATION.md`)
- [x] API 키 0건, 개인정보 0건, 문서 금지 문구 0건, `SUBMISSION_DESCRIPTION_2000.md`(1,407자)·`FINAL_QA_AUDIT.md` 포함

## 2. 반영·제출 전 확인 사항 (외부 반영은 별도 확인 후)

- [ ] (반영 시) 소스 ZIP을 저장소에 올려 커밋·push, Render 재배포 후 `/api/health`에서 `appVersion:"v5"`·`insightsCache:1` 확인
- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] 배포 후 live 확인:
  - [ ] `GET /` 첫 HTML에 `#diff-board`·`#consensus-radar`·`#data-indices`·`#passport`·`#watchlist`가 실측 수치로 렌더되는지(인사이트 호출 실패 시에도 홈 200·폴백 문구)
  - [ ] `GET /board`·`GET /api/insights/services-home-electrical.json` — live `rankings`·`matrix`·`history` 응답으로 같은 지표 계산 확인(핀 행 `rank: null` 처리)
  - [ ] `GET /passport/YS-…?claim=…&h=…` — 홈·검증서의 봉인이 패스포트 페이지·JSON과 같은지, `h` 불일치 시 "봉인 불일치" 표시
  - [ ] `GET /api/export/rfp?format=md`·`format=json`, `GET /api/calendar/2026-53.ics` 첨부/형식 확인
  - [ ] 대표 예시 3건 연타 200/200/200, `/audit` 후속 조치·`.ics`·RFP 버튼
  - [ ] 375×812·1280×800 레이아웃(배포 후 실제 브라우저에서 한 번 더 확인)
- [ ] 제출 전 점검:
  - [ ] 배포 주소·GitHub 저장소 공개 접근, 최신 커밋 주소 확인
  - [ ] `grep -rnE "grk_[A-Za-z0-9_]{20,}" .` → 테스트 가짜 키 외 0건
  - [ ] `.env` 미커밋(`.gitignore` 확인), 검증서·첫 화면에 **출처: GenRank.com**·측정 주 2026-52·방법론 v7.2 표시
  - [ ] `GET /api/health` 키·개인정보 없음
  - [ ] 2027-01-11 23:59 KST 전 제출 — 제출 설명은 `SUBMISSION_DESCRIPTION_2000.md`(1,407자, 2,000자 이내) 사용
  - [ ] 공개 시연 영상 주소·소개 글 주소를 제출 폼에 함께 기재

## 3. 참고 문서

- `README.md` — v5 3대 제품·실측 수치·스크린샷·빠른 시작·라우트 표·환경변수·`/api/v2/...` 표·quirks·테스트·구성
- `SUBMISSION_DESCRIPTION_2000.md` — 제출 설명 초안(1,407자)
- `FINAL_QA_AUDIT.md` — 브리프 체크리스트·4대 자체 감사·항목별 예상 근거·미확인 한계
- `docs/VERIFICATION.md` — v5 테스트 342·런타임 22경로·스크린샷 25장·상호작용 검수 결과
- `docs/screenshots/` — Playwright 375×812·1280×800 스크린샷 25장
- `docs/API_QUIRKS.md` · `docs/FIXTURE_NOTES.md` · `docs/LIVE_SERVER_GUIDE.md` · `docs/ARCHITECTURE.md`
