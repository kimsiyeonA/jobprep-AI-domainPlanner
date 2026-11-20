# 취업준비 플래너 — 공공기관 채용 Agent

공공기관 채용 공고를 **내 조건으로 찾고**, 공고마다 지원 자격 · 기관 사업 · 직무 역량을 근거로 **맞는지 판정**한 뒤, 마감일에서 거꾸로 계산한 **지원 계획**과 자소서 · 면접 준비까지 이어 주는 서비스입니다.

- 메인 Agent(LangGraph)가 외부 API Tool 3개를 계획 · 호출 · 재계획하고, 판정은 코드가, 설명은 모델이 합니다.
- 로깅 Agent 가 실행마다 단계 · Tool 호출 · 재계획을 기록하고, 화면에서 실행 순서대로 볼 수 있습니다.
- 심화: **F3023 캘린더 연동 Tool** — 일정 조회 · 등록 Tool 을 로컬 저장소 구현체로 먼저 만들고 Google Calendar 로 교체.

| 문서 | 내용 |
|---|---|
| [요구사항 정의서](docs/요구사항_정의서.md) | 도메인 · 조건 충족 근거 · F3001~F3023 표 · 기획 검증 |
| [Agent 설계](docs/Agent_설계.md) | 단계별 입출력 · 재계획 조건 · 이벤트 흐름 · Memory · LLM 호출 조건 |
| [Tool 정의서](docs/Tool_정의서.md) | Tool 별 입력 · 출력 · 실패 코드 · 등록 방법 |
| [API 명세서](docs/API_명세서.md) | 백엔드 경로 · 요청/응답 · 계획 · 실행 로그 API |
| [검증 결과](docs/검증_결과.md) | 확인 항목별 결과 · 대표 시나리오 · 점검 목록 |
| [실행 로그 샘플](docs/실행로그_샘플/) | 대표 요청 · 재계획 사례 전체 로그 |
| [셀프 체크리스트](docs/셀프_체크리스트_취업준비플래너.xlsx) | 명세 4.9 · 6장 — 항목별 결과 · 증빙 |
| [배포 가이드](docs/배포_가이드.md) | Netlify(화면) + Render(백엔드) + Neon(DB) — 무료 · 카드 없이 |
| [기획 기록](docs/기획/) | 도메인 확정 · 기획 체크리스트 · 대표 시나리오 추적 (11/18 ~ 11/20) |

---

## 1. 실행 방법

필요한 것: Python 3.11+ · Node.js 18+ · (선택) SSAFY GMS 키 · Google Cloud OAuth 클라이언트

```bash
# 0) 키 파일 — 프로젝트 맨 위(이 README 옆)에 .env (2장 참고). git 에 올리지 않는다.

# 1) 백엔드 — 반드시 backend 폴더에서 실행 (app 모듈 기준)
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
#   → http://localhost:8000/docs (API 문서)

# 2) 프론트엔드 — 새 터미널
cd frontend
npm install
echo VITE_USE_MOCK=false > .env   # 없으면 화면이 목업 데이터로만 동작
npm run dev
#   → http://localhost:5173
```

- 화면은 `/api` 를 Vite 프록시로 8000 에 넘깁니다 (로그인 쿠키가 화면 주소에 붙도록).
- Google 설정 없이 내 PC 에서 써 보려면 `.env` 에 `DEV_USER=me` — 로그인 없이 그 사용자로 동작합니다. **배포 서버에서는 비워 두세요.**
- DB 는 `backend/data/app.db` (SQLite, 자동 생성). 비우려면 서버를 끄고 파일을 지우면 됩니다.

확인 명령 (backend 폴더):

```bash
python -m pytest -q                       # 단위 테스트 (실제 API 를 부르지 않음)
python scripts/run_agent.py --events      # 대표 · 재계획 시나리오를 실제 API 로 (GMS: --gms)
python scripts/print_graph.py             # Agent 그래프 구조
python scripts/export_run_logs.py         # 최근 실행 로그 → docs/실행로그_샘플/
python scripts/live_check_postings.py     # Tool 별 실제 API 확인 (institution · competencies 도 있음)
```


## 2. API 키 발급 · 설정

`.env` (프로젝트 맨 위 또는 `backend/.env`):

```dotenv
# 공공데이터포털 — API(활용신청)마다 키가 따로 나옵니다. 'Decoding' 키를 넣습니다.
RECRUITMENT_KEY=          # 재정경제부_공공기관 채용정보 조회서비스
BIZ_KEY=                  # 재정경제부_공공기관 사업정보 조회서비스
# 고용24
WORK24_KEY=               # 표준직무기술서 OPEN API 인증키
# SSAFY GMS (없으면 규칙 대역으로 동작)
GMS_API_KEY=
LLM_MODEL=gpt-5.4-nano
# Google 로그인 · 캘린더 (없으면 DEV_USER 로)
GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=
GOOGLE_REDIRECT_URI=http://localhost:5173/api/auth/google/callback
FRONTEND_URL=http://localhost:5173
DEV_USER=
CALENDAR_PROVIDER=auto    # 일정 Tool 구현체: auto · local · google
COOKIE_SECURE=false       # https 배포에서는 true
```

| 키 | 발급 절차 요약 |
|---|---|
| `RECRUITMENT_KEY` · `BIZ_KEY` | [공공데이터포털](https://www.data.go.kr) 로그인 → 데이터 이름 검색 → [활용신청] (보통 자동 승인) → 마이페이지 › 개발계정에서 **각 API 의 Decoding 키**. 같은 키로 다른 API 를 부르면 401 |
| `WORK24_KEY` | [고용24](https://www.work24.go.kr) › 오픈API › 표준직무기술서 신청 → 승인 후 인증키 |
| `GMS_API_KEY` | [SSAFY GMS](https://gms.ssafy.io/web/) 에서 발급 |
| `GOOGLE_CLIENT_ID/SECRET` | 아래 2-1 |

### 2-1. Google 로그인 · 캘린더 (F3023)

1. [Google Cloud 콘솔](https://console.cloud.google.com) → 프로젝트 만들기 → **API 및 서비스 › 라이브러리 › Google Calendar API 사용**.
2. **Google 인증 플랫폼(OAuth 동의 화면)** → 외부 · 앱 이름 · 지원 이메일. 범위(scope)에 `openid` `email` `profile` `…/auth/calendar.events` `…/auth/calendar.app.created`.
3. **대상 › 테스트 사용자**에 로그인할 Google 계정을 추가 (게시 전에는 여기 없는 계정이 `403 access_denied`).
4. **클라이언트 › 웹 애플리케이션** 만들기 → 승인된 리디렉션 URI: `http://localhost:5173/api/auth/google/callback` (배포 시 배포 주소로 하나 더).
5. 클라이언트 ID · 보안 비밀을 `.env` 에 → 서버 다시 시작 → 화면 [Google 로 로그인]. 동의 화면에서 캘린더를 빼면 로그인만 되고 캘린더는 '연결 안 됨'.

## 3. 기능

### 3-1. 필수 (F3001 ~ F3019)

| 영역 | 기능 |
|---|---|
| Tool (F3001~F3004) | `search_job_postings`(채용정보) · `get_institution_info`(기관 사업) · `get_job_competencies`(고용24 직무 역량). 레지스트리에 이름 · 설명 · 입력 스키마로 등록, 실패는 `ok:false` + 실패 코드 |
| 메인 Agent (F3005~F3011) | 조건 분석 → Tool 선택(모델) → 후보 조회 → 코드로 거르기 → (0건이면 **먼저 묻고** 고른 조건만 하나씩 넓히는 재계획, 상한 3) → 근거 보강(앞 결과 → 뒤 입력) → 항목별 판정 → 설명 → 응답. 판정표 · 근거 Tool 결과 · 제외 사유 표시. 결과 화면 필터에서 바꾼 조건만 갱신해 다시 찾음(F3010) |
| 로깅 (F3012~F3014) | EventBus 발행 → 로깅 Agent 가 SQLite 에 실행 단위로 저장. 목록 · 상세(순서대로) · 삭제, 수정 API 없음 |
| 계획 (F3015~F3016) | 마감에서 거꾸로 계산한 단계 · 생성 일시 저장, 겹치는 계획은 저장하고 알림, 캘린더 · 간트 · 편집 · 삭제 |
| 서버 · 화면 (F3017~F3019) | FastAPI(대화 · 계획 · 로그 API 분리) · Vue 3. 진행 단계 칩 · 재계획 안내 · 실행 로그 화면 · 찾는 중 표시 · 키 누락/실패 안내 · 서비스 상태 |

### 3-2. 심화 — F3023 캘린더 연동 Tool

- `list_schedule(start, end, exclude_plan_id)` · `register_schedule(plan_id)` 를 레지스트리에 등록. **등록은 계획 id 하나만** 받고 제목 · 날짜는 서버가 저장소에서 읽습니다.
- 구현체 둘: **로컬 저장소**(등록 일정 + 할 일)로 먼저 확인 → **Google Calendar API** 로 교체. 출력 형식이 같은지 테스트로 대조합니다.
- 조회한 일정은 **일정 제안의 겹침 판단**에 들어갑니다 ("할 일 12/03 토익 시험 — 그날은 분량을 줄이세요").
- Google 로그인 한 번에 캘린더 권한까지, '취업준비' 캘린더 자동 생성, 다시 보내면 고침(중복 없음), 계획 삭제 시 일정도 삭제, `.ics` 내보내기.

### 3-3. 추가 기능

- 자소서 검토 · 인재상 키워드 · 면접 키워드(제출 후, 다시 뽑기) — 모델 결과를 원문과 대조해 없는 말은 버림
- 공고 직접 추가 · **링크/PDF 로 채우기** (잡코리아 · 사람인 상세요강 포함, 막힌 사이트는 "링크로는 읽을 수 없어요")
- 조건 케이스(4개) · 관심 공고 · 공고 비교 · 공고 질문 · 할 일
- Google 로그인 · 사용자별 데이터 (공고 원본만 공용)

## 4. 외부 API 출처와 이용 조건

| API | 제공 | 이용 조건 · 한도 | 이 서비스에서 지키는 것 |
|---|---|---|---|
| 재정경제부_공공기관 채용정보 조회서비스 | 공공데이터포털 (재정경제부) | 이용허락범위 **제한 없음** · 개발계정 일일 트래픽 한도(마이페이지에서 확인) | 출처 표시 · 원문 공고 링크 제공 · 한 번에 최대 3쪽 |
| 재정경제부_공공기관 사업정보 조회서비스 | 공공데이터포털 (재정경제부) | 포털 상세 페이지의 이용허락범위 · 개발계정 트래픽 한도 | 출처 표시 · "기관이 제공한 사업정보 기준" 안내 · 같은 기관은 한 번만 호출 |
| 표준직무기술서 OPEN API | 고용24 (한국고용정보원) | **공공누리 제4유형** — 출처 표시 · 비상업적 이용 · 변경 금지 | 문구는 원문 그대로, AI 글은 다른 칸에 "AI 참고 설명(원문 아님)" · 세부 화면 직접 링크 제외 · 출처 표시 |
| Google Calendar API | Google | [Google API 서비스 사용자 데이터 정책](https://developers.google.com/terms/api-services-user-data-policy) · 프로젝트 할당량 | 필요한 범위만(`calendar.events` · `calendar.app.created`) · 우리 앱이 만든 일정만 고치고 지움 · 연결 해제 시 토큰 취소 |
| SSAFY GMS (OpenAI 호환) | SSAFY | 교육 과정 이용 규정 · 호출 한도 | 키는 `.env` 만 · 모델 결과는 코드로 검증 |
| 링크로 채우기 (잡코리아 · 사람인 등) | 각 사이트 | 각 사이트 이용약관 | 사용자가 요청한 한 페이지만 읽음 · 막힌 사이트는 우회하지 않음 · 저장은 사용자가 확인한 뒤 |

> 이용허락범위 · 한도는 바뀔 수 있으니 제출 전에 각 포털의 데이터 상세 페이지에서 다시 확인합니다.

## 5. 폴더 구조

```
backend/
  app/
    agent/          메인 Agent — graph.py(LangGraph) · replan.py · matching.py · events.py(EventBus) · gms_llm.py · fake_llm.py
    tools/          Tool — registry.py · job_postings.py · institution.py · competencies.py · schedule.py(F3023) · resume_review.py · keywords.py
    logging_agent/  로깅 Agent — recorder.py(구독 · 저장) · summarizer.py(실행 후 요약)
    services/       계획 · 공고 · 자소서 · Google 캘린더 · 공고 가져오기
    api/routes/     FastAPI 라우트 (agent · plans · postings · resumes · cases · status · google)
    db/             SQLite (records · run_logs · run_events) · 사용자별 저장소
  scripts/          실제 API 확인 · 그래프 출력 · 실행 로그 내보내기
  tests/            pytest (실제 API 대신 MockTransport)
frontend/src/
  views/ components/ store/(Pinia) services/(API) utils/
docs/               제출 문서 · 실행 로그 샘플 · 캡처
```

`.gitignore` 에 꼭 들어 있어야 할 것: `.env` · `*.db` · `backend/data/` · `.venv/` · `node_modules/` · `frontend/dist/` · `__pycache__/`
