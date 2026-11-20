# 취업준비 플래너 — 프론트엔드 (Vue 3)

Vue 3 + Vite + Vue Router + Pinia + Axios. 디자인은 확정 목업(페이퍼 테마)을 그대로 옮겼다.

## 실행

```bash
cp .env.example .env      # VITE_USE_MOCK=true 면 백엔드 없이 목업 데이터로 동작
npm install
npm run dev               # http://localhost:5173
```

백엔드(FastAPI, :8000)가 준비되면 `.env` 에서 `VITE_USE_MOCK=false` 로 바꾼다. 개발 서버가 `/api` 를 8000번으로 넘긴다 (`vite.config.js`).

## 폴더 구조

```
src/
├── assets/styles/     tokens.css(색·글꼴·모서리 변수) · base.css(전역 + 공통 클래스)
├── components/
│   ├── common/        BaseButton · BaseChip · BaseCard · BaseModal · ToggleChips · TagInput
│   │                  ProgressBar · DdayBadge · PageHeader · TabNav · StatusBlock · EmptyState · LoadingBlock
│   ├── layout/        AppHeader(상단 메뉴) · CaseSwitcher(케이스 ▾)
│   ├── case/          CaseList · CaseForm
│   ├── posting/       PostingCard · FilterBar · FilterDropdown · ReplanNotice · AgentSteps
│   │                  VerdictTable · PostingQA · CompareTable · AddPostingModal
│   ├── plan/          PlanStepTable · MonthCalendar · GanttChart · TodoList · CalendarSyncCard
│   ├── resume/        ResumeCard · ResumeTabs · QuestionList · ReviewItem · EvidencePanel
│   │                  SubmitChecklist · InterviewQuestionCard
│   ├── log/           RunList · RunEventTable
│   └── status/        ConnectionCard
├── views/             화면 19개 (아래 표)
├── router/            index.js — URL ↔ 화면, meta.section(메뉴 강조) · meta.showCase(케이스 ▾ 표시)
├── store/             Pinia: case · search · saved · plan · resume
├── services/          http.js(axios + 공통 응답 처리) · 도메인별 api · mock/(목업 데이터)
├── utils/             date · constants · conditions · verdict · errorMessages · clone
├── composables/       useAsync · useModal · useAgentSteps · useDday
├── layouts/           DefaultLayout(헤더 포함) · BlankLayout
├── App.vue
└── main.js
```

## 화면 ↔ 라우트 (목업 보드 번호)

| 번호 | 화면 | 경로 | view |
|---|---|---|---|
| 01 | 홈 | `/` | HomeView |
| 02 | 조건 케이스 | `/cases` | CaseView |
| 03 | 공고 찾기 | `/search` | SearchView |
| 04-1 | 검색 결과 | `/postings` | SearchResultView |
| 04-2 | 관심 공고 | `/saved` | SavedPostingsView |
| 05 (+05-Q) | 공고 상세 · 질문 | `/postings/:id?from=search\|saved` | PostingDetailView |
| 06 (+06-1) | 공고 비교 · 추가 팝업 | `/compare?ids=a,b` | CompareView |
| 07 | 지원 계획 편집 | `/plans/new?posting=ID`, `/plans/:id` | PlanEditView |
| 08 | 캘린더 + 할 일 | `/calendar` | CalendarView |
| 09 | 간트 | `/calendar/gantt` | GanttView |
| 10-1 | 내 자소서 | `/resumes` | ResumeListView |
| 10-2 | 문항별 작성 | `/resumes/:id?q=문항ID` | ResumeWriteView |
| 11 | 자소서 검토 | `/resumes/:id/items/:itemId/review` | ResumeReviewView |
| 11-2 | 최종 확인 | `/resumes/:id/final` | ResumeFinalView |
| 12 | 면접 준비 | `/resumes/:id/interview` | InterviewView |
| 13 | 실행 로그 | `/logs/:runId?` | RunLogView |
| 14 | 설정 | `/settings` | SettingsView |
| 15 | 서비스 상태 | `/status` | ServiceStatusView |

## 데이터 흐름 (한 줄 요약)

`view` → `store`(공유 상태) 또는 `services/*Api`(한 화면에서만 쓰는 데이터) → `http.js` → FastAPI
`http.js` 가 백엔드 공통 응답 `{ok, data}` 에서 `data` 만 꺼내고, `{ok:false, error:{code}}` 는 `ApiError(code)` 로 던진다.
화면은 `error.code` 로 `utils/errorMessages.js` 의 문구를 보여 준다 (`StatusBlock`).

## 규칙

- 매칭 점수·마감 일수·일정 역산·겹침 검사는 **백엔드 코드**가 계산한다. 프론트는 받은 판정표를 보여 주기만 한다.
- 계획을 만들면 그 공고는 관심 공고에 자동 저장된다 (백엔드 규칙).
- 인증키는 프론트에 두지 않는다. `.env` 에는 API 주소와 목업 여부만 둔다.
