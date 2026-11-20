# Agent 설계 (11/20) — 취업준비 플래너

> 코드: `backend/app/agent/` (메인 Agent) · `backend/app/logging_agent/` (로깅 Agent) · `backend/app/tools/` (Tool)
> 그래프 출력: `python scripts/print_graph.py` (Mermaid) · `--ascii` (갈림길 목록)

**원칙 — 모델은 고르고 말하고, 코드는 계산하고 판정한다.**
모델(LLM)이 하는 일은 ① 부를 Tool 고르기 ② 공고마다 직무 역량 검색어 고르기 ③ 판정표를 문장으로 설명하기 세 가지뿐이다. Tool 실행 · 거르기 · 재계획 · 판정 · 일정 계산은 코드가 한다. 그래서 모델이 없어도(키 없음 · 실패) 대역(`FakeLLM`, 규칙)으로 같은 흐름이 끝까지 돈다.

---

## 1. 전체 구조

```mermaid
flowchart LR
  UI[Vue 화면] -- POST /api/agent/search --> API[FastAPI 라우트]
  API -- 조건 검증 Conditions --> G
  subgraph G[메인 Agent · LangGraph]
    direction TB
    plan --> search
    search -.-> filter
    search -.-> respond
    filter -.-> enrich
    filter -.-> replan
    filter -.-> release_keywords
    filter -.-> respond
    replan -.-> search
    replan -.-> filter
    release_keywords --> enrich
    enrich --> judge --> explain --> respond
  end
  G -- registry.call --> T[(Tool 레지스트리)]
  T --> A1[채용정보 API]
  T --> A2[사업정보 API]
  T --> A3[고용24 API]
  G -- emit 이벤트 --> BUS((EventBus))
  BUS -- 구독 --> REC[로깅 Agent<br/>SqliteRecorder]
  REC --> DB[(run_logs · run_events)]
  REC -. 실행 끝 .-> SUM[요약 summarizer]
```

요구사항이 말하는 단계와의 대응: **분석**(라우트의 `Conditions` 검증 + `plan`) → **계획**(`plan`) → **실행**(`search` · `filter` · `replan` · `enrich`) → **판단**(`judge` · `explain`) → **응답**(`respond`).

## 2. 실행 단계와 단계별 입출력

상태(`AgentState`, `agent/state.py`)에 단계마다 결과를 쌓고, 다음 단계가 그것을 읽는다.

| 노드 | 누가 | 읽는 것 | 쓰는 것 | 하는 일 |
|---|---|---|---|---|
| (입력) | 코드 | 요청 JSON | `request` | `Conditions` 로 검증 · 이름 → 코드. 말하지 않은 조건은 비움. `request` 는 **판정 기준으로 끝까지 고정** |
| `plan` | **모델** | `request` · Tool 명세(공고 찾기용 3개) | `plan{tools, reason, competency_keywords}` · `cond`(=request) | 부를 Tool 과 이유. 목록에 없는 이름은 버리고, 후보 조회는 항상 넣음 |
| `search` | 코드 + Tool | `cond` | `search`(공통 응답 그대로) · `pool` | `search_job_postings` 1회 (최대 3쪽) |
| `filter` | 코드 | `pool` · `cond` | `candidates` | 마감 여유 · 키워드 부분일치로 거름 — **Tool 을 다시 부르지 않음** |
| `replan` | 코드 | `cond` · `replan_done` · `request.relax` | `cond`(한 조건만 넓힘) · `replans[]` | 3장 |
| `release_keywords` | 코드 | `pool` | `candidates` · `keyword_released` | 키워드만 풀고 다시 거름(재조회 없음, 마지막 수단) |
| `enrich` | 코드 + Tool + **모델** | `candidates[:3]` · `plan.tools` | `enriched{공고id: {institution, competencies}}` · `errors[]` | 앞 결과 → 뒤 입력: `inst_code` → 기관 사업, 모델이 고른 검색어 + NCS 대분류 → 직무 역량. **같은 입력은 한 번만**. 실패는 `errors[]` 에 남기고 계속 |
| `judge` | 코드 | `request` · `cond` · `enriched` | `results[]{verdict, score, status, statusLabel}` | 항목별 판정표 (`ok` · `fail` · `relaxed` · `unknown`) |
| `explain` | **모델** | 판정표 · 기관 사업 · 역량 | `results[].explanation` | 앞 3건만, 판정표에 있는 값만 써서 설명 (숫자를 새로 만들지 않게 지시) |
| `respond` | 코드 | 전체 | `stop` · `answer` | 멈춘 이유 정리 · 최종 안내 문장(코드 문장) · `done` 이벤트 |

갈림길 (`after_search` · `after_filter` · `after_replan`):
- `search` 실패가 키 오류 · 한도 · 입력 오류 · 시간 초과면 → `respond` (재계획 안 함). 0건(`NO_RESULT`)이면 → `filter`.
- `filter` 결과가 있으면 → `enrich`. 없으면 넓힐 수 있는 조건이 남았고 상한 전이면 → `replan`, 키워드 때문이면 → `release_keywords`, 아니면 → `respond`.
- `replan` 이 넓힌 조건이 지역 · 고용형태면 → `search`(다시 조회), 마감 여유면 → `filter`(**받은 결과 재사용**).

## 3. 계획 수립과 재계획의 판단 조건

### 3-1. 계획 (F3006)

- 모델이 Tool 설명("언제 쓰는지")을 보고 고른다. 공고 찾기 그래프에는 **공고 찾기용 Tool 3개만** 보여 준다 (자소서 · 일정 Tool 은 다른 화면의 일).
- **Tool 이 필요 없는 요청은 그래프를 타지 않는다**: 공고 질문(`/postings/{id}/qa` — 이미 받은 공고 자료만으로 답), 문장 → 조건(`/agent/parse-conditions` — 규칙), 조건 바꾸기 · 비교(저장된 자료). 공고 질문은 **Tool 호출 0회** 실행(`kind=qa`)으로 로그에 남아 계획이 다르다는 것을 확인할 수 있다.

### 3-2. 재계획 (F3009) — `agent/replan.py`

| 규칙 | 내용 |
|---|---|
| 언제 | 통과 후보가 **0건일 때만** |
| 먼저 묻기 (11/19 피드백) | 기본은 넓히지 않고 `stop = NEED_CONFIRM` + 넓힐 수 있는 조건 `options[]` 을 돌려준다 → 화면 팝업. 사용자가 고른 것만 `relax[]` (+ `relaxRegions` · `relaxMinDays`) 로 다시 보낸다. `autoReplan=true` 면 묻지 않음(스크립트 · 테스트) |
| 무엇을 | **사용자가 말한 조건만**, ① 지역(고른 지역을 더하거나 전국) → ② 고용형태(전체) → ③ 마감 여유(고른 값, 없으면 3일) 순서로 **한 번에 하나씩**. 결과가 나오면 멈춘다 |
| 결과 재사용 | ③ 마감 여유 · ④ 키워드는 이미 받은 `pool` 을 다시 거르기만 (재조회 없음). 보강 단계는 같은 입력이면 다시 부르지 않음 |
| 상한 | `MAX_REPLAN = 3` (설정). 이미 넓힌 조건은 다시 넓히지 않음 → 무한 반복 불가 |
| 상한 · 더 넓힐 것 없음 | `stop = NO_RESULT_REPLAN_DONE` + "조건을 조정할까요?" |
| 하지 않는 경우 | `API_KEY_MISSING` · `API_KEY_INVALID` · `RATE_LIMIT` · `INVALID_INPUT` · `TIMEOUT` · `UPSTREAM_ERROR` — 넓혀도 해결되지 않음 |
| 판정에 반영 | 넓혀서 통과한 항목은 판정표에 `relaxed`(원래 조건 기준으로는 아님)로 남김 — 원래 조건(`request`)이 기준 |

## 4. 메인 Agent 와 로깅 Agent 의 관계 · 이벤트 흐름

```mermaid
sequenceDiagram
  participant R as 라우트
  participant A as 메인 Agent
  participant B as EventBus
  participant L as 로깅 Agent (SqliteRecorder)
  participant D as SQLite
  R->>B: session.start (kind, title, 조건, 사용자)
  B->>L: 전달
  L->>D: run_logs 한 줄
  loop 노드마다
    A->>B: step.enter / step.exit (ms)
    A->>B: plan (고른 Tool · 이유) / tool.call / tool.result (ok, code, 건수, ms)
    A->>B: replan (무엇을 어디서 어디로, 재조회 여부) / judge (건수) / llm.call (목적, 성공·대역, ms)
    B->>L: 전달 (키는 가린 뒤)
    L->>D: run_events 한 줄 (발생 순서)
  end
  A->>B: done (건수, 멈춘 이유)
  L->>D: run_logs 마무리 (상태 · 횟수 · 총 시간)
  L-->>D: 요약 한 문단 (summary 칸, 따로)
```

- **발행은 구독자를 모른다** — Agent 는 `emit(...)` 만 한다. 연결은 `events.py` 의 `bus.subscribe(SqliteRecorder(...))` 한 줄이고, 빼도 Agent 는 그대로 돈다 (테스트의 `run_search(..., emit=…)` 는 로거 없이 실행).
- 구독자가 예외를 내도 `EventBus.publish` 가 삼키고 Agent 는 계속 (NF3003). 저장 실패도 대화를 막지 않음.
- 이벤트는 **실행 id(`run-MMDD-HHMMSS-xxxx`) 단위**로 저장 → 실행끼리 섞이지 않음. 사용자 id 도 함께(남의 로그는 안 보임).
- **로깅 Agent 는 수집 · 저장에 LLM 을 쓰지 않는다.** 실행이 끝난 뒤 요약 한 문단만 모델(없으면 코드 문장)로 쓰고, **원본 이벤트와 다른 칸(`summary`)** 에 둔다 — 원본을 대신하지 않음.
- 실행 종류(`kind`): `search` · `detail`(공고 상세 보강) · `plan`(일정 제안) · `calendar`(일정 등록) · `review` · `talent` · `interview` · `qa`.

| 이벤트 | 실려 있는 것 | 실행 로그 줄 |
|---|---|---|
| `session.start` | kind · title · 조건 · 사용자 | (실행 머리) |
| `step.enter` / `step.exit` | 노드 이름 · 걸린 ms | 계획 · 판정 줄의 ms |
| `plan` | 고른 Tool · **이유** · 역량 검색어 | planner · 조건 분석 · Tool 선택 |
| `tool.call` / `tool.result` | Tool · 입력(키 가림) · ok · 실패 코드 · 건수 · ms | tool 줄 (0건 = 노랑, 실패 = 빨강) |
| `replan` | kind · 넓힌 조건 · from → to · 재조회 여부 · 몇 번째 | replan 줄 (노랑) |
| `llm.call` | 목적 · 모델 · 성공/대역 · ms | llm 줄 |
| `judge` | 전체 · 통과 · 키워드 불일치 · 제외 | judge 줄 |
| `evidence` | 일정 제안 근거 (문항 수 · 다른 계획 · 일정 수 · 구현체) | planner 근거 수집 |
| `done` | 건수 · 멈춘 이유 | respond 줄 |

## 5. 대화 맥락(Memory)의 보관 범위와 갱신 방식 (F3010)

| 무엇을 | 어디에 | 얼마나 | 갱신 |
|---|---|---|---|
| 마지막 조건 · 결과 | 화면 `searchStore` | 화면을 떠나기 전까지 | 결과 화면에서 **바꾼 칸만** 고쳐 다시 찾음 → 나머지 조건 유지 |
| 조건 케이스 | 서버 `case` (사용자별) | 저장하는 동안 (최대 4개) | 케이스 편집 = 바뀐 칸만 `PUT` |
| 0건 팝업 | 요청의 `relax[]` | 그 실행 한 번 | 원래 조건은 그대로 두고 넓히기만 (조건에 남지 않음) |
| 공고별 판정 | `pview` (사용자별 · 공고별) | 다시 찾을 때까지 | 같은 공고를 다시 찾으면 새 조건의 판정으로 덮어씀 |
| 공고 질문 기록 | `qa` (사용자별 · 공고별) | 계속 | 화면에 보여 주기만 — **다음 답의 근거로 다시 넣지 않음** (공고 자료만 근거) |
| Tool 원본 응답 | **보관하지 않음** | — | 판정표 · 건수 · 기관 사업 이름 · 역량 이름 같은 **요약만** 남김. 실행 로그에도 건수 · 코드만 |

후속 요청은 **조건 양식으로** 받는다 — 결과 화면 위에 지금 조건이 그대로 보이고, 사용자가 바꾼 칸만 바뀐다. 0건이면 팝업이 원래 조건을 보여 주고 넓힐 조건만 고르게 한다. 그래서 무엇이 유지되고 무엇이 바뀌었는지 사용자가 화면에서 바로 확인할 수 있다.

## 6. LLM 을 부르는 조건과 부르지 않는 조건

| 곳 | 부르는 조건 | 부르지 않는 조건 (코드로) |
|---|---|---|
| 메인 · `plan` | 공고 찾기 실행마다 1회 (Tool 선택 + 이유) | 모델 없음 · 실패 → 규칙(3개 모두) |
| 메인 · `enrich` | 통과 후보 앞 3건 × 공고마다 역량 검색어 | 0건 · 4번째 이후 · 같은 공고 재사용 |
| 메인 · `explain` | 앞 3건 설명 | 판정 · 점수 · 정렬 · 재계획 · 최종 안내 문장 (11/19 모델이 사실을 바꿔 말해 코드 문장으로 고정) |
| 로깅 Agent | 실행이 끝난 뒤 요약 1회 | 이벤트 수집 · 저장 · 상태/횟수 계산 (전부 코드) |
| 로컬 Tool (자소서 · 인재상 · 면접) | 사용자가 버튼을 누를 때 | 모델 결과를 원문과 대조 · 위치 계산 · 버리기 (코드) |
| 공고 가져오기 | 링크 · PDF 글에서 양식 칸 고르기 | 내려받기 · 안전 검사 · JSON-LD 칸 (코드) |
| 일정 제안 · 일정 Tool | **부르지 않음** | 날짜 역산 · 겹침 계산 · 일정 조회/등록 모두 코드 |

모든 모델 호출은 `llm.call` 이벤트로 남고, 실패하면 대역으로 바뀌며 응답의 `llmFallbacks` 로 셀 수 있다.

## 7. 심화 — F3023 캘린더 연동 Tool 의 자리

```mermaid
flowchart LR
  PE[계획 편집 · 일정 제안<br/>POST /api/plans/suggest] -- list_schedule(start, end, exclude) --> RS[(Tool 레지스트리)]
  SYNC[Google 로 보내기<br/>POST /plans/{id}/calendar-sync] -- register_schedule(plan_id) --> RS
  RS --> P{구현체 고르기<br/>CALENDAR_PROVIDER}
  P -- local / 연결 안 됨 --> L[LocalCalendar<br/>저장소 calendar · 할 일]
  P -- google / 연결됨 --> GG[GoogleCalendar<br/>Calendar API v3]
  RS -- 일정 목록 --> SUG[plan_service.suggest<br/>겹치는 날 이유에 반영]
```

- 입출력 형식을 먼저 정하고(Tool 정의서 9-3) **로컬 구현체로 확인 → Google 구현체로 교체**. 두 구현체의 출력 칸이 같은지 테스트로 대조(`test_schedule_tools.py`).
- 등록 Tool 은 **계획 id 하나만** 받는다 — 제목 · 날짜는 서버가 저장소에서 읽으므로 모델이 지어낼 자리가 없다.
- 조회한 일정(Google 일정 · 할 일)은 일정 제안의 **겹침 판단**에 들어가 이유 문장으로 나온다 (제약 적합성 반영).
- 심화는 "과제 중 선택"이라 F3023 만 골랐다 (F3020 · F3021 · F3022 는 선택하지 않음). 지금 구조에서 `plan` 노드가 Planner, 실행 노드들이 Worker 역할을 나눠 맡고 있어 분리할 자리는 정해져 있다.
