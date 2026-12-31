# CallSlip v12.2 — 「AI 추천 정전: 출처 플러그를 뽑아보세요」 · GenRank 2027 개발 트랙 · 0248

**부산·대구·대전·광주에서 전기·에어컨·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증**

"부산 전기공사 업체 추천해 줘"를 AI 6곳에 물으면 1위가 다릅니다. 그 답이 어디를 인용했는지 아무도 보여 주지 않습니다. CallSlip v12.2(v12.0)는 GenRank.com 한국어 지수 2026-53의 도시 질문 4개×AI 6곳 = 답변 24개·인용 출처 35개(134건)를 멀티탭 플러그로 세웁니다. 플러그를 뽑으면 그 출처를 인용한 답이 빠지고 남는 답이 0개인 업체의 전구가 꺼집니다.

- **GenRank API 호출 코드**: `sixeyes/genrank/client.py:369` question_results() → `:236` request() → `:119` _execute() · `sixeyes/genrank/endpoints.py:94` /questions/{slug}/results · 호출부 `sixeyes/insight/callslip.py:1069` client.question_results(q_slug, region_id=region_id) · BASE https://www.genrank.com/api/v2 · 헤더 Authorization: Bearer $GENRANK_API_KEY(값 0건).
- **재현**: GET /api/v2/questions/{slug}/results?region_id={region_id}&language=ko → GENRANK_API_KEY=... python3 scripts/build_outage_snapshot.py --fetch(4콜) → data/outage_2026-53.json. 키 없이 uvicorn app.main:app --port 8000 → DEMO FALLBACK.
- **출처 표기·실측**: 홈 상단·주요 카드 상하단에 「출처: GenRank.com」 직링크 배지. 실행 시점 계산(하드코딩 0건): sankun.com 뽑기 → 답 11개 빠짐 · 23곳 중 12곳(52.2%) 꺼짐 · 대전 6/6 전멸. sankun+soomgo 18 · 생활플랫폼 4 · 네이버 3 · 공공 7. 다시 꽂으면 23곳 복구. 부산전기공사는 "이번 주 0회·4주 합산 5회"로 처음부터 꺼짐.
- **화면**: 전구 24곳(도시별 6) · 플러그 35(상위 8) · 묶음 3 · 답변 원문 드로어 · 서버 호출 0회, 키 노출 0.
- **명부 대조(접힘)**: 등록 명부 3,281곳 중 AI 언급 24곳(0.7%) — 등록 확인 16곳(66.7%) · 「명부 내 정확 일치 미확인」 8곳(33.3%) · AI 답변에 한 번도 나오지 않은 등록업체 3,257곳. data.go.kr 전기공사업 등록 명부(전국 22,181행) 대조 가상 두꺼비집 24칸, 「전화로 등록번호 확인」 문구만 씁니다. 비전기 업종 API 호출 0회. 단정하지 않습니다(조회 범위: 4개 광역시 명부, 타 지역 동명·유사 상호 가능).
- **내려받기**: /api/outage.json·.csv · /api/market-gap.json·.csv · /api/changes.xml. "출처가 추천의 원인이라는 뜻도 업체의 자격·품질 평가도 아닙니다" · "출처는 개별 업체가 아니라 답변 전체에 연결됩니다" · "AI 언급 횟수이며 품질·시공 순위가 아닙니다".
- **품질**: pytest 전건 통과 · Playwright 4뷰포트 넘침 0 · 터치 44px↑ · 최소 13px · 대비 5.52:1 · 콘솔 오류 0.

출처: GenRank.com (2026-53) · data.go.kr (2026-08-11) · 전남광주 명부 2025-10-31. 로그인·쿠키·분석 도구 없음.
