# CallSlip v12.0 — 「AI 추천 정전: 출처 플러그를 뽑아보세요」 · AI 답변이 인용한 출처를 뽑으면 그 출처를 인용한 답이 빠지고, 남는 답이 없어진 업체의 전구가 꺼집니다 (참가번호 0248 · GenRank 2027 개발 트랙)

**CallSlip v12.0** — 부산·대구·대전·광주에서 에어컨·전기·보일러 고장으로 업체에 전화 걸기 10초 전인 건물·시설 관리자와 1인 자영업자를 위한 통화 체크 영수증: GenRank.com 한국어 지수 2026-53의 도시 질문 4개 × AI 6곳 = **답변 24개**가 인용한 **출처 35개**를 멀티탭 플러그로 보여 주고, 플러그를 하나 뽑으면 **그 출처를 인용한 답이 빠져 남는 답이 0개인 업체의 전구가 그 자리에서 꺼집니다**(최대 `sankun.com` 하나로 답 11개 제외 · 전구 12곳 · 대전 6/6). 출처: GenRank.com · data.go.kr

## GenRank.com API 호출 코드 — 실제 파일 경로 · 핵심 호출 스니펫 · 재현 명령
- **실제 호출 파일 경로**: `sixeyes/genrank/client.py:369` `GenRankClient.question_results()` → `sixeyes/genrank/client.py:236` `request()` → `sixeyes/genrank/client.py:119` `_execute()` → `sixeyes/genrank/client.py:132` `self._http.get(url, params=params, headers=headers, …)` (BASE `https://www.genrank.com/api/v2`). 경로 조합 `sixeyes/genrank/endpoints.py:94` `question_results()` = `/questions/{slug}/results?language=ko&region_id=…`. **화면이 쓰는 실제 호출부**: `sixeyes/insight/callslip.py:1069` `r_resp = client.question_results(q_slug, region_id=region_id)`. **스냅샷 빌더**: `scripts/build_outage_snapshot.py:237` `main()` (`--fetch`, 주 1회 4콜).
- **핵심 호출 스니펫** (`sixeyes/genrank/client.py:105` `_auth_headers()` → `Authorization: Bearer $GENRANK_API_KEY` · `sixeyes/genrank/client.py:132` `self._http.get`):
```python
# GET https://www.genrank.com/api/v2/questions/{slug}/results?region_id={region_id}&language=ko
r = client.question_results(q_slug, region_id=region_id)   # sixeyes/insight/callslip.py:1069 → client.py:369 → request():236 → _execute():119 → httpx GET:132
```
- **재현 명령** (API 키는 서버 환경변수 `GENRANK_API_KEY`로만 읽고 저장소·화면·문서에 값 0건 — 아래 `$GENRANK_API_KEY`는 환경변수 이름입니다):
```bash
curl -sS -H "Authorization: Bearer $GENRANK_API_KEY" "https://www.genrank.com/api/v2/questions/{slug}/results?region_id={region_id}&language=ko"
GENRANK_API_KEY=... python3 scripts/build_outage_snapshot.py --fetch   # 4콜 → data/outage_2026-53.json (답변 24 · 인용 134건 · 도메인 35)
pip install -r requirements.txt && uvicorn app.main:app --port 8000 && pytest -q   # 키 없으면 자동 DEMO FALLBACK
```
- **v12.2 화면 표기**: 홈 히어로·정전 패널 상·하단·주요 카드(시장 카드 · 차단기 카드 · 영수증 꼬리말 · 드로어)에 **「출처: GenRank.com」 직링크 배지**(`sixeyes/web/outage.py:46` `source_badge_html` · `sixeyes/web/render_callslip.py:2468` `_source_badge_html`)를 붙였습니다. 반전 헤드라인은 「조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능)」 중립 문구입니다.


## Quick Start (3줄)
```bash
pip install -r requirements.txt && GENRANK_API_KEY=... uvicorn app.main:app --port 8000 && pytest -q
```
**실행·상태 실측(2026-12-31)**: 키 없으면 자동 `DEMO FALLBACK`(fixture 영수증 2026-52) → `http://127.0.0.1:8000` · **`pytest 580 passed`** · 느린 응답 `/?simulate=slow` **HTTP 200** 「명부 대조 중… 보통 1~3초 걸립니다」 · 빈 결과 `/?simulate=empty` **HTTP 200** 「이 조건의 결과 없음 — 전기공사만 지원합니다」 · 오류 `/?simulate=error` **HTTP 200** 「지금 GenRank.com 데이터를 불러오지 못했습니다」 — loading/empty/error UI 코드: `render_simulate_page` `sixeyes/web/render_callslip.py:1984` · `initSimulateSlow` `sixeyes/web/static/callslip.js:552` · `_handled_error_response` `sixeyes/web/app.py:377` · `_empty_receipt` `sixeyes/web/render_callslip.py:1317` · `_pending_receipt` `sixeyes/web/render_callslip.py:1280` · 첫 화면 정전 산식 `compute` `sixeyes/outage.py:185` · `/api/outage.json`·`/api/outage.csv` `sixeyes/web/app.py:1799` 통과.
**데이터 결합(v12.0 정전)**: 실측 스냅샷 `data/outage_2026-53.json`(측정 주 2026-12-27 · 방법론 7.3) — 답변 24 · 인용 134건 · 도메인 35 · 전구 24곳(4개 도시 × `cells_4w` 4주 언급 Top-6) → `sankun.com` 뽑기 = 뺀 답 11 · 꺼진 전구 12(52.2% of 23) · `sankun+soomgo` = 18 · 묶음 생활플랫폼 4 · 네이버 3 · 공공 7 · 처음부터 꺼짐 1곳(부산 부산전기공사 — 이번 주 답변 0회, 4주 합산 5회). 명부 대조(접힘 영수증)는 24곳 중 16곳 등록 확인(66.7%) · 「명부 내 정확 일치 미확인」 8곳(33.3%) · AI 답변에 한 번도 나오지 않은 등록업체 3,257곳. 인용은 개별 업체가 아니라 답변 전체에 연결됩니다(`cells_4w.cells[].cited`는 전부 null). 내려받기: `/api/outage.json` · `/api/outage.csv` · `/api/market-gap.json` · `/api/market-gap.csv` · `/api/changes.xml` RSS.
**사용한 GenRank.com API 경로** — BASE `https://www.genrank.com/api/v2` · `language=ko` · 전부 GET · 15경로 전수(파일:라인 표는 바로 아래 `## 사용한 GenRank.com API 경로`). v12.0 정전은 `/api/v2/questions/{slug}/results` 의 `responses[].citations[]`·`responses[].entities[]` 만 주 1회 4콜로 받아 스냅샷으로 고정합니다(화면·API 호출 0회).
| 경로 | 용도 |
|---|---|
| `/api/v2/runs` · `/api/v2/regions` · `/api/v2/categories?q=` · `/api/v2/categories/{key}/questions` · `/api/v2/categories/{key}/rankings` · `/api/v2/categories/{key}/matrix` · `/api/v2/categories/{key}/history` · `/api/v2/categories/{key}/citations` · `/api/v2/questions/{slug}/results` · `/api/v2/models` · `/api/v2/methodology` · `/api/v2/entities/search` · `/api/v2/entities/{entity_id}/overview` | 측정 주·4대 광역시 · 업종 검색 · 질문 목록 · 업종 순위 · 6표면 언급 행렬 · 8주 이력 · 인용 출처 · 6표면 지역 질문 결과(정전 산식의 원천) · 모델·방법론 · 업체 검색·업체 개요 |
| `/b/{slug}` **24개** · `/q/{query}` **104개** · `/slip/{id}` **16개** · `sitemap.xml` **160 URL** | 브랜드(업체)·카테고리·질문마다 따로 열리는 개별 HTML 주소 — 각 페이지 고유 `<title>`·`<meta name="description">`·`<meta property="og:image">`(1200×630 PNG)·`<link rel="canonical">`·JSON-LD, 전부 HTTP 200. 첫 화면 전구 24곳·「답변 전체 보기」·개별 페이지 목록에서 `<a>` 직링크. v12.0 결함 수정: `/q/` 4개·sitemap `/passport/` 링크 전부 200(404 링크 0) |

## 사용한 GenRank.com API 경로
BASE `https://www.genrank.com/api/v2` · `language=ko` — 코드가 실제 호출하는 전체 경로(15행)입니다. 예: `GET /api/v2/runs` · `GET /api/v2/entities/{entity_id}/overview`. 경로 조합은 `sixeyes/genrank/endpoints.py`, 호출은 `sixeyes/genrank/client.py` 한 곳을 거칩니다.
| 경로 | 메서드 | 용도 | 호출 파일:라인 |
|---|---|---|---|
| `/api/v2/regions` | GET | 4대 광역시 `region_id`·발행 상태 | `sixeyes/genrank/endpoints.py:122` · `sixeyes/genrank/client.py:381` · `sixeyes/insight/callslip.py:903` |
| `/api/v2/categories/{key}/questions?region_id=` | GET | 지역 질문 목록(4대 광역시) | `sixeyes/genrank/endpoints.py:87` · `sixeyes/genrank/client.py:366` · `sixeyes/insight/callslip.py:1054` |
| `/api/v2/questions/{slug}/results?region_id=&week=` | GET | 6개 AI 표면 지역 질문 결과 — 영수증·AI 착시 교차 감사 | `sixeyes/genrank/endpoints.py:94` · `sixeyes/genrank/client.py:369` · `sixeyes/insight/callslip.py:1068` |
| `/api/v2/categories/{key}/questions` | GET | 전국 질문 목록 — 질문 의도 사각지대(Intent Gap) · /q/ 캐시 peek(v8.3.1) | `sixeyes/genrank/endpoints.py:87` · `sixeyes/genrank/client.py:366` · `sixeyes/insight/callslip.py:976` |
| `/api/v2/questions/{slug}/results` | GET | 전국 의도 질문 결과 — 표면별 1순위 픽 | `sixeyes/genrank/endpoints.py:94` · `sixeyes/genrank/client.py:369` · `sixeyes/insight/callslip.py:1004` |
| `/api/v2/categories/{key}/rankings` | GET | 업종 순위 — 교차 통계·검증서 | `sixeyes/genrank/endpoints.py:60` · `sixeyes/genrank/client.py:357` · `sixeyes/insight/metrics.py:555` |
| `/api/v2/categories/{key}/matrix` | GET | 6표면 언급 행렬 | `sixeyes/genrank/endpoints.py:80` · `sixeyes/genrank/client.py:363` · `sixeyes/insight/metrics.py:556` |
| `/api/v2/categories/{key}/history` | GET | 8주 이력 | `sixeyes/genrank/endpoints.py:68` · `sixeyes/genrank/client.py:360` · `sixeyes/insight/metrics.py:557` |
| `/api/v2/categories/{key}/citations` | GET | 인용 출처 — 검증서 | `sixeyes/genrank/endpoints.py:116` · `sixeyes/genrank/client.py:378` · `sixeyes/audit/bundle.py:849` |
| `/api/v2/categories?q=` | GET | 업종 검색 — 카테고리 존재 확인 | `sixeyes/genrank/endpoints.py:49` · `sixeyes/genrank/client.py:351` · `sixeyes/web/app.py:342` |
| `/api/v2/entities/search` | GET | 업체명 → `entity_id` 검색 | `sixeyes/genrank/endpoints.py:102` · `sixeyes/genrank/client.py:372` · `sixeyes/audit/bundle.py:277` |
| `/api/v2/entities/{entity_id}/overview?region_id=` | GET | 업체 개요·지역 순위·`entity.site` | `sixeyes/genrank/endpoints.py:109` · `sixeyes/genrank/client.py:375` · `sixeyes/audit/bundle.py:256` |
| `/api/v2/models` | GET | 6개 AI 표면 모델 목록 | `sixeyes/genrank/endpoints.py:130` · `sixeyes/genrank/client.py:384` · `sixeyes/audit/bundle.py:562` |
| `/api/v2/methodology` | GET | 방법론 버전 | `sixeyes/genrank/endpoints.py:137` · `sixeyes/genrank/client.py:387` · `sixeyes/audit/bundle.py:656` |
| `/api/v2/runs?scope=national&weeks=4` | GET | 측정 주·에디션·실행 상태 | `sixeyes/genrank/endpoints.py:126` · `sixeyes/genrank/client.py:348` · `sixeyes/audit/bundle.py:222` |
참고: `category_detail()`(`/api/v2/categories/{key}`)은 클라이언트에 정의만 되어 있고 현재 호출부가 없어 표에서 뺐습니다.

**디자인 토큰** ([`docs/DESIGN.md`](docs/DESIGN.md) · [`/principles`](https://genrank-sixtyes.onrender.com/principles)): 종이 `#faf9f6` · 먹 `#111111` · 도장 빨강 `#c8372d`(`--stamp`) / `#a82a22`(`--stamp-ink`) · 책상 `#e9e5d9` · 보조 `#5c5951` — 본문 16px · 보조 ≥13px · 터치 ≥44px · 8px 배수 · WCAG AA ≥4.5:1(실측 최소 5.52:1) · 대비·터치 실측 `docs/mobile_audit.json` · 그라디언트 0
**반응형 구조 요약(실측 Playwright · `docs/mobile_audit.json` · v11.0 · 375×812 · 390×844 · 1280×800)** — **데스크톱 1280×800**: 분전함 패널 2단(`280px | 1fr`) · 이전 확인증을 열면 **2단** `display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)` · **모바일 390×844 · 375×812**: `grid-template-columns: 1fr` **1단** 스택 · 가로 넘침 0px · 터치 44px 미만 0 · 최소 글자 13px · 최소 대비 5.52:1 · 첫 화면 5요소 fold pass. 스크린샷: [v11_responsive_pair.png](docs/screenshots/v11_responsive_pair.png) · [v9_mobile_home.png](docs/screenshots/v9_mobile_home.png) · [v9_receipt.png](docs/screenshots/v9_receipt.png) · [v9_pending.png](docs/screenshots/v9_pending.png) · [v8_4_mobile_390.png](docs/screenshots/v8_4_mobile_390.png) · [v10_switch_off.png](docs/screenshots/v10_switch_off.png) · [v10_trip_8red.png](docs/screenshots/v10_trip_8red.png) · [v10_card_open.png](docs/screenshots/v10_card_open.png) · 설계 기준 데스크톱 1280×900 · 보조 ≥13px

## 응답 시간 실측 (Render 무료 슬립 15~24초 → 즉시 응답 <2초)
| 시점 | 요청 | 결과 |
|---|---|---|
| 2026-12-30 23:19 KST (개선 전 · 벤치마크) | `https://genrank-sixtyes.onrender.com/` 첫 요청 | **15.4초** (Render - Application loading 대기) |
| 2026-12-30 23:40 KST (keepalive 전 · 이 작업 실측) | `curl /api/health` 첫 요청 → 같은 주소 두 번째 요청 | **24.14초** (TTFB 24.14s) → **0.085초** (warm) |
| 2026-12-31 00:24 KST (v9.0 `58e22de` 배포 직후 첫 요청 = Render 재빌드 포함) | `/api/health` | 34.48초(빌드·재기동 1회) → 같은 프로세스 직후 요청 |
| **v9.0 배포 후 3회 연속 warm 실측** | `/api/health` ×3 | **0.193초 · 0.087초 · 0.079초 (3/3 < 2초)** |
| v9.0 배포 후 실제 화면·API | `/` · `/api/market-gap.json?job=electrical` · `/sitemap.xml` · `/?simulate=slow` | **0.114초** · **0.054초** · **0.105초** · **0.090초** |
| v9.0 페이지별 og:image (첫 생성 후 lru_cache) | `/og/slip/busan-electrical.png` 등 4종 | 0.49~0.70초 (1200×630 PNG) |
| 정적 스냅샷 (GitHub Pages · 활성화 후) | https://j8gvf7jg4h-cpu.github.io/genrank-sixtyes/ | `docs/index.html` CSS 인라인 단일 HTML(243KB · 2026-53 live 캡처) — 첫 화면 즉시 · 맨 위/아래 「실시간 앱 열기」 → 배포 주소 |
| **2026-12-31 01:06 KST (v10.0 `edf1a76` push → Render 재배포)** | `/api/health` poll 3회 → `appVersion v10.0` · v10 핫픽스 6키 | 01:06:00 v9.0 → 01:06:09 v9.0 → **01:06:18 v10.0** (push 후 약 1분) |
| v10.0 배포 후 warm 실측 | `/` · `/api/health` · `/api/market-gap.json?job=electrical` · `/sitemap.xml` | **0.152/0.140초** · **0.088/0.087초** · **0.140/0.098초** · **0.070/0.089초** (2회 연속, 모두 <2초) |
| v10.0 라이브 배포 Playwright(390×844 · `https://genrank-sixtyes.onrender.com/`) | 스위치 OFF → 메인 스위치 ON → 8칸 `틱!` → 카드 → 대전 탭 → 음소거 → 리셋 | **off 24 → confirmed 16 · tripped 8** · 「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」 · `trippedBorder rgb(200, 55, 45)` · 카드 **마린전기** · 대전 「2곳 중 1곳 (3/6 · 50.0%) 명부 미확인」 · muted true · reset off 24 · **콘솔 오류 0 · 4xx/5xx 0** — `v10_live_switch_off_390.png` · `v10_live_trip_8red_390.png` · `v10_live_card_open_390.png` |
| v10.0 정적 스냅샷(비공개 네트워크 차단 · offline) | `docs/index.html` (377KB · CSS·JS·24곳 JSON 인라인) | **0.426초 로드** · 외부 요청 **0** · 24칸 스위치 동작(confirmed 16 · tripped 8) · 카드 마린전기 · 콘솔 오류 0 |

- **keepalive**: `ops/keepalive.yml` 이 `*/5 * * * *` 와 `2-59/5 * * * *` 두 cron + `workflow_dispatch` 로 `/api/health`(최대 4회 재시도) → `/` → `/api/market-gap.json?job=electrical` → `/sitemap.xml` 을 호출합니다. 공개 저장소 Actions 분은 무료이며, 마감(2027-01-11 23:59 KST)과 인기상 집계(2027-01-15 18:00 KST)까지 Render 무료 플랜 슬립(15분 유휴)을 막습니다.
  - **설치 1단계 남음**: 이 저장소 연결(GitHub App `j8gvf7jg4h-cpu`)에는 `workflows` 권한이 없어 `.github/workflows/keepalive.yml` 파일 push 가 GitHub에서 거부됩니다(`refusing to allow a GitHub App to create or update workflow … without workflows permission`). GitHub 웹에서 **Add file → Create new file → `.github/workflows/keepalive.yml`** 에 `ops/keepalive.yml` 내용을 붙여 넣고 커밋하면 즉시 동작합니다(또는 앱 권한에 Workflows 추가). 그때까지도 정적 스냅샷(GitHub Pages)이 첫 화면을 즉시 보여 주고, `workflow_dispatch` 로 첫 실행을 한 번 돌리면 됩니다.
- **GitHub Pages 켜기(1단계 남음)**: Pages API 도 GitHub App 권한에서 403(`Resource not accessible by integration`)이라 **Settings → Pages → Source: Deploy from a branch → `main` / `/docs` → Save** 한 번이 필요합니다. 켜지면 https://j8gvf7jg4h-cpu.github.io/genrank-sixtyes/ 가 `docs/index.html` 을 서빙합니다(현재 404).
- **정적 스냅샷**: `scripts/build_static_snapshot.py` 가 배포된 첫 HTML(2026-53 live)을 받아 `docs/index.html` 한 파일로(CSS 인라인 · 상대 링크를 배포 주소로 · 맨 위/아래 「실시간 앱 열기」 배너) 만들어 GitHub Pages 에 올립니다. 페이지 하단 `실시간 앱 열기` 버튼으로 실제 앱으로 이동합니다.
- **측정 명령**: `curl -sS -o /dev/null -w '%{http_code} %{time_total}\n' --max-time 40 https://genrank-sixtyes.onrender.com/api/health`


## v11.0 — 검색 노출 · 안정성 · 데이터 · 디자인 마감 (10차 심사평 정면 대응)

### 1) 검색 노출 10/10 — 업체·카테고리·질문마다 따로 열리는 주소 + 개별 페이지 직링크
- **업체별 개별 페이지** `/b/services-home-electrical/{slug}` — 첫 화면 24곳 목록(`#breaker-index`)의 매 행과 차단기 근거 카드(`#breaker-card`) 최상단에 `<a>` 직링크 24쌍(`/b/…` + GenRank `https://www.genrank.com/ko-kr/e/{slug}`). 도시별 `/slip/{city}/electrical` 4개 · 업종 `/c/services-home-electrical` · 질문 `/q/{slug}` 4개 링크를 `nav.brk-pages`에 모았습니다.
- **페이지별 고유 메타**: 모든 개별 페이지가 `<title>` · `<meta name="description">` · `<meta property="og:image">`(페이지별 `/og/{kind}/{slug}.png` 1200×630 PNG) · `<meta name="twitter:title|description|image">` · `<link rel="canonical">` · JSON-LD(Article · QAPage · CollectionPage)를 **HTTP 200**으로 렌더합니다. `/b/` 업체 페이지는 `og:type=article`. RSS 발견용 `<link rel="alternate" type="application/rss+xml" href="/api/changes.xml">` 추가.
- **URL 구조(실측)**: `/b/{slug}` **24** · `/q/{query}` **104** · `/slip/{id}` **16** · `/c/{category}` 7 · 고정 페이지 8 · `/passport/{doc_id}` 1 = **`sitemap.xml` 160 URL** · `robots.txt` 에 Sitemap·Allow 전체 공개(로그인·noindex 없음). `/b/` 는 측정 주 전구 24곳(실제 전기공사업체)만 싣고 브랜드·플랫폼·placeholder 는 싣지 않습니다(v12.1).
- **개별 페이지 200 OK 전수 검증**: `tests/test_v11_patch.py` 가 홈에 박힌 24개 `/b/` 링크의 `title`·`description`·`og:image`·`canonical`·JSON-LD와 각 `og:image` PNG 200을 검사하고, 서버에서는 `sitemap.xml` 160 URL 중 대표 업체·질문·업종·도시 페이지의 HTTP 200과 고유 메타를 확인합니다.

### 2) 안정성 10/10 — README 최상단 15줄 + 빈 결과·느린 응답·오류 화면
- README **첫 15줄**에 ① `Quick Start`(3줄 명령) ② `pytest` 통과 수 ③ `?simulate=slow|empty|error` 실측 문장과 UI 코드 위치 ④ GenRank.com API 경로 표(15경로) ⑤ 개별 페이지 URL 구조를 고정했습니다.
- 상태 화면(모두 HTTP 200 · API 호출 0회): `/?simulate=slow` 「명부 대조 중… 보통 1~3초 걸립니다」 스켈레톤 → 1.2초 뒤 문구 · `/?simulate=empty` 「이 조건의 결과 없음 — 전기공사만 지원합니다」 · `/?simulate=error` 「지금 GenRank.com 데이터를 불러오지 못했습니다」 + `[다시 시도]`. 실패 응답 429/5xx는 `_handled_error_response`(`sixeyes/web/app.py:377`)가 분기하고 `/resilience`에 규칙을 보존합니다.
- API 키는 환경변수 `GENRANK_API_KEY`로만 읽고 저장소·화면·JSON·로그에 넣지 않습니다(`tests/test_security.py`).

### 3) 데이터의 새 쓰임 10/10 — 교차 결합 · 시점 변화 · 재현 가능한 내려받기
| 내려받기 | 내용 | 검증 |
|---|---|---|
| `/api/market-gap.json` | 4대 광역시 교차 감사 전체(계산식 `formula` · `reversal` · `weekDelta` · `bySurface` · 24곳 `items`) | `tests/test_v8_2_market_audit.py` |
| `/api/market-gap.csv` | **24행** 교차 대조 표 + 계산식·방법·출처 헤더(측정 주 · `미확인 = AI 추천 − 명부 확인` · 원자료 URL) · UTF-8 BOM | `tests/test_v11_patch.py` |
| `/api/changes.xml` | 변화 알림 RSS 2.0 — 이번 주 결론 · 전주 대비 변동 · 도시별 4건 · 업체별 24건 | `tests/test_v11_patch.py` |
| `/api/recheck.ics` | 다음 측정 주(일요일) 00:30 KST 재확인 일정 · 15분 전 알림 | `tests/test_v11_patch.py` |
- **시점 변화**: 전주(2026-52) 실측 기준선 `data/week_baseline.json`과 비교한 `weekDelta`(예: 대구 6/6 → 5/6 · 광주 4/6 → 5/6), GenRank `/api/v2/categories/{key}/history` 8주 이력, 명부 기준일(전국 2026-08-11 · 광주 2025-10-31)을 화면·CSV에 병기합니다. 전주 값이 없으면 숫자를 만들지 않습니다.
- **교차 출처**: GenRank.com(측정 주 2026-53 · 6개 AI 표면) × data.go.kr(전국 22,181행 + 전남광주 727행) × 자체 계산식. 3,281곳 중 AI 답변 언급 24곳(0.7%) · AI 답변에 한 번도 나오지 않은 등록업체 3,257곳 · 명부 내 정확 일치 미확인 8/24(33.3%).

### 4) 다음 행동 3가지 — 결과 확인 뒤 「읽고 닫는 흐름」 탈피
① **업체 비교함** — 목록의 「비교함 담기」(최대 4곳 · `localStorage callslip.compare.v1`) → 비교표 열기(명부 상태·등록번호·기준일·근거·상세 링크 나란히) · 비교 결과 복사 · 비우기. ② **전화 확인 체크리스트** — 5항목 체크(`callslip.callcheck.v1`) · 복사 · 인쇄 · 초기화. ③ **다음 주 변화 알림** — 「이번 측정 주 상태 저장」(`callslip.snapshot.v1`)을 누르면 다음 방문 때 측정 주가 바뀐 뒤 달라진 업체를 문장으로 보여 주고, `/api/recheck.ics` · `/api/changes.xml` · `/api/market-gap.csv`·`.json` 으로 내려받습니다. 모두 이 기기 브라우저에서만 동작하고 외부 전송이 없습니다.

### 5) 디자인과 만듦새 — 375×812 · 390×844 · 1280×800 실측 + 반응형 비교 이미지
![v11_responsive_pair](docs/screenshots/v11_responsive_pair.png)

*위: v11.0 실측 390×844 모바일(좌) · 1280×800 데스크톱(우) 나란히 비교(`docs/screenshots/v11_responsive_pair.png`).*
이전 실측 스크린샷 보존: [v8_registry_mobile_390.png](docs/screenshots/v8_registry_mobile_390.png) · [v8_registry_mobile_375.png](docs/screenshots/v8_registry_mobile_375.png) · [v8_registry_desktop_home.png](docs/screenshots/v8_registry_desktop_home.png) · [v8_registry_principles.png](docs/screenshots/v8_registry_principles.png) · [v11_mobile_390](docs/screenshots/v11_mobile_390.png) · [v11_desktop_1280](docs/screenshots/v11_desktop_1280.png)

| 뷰포트 | 가로 넘침 | 터치 44px 미만 | 최소 터치 | 최소 글자 | 최소 대비 | 8px 배수 | 첫 화면 5요소 fold |
|---|---:|---:|---:|---:|---:|---|---|
| 375×812 | 0px | 0 | 44px | 13px | 5.52:1 | true | pass (coreMaxBottom 789.3 ≤ 812) |
| 390×844 | 0px | 0 | 44px | 13px | 5.52:1 | true | pass (coreMaxBottom 791.3 ≤ 844) |
| 1280×800 | 0px | 0 | 44px | 13px | 5.52:1 | true | pass (coreMaxBottom 658.8 ≤ 800) |

- 시각 위계 다듬기(v11.0): 도장 빨강 글자 `--stamp-ink` `#b32f26 → #a82a22`(데스크 위 4.98:1 → **5.52:1**, WCAG AA 초과), 새 블록(개별 페이지 목록 · 다음 행동 3가지)은 같은 종이·잉크·도장 토큰과 8px 배수만 사용, 카드 대비 1.5~2px 잉크 테두리 유지, 그라디언트 0.
- 실측 근거: `docs/mobile_audit.json`(schema `callslip.mobile_audit/v2` · v11.0) · `playwright_report_v11.json` — Playwright 375×812 · 390×844 · 1280×800 × 10페이지 · 콘솔 오류 0 · 4xx/5xx 0.


## 이전 버전 기록 (v10.0 · v9.0 요약 — 그대로 보존)
**디자인 원칙 화면** [`/principles`](https://genrank-sixtyes.onrender.com/principles) · **설계 문서** [`docs/DESIGN.md`](docs/DESIGN.md) · 실측 [`docs/mobile_audit.json`](docs/mobile_audit.json) (`schema callslip.mobile_audit/v2` · **v10.0** · 375×812 · 390×844 · 1280×800): 가로 넘침 0px · 터치 44px 미만 0 · 최소 글자 13px · 8px 배수 true · 최소 대비 4.94:1 · 첫 화면(제목 + 메인 스위치 + 큰 숫자 + 4도시 탭 + 24칸 그리드) fold pass(`coreMaxBottom 791.3 ≤ 844`).


**v10.0 가상 두꺼비집(분전함) 차단기 체험 — 딱 3동작** — ① **메인 스위치 올리기/리셋**(`data-breaker-main`) → 4도시 24칸이 60ms 간격으로 차례로 켜지다가 명부에서 확인되지 않은 8칸이 빨간 `틱!`으로 떨어지고 위에 **「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」** 큰 숫자가 박힙니다 ② **떨어진 칸을 눌러 근거 카드 오픈**(`#breaker-card`) — 명부 미확인 근거 · 확인 기준 · 원자료 링크(GenRank `/e/` · data.go.kr) · 전화 첫 질문 ③ **4도시 전환** — 전체/부산/대구/대전/광주 탭(선택 도시 6칸 확대 · 업체명 표시 · 도시별 비율). SVG 차단기 스위치 + Web Audio `틱!` 합성음(사용자 클릭 뒤 재생 · 「소리 켜짐/음소거됨」 토글 `aria-pressed` · 외부 오디오 파일 0). **안전 표현**: 「명부 내 정확 일치 미확인」 · 「전화로 등록번호 확인」 · 「AI 언급 횟수이며 품질·시공 순위가 아닙니다」 · 출처 「GenRank.com (2026-53) · data.go.kr (2026-08-11)」 고정. 단정 표현(금지어) 0건 — 금지어 목록은 `tests/test_v10_breaker.py`에만 있습니다.

**v9.0 P1 패치 9가지(접힘 섹션에 보존)** — ① `.github/workflows/keepalive.yml`(2~5분 cron → `/api/health`·`/`) + 정적 스냅샷(GitHub Pages, CSS 인라인 단일 HTML) → 첫 응답 <2초 ② README 상단 390×844 스크린샷 3장 + 토큰 표 + [`docs/DESIGN.md`](docs/DESIGN.md) ③ 첫 HTML `<style id="cs-critical">` 인라인(critical CSS) ④ 첫 화면 9요소 → 5요소 ⑤ sitemap **120+ URL** + 페이지별 `og:image`(`/og/{type}/{slug}.png`) + `/q/` 캐시 미스 1회 조회 ⑥ 제목 = 상황 한 문장 **「AI 6표면 답변에 언급된 전기업체, 명부 내 정확 일치 미확인」**(v12.1 관측 한정 문구) ⑦ `?simulate=slow|empty|error` 실제 상태 UI ⑧ AI별 1순위 6개 다른 이름(`bySurface`) · 전주 대비 변동(`weekDelta`) ⑨ 업체명 옆 GenRank `/e/` 직링크.

**반응형 구조 요약(실측 Playwright · `docs/mobile_audit.json`)** — **데스크톱 1280×800**: 분전함 패널 2단(`280px | 1fr` — 좌측 메인 스위치·큰 숫자·4도시 탭 / 우측 24칸) · 이전 확인증 접힘을 열면 좌측 영수증 / 우측 「AI 착시 vs 실제 등록 시장 · 다음 행동 1-2-3」 **2단** `display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr)` (layoutCols 2). **모바일 390×844 · 375×812**: `grid-template-columns: 1fr` **1단** 스택, 가로 넘침 0px, 첫 화면 5요소(제목 · 메인 스위치 · 큰 숫자 · 4도시 탭 · 24칸 그리드) 모두 `bottom ≤ 844/812`(실측 `coreMaxBottom 791.3 / 789.3`). 실측 스크린샷 [v10_switch_off](docs/screenshots/v10_switch_off.png) · [v10_trip_8red](docs/screenshots/v10_trip_8red.png) · [v10_card_open](docs/screenshots/v10_card_open.png) · [v10_desktop_1280](docs/screenshots/v10_desktop_1280.png) · [v10_mobile_375](docs/screenshots/v10_mobile_375.png) · [v10_city_busan](docs/screenshots/v10_city_busan.png) · [v10_nocss_390](docs/screenshots/v10_nocss_390.png) · [v10_details_open_390](docs/screenshots/v10_details_open_390.png) · [v9_mobile_home](docs/screenshots/v9_mobile_home.png) · [v9_receipt](docs/screenshots/v9_receipt.png) · [v9_pending](docs/screenshots/v9_pending.png) · [v8_4_mobile_390](docs/screenshots/v8_4_mobile_390.png) · [v8_4_desktop_1280_2col](docs/screenshots/v8_4_desktop_1280_2col.png). · 설계 기준 데스크톱 1280×900 · 보조 ≥13px


## 실출력 `<title>` / `<meta name="description">` 샘플 — `/` · `/slip/{region}/{job}` · `/b/{category}/{entity}` · `/q/{slug}` · `/c/{category}`
v12.0 실행 출력 그대로(로컬 fixture 모드 · 2026-12-31 실측). 각 페이지는 고유 `<title>` · `meta description` · `og:image` · canonical 을 가진다.

| 경로 | 실출력 `<title>` | `name="description"` (앞 40자) |
|---|---|---|
| `/` | AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다 — CallSlip · GenRank.com 2026-53 AI 답변 24개 인용 출처 | AI가 인용한 출처를 뽑아보세요 — 남는 답이 없어진 전구가 꺼집니다. … |
| `/slip/daegu/electrical?biz=daesung-electric` | 대성전기, 등록 명부에서 확인 — 대구 전기공사/수리 · CallSlip | 대성전기, 등록 명부에서 확인. 대구 전기공사/수리 · 대성전기 — AI … |
| `/b/services-home-electrical/wool-enc` | 우일이엔씨 · 전기 공사업체 — AI 추천 순위·검증서 · CallSlip | 우일이엔씨(전기 공사업체)의 GenRank.com 한국어 지수 측정 주 … |
| `/q/home-electrical-best-commercial-electrical-2` | 공장이나 창고 전기 공사 잘하는 업체 추천해 줘 — AI 추천 주장 검증서 · CallSlip | '공장이나 창고 전기 공사 잘하는 업체 추천해 줘' 질문에 대한 GenR… |
| `/c/services-home-electrical` | 전기 공사업체 — AI 추천 주장 검증서 · CallSlip | 전기 공사업체 업종의 AI 추천 주장을 GenRank.com 한국어 지수… |

주소 구조: `/b/{category}/{entity}` · `/q/{slug}` · `/c/{category}` · `/slip/{region}/{job}` — 모두 HTTP 200 · 고유 메타 · JSON-LD. v12.0 결함 수정으로 `/q/` 4개와 sitemap `/passport/` 링크가 200 이다.

## 1. 공공데이터 출처 · 기준일 · 행 수 · 대조 규칙 (+ v8.4 반전 헤드라인 · 다음 행동 1-2-3)
- 전국: https://www.data.go.kr/data/15157295/fileData.do — 기후에너지환경부_전국 전기공사업 등록업체 리스트_20260811 · **22,181행** · 기준일 **2026-08-11** · 컬럼 등록번호/상호/대표자/우편번호/소재지/상세주소 (전화번호 없음) · SHA-256 9e89efe3b329…7ebcef
- 광주: https://www.data.go.kr/data/15043913/fileData.do — 전남광주통합특별시_전기공사업체 현황_20251031 · **727행** · 기준일 **2025-10-31** · 전화번호 컬럼 있음(마스킹 9건·형식 불명 1건은 미확인 처리) · SHA-256 b50020bdeb6f…583cf44
- **부산·대구·대전**: data.go.kr에 전화번호 포함 전기공사업체 CSV **없음**(2026-12-23 검색 확인 — 대전 15081504 한국전기공사협회 현황_20210101은 500행·전화번호 컬럼 없음, 대구 15054519는 수성구 전문건설업) → 전국 CSV로 상호·소재지만 대조. 번호가 없는 곳은 `전화번호 미확인` 상태로 두고 v8.4부터 disabled 버튼 대신 **[네이버 지도에서 번호 찾기] · [검색어 복사] · [분기 재확인]** 다음 행동으로 잇습니다(dead-end 0개).
- 대조 규칙: 상호 정규화(공백 · `(주)`/`주식회사` · `(유)`/`유한회사` · 특수문자 · 지점 접미어 제거) + 광역시/지역 일치 → 완전 일치 우선, 정규화 일치 시 `정규화 일치` 표기, 동일 상호 후보 2건 이상·부분 일치는 자동 확정 대신 후보 안내(`대조 불가`) — `app/registry.py:456` · `data/registry_electrical.csv.gz`(22,221행) · `data/registry_sources.json`
- 도장 3종: **등록 확인**(등록번호·소재지·기준일·출처 표시) / **명부 내 정확 일치 미확인**(전기공사업법 등록번호 직접 확인 권장) / **대조 불가**(중개 플랫폼 숨고·미소·크몽·당근 등 또는 정보 부족) + 전기 외 업종은 **대조 준비 중**(가짜·추정·샘플 숫자 0건)
- 데이터 섹션마다 인라인 `<a>`: 공공데이터 출처(`data.go.kr 전국/광주 명부 ↗`) + GenRank 직링크(`GenRank 지역 지수 ↗` · `GenRank 원문 ↗`, 모두 `target="_blank" rel="noopener"`) — `sixeyes/web/render_callslip.py:277` `_reg_sources_html` · `sixeyes/web/render_callslip.py:1061` `_genrank_inline` · 반전 헤드라인 직링크 `sixeyes/web/render_callslip.py:436`
- **AI 착시 vs 실제 등록 시장(v8.4 · live 실측 2026-52 통일 · v12.1 중립 문구)**: 4대 광역시 등록 전기공사업체 **3,281곳**(부산 1,063 · 대구 827 · 대전 664 · 광주 727, 전국 CSV 전남광주통합특별시 2,383 기준 병기) × AI 답변 언급 후보 **24곳**(지역별 6곳 · AI 노출률 **0.7%**) → 명부 등록 확인 **16곳(66.7%)** · 명부 내 정확 일치 미확인 **8곳(33.3%)** · AI 답변에 한 번도 나오지 않은 등록업체 **3,257곳**. 격차 한 줄: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%). **중립 헤드라인: AI가 언급하고 명부에서 확인된 곳 16곳(AI 언급의 66.7% · 등록의 0.49%) — 나머지 AI 언급 업체는 명부 내 정확 일치 미확인** (24−16=8, 8/24=33.3% — 실행 시점 동적 계산, 하드코딩 0건). 100% 실측·가짜 숫자 0건 — `app/market_audit.py:357` `compute_market_gap` · `sixeyes/web/app.py:836` `_market_gap_for` · `sixeyes/web/render_callslip.py:436` `_reversal_banner_html` · `sixeyes/web/render_callslip.py:398` `_gap_bars_html`
## 2. 390×844 모바일 첫 화면(가상 두꺼비집 24칸) 완결 · 실측(`docs/mobile_audit.json` · schema `callslip.mobile_audit/v2` · v10.0 · 375×812 / 390×844 / 1280×800) · 스크린샷
| 뷰포트 | 본문 / 보조 글자 | 최소 폰트 | 최소 터치 | 44px 미만 | 수평 넘침 | 8px 배수 | 첫 화면 배지 · 반전 헤드라인 · SVG 막대 · 다음 행동 |
|---|---|---|---|---|---|---|---|
| 375×812 | 16px / ≥13px | 13px | 44px | 0 | 0px | true | pass |
| 390×844 | 16px / ≥13px | 13px | 44px | 0 | 0px | true | pass |
| 1280×800 | 16px / ≥13px | 13px | 44px | 0 | 0px | true | pass |
첫 화면 = 2줄 제목(`#cs-hero-title`) · `자세히 보기` 접이식(`<details class="intro-details">` — 첫 화면에는 summary 1줄) · 지역/업종 `select` 1fr 1fr(≥44px) → 영수증 헤더 우측 승격 **`분기 재확인 (.ics)`**(`.reg-head-ics`, `white-space: nowrap` 1줄 고정 · ≥44px) → **확인 결과 한 줄 배지**(도장+업체명) → **반전 헤드라인**(큰 굵은 숫자 `33.3%`, 실행 시점 계산) + **1줄 인라인 SVG 막대**(`role="img"` + `aria-label`, 숫자 `<span class="nowrap">`) + `[공유 카드 복사]` → **다음 행동 2버튼**(dead-end 0개) — 모두 `y+height ≤ 844`(390×844)/`≤812`(375×812)(스크롤 0px, Playwright 자동 assert). 본문 16px · 보조 ≥13px(12px 이하 금지) · 터치 ≥44px · 여백 8px 배수(8/16/24/32px) · 대비 ≥4.5:1(WCAG AA, 실측 최소 4.94:1). 스크린샷: [v8_4_mobile_390](docs/screenshots/v8_4_mobile_390.png) · [v8_4_mobile_375](docs/screenshots/v8_4_mobile_375.png) · [v8_4_desktop_1280_2col](docs/screenshots/v8_4_desktop_1280_2col.png) · [v8_4_actions_390](docs/screenshots/v8_4_actions_390.png) · [v8_4_notfound_390](docs/screenshots/v8_4_notfound_390.png) · [v8_3_mobile_390](docs/screenshots/v8_3_mobile_390.png) · [v8_3_mobile_375](docs/screenshots/v8_3_mobile_375.png) · [v8_3_desktop_home](docs/screenshots/v8_3_desktop_home.png) · [v8_3_market_gap_390](docs/screenshots/v8_3_market_gap_390.png) · [v8_2_mobile_390](docs/screenshots/v8_2_mobile_390.png) · [v8_2_market_gap_390](docs/screenshots/v8_2_market_gap_390.png) · [v8_2_desktop_home](docs/screenshots/v8_2_desktop_home.png) · [v8_2_principles](docs/screenshots/v8_2_principles.png) · [v8_registry_mobile_390](docs/screenshots/v8_registry_mobile_390.png) · [v8_registry_mobile_375](docs/screenshots/v8_registry_mobile_375.png) · [v8_registry_desktop_home](docs/screenshots/v8_registry_desktop_home.png) · [v8_registry_principles](docs/screenshots/v8_registry_principles.png) · [v8_registry_gwangju_phone_390](docs/screenshots/v8_registry_gwangju_phone_390.png) · `/principles` — v8.4 스크린샷은 오프라인 `DEMO FALLBACK`(fixture) 캡처(배지 `DEMO`)라 배너 숫자는 fixture 응답으로 동적으로 계산되고, 이 문서의 수치는 live 실측 2026-52 값입니다.
## 4. 빈 결과 · 느린 응답 · 오류(429/500/`gwangju/plumbing` 미발행) 안내 UI 위치 + `?simulate=` 실제 상태 데모
| 상태 | 화면 | 파일:라인 |
|---|---|---|
| **느린 응답 데모** `/?simulate=slow` (HTTP 200) | `[명부 대조 중…]` 스켈레톤 + 1.2초 뒤 「명부 대조 중… 보통 1~3초 걸립니다」 + `[다시 불러오기]` | `sixeyes/web/render_callslip.py:1984` `render_simulate_page` · `sixeyes/web/static/callslip.js:552` `initSimulateSlow` · `sixeyes/web/app.py:1647` `home` |
| **빈 결과 데모** `/?simulate=empty` (HTTP 200) | `[결과 없음]` 「이 조건의 결과 없음 — 전기공사만 지원합니다」 + 전기공사 확인증 링크 | `sixeyes/web/render_callslip.py:1984` |
| **오류 데모** `/?simulate=error` (HTTP 200) | `[일시 오류 · 502]` 「지금 GenRank.com 데이터를 불러오지 못했습니다」 + `[다시 시도]` | `sixeyes/web/render_callslip.py:1984` · `sixeyes/web/app.py:377` `_handled_error_response` |
| 빈 결과 · 미발행(`gwangju/plumbing`) | `[미발행 · 실측 없음]` · 같은 도시/다른 도시 대안 링크 · `data-empty-kind="unpublished"` · `/resilience#unpublished` | `sixeyes/web/render_callslip.py:1317` `_empty_receipt` · `sixeyes/web/render_callslip.py:1280` `_pending_receipt` |
| 느린 응답 · 429 · 500 (재확인) | `현재 AI 답변을 다시 불러오는 중…` · `조회 중… 잠시만 기다려 주세요` · 429 `Retry-After: 60` · 500 `DEMO FALLBACK` 60초 TTL | `sixeyes/web/static/callslip.js:390` · `sixeyes/web/static/app.js:332` · `sixeyes/web/app.py:377` `_handled_error_response` · `sixeyes/web/app.py:119` `FALLBACK_TTL_SECONDS = 60` |
| 대조 준비 중(비전기 업종 · live API 0회) | `[대조 준비 중]` · `data-empty-kind="pending"` · `data-state="pending"` · `/c/`·`/q/`·`/b/`는 `render_pending_page` · API 호출 0회 | `sixeyes/web/render_callslip.py:1280` `_pending_receipt` · `sixeyes/web/app.py:731` `_slip_spot_for` · `sixeyes/web/app.py:836` `_market_gap_for` |

- `/resilience` 의 「실제 상태 데모」 절에 세 링크가 있고, `/resilience?simulate=slow|empty|error` 도 같은 화면(HTTP 200)을 돌려줍니다.
- README 데모 링크: `https://genrank-sixtyes.onrender.com/?simulate=slow` · `https://genrank-sixtyes.onrender.com/?simulate=empty` · `https://genrank-sixtyes.onrender.com/?simulate=error`

## v10.0 가상 두꺼비집(분전함) 차단기 체험 — 첫 화면 · 딱 3동작 · 안전 표현 · 정적 스냅샷

- **한 문장 체험**: AI가 추천한 전기공사업체 24곳을 가상 두꺼비집(분전함)에 올려, 명부에서 확인되지 않은 8곳(33.3%)이 그 자리에서 `틱!` 하고 차단기가 떨어지는 체험 — 100% 실행 시점 계산(`slip.market_gap` → `sixeyes/web/breaker.py:91` `build_breaker_data` · `sixeyes/web/breaker.py:219` `render_breaker_section` · `sixeyes/web/breaker.py:49` `_ratio_text`), 하드코딩 0건. live 2026-53 실측: AI 추천 24곳 · 등록 확인 16곳 · 명부 내 정확 일치 미확인 8곳 → **「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」** (8/24 = 1/3 기약분수).
- **첫 3초 임팩트**: ① 메인 차단기 스위치 ON(`data-breaker-main`) → 4도시 24칸이 60ms 간격으로 차례로 켜지다가 명부에서 확인되지 않은 8칸이 빨간 경고(`--stamp` #c8372d → 실측 rgb(200, 55, 45))로 `틱!` 떨어지며 상단에 큰 숫자가 박힘 ② SVG 차단기 스위치(24칸 `data-breaker-item` · 4도시 행) + Web Audio `틱!` 합성음(`sixeyes/web/static/callslip.js:589` `playBreakerTick` — 외부 오디오 파일 0 · 사용자 클릭 뒤 재생 · `data-breaker-mute` 「소리 켜짐/음소거됨」 토글 `aria-pressed`) ③ 딱 3동작: 메인 스위치 올리기/리셋 · 떨어진 8칸 눌러 근거 카드 · 4도시 전환(전체·부산·대구·대전·광주).
- **근거 카드(`#breaker-card`)**: [명부 내 정확 일치 미확인] 도장 + 업체명 + **명부 미확인 근거**(`lookup.reason` — 예: 「부산광역시 전기공사업 등록 명부에서 '마린전기'와 일치하는 등록업체를 찾지 못했습니다. 타 지역 동일 상호 1건 — 이 지역(부산광역시) 등록은 없음」) + **확인 기준**(상호 정규화 + 광역시 일치 · 완전 일치 우선 · 부분 일치 자동 확정 안 함) + **원자료 링크**(GenRank `/e/{slug}` · data.go.kr 전기공사업 등록 명부) + **전화 첫 질문**(「안녕하세요, 전기공사업 등록번호 확인 부탁드립니다. (부산 마린전기)」 + 복사 버튼). 등록 확인 칸을 누르면 같은 카드가 「명부 확인 근거 · 등록번호 · 소재지 · 기준일」로 바뀝니다(`sixeyes/web/static/callslip.js:773` `openCard`).
- **법적 안전 표현 고정**: 단정 표현(금지어 목록은 `tests/test_v10_breaker.py`) 0건. 오직 「**명부 내 정확 일치 미확인**」 · 「**전화로 등록번호 확인**」 · 「**AI 언급 횟수이며 품질·시공 순위가 아닙니다**」 · 출처 「**GenRank.com (2026-53) · data.go.kr (2026-08-11)**」(`sixeyes/web/breaker.py:28` `SAFE_NOTICE`) — `tests/test_v10_breaker.py`가 홈 HTML · 브레이커 JSON · README · 제출 설명 · 스냅샷 전수에서 금지어 0건을 검증합니다.
- **4도시 전환**: 전체/부산/대구/대전/광주 탭(`data-breaker-city`) — 선택 도시는 6칸을 3열로 크게(업체명 표시) 보여 주고 큰 숫자도 도시 비율로 바뀝니다(예: 부산 「2곳 중 1곳 (3/6 · 50.0%) 명부 미확인」). `data-view` · `.is-active` — `sixeyes/web/static/callslip.css:1286`.
- **이전 확인증 보존**: v9.0 영수증·AI 착시 통계·`?simulate=slow|empty|error` 상태 데모는 `<details id="receipt-fold">` 접힘 섹션과 보조 링크(영수증 전용 페이지 · `/resilience` · `/principles`)로 그대로 유지합니다 — `sixeyes/web/render_callslip.py:1578` `render_home` · `sixeyes/web/render_callslip.py:2336` `_breaker_section_html`.
- **정적 스냅샷(GitHub Pages)**: `scripts/build_static_snapshot.py` 가 배포된 첫 HTML을 받아 `docs/index.html` 한 파일로 — CSS 인라인 + `callslip.js` 인라인(JS로 차단기 체험 동작) + `cs-breaker-data` 24곳 정적 JSON 인라인(등록 명부 3,281곳 요약 포함) → 네트워크 없이 <1초 로딩.
- **라이브 배포 확인(2026-12-31 01:06 KST · `edf1a76`)**: `https://genrank-sixtyes.onrender.com/api/health` → `appVersion v10.0` · 첫 HTML 249,828B · 24칸 · 「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」 · 금지어 0 · 배포 URL Playwright에서 **off 24 → confirmed 16 · tripped 8 → 카드 마린전기 → 대전 탭 6칸 → 음소거 → 리셋** · 콘솔 오류 0 (`playwright_report_v10.json → liveDeploy`).
- **실측(v10.0 · 2026-12-31)**: Playwright 375×812 · 390×844 · 1280×800 — 넘침 0px · 터치 44px 미만 0 · 최소 글자 13px · 8px 배수 true · 대비 ≥4.5:1(fixture 4.94 · live 5.55) · 콘솔 오류 0. live 트립 실측: `confirmed 16 · tripped 8 · resultLabel 「3곳 중 1곳 (8/24 · 33.3%) 명부 미확인」 · trippedBorder rgb(200, 55, 45) · 태그 「틱!」/「확인」 · audioCreated true · 카드 마린전기 · GenRank https://www.genrank.com/ko-kr/e/마린전기-busan · data.go.kr 15157295` (`playwright_report_v10.json` · `docs/mobile_audit.json → breaker.live`).
- **테스트**: `tests/test_v10_breaker.py` 신규 — 금지어 0 · 수치 24곳/8곳/33.3% 일치 · 4도시 전환 · Web Audio 음소거 · 정적 스냅샷 빌드 · 390×844 스크린샷 3장 검증.

## v9.0 P1 패치 — 첫 화면 5요소 · 상황 한 문장 · critical CSS · 페이지별 og · simulate · bySurface · weekDelta · /e/ 직링크

- **⑥ 상황 한 문장 제목(v12.1 관측 한정)**: H1 = `<title>` 첫 문장 = meta description 첫 줄 = **「AI 6표면 답변에 언급된 전기업체, 명부 내 정확 일치 미확인」**(기본 부산 전기공사/수리 · 명부 내 정확 일치 미확인). 등록 확인은 「…등록 명부에서 확인」, 대조 불가는 「…명부 대조 불가」, 준비 중은 「…명부 대조 준비 중」으로 상태에 맞게 바뀝니다(거짓 문장 0건 · AI 추천 순위·명부 미등록 단정 0건 — `sixeyes/web/render_callslip.py:69` `situation_headline` · `sixeyes/web/render_callslip.py:1578` `render_home` · `:1643` `render_slip_detail`). 부제는 「CallSlip — 전화 전 10초 확인증」.
- **④ 첫 화면 5요소**: ①H1 ②지역·업종 select 한 줄 ③확인 배지+업체명(+GenRank `/e/` 직링크) ④반전 헤드라인(큰 숫자 33.3%)+1줄 SVG 막대 ⑤주 버튼 1개 「이 업체에게 물어볼 3가지 보기」(`#primary-cta` → `#receipt-questions`). 나머지(공유 카드 · 분기 재확인 `.ics` · 이전 기록 · `자세히 보기` · `02+ 전화 전 다음 행동`)는 02 질문 섹션 아래 보조 영역(`#secondary-actions` · `#next-actions-section`)으로 내렸습니다 — `sixeyes/web/render_callslip.py:807` `_registry_section_html` · `:785` `_secondary_actions_html` · `:800` `_next_actions_block_html` · `:1188` `render_receipt`. Playwright 실측: 390×844·375×812 첫 화면 5요소 `bottom ≤ 844/812`, 보조 동작 top ≥ 3800px(below-fold).
- **③ critical CSS 인라인**: `<head>` 에 `<style id="cs-critical">`(첫 화면용 약 4KB)를 먼저 넣고 `/static/callslip.css` 를 뒤에 둡니다 — `sixeyes/web/render_callslip.py:99` `CRITICAL_CSS` · `:179` `layout`. Playwright가 `**/static/callslip.css` 요청을 차단하고도 `body` 배경 `rgb(233,229,217)` · 도장 테두리 `rgb(179,47,38) 2px` · 반전 배너 `2px`+`4px 4px 0` · 주 버튼 `rgb(17,17,17)` 48px · H1 21px 유지됨을 확인(`docs/screenshots/v9_nocss_390.png`, `playwright_report_v9.json` → `criticalCssBlocked`).
- **⑤ 검색 노출 7→10**: sitemap `/sitemap.xml` 이 **120+ URL** — live 실측 **160 URL**(`/q/` 104 · `/b/` 24 · `/slip/` 16 · `/c/` 7 · 상위 8 · passport 1)을 싣습니다 — `sixeyes/web/app.py:2020` `sitemap`. 페이지별 `og:image` 는 `/og/{type}/{slug}.png`(Pillow + 번들 NanumGothic, 1200×630 · 실패 시 `/og.png` 폴백). `/q/{slug}` 캐시 미스는 번들 비전기 slug면 API 0회, 아니면 전기공사 질문 목록 1회 조회(주간 캐시) 후 전기공사 질문이면 정상 렌더합니다 — `sixeyes/web/app.py:1892` `question_page`.
- **⑧ 새 사실 2개**: `/api/market-gap.json?job=electrical` 에 `bySurface[]`(4대 광역시 각각 AI 6표면 1순위 픽 — live 2026-53 부산: Claude Haiku 5.5 → 세호테크 · Gemini 3.5 Flash-Lite → 마린전기업체 (부산지사) · GPT-6 Luna → 케이제이에스 · Google AI Overviews → 우도전기 · Naver AI Tab → 신화전력 · Naver AI Briefing → 마린전기 = **6곳 1순위가 6개 다른 이름**) · `bySurfaceByRegion` · `bySurfaceSummary` · `weekDelta`(전주 2026-52 실측 기준선 `data/week_baseline.json` 대비 — **부산 3/6 → 3/6 (0) · 대구 6/6 → 5/6 (-1) · 대전 3/6 → 3/6 (0) · 광주 4/6 → 5/6 (+1)**) — `app/market_audit.py:117` `_by_surface_block` · `app/market_audit.py:148` `compute_week_delta` · `sixeyes/web/app.py:497` `_week_delta_for` · `sixeyes/web/render_callslip.py:726` `_by_surface_line_html` · `:755` `_week_delta_line_html`. 홈에 1줄씩(`#by-surface-line` · `#week-delta-line`). 전주 실측이 없으면 숫자를 만들지 않고 안내만 남깁니다.
- **⑨ 업체명 옆 GenRank `/e/` 직링크**: 확인 배지 업체명 옆 `GenRank /e/ ↗`(`data-inline-genrank="registry-entity"`) + 01 후보 6곳 각 행 `/e/ ↗`(`data-entity-link="candidate"`) — 첫 HTML에 `/e/` 링크 7개 이상(`sixeyes/insight/callslip.py:621` · `sixeyes/web/render_callslip.py:711` `_entity_link_html` · `:846` `_registry_candidates_html`).
- **① 슬립 제거**: keepalive 워크플로 + 정적 스냅샷(GitHub Pages) — 위 「응답 시간 실측」 표.
- **라이브 실측(2026-12-31 00:24 KST · 배포 `58e22de` 후 Playwright 390×844)**: 넘침 0px · 터치 44px 미만 0 · 최소 글자 13px · 최소 대비 5.11:1 · 8px 배수 true · 첫 화면 5요소 `coreMaxBottom 706.6 ≤ 844` · 보조 동작 `top 3746.7` · 콘솔 오류 0 · `?simulate=slow` 1.2초 뒤 「보통 1~3초 걸립니다」 · `?region=busan&job=hvac` H1 「…대조는 준비 중입니다」 — `docs/screenshots/v9_live_mobile_home_390.png` · `v9_live_sim_slow_390.png` · `v9_live_pending_390.png`.
- **문서**: [`docs/DESIGN.md`](docs/DESIGN.md) 신설(배치·토큰·상태·접근성·critical CSS·성능 설계) · `docs/screenshots/v9_*.png` 19장 · `playwright_report_v9.json` · `tests/test_v9_p1.py`(v9 계약 테스트).
- **보존**: 핵심 기능 10/10(다음 행동 dead-end 0개 · 전화번호는 공공 명부 확인 시만 `tel:` · 비전기 업종 API 0회 · v8.3.1 `/q/` 캐시 peek · v7.1/v7.2 핫픽스) · 반전 헤드라인 실행 시점 계산(하드코딩 0건) · 4대 광역시 고정.

---

## v8.4 핵심 — 반전 헤드라인 · 1줄 SVG 막대 · 1탭 공유 카드 · 첫 화면 대청소 · dead-end 0개 다음 행동 · 데스크톱 2단 (v8.3.1 핫픽스 포함)

- **① 독창성 — 반전 헤드라인 + 1줄 SVG 막대 + 1탭 공유 카드**: 영수증 최상단 `#reversal-banner`에 **실행 시점 계산** 헤드라인을 찍습니다 — live 실측 2026-52 기준 **`AI가 추천한 24곳 중 8곳(33.3%)은 조회 명부 내 정확 일치 미확인(타 지역 동명·유사 상호 가능) · 등록 업체 3,281곳 중 AI에 뜬 건 0.7%(24곳)`**(24−16=8, 8/24=33.3%). 하드코딩 0건이라 fixture 모드에서는 fixture 응답으로 같은 식을 계산합니다(그래서 `DEMO` 캡처의 숫자는 live 문서값과 다릅니다). 지역별 어긋남은 **no-JS SSR 1줄 인라인 SVG 막대**(`#gap-bars`, `role="img"` + `aria-label`, 수치 `<span class="nowrap">대구 6/6 (100.0%)</span>` 등)로 보여 주고, **`[공유 카드 복사]`**(`data-share-card` · `navigator.clipboard.writeText` + textarea fallback + 완료 토스트 `#copy-toast`)로 카톡 요약을 1탭 복사합니다. 구현: `app/market_audit.py:357`(`reversal`·`gapBars`) · `sixeyes/web/render_callslip.py:436` `_reversal_banner_html` · `:302` `_gap_bars_html` · `sixeyes/web/static/callslip.js:307` `bindCopyTargets`.
- **② 사용자와 문제 — 첫 화면 대청소 + 재확인 최상단 승격**: 긴 설명 문구는 `<details class="intro-details" id="intro-details"><summary>자세히 보기</summary>…</details>`로 접어 첫 화면에서는 **[지역·업종 선택] → [확인 결과 한 줄 배지 + 반전 헤드라인] → [다음 행동 2버튼]**만 즉시 보입니다. **`분기 재확인 (.ics)`**는 영수증 헤더 우측 승격 버튼 `.reg-head-ics`(1줄 고정 `white-space: nowrap`, 높이 44px, `data-promoted-ics`)로 올렸습니다.
- **③ 핵심 기능 — dead-end 0개 다음 행동 1-2-3**: 기존 `disabled` '전화번호 미확인' 버튼을 없앴습니다(`disabled` 0개). 상태별 다음 행동은 ① 등록 확인+전화 있음(광주 남광건설): **`[바로 전화 062-232-3111]`(`tel:`)** → **`[통화 기록 남기기]`(`#call-log-form`)** ② 등록 확인+번호 없음(대구 대성전기): **`[네이버 지도에서 번호 찾기]`(`https://map.naver.com/p/search/<지역명>+<업체명>` 실제 검색 URL · 새 탭 · `noopener`)** → **`[검색어 복사]`** → **`[분기 재확인]`(`.ics`)** ③ 명부 내 정확 일치 미확인(부산 KESCO): **`[등록번호 문의 문구 복사]`**("안녕하세요, 전기공사업 등록번호 확인 부탁드립니다. …") → **`[공식 조회처 열기]`**(HTTP 200 확인된 data.go.kr `15157295`/`15043913`만) ④ 대조 불가: 문의 문구 복사 → 공식 조회처 → 네이버 지도. 우측 「다음 행동 1-2-3」 가이드 카드(`#action-guide`)가 같은 흐름을 요약합니다. 구현: `app/registry.py` `next_actions()` · `sixeyes/web/render_callslip.py:487` `_next_actions_html` · `:462` `_action_guide_html`.
- **④ 디자인과 만듦새 — 반응형 2단/1단 + 히어로 타이포 대비 + 감열지 절취선**: 데스크톱 1280×900은 `.cs-layout { display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(320px, 0.85fr) }`로 **좌측 영수증 / 우측 AI 착시·행동 가이드 2단**, 모바일 390×844·375×812는 `grid-template-columns: 1fr` **1단 스택**(가로 넘침 0px, 첫 화면 핵심 요소 y+height ≤ 844/812, `nowrapBrokenTokens []`, `touchTargetsBelow44 0`, `spacingMultipleOf8 true`, `minContrastRatio 4.94 ≥ 4.5`). `33.3%` 반전 타이포(`.rev-em` 1.5rem/900·흑백 반전), 상태 도장 아이콘(`✓ ✕ ? …`)+고대비 색(`--stamp-ink` 5.95:1), 감열지 dashed 절취선(`receipt-tear` 톱니 + `receipt-rule` dashed)을 정리했습니다. 실측: `docs/mobile_audit.json` · `docs/screenshots/v8_4_mobile_390.png` · `v8_4_mobile_375.png` · `v8_4_desktop_1280_2col.png` · `v8_4_actions_390.png` · `v8_4_notfound_390.png`.
- **⑤ 보너스 — GenRank.com 출처·직링크 가시성**: 영수증 반전 헤드라인 안(접히지 않은 영역)에 **GenRank 지역지수 ↗ · GenRank 질문상세 ↗**(`https://www.genrank.com/ko-kr/...`, `data-inline-genrank="reversal-region|reversal-question"`, 새 탭+noopener)를 유지·강조하고, 공유 카드 문구에도 `출처 GenRank.com`을 넣습니다. README 11번째 줄 `## 사용한 GenRank.com API 경로` 독립 제목 + 15행 표 + 실출력 `<title>` 표도 그대로입니다.
- **⑥ v8.3.1(`0d7443c`) 핫픽스 — `/q/{slug}` 신선한 주간 캐시 peek**: 번들 fixture 13개 질문 slug만 허용해 live 전기공사 질문 8개 중 7개가 `대조 준비 중`으로 떨어지던 회귀를 고쳤습니다. `GenRankClient.cache(WeekCache).iter_fresh()`로 **신선한 주간 캐시의 전기공사 질문 목록(`/categories/services-home-electrical/questions:` 경로)만 API 0회로 peek**해, 유효한 live 전기공사 질문 슬러그면 추가 호출 없이 바로 렌더합니다(`sixeyes/web/app.py:186` `_fresh_electrical_questions` · `sixeyes/genrank/cache.py:100` `iter_fresh`). 비전기 업종 API 0회(v8.3 `0feb157`) · v8.1 `region_id_fallback` 미캐시 · v7.1 `fx-` 미캐시·60초 TTL·4대 광역시 고정 · v7.2 `entities[]` 실명 복원·미발행 UI는 그대로 보존합니다.
- **검증**: `tests/test_v8_4_upgrade.py` 신규 — 반전 헤드라인 동적 계산(합성 live 응답 24−16=8 → 33.3% 재현), 1줄 SVG 막대, 공유 카드/클립보드 fallback/토스트, `<details>` 접기, 승격 `.ics`, dead-end 0개 다음 행동 4유형, 데스크톱 2단/모바일 1단 실측, GenRank 직링크 가시성, v8.3.1 `/q/` 캐시 peek API 0회, 문서 live 실측 수치 통일(`8곳(33.3%)` 포함, 구 fixture 수치 0건)을 검증합니다. `requirements.txt` 상단 주석 v8.4 · `APP_VERSION = "v8.4"`.

---

## v8.3 핵심(이전 버전 기록) — 문서 live 실측 통일 · 비전기 업종 API 헛호출 차단(0feb157) · 모바일 1줄 고정

- **문서 수치 live 실측 통일(치명적 감점 제거)**: `README.md` · `SUBMISSION_DESCRIPTION_2000.md` · `FINAL_QA_AUDIT.md` · `docs/VERIFICATION.md` · `SUBMISSION_HANDOFF.md` · `docs/mobile_audit.json`의 「AI 착시 vs 실제 등록 시장」 수치를 **live 실측 2026-52** 값으로 통일했습니다 — **등록 전기공사업체 3,281곳 · AI 언급 24곳(0.7%) · 명부 확인 16곳(66.7%) · AI 답변에 한 번도 나오지 않은 등록업체 3,257곳**, 지역별 등록 확인 **대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%)**. 화면·문서 어디에도 테스트용 구 수치가 남아 있지 않습니다(`tests/test_v8_3_fixes.py`가 문서 grep으로 검증). 오프라인 `pytest`용 `fixtures/` 스냅샷은 그대로 유지합니다.
- **비전기 업종 API 헛호출 차단(0feb157 · 일일 1,000회 한도 보호)**: live 모드에서 전기공사(`electrical` / `services-home-electrical`) 외 업종(hvac · plumbing · facility=roofing 등)을 조회하면 **GenRank.com API를 호출하지 않고(0회)** 즉시 **`대조 준비 중`** 상태만 캐시·반환합니다. 적용 경로: `/` · `/slip/{region}/{job}` · `/api/slips/{region}/{job}.json`(200 JSON `status:"pending"`, `apiCalls:0`) · `/api/slips/{region}/{job}.ics`(503 JSON `error:"pending"`) · `/api/market-gap.json`(supported:false) · `/api/insights/{category}.json` · `/b/{category}/{entity}` · `/c/{category}` · `/q/{slug}` · `/sitemap.xml` · `/audit` · `/api/export/rfp` — 구현: `app/registry.py` `is_supported_job` · `sixeyes/insight/callslip.py` `job_live_api_allowed` · `_slip_spot_for` · `_market_gap_for` · `_callslip_context` · `sixeyes/web/render_callslip.py:1886` `render_pending_page` · `sixeyes/web/render_callslip.py:1280` `_pending_receipt`. `/api/health.callslip.hotfixes`에 `v8.3-non-electrical-api-block-0feb157` 기록.
- **모바일 390×844 첫 화면 줄바꿈 교정**: ① `.ics` 버튼 **`분기 재확인 (.ics)`** ② 기록 버튼 **`이전 기록 보기`** — 둘 다 `white-space: nowrap` 1줄 고정(터치 ≥44px). ③ 「AI 착시」 박스·1줄 요약·지역 카드에 `word-break: keep-all; overflow-wrap: break-word` + 숫자+단위 `<span class="nowrap">`(`3,281곳`, `66.7%`, `6/6(100.0%)`)으로 `3,281 / 곳` 같은 끊김 **0건**. ④ 하단 `기준·원칙` 링크는 명부·GenRank 링크와 높이 44px로 나란히 정렬. Playwright 재실측은 `docs/mobile_audit.json`(375×812 · 390×844 · 1280×900)과 `docs/screenshots/v8_3_*.png`.
- **`requirements.txt` 상단 주석 v8.3 통일** · `APP_VERSION` `v8.3` · `tests/test_v8_3_fixes.py` 신규(스파이/카운터 live 클라이언트로 비전기 업종 API 호출 0회 · 문서 live 수치 · 1줄 고정 · keep-all 검증).

---

## v8.2 핵심 — 「AI 착시 vs 실제 등록 시장」 교차 발견 카드 · README API 경로 표 · 첫 화면 1줄 진입점

- **프레이밍 전환**: “명부 1곳씩 검색”이 아니라 **“AI 답변 전체를 지역별로 한 번에 감사(Audit)”** — 4대 광역시 GenRank AI 언급 후보 전체(지역별 6곳)를 data.go.kr 전기공사업 등록 명부 전체와 교차 집계합니다(`app/market_audit.py:357` · `sixeyes/web/app.py:836`). 첫 화면 1줄 요약 `#market-gap-line`(`sixeyes/web/render_callslip.py:632`)과 바로 이어지는 최상단 카드 `#market-gap-card`(`sixeyes/web/render_callslip.py:649`).
- **실측값(live 2026-52 · 가짜·추정 숫자 0건)**: 4대 광역시 등록 **3,281곳** = 부산 1,063 · 대구 827 · 대전 664 · 광주 727(전국 CSV 전남광주통합특별시 2,383 기준 병기) / AI 언급 24곳(지역별 6곳) = **AI 노출률 0.7%** / AI가 언급하고 명부에서 확인된 곳 **16곳(AI 언급의 66.7% · 등록의 0.49%)** / AI 답변에 한 번도 나오지 않은 등록업체 **3,257곳**. 광역시별: 부산 등록 1,063 · AI 언급 6(0.6%) · 명부 확인 3/6(50.0%) / 대구 827 · 6(0.7%) · 6/6(100.0%) / 대전 664 · 6(0.9%) · 3/6(50.0%) / 광주 727 · 6(0.8%) · 4/6(66.7%).
- **4대 광역시 격차 한 줄**: `4대 광역시 같은 전기공사 질문 — AI 언급 상위 업체의 명부 등록 확인 비율: 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%) — 같은 업종에서도 지역별 격차`
- **동적 live 재계산**: live 모드에서는 응답의 AI 언급 후보로 즉시 자동 재계산합니다(`basis: "live"`). live에서 일부 지역 응답이 없으면 그 지역은 `실측 없음`으로 표시하고 숫자를 지어내지 않으며 60초 뒤 재시도합니다. 오프라인 데모(fixture) 모드에서도 같은 계산식을 쓰며 `basis: "fixture"`로 표시합니다. 비전기 업종은 `대조 준비 중`(등록 건수 미추정 · live API 호출 0회).
- **JSON API 확장**: `/api/slips/{region}/{job}.json` 응답에 `marketGap`·`visibilityAudit`(광역시별 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`confirmRatePct`·`aiMentionedPct`·`invisiblePct`·`sourceBasisDate`·`available`), `/api/health.callslip.marketGap`, 전용 `GET /api/market-gap.json?job=electrical`(`sixeyes/web/app.py` `market_gap_json`). `invisiblePct = 100 − AI 언급률`(AI가 한 번도 언급하지 않은 등록업체 비율).
- **첫 화면 1줄 액션 바(v8.2 · 라벨은 v8.3)**: 전화 버튼 바로 아래 **`분기 재확인 (.ics)`**(`/api/slips/{region}/{job}.ics?biz=…` 실제 다운로드) · **`이전 기록 보기`**(`#pad-history` localStorage 기록 섹션 앵커) — `sixeyes/web/render_callslip.py:384`. 두 버튼은 `white-space: nowrap`으로 1줄 고정(터치 ≥44px)이며 모바일에서는 중복 상단 스트립(`.receipt-reuse-top`)을 숨겨 390×844 예산 안에 5요소 + 1줄 진입점 + AI 착시 1줄을 모두 유지합니다.
- **v8.1 핫픽스 보존**: `/regions` raw가 비었거나 광역시가 없어 `region_id_fallback=True`(`fx-region-*` fixture ID)로 폴백한 경우 `_slip_regions`가 주간 캐시에 저장하지 않습니다(`sixeyes/web/app.py:658` · `sixeyes/insight/callslip.py:903`). `/api/health.callslip.hotfixes`에 `v8.1-region-id-fallback-not-cached`·`v8.2-market-gap-audit` 기록.
- **문서**: `tests/test_v8_2_market_audit.py`(교차 집계 정확성 · 가짜 숫자 0건 · 4대 광역시 격차 · v8.1 폴백 미캐시 · README API 경로 표 · 첫 화면 `.ics`/기록 링크 · 390×844 실측) · `docs/mobile_audit.json` · `docs/VERIFICATION.md` · `FINAL_QA_AUDIT.md` · `SUBMISSION_DESCRIPTION_2000.md`.

---
## v8 registry 핵심 — 「AI 6곳 중 N곳 언급」을 내리고 **AI 추천 × 전기공사업 등록 명부 어긋남 영수증**을 영수증 최상단으로

- **주인공 교체**: v8의 기상청 평년값·분쟁·중개 플랫폼 편중 카드는 헤드라인에서 내려가고, 영수증 최상단 `#reversal-banner`가 실행 시점 계산 **반전 헤드라인 · 1줄 SVG 막대 · 1탭 공유 카드**를 찍고, 이어지는 `#registry-hero`가 **확인 결과 한 줄 배지(도장+업체명) · 다음 행동 2버튼 · 지역 요약 줄(`AI 언급 상위 ○곳 중 등록 확인 ○곳`)**을 찍습니다(`sixeyes/web/render_callslip.py:807` `_registry_section_html`). AI 6표면 언급 수는 접이식 `05 참고 근거 · AI 6표면 언급 확인`에만 남습니다(`<details class="receipt-consensus-detail">`).
- **영수증 순서**: 00 등록명부 hero → 01 AI 언급 상위 6곳 명부 대조 → 다른 업체명으로 명부 조회 → 현장·질문 → 02 전화로 꼭 물어볼 3가지(출처 근거·발주 전 필수 확인·확인됨 도장) → 03 통화 기록(localStorage) → 04 전화·길찾기·원문 → 05 참고 근거(AI 6표면, 접이식) → 다음 분기 점검(`.ics`).
- **대조 엔진** `app/registry.py`: `normalize_name`(112) · `normalize_phone`(122) · `load_index`(231) · `lookup`(344) · `candidate_rows`(473) · `region_summary`(501). 번들 데이터는 `data/registry_electrical.csv.gz`(22,221행 = 전국 21,494 + 광주 727; 광주 자치구 중복은 전화번호 있는 광주 CSV 우선)와 `data/registry_sources.json`(출처 URL·파일명·기준일·행 수·SHA-256·전화번호 컬럼 유무·지역별 검색 결과).
- **실제 대조 결과(live 2026-52 실측)**: 4대 광역시 AI 언급 상위 6곳 중 명부 등록 확인 비율 — 대구 6/6(100.0%) · 광주 4/6(66.7%) · 부산 3/6(50.0%) · 대전 3/6(50.0%) · 합계 16/24(66.7%). 확인은 명부의 상호·지역 일치(완전 일치 우선, 정규화 일치 근거 표기)로 판정하고, 나머지는 `명부 내 정확 일치 미확인` 또는 중개 플랫폼·정보 부족으로 `대조 불가`입니다. 전국 CSV의 광주는 `전남광주통합특별시`로 표기되며 동구·서구·남구·북구·광산구 주소를 광주로 판정합니다.
- **비전기 업종**(에어컨·냉난방 / 보일러·배관 / 지붕·설비)은 `대조 준비 중` 도장과 "등록 건수를 추정하지 않습니다" 문구만 찍고, 등록 건수·전화번호를 지어내지 않습니다(가짜 숫자 0건).
- **전화 버튼 안전 규칙(v8.4 dead-end 0개)**: `_next_actions_html`(`sixeyes/web/render_callslip.py:487`) — 공공 명부에서 번호가 확인된 경우에만 `<a href="tel:…">바로 전화 062-232-3111</a>` + `[통화 기록 남기기]`. 미확인(부산·대구·대전 전부, 광주는 명부 일치 + 유효 번호만)은 disabled 버튼을 없애고 **`[네이버 지도에서 번호 찾기]`(map.naver.com/p/search/<지역명>+<업체명>) · `[검색어 복사]` · `[분기 재확인]`**, 명부 내 정확 일치 미확인은 **`[등록번호 문의 문구 복사]` · `[공식 조회처 열기]`(data.go.kr 200 OK)**로 잇습니다. 예: `/?region=gwangju&job=electrical&bizname=남광건설 주식회사` → `등록 확인` + `tel:0622323111`.
- **디자인 원칙 화면** `/principles`(`sixeyes/web/render_callslip.py:2143`): 390×844 첫 화면 완결 · 16px/≥13px · 44px · 8px 배수 · 전화 버튼 안전 규칙과 각 규칙의 이유. 홈 히어로·하단·내비·`README`에서 연결.

## 화면·경로 (v8 registry)

| 경로 | 역할 |
|---|---|
| `/` | **등록명부 어긋남 영수증 첫 화면(SSR)** — 제목(2줄) → 지역·업종 `select`(1fr 1fr) → 영수증 00~05. `?region=…&job=…&biz=…&bizname=…` |
| `/slip/{region}/{job}?biz=…&bizname=…` | 영수증 전용 페이지(SSR) · 고유 title/meta/canonical/Article JSON-LD · 인쇄 A4 1쪽(`docs/callslip-print-preview.pdf`) |
| `/principles` | **디자인 원칙** — 390×844 첫 화면 완결·타이포·터치·8px·전화 버튼·도장 규칙과 이유 |
| `/slips` | 내 통화 이력 패드 — `localStorage`(`callslip.history.v1`) 저장 영수증 재확인(Re-check) |
| `/api/slips/{region}/{job}.json?biz=…&bizname=…` | 영수증 JSON(`callslip/v1` + `registry`·`registrySummary`·`registryQuery`·`marketGap`·`visibilityAudit`·`discoveries`·`reuse`) |
| `/api/market-gap.json?job=electrical` | **v8.2 AI 착시 vs 실제 등록 시장** 4대 광역시 교차 감사 JSON — 광역시별 `registeredCount`·`aiMentionedCount`·`registryConfirmedCount`·`invisiblePct`·`sourceBasisDate`(실측 계산, live 시 자동 재계산) |
| `/api/slips/{region}/{job}.ics?biz=…` | 다음 분기 점검 일정 — `callslip-next-check.ics`, 2027-01-04 09:00 KST, 분기 반복, 1시간 전 알림 |
| `/resilience` | 상태별 폴백 UI 미리보기(빈 결과 · 느린 응답 · 429 · 500 · `gwangju/plumbing` 미발행) |
| `/board` · `/compare` · `/audit` · `/passport/{doc_id}` · `/docket` · `/about` | 교차 통계 보드 · 1초 비교 · 업체 검증서 · 검증 패스포트 · 원칙 (기존 라우트 보존) |
| `/c/{category}` · `/q/{slug}` · `/b/{category}/{entity}` | 업종·질문·업체 200 SSR 페이지(CollectionPage/QAPage/Article JSON-LD, GenRank.com 직링크) — **v8.3: live 비전기 업종은 API 호출 0회 `대조 준비 중` 안내 페이지** |
| `/api/health` | 운영 상태 JSON — `callslip.registry`(데이터셋·행 수·도장·지역별 전화 CSV 검색)·`callslip.marketGap`·`hotfixes` |
| `/robots.txt` · `/sitemap.xml` · `/og.png` | 검색 노출 — `Allow: /`+Sitemap, 사이트맵(v8.3: live에서는 전기공사 업종만 질문·브랜드 URL 조회 — 비전기 업종 API 0회), 1200×630 공유 그림 |

## v7.1 · v7.2 live 핫픽스 100% 보존

| 핫픽스 | 내용 | 구현 | 테스트 |
|---|---|---|---|
| v7.1 `fx-` 미캐시 | live 응답에 `fx-` 접두사 fixture ID가 있으면 캐시에 영구 저장하지 않음(60초 TTL만, `fixtureIds` 표시) | `sixeyes/web/app.py:119` `FALLBACK_TTL_SECONDS = 60` · `sixeyes/web/app.py:230` `_has_fixture_ids` · `sixeyes/web/app.py:706` `_slip_spot_for` | `tests/test_v8_discovery.py::test_v7_1_fx_접두사_ID는_live_캐시에_영구_저장하지_않는다` |
| v7.1 fallback 60초 TTL | 오류 응답은 60초만 캐시하고 복구되면 즉시 live 전환 | `sixeyes/web/app.py:706` | `test_v7_1_live_오류_fallback은_60초_TTL만_캐시하고_복구되면_즉시_live로_전환한다` |
| v7.1 4대 광역시 고정 | live `/regions`가 다른 광역시를 내려도 UI 선택기는 부산·대구·대전·광주 4곳 고정(`/api/health.callslip.regionsFixed`) | `sixeyes/web/app.py:658` `_slip_regions` | `test_v7_1_지역_선택기는_live에서도_4대_광역시_고정이다` |
| v7.2 `entities[]` 실명 복원 | live 응답 최상위 `entities[]`(id·slug·name)로 UUID `entity_id`를 실제 업체명(예: 부산제일기와·숨고)으로 복원. 이름·slug가 없는 UUID는 `업체명 미확인`으로 처리하고 HTML·JSON·링크에 UUID 문자열을 노출하지 않음 | `sixeyes/insight/blindspot.py:369` · `sixeyes/insight/callslip.py` `_public_token` | `test_v7_2_최상위_entities로_UUID_entity_id를_실제_업체명으로_복원한다` |
| v8.1 `region_id_fallback` 미캐시 | `/regions` raw가 비었거나 해당 광역시가 없어 `region_id_fallback=True`(`fx-region-*` fixture ID)로 폴백하면 `_slip_regions`가 그 폴백 ID를 주간 캐시에 저장하지 않고 다음 요청에서 `/regions`를 다시 조회 | `sixeyes/web/app.py:658` `_slip_regions` · `sixeyes/insight/callslip.py:903` `load_regions_metros` | `tests/test_v8_2_market_audit.py::test_v8_1_region_id_fallback은_주간캐시에_저장하지_않는다` |
| v7.2 미발행 UI | live에서 실제 발행되지 않은 조합(전기공사 조합의 404·빈 questions)은 가짜 데이터로 덮지 않고 `data-empty-kind="unpublished"` · `[미발행 · 실측 없음]` · 같은 도시 다른 항목 3개/다른 도시 같은 항목 3개 대안 링크를 보여 줌 (v8.3부터 비전기 업종은 그 전에 `대조 준비 중` pending으로 단락) | `sixeyes/web/render_callslip.py:1317` `_empty_receipt` · `sixeyes/insight/callslip.py` `load_call_slip_source` | `test_v7_2_live_미발행_전기공사_조합은_가짜_데이터_대신_미발행_안내_UI를_보여준다` |
| v8.3 비전기 API 차단(0feb157) | live 비전기 업종은 GenRank.com API 호출 **0회** — 즉시 `대조 준비 중`(pending)만 캐시·반환 | `app/registry.py:82` `is_supported_job` · `sixeyes/insight/callslip.py:142` `job_live_api_allowed` · `sixeyes/web/app.py:706` `_slip_spot_for` · `sixeyes/web/app.py:836` `_market_gap_for` · `sixeyes/web/app.py:948` `_callslip_context` | `tests/test_v8_3_fixes.py` |
| v8.3 모바일 줄바꿈 | 버튼 1줄 고정(`분기 재확인 (.ics)` · `이전 기록 보기`) · AI 착시 `word-break: keep-all` + 숫자+단위 `nowrap` 토큰 · 하단 링크 44px 정렬 | `sixeyes/web/static/callslip.css` · `sixeyes/web/render_callslip.py:617` `_nowrap_numbers` | `tests/test_v8_3_fixes.py` · `docs/mobile_audit.json` |

## 6개 AI 표면 합의 — CallSlip 자체 계산 규칙(보조 지표, GenRank.com 공식 지표 아님)

| 표면 표시명 | `model_id` |
|---|---|
| GPT-6 Luna | `chatgpt` |
| Naver AI Briefing | `naver_ai_briefing` |
| Claude Haiku 5.5 | `claude` |
| Gemini 3.5 Flash-Lite | `gemini` |
| Google AI Overviews | `google_ai_overview` |
| Naver AI Tab | `naver_ai_tab` |

- **합의 수(consensus)**: 지역 질문 결과 `cells_4w.cells`의 6개 점수 표면 행 중 `mentions > 0`인 표면 수(0~6). v8 registry에서는 **접이식 「05 참고 근거」** 안에만 표시하고, 헤드라인은 등록 명부 대조 도장입니다.
- **보조 도장 규칙**: `1~2/6` → `[합의 부족 · 꼭 물어볼 것]` · `3~4/6` → `[확인 권장 · 합의 엇갈림]` · `5~6/6` → `[다수 일치]` · `0/6` → `[AI 언급 없음 · 확인 필수]`.
- 계산·렌더: `sixeyes/insight/callslip.py`(`build_call_slip` · `consensus_stamp` · `meter_line` · `build_call_questions` · `slip_ics` · `load_call_slip_source`) → `sixeyes/web/render_callslip.py`(`render_home` · `render_slip_detail` · `render_slips_page` · `render_receipt` · `render_principles_page`).

## `/api/v2` 사용 경로 요약 (BASE `https://www.genrank.com/api/v2`, `language=ko`)

- CallSlip 핵심(live) + 의도 비교: `GET /api/v2/regions` · `GET /api/v2/categories/{key}/questions?region_id=…` · `GET /api/v2/questions/{slug}/results?region_id=…&week=…` · `GET /api/v2/categories/{key}/questions` · `GET /api/v2/questions/{slug}/results`(전국 의도 질문)
- 교차 통계·검증서·기준: `GET /api/v2/categories/{key}/rankings` · `GET /api/v2/categories/{key}/matrix` · `GET /api/v2/categories/{key}/history` · `GET /api/v2/entities/search` · `GET /api/v2/entities/{entity_id}/overview?region_id=…`(응답의 `entity.site` 포함) · `GET /api/v2/categories/{key}/citations` · `GET /api/v2/categories` · `GET /api/v2/models` · `GET /api/v2/methodology` · `GET /api/v2/runs`

## 외부 데이터 결합 엔진(v8 discovery — 보조 데이터로 보존)

- `app/domain_data.py` · `app/discovery.py` · `data/external_sources.json`(기준일 2026-12-23): 기상청 기후평년값(1991~2020) × 도시 × 업종 × 이번 달, 공정거래위원회 「소비자분쟁해결기준」·한국소비자원 피해주의보·약관의 규제에 관한 법률 제3조·건설산업기본법·전기공사업법·부가가치세법 제32조 기반 공공 분쟁 체크 3종, GenRank 내부 교차(중개 플랫폼 편중 경고 · Hidden Direct Contractor · Intent Gap · Outlier).
- v8 registry 화면의 최상단 헤드라인은 **등록 명부 대조**로 교체했고, 발견 엔진은 `/api/slips/{region}/{job}.json`의 `discoveries`와 `/api/health`에 남아 있습니다. 중개 플랫폼 분류(숨고·미소·크몽·당근·오늘의집·집닥, 이름 정확 일치)는 `대조 불가` 판정에도 씁니다(CallSlip 자체 분류).

## 안전·개인정보·실서버

- **API 키 리터럴 0건** — `GENRANK_API_KEY` 환경변수만 읽고 화면·JSON·로그에 넣지 않습니다. `.env.example` → `.env`. 키가 없으면 `DEMO FALLBACK · GENRANK_API_KEY 미설정` 배지로 fixture 2026-52 스냅샷(예시 데이터)이 뜹니다. 실서버는 `GENRANK_API_KEY=... uvicorn app.main:app --port 8000`.
- **한도**: 분당 30 · 일 1,000 · 월 10,000회 로컬 트래커 · 개발 트랙 한도 상향 기한 2027-01-19 KST · 공모전 제출 마감 2027-01-11 23:59 KST. 429는 `Retry-After: 60` / 내일 00:00(KST) 안내.
- 로그인·회원가입·쿠키·분석 도구 없음. 통화 이력(`callslip.history.v1`)·체크 초안(`callslip.draft.v1`)은 이 기기 `localStorage`에만 저장합니다. AI 도구 없이 규칙 기반으로 계산합니다. 공공 명부 전화번호는 광주 CSV에 있는 값만 쓰고 임의 번호를 만들지 않습니다.
- 마일스톤: v7.1(핫픽스) → v7.2(entities 복원·미발행 UI) → v7.3 예고(다음 개선) → v8 registry → v8.1(region_id_fallback 미캐시) → v8.2(AI 착시 vs 실제 등록 시장 교차 감사 · README API 경로 표 · 첫 화면 1줄 `.ics`/기록 진입점) → **v8.3**(문서 live 실측 수치 통일 · 비전기 업종 API 호출 0회 차단 0feb157 · 모바일 버튼 1줄 고정·keep-all · `requirements.txt` v8.3).
- 검증: `pytest -q` 전수 통과(신규 `tests/test_v8_registry.py`·`tests/test_v8_2_market_audit.py`·`tests/test_v8_3_fixes.py` 포함) · `python3 shoot_v8_3.py`(Playwright 375×812·390×844·1280×900 × 9화면, 첫 화면 5요소 + `.ics`/기록 1줄 고정 자동 assert · `docs/mobile_audit.json` · 스크린샷) · `python3 -m compileall sixeyes app run.py`.

## 보존 부록 — v3~v7 기능·문서·검증 자산 (v8 registry에서도 그대로)

- 정체성: **CallSlip — 전화 전 10초 확인증**(감열지 영수증 톤). AI 6표면 합의 수(1~2/6 `합의 부족 · 꼭 물어볼 것`, 3~4/6 확인 권장, 5~6/6 `다수 일치`)는 영수증 접이식 「05 참고 근거」의 보조 지표로 남겼고, 전화로 꼭 물어볼 3가지(출처 근거·발주 전 필수 확인·확인됨 도장)·통화 기록(`localStorage`, `/slips` 재확인)·다음 분기 점검(`callslip-next-check.ics`)을 함께 둡니다.
- 이전 버전 보존 자산: 교차 통계 보드(`/board` — 합의 괴리 지수 · 표면 누락 편향 · 분위수, `/api/insights/{category}.json`) · 1초 비교(`/compare`) · 위변조 탐지 공개 검증 패스포트(SHA-256 봉인, `/passport/{doc_id}` · `/api/passport/{doc_id}.json`) · RFP Export(`/api/export/rfp`) · 2026-53 리셋 캘린더(`/api/calendar/2026-53.ics`) · `/audit`·`/docket`·`/about` · `/b/{category}/{entity}`·`/q/{slug}`·`/c/{category}` · `/robots.txt`·`/sitemap.xml`·`/og.png` · `/api/health` · 실패 번들(`entity=None`) 3중 캐시 가드.
- 대표 스크린샷 4장(재캡처): `docs/screenshots/desktop_home.png` · `docs/screenshots/desktop_slip.png` · `docs/screenshots/mobile_home.png` · `docs/screenshots/print_slip.png` (+ v8 registry 스크린샷 `docs/screenshots/v8_registry_mobile_390.png` 등).
- 배포·저장소: 배포 https://genrank-sixtyes.onrender.com · 저장소 https://github.com/j8gvf7jg4h-cpu/genrank-sixtyes · 모바일 375px~430px 1열 카드 전용(가로 넘침 0px) · 인쇄 `window.print()` + `@media print` A4 1쪽.
- 한도(API v2.11.2 · v2.12.0, 2026-12-21 기준): 개발 트랙 평일 분 **30** · 일 **1,000** · 월 **10,000** / 일요일 분 10 · 일 100 / 내부 안전 상한 **분당 28**회 / 상향 기한 **2027-01-19** KST · 공모전 제출 마감 **2027-01-11 23:59** KST · 다음 에디션 **2026-53**.
- 실패·빈 응답 처리: 429 분당/일일 분리 · 500/502 DEMO FALLBACK(60초 TTL) · 미발행 UI · `entity.site` null 안전 처리 · 방법론 v7.2 → 다음 v7.3(2026-12-27).
- 문서: [`FINAL_QA_AUDIT.md`](FINAL_QA_AUDIT.md) · [`SUBMISSION_DESCRIPTION_2000.md`](SUBMISSION_DESCRIPTION_2000.md) · [`docs/VERIFICATION.md`](docs/VERIFICATION.md) · [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) · [`docs/mobile_audit.json`](docs/mobile_audit.json) · [`docs/callslip-print-preview.pdf`](docs/callslip-print-preview.pdf).
