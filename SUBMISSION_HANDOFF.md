# SUBMISSION_HANDOFF — v4 패치 반영·제출 확인 목록

여섯눈(SixEyes)은 **https://genrank-sixtyes.onrender.com** 에 배포되어 있고, GitHub 공개 저장소(https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes, 기반 커밋 `37f5824`) 위에 v4 패치를 얹은 패키지입니다. **버전 v4 · 참가번호 0248** · 1차 최종 제출 `#0248` 완료(1차 AI 심사 36.0/80) · 2차 재심사 대응. 아래는 이 패키지에서 끝난 것과 제출 전에 확인할 것입니다.

> 이 패키지 작업은 외부 git push·Render 재배포를 하지 않았습니다. 소스 검증·패키징까지 완료했고, 반영(push·재배포)은 별도 확인 후 진행합니다.

## 1. 이 패키지(v4)에서 끝난 것

- [x] 「여섯눈(SixEyes)」 전 흐름: 접수(`/`) → 감사 번들 → 판정 → 검증서(`/audit`) → 대장(`/docket`) → 운영 상태(`/api/health`)
- [x] **v3.1 한글 slug 핫픽스 보존**(기반 커밋 `37f5824` 그대로): ① 한글 `ENTITY_TOKEN_RE` + `quote` 인코딩 ② `looks_like_entity_token` 한글 slug 인식 ③ `/b/` 라우트 `assume_token=True` ④ sound 단일 후보 오표시 가드 ⑤ `.env` 분리(키 리터럴 0건, 환경변수 `GENRANK_API_KEY`, 키 없으면 자동 fixture)
- [x] **v4 패치 6가지 — 1차 AI 심사(36.0/80) 대응**
  1. **첫 화면 실측 샘플 검증서 카드**: `/` 첫 GET 응답 HTML에 2026-52 / v7.2 실측 샘플(한라전기·포항시·지역 1위 → `조건부`)을 JS/클릭 없이 렌더 — 판정 배지, **주장 vs 실측 근거표**(근거 5칸 × 주장·실측·상태·원문), **AI 6곳 합의 구조**(6표면 합계 `18/24`·합의 `6/6곳`), 발급번호 `YS-2026-12-20-services-home-electrical-hanra-electric`, 배지 "현재 보고 계신 화면은 2026-52 / v7.2 실측 샘플입니다". 예시 3건 버튼 유지. 프리워밍 `example_cache` 우선, 비어 있으면 즉석 계산, live 실패 시 홈 200 유지
  2. **자료별 `genrank.com` 직링크**: 샘플 카드·`/audit` 근거표 5행·AI 서비스/근거 출처/상위 질문 표·`/b/`·`/c/`·`/q/` 각 행에 `https://www.genrank.com/ko-kr/...` (`/e/{slug}`, `/q/{slug}`, `/c/{category}`, `/c/{category}/r/{region}`) · 새 탭 `target="_blank" rel="noopener"`. `/` HTML **14개**, `/audit` **25개 이상**, `/b/` 5개 이상
  3. **첫 화면 압축·above the fold**: 히어로 1~2줄, **폼 + 샘플 카드 2단 `.top-grid`** 최상단 배치, 차별점 4줄은 접이식 `<details>`로 이동
  4. **후속 행동 블록**: `/audit`·`/` 샘플 카드 하단에 ① 증빙 인쇄 / 캡처 저장(`window.print()` + `@media print`) ② 판정별 **주장 수정 문구** + 원클릭 복사(`data-copy-text`, `navigator.clipboard`/폴백) ③ **다음 에디션 2026-53 재확인 체크리스트** 5개(예상 확인 시점 **2026-12-27 00:30 KST** 이후, localStorage 저장)
  5. **모바일 시각 구성**: `@media (min-width: 375px) and (max-width: 768px)` 명시, `.table-wrap` 가로 스크롤 래퍼, 터치 대상 `min-height: 44px`, 폰트·패딩 최적화. Playwright 375×812 모바일·1280×800 데스크톱 스크린샷 8장 `docs/screenshots/`에 캡처·시각 검수·문서 링크(`README.md`, `docs/VERIFICATION.md`)
  6. **README 최신화**: 실제 호출 중인 **`/api/v2/...` 엔드포인트 표**(16경로·용도) + `https://www.genrank.com/ko-kr/...` 직링크 표, 버전 **v4**·참가번호 **0248**·기반 커밋 `37f5824`·배포 URL·저장소 명시
- [x] `pytest -q` **302 passed**(v3.1 9 + v4 22 + 기존 271), `compileall` 통과, uvicorn fixture 런타임 점검 통과 (`docs/VERIFICATION.md`)
- [x] API 키 0건(`GENRANK_API_KEY` 환경변수 + `.env.example`), 개인정보 0건, fixture/mock 모드와 실서버 연결 가이드(`docs/LIVE_SERVER_GUIDE.md`)

## 2. 반영·제출 전 확인 사항 (외부 반영은 별도 확인 후)

- [ ] (반영 시) 소스 ZIP을 저장소에 올려 커밋·push, Render 재배포 후 `/api/health` 확인 — 이 작업 범위에서는 push·재배포하지 않음
- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] `/api/health` 확인: `configured:true`, `week:"2026-12-20"`, `edition:"2026-52"`, `methodologyVersion:"7.2"`, `quota.limits:{perMinute:30,perDay:1000,perMonth:10000}`, `devTrackUntil:"2027-01-19"`, `internalMinuteCap:{weekday:28,sunday:8}`, 기동 직후 `prewarmedExamples:3`
- [ ] 대표 예시 3건이 1분 안에 연달아 열리는지 확인(3번째도 200):
  - 포항시 한라전기·지역 1위 → `조건부` (1위/53곳·`62.8999`, 전국 188곳 안에는 없음, AI 합의 `6/6곳`, 점수 표면 6곳 `18/24`)
  - 우일이엔씨·전국 1위 → `뒷받침되지 않음` (3위/188곳·`68.6598`; 조건 질문 `home-electrical-best-commercial-electrical-2`에서 답변 내 언급 순서 2위, 4주 셀 `7/24`·합의 `4/6`곳·은퇴 2곳 `(0/2)`)
  - 없는 업체 → `확인 불가`
- [ ] v4 화면 확인: `/` 첫 HTML에 실측 샘플 카드·근거표·AI 6곳 합의 구조·후속 조치, genrank 직링크 5개 이상, `/audit` 후속 조치(인쇄·복사·2026-53 체크리스트), 375×812·1280×800 레이아웃
- [ ] 제출 전 점검:
  - [ ] 배포 주소·GitHub 저장소 공개 접근
  - [ ] `grep -rnE "grk_[A-Za-z0-9_]{20,}" .` → 테스트 가짜 키 외 0건
  - [ ] `.env` 미커밋(`.gitignore` 확인)
  - [ ] 검증서·첫 화면에 **출처: GenRank.com**과 **측정 주 2026-52 · 방법론 v7.2** 표시
  - [ ] `GET /api/health` 키·개인정보 없음
  - [ ] 2027-01-11 23:59 KST 전 제출 — 공개 시연 영상 주소와 소개 글 주소는 제출 폼에 함께 기재

## 3. 참고 문서

- `README.md` — 개요·차별점·빠른 시작·환경변수·경로·API v2 목록·v4 요약·스크린샷·구성
- `docs/VERIFICATION.md` — v4 테스트·빌드·런타임·스크린샷 시각 검수 결과
- `docs/screenshots/` — 375×812 모바일·1280×800 데스크톱 스크린샷
- `docs/API_QUIRKS.md` — 구조 차이 8가지 + `entity.site` null 처리 표
- `docs/LIVE_SERVER_GUIDE.md` — 실서버 연결·첫 점검·검증 시나리오·배포 메모
- `docs/FIXTURE_NOTES.md` — 실측값 vs 예시값 구분
- `docs/ARCHITECTURE.md` — 모듈 책임·요청 흐름
