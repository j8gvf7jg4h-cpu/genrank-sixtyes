# SUBMISSION_HANDOFF — v3 패치 반영·제출 확인 목록

여섯눈(SixEyes)은 **https://genrank-sixtyes.onrender.com** 에 배포되어 있고, GitHub 공개 저장소(https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes, 기반 커밋 `df4ead03`) 위에 v3 패치를 얹은 패키지입니다. 아래는 이 패키지에서 끝난 것과 제출 전에 확인할 것입니다.

## 1. 이 패키지(v3)에서 끝난 것

- [x] 「여섯눈(SixEyes)」 전 흐름: 접수(`/`) → 감사 번들 → 판정 → 검증서(`/audit`) → 대장(`/docket`) → 운영 상태(`/api/health`)
- [x] GenRank API v2.11.2 · v2.12.0 반영: 한도 30/1,000/10,000(일요일 KST 10/100/10,000 유지), 개발 트랙 기한 **2027-01-19 KST**, v2.12.0 `entity.site` null 안전, 에디션 `2026-52`·방법론 `v7.2`·측정 중 주 없음
- [x] 실측 구조 quirks 8가지 파서·UI·테스트 반영 (`docs/API_QUIRKS.md`) — 2026-12-21 live 교차 검증(42회) 수정 포함
- [x] 2026-52 실측 수치 fixture 35개와 fixture 검증 테스트
- [x] **v3 패치 5가지**
  1. 429/분당 상한: 내부 평일 상한 15 → **28**, `MINUTE_CAP` 전용 안내("잠시 요청이 몰렸습니다 · 잠시 후 1분 뒤 다시 시도해 주세요") + `Retry-After: 60`, 오늘 한도 소진·일요일 상한과 분리, 대표 예시 3건 **기동 시 프리워밍**(`example_cache`, 한도와 무관하게 저장본으로 열림)
  2. 검색 노출: `/og.png` 200, `/b/{category}/{entity}` **200 SSR 브랜드 페이지**, `sitemap.xml` 대표 브랜드 URL·`<lastmod>`, `/about`·`/docket` 고유 meta description, JSON-LD, 오류 `noindex`
  3. 렌더 버그: "이 업체가 점수를 받은 질문 수: **0개**"(숫자 누락), 업종 한글명 없을 때 key 중복 표시 수정, GenRank.com 업체·질문 딥링크 보강
  4. README 최신화(배포 URL·화면/SEO 경로·사용 API 경로 표), 미배포 납품 문구 제거
  5. 차별점 명시(결정적 규칙 기반 판정서 + 빈칸 근거 + 업체 확인 체크리스트 + 발급번호), `.claim-box` 왼쪽 색 띠 제거, 근거 5칸 숫자 상자 격자 → 표(`evidence-table`)
- [x] `pytest -q` **271 passed**(기존 253 + v3 회귀 18), `compileall` 통과, uvicorn 런타임 점검 통과 (`docs/VERIFICATION.md`)
- [x] API 키 0건(환경변수 `GENRANK_API_KEY` + `.env.example`), fixture/mock 모드와 실서버 연결 가이드(`docs/LIVE_SERVER_GUIDE.md`)

## 2. 제출 전 확인 사항

- [ ] 호스팅(Render) 환경변수: `GENRANK_API_KEY`(서버 전용), `GENRANK_MODE=live`, 필요 시 `GENRANK_PUBLIC_URL`·`SIXEYES_PREWARM`
- [ ] `/api/health` 확인: `configured:true`, `week:"2026-12-20"`, `edition:"2026-52"`, `methodologyVersion:"7.2"`, `quota.limits:{perMinute:30,perDay:1000,perMonth:10000}`, `devTrackUntil:"2027-01-19"`, `internalMinuteCap:{weekday:28,sunday:8}`, 기동 직후 `prewarmedExamples:3`
- [ ] 대표 예시 3건이 1분 안에 연달아 열리는지 확인(3번째도 200):
  - 포항시 한라전기·지역 1위 → `조건부` (1위/53곳·`62.8999`, 전국 188곳 안에는 없음, AI 합의 `6/6곳`, 점수 표면 6곳 `18/24`)
  - 우일이엔씨·전국 1위 → `뒷받침되지 않음` (3위/188곳·`68.6598`; 조건 질문 `home-electrical-best-commercial-electrical-2`에서 답변 내 언급 순서 2위, 4주 셀 `7/24`·합의 `4/6`곳·은퇴 2곳 `(0/2)`)
  - 없는 업체 → `확인 불가`
- [ ] 검색 노출: `/og.png` 200, `/b/services-home-electrical/hanra-electric` 200, `/sitemap.xml`에 `<lastmod>`·`/b/` 포함, `/about`·`/docket` meta description 고유
- [ ] 제출 전 점검:
  - [ ] 배포 주소·GitHub 저장소 공개 접근
  - [ ] `grep -rnE "grk_[A-Za-z0-9_]{20,}" .` → 테스트 가짜 키 외 0건
  - [ ] `.env` 미커밋(`.gitignore` 확인)
  - [ ] 검증서·첫 화면에 **출처: GenRank.com**과 **측정 주 2026-52 · 방법론 v7.2** 표시
  - [ ] `GET /api/health` 키·개인정보 없음
  - [ ] 2027-01-11 23:59 KST 전 제출 — 공개 시연 영상 주소와 소개 글 주소는 제출 폼에 함께 기재

## 3. 참고 문서

- `README.md` — 개요·차별점·빠른 시작·환경변수·경로·API 목록·v3 요약·구성
- `docs/API_QUIRKS.md` — 구조 차이 8가지 + `entity.site` null 처리 표
- `docs/LIVE_SERVER_GUIDE.md` — 실서버 연결·첫 점검·검증 시나리오·배포 메모
- `docs/FIXTURE_NOTES.md` — 실측값 vs 예시값 구분
- `docs/ARCHITECTURE.md` — 모듈 책임·요청 흐름
- `docs/VERIFICATION.md` — 테스트·빌드·런타임 점검 결과
