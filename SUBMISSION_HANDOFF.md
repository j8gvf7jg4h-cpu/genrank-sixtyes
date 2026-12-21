# SUBMISSION_HANDOFF — 인수 측 확인 목록

이 패키지는 구현·테스트 빌드입니다. 아래 항목은 인수 측이 실서버 키와 계정으로 마무리합니다.

## 1. 이 빌드에서 끝난 것

- [x] 「여섯눈(SixEyes)」 전 흐름 구현: 접수(`/`) → 감사 번들 → 판정 → 검증서(`/audit`) → 대장(`/docket`) → 운영 상태(`/api/health`)
- [x] GenRank API v2.11.2 · v2.12.0 반영: 한도 30/1,000/10,000(일요일 KST 10/100/10,000 유지), 개발 트랙 기한 **2027-01-19 KST**, v2.12.0 `entity.site` null 안전, 에디션 `2026-52`·방법론 `v7.2`·측정 중 주 없음
- [x] 실측 구조 quirks 8가지 파서·UI·테스트 반영 (`docs/API_QUIRKS.md`) — 2026-12-21 실서버 live 교차 검증(42회)에서 확인된 4건(+부수 참고) 정정 포함
- [x] 2026-52 실측 수치 fixture 35개와 fixture 검증 테스트
- [x] `pytest -q` **252 passed**, `compileall` 통과, uvicorn 런타임 점검 통과 (`docs/VERIFICATION.md`)
- [x] API 키 0건(환경변수 `GENRANK_API_KEY` + `.env.example`), fixture/mock 모드와 실서버 연결 가이드(`docs/LIVE_SERVER_GUIDE.md`)

## 2. 인수 측이 이어서 할 것

- [ ] `cp .env.example .env` → 발급 키를 `GENRANK_API_KEY`에 넣고 `GENRANK_MODE=live`로 기동
- [ ] `/api/health` 확인: `configured:true`, `week:"2026-12-20"`, `edition:"2026-52"`, `methodologyVersion:"7.2"`, `quota.limits:{perMinute:30,perDay:1000,perMonth:10000}`, `devTrackUntil:"2027-01-19"`
- [ ] 예시 3개로 실서버 교차 확인:
  - 포항시 한라전기·지역 1위 → `조건부` (1위/53곳·`62.8999`, 전국 188곳 안에는 없음, AI 합의 `6/6곳`, 점수 표면 6곳 `18/24`, `score_summary` 20/26 안내, 합의 업체 8곳)
  - 우일이엔씨·전국 1위 → `뒷받침되지 않음` (3위/188곳·`68.6598`; 조건 질문 `home-electrical-best-commercial-electrical-2`에서 답변 내 언급 순서 2위, 4주 셀 `7/24`·합의 `4/6`곳·은퇴 2곳 `(0/2)`)
  - 없는 업체 → `확인 불가`
  - 추가: 숨고·전국 1위, 이카운트 ERP·산업별 전문 소프트웨어·상위 10위(10위/859곳·`98.5691`, 질문 23개)
- [ ] 실서버 응답의 질문 slug·업체 slug가 fixture 예시 slug와 다르면 화면은 API 응답 값을 그대로 쓰므로 추가 수정이 필요 없음(접수 화면 질문 목록도 `/categories/{key}/questions` 실응답을 사용). 공장 질문 실서버 slug `home-electrical-best-commercial-electrical-2`는 fixture에 반영됨
- [ ] v2 패치 반영 확인(2026-12-21 실서버 교차 검증 후): ① 지역 overview 최상위 `models[]` 없음 → `questions[].models[]`/지역 질문 결과 `cells_4w` 대체 집계 ② 평탄 `cells_4w.cells`의 `entity_id` 필터 ③ 공장 질문 예시 slug 정정 ④ 조건 질문 순위를 “답변 내 언급 순서”로 명확히 구분 ⑤ `포항시`·`gate.models_agreeing`·지역 `/history` 빈 points 반영
- [ ] GitHub 공개 저장소 생성·커밋(대회 기간 커밋 이력 유지) → 호스팅 배포(`uvicorn sixeyes.web.app:app --factory --host 0.0.0.0 --port $PORT`) → 환경변수 등록
- [ ] 제출 전 점검:
  - [ ] 배포 주소·저장소 공개 접근
  - [ ] `grep -rnE "grk_[A-Za-z0-9_]{20,}" .` → 테스트 가짜 키 외 0건
  - [ ] `.env` 미커밋(`.gitignore` 확인)
  - [ ] 검증서·첫 화면에 **출처: GenRank.com**과 **측정 주 2026-52 · 방법론 v7.2** 표시
  - [ ] `GET /api/health` 키·개인정보 없음
  - [ ] 2027-01-11 23:59 KST 전 제출

## 3. 참고 문서

- `README.md` — 개요·빠른 시작·환경변수·한도·구성
- `docs/API_QUIRKS.md` — 구조 차이 8가지 + `entity.site` null 처리 표
- `docs/LIVE_SERVER_GUIDE.md` — 실서버 연결·첫 점검·검증 시나리오·배포 메모
- `docs/FIXTURE_NOTES.md` — 실측값 vs 예시값 구분
- `docs/ARCHITECTURE.md` — 모듈 책임·요청 흐름
- `docs/VERIFICATION.md` — 테스트·빌드·런타임 점검 결과
