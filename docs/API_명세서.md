# API 명세서 (11/20) — 취업준비 플래너 백엔드

> FastAPI · 기본 주소 `http://localhost:8000` (개발 중 화면은 `http://localhost:5173/api/…` 로 Vite 프록시를 거친다).
> 자동 문서: `http://localhost:8000/docs` (Swagger) — 요청 · 응답 모양을 바로 시험할 수 있다.
> 코드: `backend/app/api/routes/*.py` · 요청 본문은 Pydantic 모델(또는 화면과 같은 JSON 모양) · 테스트: `backend/tests/test_api*.py`

---

## 0. 공통 약속

### 0-1. 응답 형식

```json
{ "ok": true,  "data": { ... } }
{ "ok": false, "error": { "code": "NOT_FOUND", "message": "지원 계획 정보를 찾을 수 없어요." } }
```

- 실패 `message` 는 화면에 그대로 보여도 되는 문장만 — **API 키 · URL · traceback 을 넣지 않는다** (NF3002). 상세는 서버 로그에만(키는 가림).
- 입력 검증 실패는 `422 INVALID_INPUT` "필드: 사유".

### 0-2. 로그인 (11/20)

- **사용자 API(아래 1~6장)는 모두 로그인 필요.** 로그인하지 않았으면 `401 AUTH_REQUIRED` → 화면은 `/login?next=…` 로 보낸다.
- 로그인 = Google 로그인 → 서버가 세션 쿠키 `sid` 를 준다 (`HttpOnly` · `SameSite=Lax` · 배포 시 `Secure`, 14일). DB 에는 sid 의 SHA-256 값만 둔다.
- **데이터는 사용자마다 따로** — 케이스 · 관심 공고 · 직접 추가 공고 · 계획 · 할 일 · 자소서 · 인재상 · 면접 · 설정 · Google 토큰 · 실행 로그. 공고 원본 · 기관 사업 · 직무 역량(공공 데이터)은 같이 쓰고, 판정표는 각자의 조건으로 계산한다. 남의 id 를 넣어도 `404`.
- 내 PC 개발용: `.env` 의 `DEV_USER=이름` 이면 쿠키 없이 그 사용자로 동작 (배포 서버에서는 비운다).
- 로그인 없이 열려 있는 것: `/api/health` · `/api/tools` · `/api/auth/*`.

### 0-3. 실패 코드

| 코드 | HTTP | 뜻 |
|---|---|---|
| `INVALID_INPUT` | 400/422 | 입력 형식 오류 |
| `AUTH_REQUIRED` | 401 | 로그인 필요 |
| `NOT_FOUND` | 404 | 없는(또는 남의) 데이터 |
| `LOCKED` | 409 | 제출 완료한 자소서 수정 |
| `NOT_CONNECTED` · `NOT_CONFIGURED` | 409 | Google 캘린더 연결 안 됨 · 서버에 Google 설정 없음 |
| `GOOGLE_EXPIRED` · `GOOGLE_FORBIDDEN` | 401 · 403 | Google 토큰 만료(지움) · 권한 부족 |
| `FETCH_BLOCKED` · `FETCH_EMPTY` · `PRIVATE_URL` · `BAD_URL` · `BAD_FILE` · `PDF_NO_TEXT` · `NO_FIELDS` | 422 | 공고 가져오기 (Tool 정의서 9-2) |
| `API_KEY_MISSING` · `API_KEY_INVALID` · `NO_RESULT` · `RATE_LIMIT` · `TIMEOUT` · `UPSTREAM_ERROR` | — | Tool 결과 코드 — Agent 응답의 `stop` · `errors[]` 에 담긴다 (Tool 정의서 1-2) |

---

## 1. Agent · 대화 요청 (F3005~F3011)

### `POST /api/agent/search` — 조건으로 공고 찾기 (메인 Agent 한 번 실행)

요청 (화면 케이스와 같은 모양 · 비운 칸 = 말하지 않은 조건):

```json
{
  "ncs": "R600020", "careers": ["R2010"], "regions": ["서울", "경기"], "hireTypes": [],
  "minDays": 7, "keywords": ["전산"], "skills": ["SQL"],
  "relax": [], "relaxRegions": [], "relaxMinDays": null, "autoReplan": false
}
```

| 필드 | 설명 |
|---|---|
| `careers` | 채용구분 코드 그대로 — `R2010` 신입 · `R2030` 신입+경력 · `R2020` 경력 (비우면 상관없음) |
| `relax` | 0건 팝업에서 넓히기로 고른 조건 — `region` · `hire_type` · `deadline` · `keyword` |
| `relaxRegions` | 지역을 넓힐 때 **더할** 지역 (비우면 전국) |
| `relaxMinDays` | 마감 여유를 넓힐 때 목표 일수 (비우면 3일) |
| `autoReplan` | `true` 면 묻지 않고 넓힌다 (예전 동작 · 스크립트용) |

응답 `data`:

```json
{
  "runId": "run-1120-131502-a1b2",
  "conditions": { "...": "원래 조건" }, "applied": { "...": "실제로 조회한 조건(넓힌 뒤)" },
  "replans": [{ "kind": "region", "relaxed": "지역", "from": "제주", "to": "제주·경기", "requery": true, "step": 1 }],
  "postings": [{ "id": "307033", "org": "…", "title": "…", "dDay": 11, "status": "pass", "statusLabel": "통과",
                 "verdict": [{ "label": "채용 구분", "value": "신입", "result": "ok" }], "score": { "met": 4, "total": 5 },
                 "keywordHits": ["전산"], "explanation": "AI 참고 설명 …", "saved": false, "hasPlan": false }],
  "total": 10, "passed": 7, "toolCalls": 4, "errors": [],
  "stop": null,
  "answer": "조건에 맞는 공고 7건을 찾았어요.",
  "llm": "gms:gpt-5.4-nano", "llmFallbacks": 0
}
```

- `stop` (멈춘 이유): `NEED_CONFIRM` (0건 → `options[]` = 넓힐 수 있는 조건 `{kind, relaxed, from, to}` — 화면 팝업) · `NO_RESULT_REPLAN_DONE` (더 못 넓힘) · Tool 실패 코드(`API_KEY_INVALID` 등, 재계획 안 함).
- `verdict[].result`: `ok` · `fail` · `relaxed`(넓혀서 통과) · `unknown`(판단 불가 — 급여 등). `status`: `pass` · `mismatch`(키워드 불일치) · `excluded`(제외 사유는 `statusLabel`).
- 실행 과정은 `runId` 로 `GET /api/runs/{runId}` (실행 로그).
- 넓히기는 `relax` 에 든 조건만, ① 지역 → ② 고용형태 → ③ 마감 여유 순서로 **하나씩** — 결과가 나오면 멈춘다(나머지는 그대로). 원래 조건(`conditions`)이 판정 기준이고, 넓혀서 통과한 항목은 `relaxed`.

### `POST /api/agent/parse-conditions` — 문장 → 조건 (Tool 을 부르지 않음)

`{"text": "정보통신 신입, 서울·경기, 마감 일주일 이상"}` → `{"ncs": "R600020", "careers": ["R2010"], "regions": ["서울","경기"], "hireTypes": [], "minDays": 7, "keywords": []}`
코드표 이름 · 숫자만 찾는 규칙 방식 — 모르는 말은 비워 둔다(지어내지 않음). 신입 · 경력을 둘 다 말하면 `R2030` 도 넣는다.

### `GET /api/tools` — 등록된 Tool 명세 (F3001)

Agent 에 넘기는 것과 같은 OpenAI function 형식 `[{type, function:{name, description, parameters}}]` — 8개: 외부 API 3 · 로컬 3 · 일정 2 (`list_schedule` · `register_schedule`).

---

## 2. 실행 로그 (F3012~F3014) — 목록 · 상세 · 삭제만 (수정 API 없음)

| 메서드 · 경로 | 설명 |
|---|---|
| `GET /api/runs` | 내 실행 로그 목록 (최근 50) `[{id, kind, title, startedAt, status, statusLabel, totalMs, toolCalls, llmCalls, replans, errors, summary}]` |
| `GET /api/runs/{runId}` | 실행 하나 + 이벤트 줄 **실행 순서대로** `events[]: {at, node, step, input, result, ms, tone}` |
| `DELETE /api/runs/{runId}` | 1건 삭제 (이벤트도 함께) |
| `DELETE /api/runs` | 내 실행 로그 모두 삭제 |

- `kind`: `search` · `detail` · `plan` · `review` · `talent` · `interview` · `qa` · `calendar`.
- `node`: `planner` · `tool` · `replan` · `judge` · `llm` · `respond` · `error`. `tone`: `ok` · `warn`(0건 · 재계획) · `err`.
- 기록에는 키를 가린 입력만 (`input` 은 `serviceKey=****`). 로그는 **고칠 수 없다** — 관찰 기록이므로.

---

## 3. 케이스 · 공고 · 관심 공고

| 메서드 · 경로 | 요청 | 설명 |
|---|---|---|
| `GET /api/cases` | — | 내 조건 케이스 (최대 4개) |
| `POST /api/cases` | 케이스 JSON (`name` + 1장 조건) | 만들기 — 5개째는 `400 INVALID_INPUT` |
| `PUT /api/cases/{id}` · `DELETE /api/cases/{id}` | | 수정 · 삭제 |
| `GET /api/postings/{id}` | — | 공고 상세. 보강(기관 사업 · 직무 역량 · AI 설명)이 없거나 검색 때 일시 오류(`TIMEOUT` · `UPSTREAM_ERROR` · `RATE_LIMIT`)였으면 이때 Tool 을 한 번 더 부른다 (`kind=detail` 로그). `institution` · `competencies` 에 `failed`(불러오지 못함) · `note`(화면 안내 문장) |
| `POST /api/postings/compare` | `{"ids": ["…","…"]}` (2~4) | 비교 — 순서는 코드(마감 → 판정 점수) |
| `GET /api/postings/{id}/qa` · `POST /api/postings/{id}/qa` | `{"question": "…"}` | 공고 질문 — 공고 자료만 근거로 답 (없으면 "공고 자료에 없어요") |
| `POST /api/postings/import/url` | `{"url": "https://…"}` | **링크 → 양식 초안** (저장 안 함). `data = {form, filledBy, missing, notes, detailRead, source:"link"}` |
| `POST /api/postings/import/pdf` | `{"filename": "a.pdf", "data": "<base64 또는 data:URL>"}` | **PDF → 양식 초안** (10MB 이하) |
| `POST /api/postings/manual` · `PUT …/manual/{id}` · `DELETE …/manual/{id}` | `{org, title, deadline, srcUrl, ncs, career, hireType, region, qualification, pref, importSource}` | 직접 추가 공고 — 저장하면 관심 공고에 자동. `srcUrl` 은 http(s) (PDF 로 가져온 공고는 비워도 됨) |
| `GET /api/saved` · `POST /api/saved` · `DELETE /api/saved/{id}` · `PATCH /api/saved/{id}` | `{"postingId"}` · `{"memo"}` | 관심 공고 · 메모 |

---

## 4. 지원 계획 · 할 일 · 캘린더 (F3015 · F3016 · F3023)

| 메서드 · 경로 | 요청 | 설명 |
|---|---|---|
| `GET /api/plans` · `GET /api/plans/{id}` | — | 목록 · 상세 |
| `POST /api/plans/draft` | `{"postingId"}` | 마감일에서 거꾸로 계산한 기본 단계 (저장 안 함) |
| `POST /api/plans/suggest` | `{"postingId", "planId?"}` | **Agent 일정 제안** — 문항 수 · 다른 계획 · (연결 시) Google 일정과 겹침을 보고 날짜와 이유 (`kind=plan` 로그) |
| `POST /api/plans` | `{postingId, org, title, deadline, status, steps:[{name,start,end,state}], memo}` | 저장 — 공고당 1개, 저장하면 관심 공고에 자동. `id` · `createdAt` · `updatedAt` 은 서버가 붙임. **응답에 `overlaps[]`** (아래) |
| `PUT /api/plans/{id}` · `DELETE /api/plans/{id}` | | 수정(응답에 `overlaps[]`) · 삭제 (Google · 로컬 일정 Tool 로 등록한 일정도 함께 지움) |
| `GET /api/plans/{id}/ics` | — | `.ics` 내보내기 (Google 연결 없이도) |
| `POST /api/plans/{id}/calendar-sync` | — (**계획 id 만**) | `register_schedule` Tool(Google 구현체) — 단계 · 마감을 Google 캘린더로. 다시 보내면 고침(중복 없음). 응답 = 계획(`steps[].synced`, `googleEventIds`, `syncedAt`) |
| `GET /api/calendar/google-events?month=YYYY-MM` | — | `list_schedule` — 그 달의 내 Google 일정 `[{date, title}]` (연결 안 됐으면 `[]`) |
| `GET /api/todos?date=` · `POST /api/todos` · `PATCH /api/todos/{id}` · `DELETE /api/todos/{id}` | `{text, date, done, tag}` | 할 일 |

- 계획 `status`: `관심` · `준비 중` · `지원 완료` · `결과` (자소서를 제출 완료하면 서버가 `지원 완료` 로, 취소하면 `준비 중` 으로).
- **겹치는 계획 (F3015)**: 같은 날짜에 겹치는 다른 계획의 단계(완료 제외)가 있어도 **저장은 하고**, 저장 결과에 `overlaps: [{planId, org, mine, other, start, end}]` 를 붙여 알린다 (저장소에는 넣지 않음). 편집 화면이 이 목록을 보여 준다. 캘린더 화면 · 일정 제안 이유에도 표시.
- 일정 제안(`plans/suggest`)은 먼저 `list_schedule` Tool 로 마감까지의 내 일정(Google 일정 또는 할 일)을 보고, 겹치는 날을 이유 문장에 적는다 (실행 로그 `kind=plan` 의 tool 줄).

---

## 5. 자소서 · 면접

| 메서드 · 경로 | 요청 | 설명 |
|---|---|---|
| `GET /api/resumes` · `POST /api/resumes` · `GET /api/resumes/{id}` | `{"postingId"}` | 공고당 하나 |
| `POST /api/resumes/{id}/items` · `PUT /api/resumes/{id}/items/{itemId}` | `{title, body, limit}` | 문항 추가 · 저장 (제출 완료면 `409 LOCKED`) |
| `POST /api/resumes/{id}/items/{itemId}/review` | — | `review_resume` — `{items[]{kind, from, to, reason, start, end}, keywords, stats, model, dropped, droppedDetail, runId}` |
| `POST /api/resumes/{id}/submit` | `{"submitted": true}` | 제출 완료 / 취소 — 계획의 '서류 제출' 단계 · 상태도 함께 |
| `GET /api/resumes/{id}/talent?refresh=` · `PUT /api/resumes/{id}/talent/mine` | `{"mine": ["…"]}` | 인재상 키워드 (공고가 원하는 것 · 내 것) |
| `GET /api/resumes/{id}/interview?refresh=true` | — | 면접 키워드 · 예상 질문 (제출 전에는 `locked: true`). `refresh` = 이전과 다른 키워드로 다시 뽑기 |
| `PUT /api/resumes/{id}/interview/questions/{qid}` | `{"done": true, "memo": "…"}` | 연습 완료 · 답변 메모 저장 |

---

## 6. 상태 · 설정

| 메서드 · 경로 | 설명 |
|---|---|
| `GET /api/status` | 연결 상태 (공고 조회 · 기관 사업 · 직무 역량 · AI 응답 · Google 캘린더) — 키 설정 여부 · 호출 수 · 평균 시간 · 최근 오류(내 것). **키 값은 내보내지 않는다** |
| `GET /api/settings` · `PUT /api/settings` | `{google: {calendar: "취업준비"\|"기본 캘린더", autoSync, showGoogleEvents, remindDayBefore}}` — `connected` · `account` · `configured` 는 서버가 정한다(화면이 못 바꿈) |
| `GET /api/health` | 서버 상태 · 키 설정 여부(값 아님) — 로그인 없이 |

---

## 7. 로그인 (11/20)

| 메서드 · 경로 | 설명 |
|---|---|
| `GET /api/auth/google/start?next=/plans` | Google 로그인 · 동의 화면으로 302. `state` 를 저장해 돌아올 때 확인(CSRF). `next` 는 이 사이트 안 주소만 |
| `GET /api/auth/google/callback?code&state` | 토큰 교환 → 사용자 만들기/고치기(id = `g` + Google sub) → 세션 쿠키 → `next` 로 302. 실패 시 `/login?error=CODE` |
| `GET /api/auth/me` | `{id, email, name, picture, dev, calendar, googleConfigured}` · 로그인 안 했으면 401 |
| `POST /api/auth/logout` | 세션 삭제 · 쿠키 지움 |
| `POST /api/auth/google/disconnect` | 캘린더 연결만 해제(토큰 취소 · 삭제) — 로그인은 유지 |

- 권한(scope): `openid email profile` + `calendar.events` + `calendar.app.created` ('취업준비' 캘린더를 만들고 관리).
- 처음 로그인한 사용자에게: 로그인 전에 쓰던 데이터 · `DEV_USER` 로 쓰던 데이터를 옮긴다(지우지 않음).

---

## 8. 화면 ↔ API 대응 (요약)

| 화면 | API |
|---|---|
| 로그인 | `auth/google/start` · `auth/me` |
| 공고 찾기 · 결과 (대화 화면) | `agent/search` · `agent/parse-conditions` · `postings/import/*` |
| 공고 상세 · 비교 · 관심 공고 | `postings/*` · `saved` |
| 지원 계획 · 캘린더 · 간트 (계획 관리 화면) | `plans/*` · `todos` · `calendar/google-events` |
| 자소서 · 면접 | `resumes/*` |
| 실행 로그 | `runs` |
| 서비스 상태 · 설정 | `status` · `settings` · `auth/*` |
