# SUBMISSION_HANDOFF — v6 「AI 블라인드 스팟 맵」 반영·제출 확인 목록

**버전 v6 · 참가번호 0248 · 측정 주 2026-52 · 방법론 v7.2** — 3차 `43.9 / 80` 뒤 "검증 리포트"를 버리고 **지도 + 게임 + 액션 앱**으로 완전 피벗한 패키지입니다.
배포 대상: https://genrank-sixtyes.onrender.com · 저장소: https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes

> 이 패키지 작업은 외부 git push·Render 재배포·제출을 하지 않았습니다. 소스 검증·패키징까지 완료했고, 반영(push·재배포)과 `0248` 4차 제출은 별도 확인 후 진행합니다.

## 1. 이 패키지(v6)에서 끝난 것

- [x] **첫 화면 = 지도 + 게임 + 액션 (첫 GET HTML SSR, 설명 0줄)**
  - ① **대한민국 17개 시·도 인라인 SVG 사각지대 히트맵** — 행안부 공개 좌표 + 통계청 경계, 5단계 색 + 포항시 마커, 지역마다 `/?category=…&region=…#blind-spot-map` 링크. 클릭 한 번에 JS가 지역 패널·실행 버튼·배틀을 즉시 교체(JS 없으면 SSR 이동). `#blind-spot-map`, `charts.korea_map_svg`, `sixeyes/insight/blindspot.py`
  - ② **지역 패널** — 4타일(사각지대 지수·AI 추천 집중도·1순위 합의·숨은 강자), 6표면별 1순위/누락 표, 최다 추천 업체 4곳, 숨은 강자 카드(네이버 지도·카카오맵·GenRank.com·1초 비교·문의 문구 복사)
  - ③ **30초 블라인드 AI 배틀** — AI 이름을 가린 6개 추천 카드(AI 1~6, `blind_battle_order` 해시 셔플). 탭 → "내 직관과 가장 닮은 AI · 내가 놓친 사각지대 점수 · 빼먹은 숨은 강자" 공개 + 공유 문구 복사 + localStorage 스트릭(`blindspot.battle.v1`). JS 없으면 `<details>정체 보기`
  - ④ **결과→즉시 실행 4버튼** — ①네이버 지도/카카오맵 길찾기(`map.naver.com/p/search/…`, `map.kakao.com/?q=…`) ②두 업체 1초 비교(`/compare`) ③AI 누락 확인 문의 문구 복사 ④내 편향 점수 카드 공유 복사
  - ⑤ **주간 리셋 루프** — `2026-53` `.ics`(2026-12-27 00:30 KST) + localStorage 스트릭·관심 지역(`blindspot.region.v1`)
- [x] **2026-52 표면명 6종 정식 통일** — `GPT-6 Luna` · `Naver AI Briefing` · `Claude Haiku 5.5` · `Gemini 3.5 Flash-Lite` · `Google AI Overviews` · `Naver AI Tab` (fixture 48곳 + `config.SURFACE_DISPLAY_NAMES` + `canonical_surface_name`)
- [x] **하드코딩 구 fixture 수치 0건** — 지도·패널·배틀·비교·보드의 모든 수치는 live API 또는 정합성 맞춘 2026-52 fixture에서 런타임 계산
- [x] **README 최상단(1~25줄)** — 호출하는 `/api/v2/...` 전체 경로 표 + 모바일 375px/데스크톱 1280px 시각 설계 요약 + 표면명 6종 + 하드코딩 0건 명시
- [x] **새 라우트** — `/compare`(2업체 6표면 비교 SSR), `/api/map/{category}.json`(지도·배틀 원자료). 사이트맵에 `/compare`·지역 URL 추가
- [x] **기존 인프라 보존** — `/audit` 검증서·근거 5칸·SHA-256 봉인 `/passport/{doc_id}`·RFP Export·`/board` 맞대결 Diff·합의 균열 레이더·교차 통계·429 분/일 분리·5xx 스냅샷·`entity=None` 실패 번들 캐시 3중 가드·한글 slug 핫픽스 4건·`.env` 분리·robots/sitemap/og.png(1200×630 v6 재제작)·JSON-LD
- [x] **검증** — `pytest -q` **366 passed**(기존 342 + v6 24), 클린 압축 해제본에서도 366 passed, `compileall` 0, fixture 런타임 26개 경로 200, Playwright 스크린샷 28장·인터랙션 검수(지역 전환·배틀 탭·스트릭·관심 지역·복사·no-JS), 콘솔 오류 0·가로 넘침 0·모바일 44px 미달 0 (`docs/VERIFICATION.md`)
- [x] API 키 리터럴 0건, 개인정보 0건, `SUBMISSION_DESCRIPTION_2000.md`·`FINAL_QA_AUDIT.md` 포함, zip 5.16MB(15MB 이하)

## 2. 반영·제출 전 확인 사항 (외부 반영은 별도 확인 후)

- [ ] (반영 시) 소스 ZIP을 저장소에 올려 커밋·push, Render 재배포 후 `/api/health`에서 `appVersion:"v6"`·`mapCache` 확인
- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] 배포 후 live 확인:
  - [ ] `GET /` 첫 HTML에 `#blind-spot-map` 지도 SVG·`#region-panel`·`#blind-battle`·`#action-board`·`#weekly-challenge`가 live 응답으로 렌더되는지
  - [ ] `GET /api/map/services-home-electrical.json` — `/regions`의 `leaves[].published` 지역만 측정되고, 나머지는 회색('측정 전')인지
  - [ ] live 표면명 6종이 화면에 그대로 나오는지(`GPT-6 Luna` 등), fixture 모드 배지가 live에서 사라지는지
  - [ ] `/compare`·`/audit`·`/board`·`/passport/YS-…`·`/api/export/rfp`·`/api/calendar/2026-53.ics` 200
  - [ ] 지도 프리워밍이 분당 한도(30) 안에서 끝나는지(최대 10개 지역 × 2회) — `/api/health`의 `quota.remaining`
- [ ] `0248` 4차 재제출 (오늘 남은 재제출 4회 중 1회)

## 3. 패키지 구성

- `README.md` — v6 제품 소개·최상단 API 경로 표·시각 설계 요약·라우트·지표 정의·안정성·한도·보안
- `docs/VERIFICATION.md` — pytest 366·런타임 26경로·스크린샷 28장·인터랙션/시각 검수
- `docs/ARCHITECTURE.md` — v6 모듈(`blindspot.py`·`korea_map.py`·`render_v6.py`)·요청 흐름·지역 전환 JS
- `docs/FIXTURE_NOTES.md` — 2026-52 지역 fixture(17 시·도 + 포항시) 구성
- `docs/API_QUIRKS.md` · `docs/LIVE_SERVER_GUIDE.md`
- `SUBMISSION_DESCRIPTION_2000.md`(2,000자 이내) · `FINAL_QA_AUDIT.md`(4대 자동 감사)
- `sixeyes/` 소스 · `fixtures/` · `tests/`(v6 회귀 24 포함 366) · `docs/screenshots/` 28장
