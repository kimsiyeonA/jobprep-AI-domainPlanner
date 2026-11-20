# Tool 정의서 (최종 · 11/20) — 취업준비 플래너

> 필수 Tool 3개(모두 외부 API 툴) + 등록 장치(F3001) + 로컬 Tool 3개(자소서 검토 · 인재상 · 면접 키워드) + 심화 일정 Tool 2개(F3023). **11/18~11/20 실제 응답으로 확인한 내용**을 기준으로 입력·출력·실패 처리를 정했다.
> Agent(모델)에게는 **이름 · 설명 · 입력 스키마만** 넘긴다(`GET /api/tools`). 설명에는 "무엇을 하는지"가 아니라 **"언제 쓰는지 / 언제 쓰지 않는지 / 0건이면 어떻게 하는지"**를 적는다.
> 코드 위치: `backend/app/tools/` · 테스트: `backend/tests/test_*.py` · 실제 API 확인: `backend/scripts/live_check_*.py`, `diag_*.py`

---

## 0. 역할 분리

| Tool | 출처 (키) | 역할 | 요구사항 |
|---|---|---|---|
| `search_job_postings` | 재정경제부_공공기관 채용정보 조회서비스 (`RECRUITMENT_KEY`) | **후보 공고** | F3002 후보 조회 |
| `get_institution_info` | 재정경제부_공공기관 사업정보 조회서비스 (`BIZ_KEY`) | **기관 맥락** — 후보의 기관코드로 조회 | F3003 상세정보 조회 |
| `get_job_competencies` | 고용24 표준직무기술서 (`WORK24_KEY`) | **직무 역량 근거** — 후보와 다른 출처 | F3004 보조 정보 검색 |
| `review_resume` | 로컬 (규칙표 + LLM 구조화 출력) | 자소서 맞춤법 · 띄어쓰기 · 제안 | 추가 기능 |
| `extract_talent_keywords` | 로컬 (공고 원문 + 직무기술서) | 공고가 원하는 인재상 키워드 | 추가 기능 |
| `extract_interview_keywords` | 로컬 (제출한 자소서 + 기관 사업 + 직무기술서) | 면접 키워드 · 예상 질문 | 추가 기능 |
| `list_schedule` | 로컬 서버 API (구현체: 저장소 / Google Calendar API) | 기간 안의 내 일정 | F3023 심화 |
| `register_schedule` | 로컬 서버 API (구현체: 저장소 / Google Calendar API) | 계획 id → 일정 등록 | F3023 심화 |

- 공공데이터포털 키는 **API(활용신청)마다 따로** 받은 Decoding 키다. 키는 `.env`(프로젝트 맨 위)에만 둔다 (NF3001).
- **Tool로 두지 않는 것** (모델 판단이 필요 없어 코드가 직접 수행): 매칭 판정, 마감까지 남은 일수, 재계획 규칙, 준비 일정 역산, 일정 겹침 검사, 케이스·관심 공고·계획 저장/수정/삭제, 공고 가져오기(링크 · PDF → 양식 초안, 9-2), 로그인.

### Tool 사이 연결 (앞 결과 → 뒤 입력, F3007)

```
search_job_postings ──postings[].inst_code──────────▶ get_institution_info.inst_code
                    └─postings[].ncs_majors (사용자 직무 우선)─▶ get_job_competencies.ncs_major
                    └─공고명·응시자격·우대사항 ─(모델이 짧은 업무 키워드 1~3개 고름)─▶ get_job_competencies.keywords
```

---

## 1. 공통 약속

### 1-1. 응답 형식

```json
{ "ok": true,  "data": { ... }, "meta": { "source": "출처 이름", "requested": {...}, "applied": {...}, "note": ["보정·제외 사실"] , "...": "Tool 별 추가" } }
{ "ok": false, "error": { "code": "NO_RESULT", "message": "사용자에게 보여 줄 수 있는 짧은 사유" }, "meta": { ... (있을 때만) } }
```

- Tool은 **예외를 밖으로 던지지 않는다.** 입력 검증 실패 · 외부 오류 · 코드 예외 모두 실패 형식으로 돌려준다 (`registry.call` 이 마지막 안전망).
- `requested` = 사용자가 준 값, `applied` = 실제로 API에 보낸 값(키 제외). 둘이 다르면 `note` 로 밝힌다 (예: 급여는 조건에서 제외).
- `message` 에는 API 키 · URL · traceback 을 넣지 않는다 (NF3002). 상세는 서버 로그에만, **키는 값으로 한 번 · 이름(`serviceKey=` `authKey=`)으로 한 번** 가린다 (`core/security.py`).
- 응답에 없는 값은 **지어내거나 0·""로 채우지 않는다** — `null` 또는 실패 코드로 알린다.

### 1-2. 실패 코드

| 코드 | 뜻 | Agent 처리 |
|---|---|---|
| `API_KEY_MISSING` | `.env` 에 키 없음 | 재시도·재계획 없이 바로 설정 안내 |
| `API_KEY_INVALID` | 키가 틀렸거나 해당 API 활용신청이 안 됨 | 재시도·재계획 없이 바로 설정 안내 |
| `INVALID_INPUT` | 입력 형식 오류 (API 를 부르기 전에 막음) | 입력을 고쳐 다시 / 사용자에게 되묻기 |
| `NO_RESULT` | 결과 0건 | **재계획 후보** (7장) |
| `NO_MATCH_IN_FIELD` | (역량) 결과는 있으나 공고 직무 분야와 맞는 게 없음 | 키워드를 바꿔 한 번 더 |
| `RATE_LIMIT` | 하루 호출 한도 초과 | 안내 후 중단 |
| `TIMEOUT` / `UPSTREAM_ERROR` | 외부 API 지연 · 오류 | 사유를 남기고 다음 단계 진행 (NF3003) |
| `NOT_FOUND` | (일정) 없는 계획 | 계획을 먼저 저장하라고 안내 |
| `NOT_CONNECTED` / `GOOGLE_EXPIRED` / `GOOGLE_FORBIDDEN` | (일정 · Google 구현체) 연결 없음 · 만료 · 권한 부족 | 설정 화면에서 다시 연결 안내 (만료면 토큰 지움). 로컬 구현체 · `.ics` 는 그대로 쓸 수 있음 |

### 1-3. 실제 응답 → 실패 코드 (11/18 · 11/19 확인)

| 출처 | 실제 응답 | 변환 |
|---|---|---|
| 공공데이터포털 ①② | `resultCode 200`, `totalCount 0` | `NO_RESULT` |
| 공공데이터포털 ①② | HTTP 200 이어도 XML `OpenAPI_ServiceResponse` · `returnReasonCode 20` | `API_KEY_MISSING` |
| 공공데이터포털 ①② | `returnReasonCode 30` (`SERVICE_KEY_IS_NOT_REGISTERED_ERROR`) · 31 · 32 | `API_KEY_INVALID` |
| 공공데이터포털 ①② | `returnReasonCode 12` (`NO_OPENAPI_SERVICE_ERROR`) | `UPSTREAM_ERROR` (주소 설정 오류 — 로그) |
| 공공데이터포털 ①② | `returnReasonCode 22` (`LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR`) | `RATE_LIMIT` |
| 공공데이터포털 ①② | 번호 없이 `returnAuthMsg` 글자만 | 글자로 판단 (`AUTH_MSG_TO_CODE`). 처음 보는 모양이면 본문 앞 300자를 키 가려 로그에 |
| 고용24 ③ | `{"result": {}}` | 그 키워드 0건 → 모두 0건이면 `NO_RESULT` |
| 고용24 ③ | `{"message_cd": "011", "message": "키워드가 입력되지 않았습니다."}` | 입력 검증에서 미리 막음 (오면 서버 쪽 이상으로 기록) |
| 고용24 ③ | `{"error": "신청하신 OpenApi 서비스가 존재하지 않습니다"}` | `API_KEY_INVALID` |
| 공통 | HTTP 429 / 401·403 / 그 밖의 4xx·5xx / JSON 아님 | `RATE_LIMIT` / `API_KEY_INVALID` / `UPSTREAM_ERROR` |
| 공통 | 연결 실패 / 시간 초과(15초) | `UPSTREAM_ERROR` / `TIMEOUT` |

### 1-4. 코드표 (`backend/app/tools/data/codes.json`)

- 출처: **코드 정의서 MOEF_NKOD_DB_05 v1.2** (2023.11.28) 전체 — 근무지 18 · 고용형태 7 · 채용구분 3 · NCS 대분류 25 · 학력 7 · 기관유형 5 · 기관분류 9 · 주무부처 42 · 세부사업분류 187(상위 > 하위 이름) · 생애주기 · 기간형식 · 편의서비스.
- PDF에서 이름이 두 줄로 갈라진 4건(R600012, B060205, B0902, B100101)은 원문을 보고 이어 붙였다.
- 정의서에 없는 **`R3027 전남광주`** 는 실제 응답에서 확인해 추가 — 광주(R3015)·전남(R3023)을 고르면 R3027 도 함께 조회한다.
- Tool 입력은 **코드(`R3010`)와 이름(`서울`) 둘 다** 받는다. 이름은 가운뎃점·마침표 차이를 무시하고 코드로 바꾼다. 표에 없는 R코드는 그대로 통과, 표에 없는 이름은 `INVALID_INPUT`.
- `전국` · `전체` · `상관없음` = 지역 조건 없음.
- 정의서에 없는 새 코드 찾기: `python scripts/collect_codes.py --dry`.

---

## 2. `search_job_postings` — 후보 공고 조회 (F3002) · `tools/job_postings.py`

**설명 (Agent용)**
> 사용자가 원하는 직무·지역·경력 조건에 맞는 지원 가능한 공공기관 채용공고 후보가 필요할 때 사용한다.
> 이미 정한 공고의 기관 사업이나 직무 역량을 알고 싶을 때는 쓰지 않는다.
> 결과가 0건(NO_RESULT)이면 사용자가 말한 조건 중 넓힐 수 있는 것을 사용자에게 묻고(7-1), 고른 조건만 넓혀 다시 호출한다.

| 입력 | 타입 | 기본 | 설명 |
|---|---|---|---|
| `ncs_codes` | string[] | `[]` | NCS 대분류 — 코드나 이름 (예: `R600020` / `정보통신`) |
| `regions` | string[] | `[]` | 근무지 — 코드나 이름. 비우면 전국 |
| `hire_types` | string[] | `[]` | 고용형태 — 코드나 이름. 비우면 상관없음 |
| `career_codes` | string[] | `[]` | **(11/19 추가) 채용구분을 하나씩** — 코드나 이름 (`R2010 신입` · `R2030 신입+경력` · `R2020 경력`). 주면 `career` 대신 이것만 거른다. Agent 는 이 입력을 쓴다 |
| `career` | `신입`·`경력`·`무관` | `무관` | (호환용) 신입 = R2010 + R2030, 경력 = R2020 + R2030. `career_codes` 가 있으면 무시 |
| `keywords` | string[] | `[]` | 공고명·응시자격·우대사항·우대조건에 **하나라도 들어 있으면** 통과 (부분일치, 대소문자 무시) |
| `min_days_left` | int 0~60 | `0` | 마감까지 최소 남은 일수 (마감일 없는 공고는 남김) |
| `salary_wanted` | int | — | 희망 급여(만 원). **API 에 급여가 없어 조건에 쓰지 않고** `meta.note` 에만 남긴다 |
| `base_date` | date | 오늘(KST) | D-day 계산 기준일 |
| `limit` | int 1~100 | `20` | |

**API 에 보내는 방식 (11/18 · 11/19 `diag_params.py` 확인)**

| 조건 | 보내는 방식 | 근거 |
|---|---|---|
| 진행 중만 | `ongoingYn=Y` | |
| 직무 · 지역 · 고용형태 | **쉼표로 이어 한 번에** (`ncsCdLst` · `workRgnLst` · `hireTypeLst`) — OR 조건 | 서울 11 → 서울,경기 13 / 정규직 4 + 비정규직 35 → 38 / 정보통신 38 + 경영 135 → 159 |
| **채용구분** | **보내지 않고 받은 뒤 코드로 거른다** (`career_code`) | `recrutSe=R2010` 6건, `R2030` 26건인데 **`R2010,R2030` → 0건** |
| 마감 여유 · 키워드 | 받은 뒤 코드로 거른다 | API 파라미터 아님 |
| 쪽 수 | `numOfRows=100`, **최대 3쪽(300건)** — 전체를 다 받았거나 마지막 쪽이면 멈춤 | 코드로 거르므로 넉넉히 받음. 더 많으면 `note` "전체 n건 중 앞 300건" |

**출력 `data` = { `postings[]`, `count` }** — 마감 가까운 순

| 필드 | 원본 | 쓰는 곳 |
|---|---|---|
| `posting_id` | `recrutPblntSn` | 관심 공고 · 계획의 공고 식별자 |
| `title` · `inst_name` | `recrutPbancTtl` · `instNm` | |
| `inst_code` | `pblntInstCd` (공시기관 코드, 예 `C0221`) | → `get_institution_info.inst_code` |
| `std_inst_code` | `pbadmsStdInstCd` (행정표준기관코드, 예 `B500001`) | 보관 (사업정보에도 됨) |
| `ncs[]` = {code, name} · `ncs_majors[]` | `ncsCdLst` + `ncsCdNmLst` · 끝 두 자리 | 매칭 / → `get_job_competencies.ncs_major` |
| `regions` · `region_codes` | `workRgnNmLst` · `workRgnLst` | 화면은 **응답의 이름** / 매칭은 코드 |
| `hire_types` · `hire_type_codes` | `hireTypeNmLst` · `hireTypeLst` | |
| `career` · `career_code` | `recrutSeNm` · `recrutSe` | 채용구분 거르기 · 매칭 |
| `education` | `acbgCondNmLst` | |
| `start_date` · `end_date` · `d_day` | `pbancBgngYmd` · `pbancEndYmd` · **기준일로 직접 계산** (`decimalDay` 안 씀) | 마감 판단 · 일정 역산 |
| `deadline_unknown` | 마감일 없음 | D-day 계산 안 함 |
| `qualification` · `screening` · `preference` · `pref_condition` | `aplyQlfcCn` · `scrnprcdrMthdExpln` · `prefCn` · `prefCondCn` | 키워드 거르기 · 자소서 검토 근거 |
| `recruit_count` | `recrutNope` | |
| `replacement` | `replmprYn == "Y"` | 대체인력 표시 (휴직대체 공고가 많음) |
| `url` | `srcUrl` — `"없음"`·http 아님 → `null` | 화면 "원문 링크 없음" |
| `keyword_hits[]` | (키워드를 줬을 때) 걸린 키워드 | 판정표 '키워드' |

**`meta`**: `source`, `requested`, `applied`, `note`, `total_count`, `career_filtered`, `deadline_filtered`, `keyword_filtered`, `base_date`

**0건일 때**
- 조회·채용구분·마감으로 0건 → `NO_RESULT` + `meta.keyword_only_zero: false`
- API 결과는 있는데 **키워드 때문에만** 0건 → `NO_RESULT` + `meta.keyword_only_zero: true`, `candidates_without_keyword: n` (재계획 ④ 를 다시 조회 없이 할 수 있다는 표시)

**실측 메모**: 11/19 정보통신·서울/경기·신입 → 13건 중 경력 3건 제외 → 10건. 정보통신 진행 중 38건 중 키워드(클라우드·전산·정보보안) 9건 — '배전분야 일용원'처럼 개발과 무관한 공고가 섞여 있어 키워드 2차 거름이 필요하다.

---

## 3. `get_institution_info` — 기관 맥락 (F3003) · `tools/institution.py`

**설명 (Agent용)**
> 후보 공고의 기관이 실제로 어떤 사업을 하는지 알아야 할 때 사용한다 (지원동기·자소서 검토, 인재상 키워드, 기관 비교).
> 공고를 찾을 때는 쓰지 않는다 — 그때는 search_job_postings.
> inst_code 는 search_job_postings 결과의 inst_code 를 그대로 넣는다.
> 결과가 0건(NO_RESULT)이면 기관 사업을 지어내지 말고 '등록된 사업정보 없음'으로 답한다.

| 입력 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `inst_code` | string | ✅ | 영문 1자 + 숫자 (`C0221` · `B500001`, 소문자는 대문자로). 형식이 아니면 API 를 부르지 않고 `INVALID_INPUT` |
| `keyword` | string | | 사업 이름·설명 부분일치 (코드로 거름). 이것 때문에 0건이면 `NO_RESULT` + `keyword_only_zero: true` |
| `limit` | int 1~50 | 기본 10 | |

- API: `biz/list?instCd=…&numOfRows=100` 1회. **11/19 확인: 공시기관 코드(C0221)와 행정표준기관코드(B500001) 둘 다 같은 29건.**

**출력 `data`**: `inst_code`, `std_inst_code`, `inst_name`, `base_year`, `business_count`(전체), `count`, `businesses[]`

| 필드 | 원본 | 처리 |
|---|---|---|
| `biz_id` | `bizSn` | |
| `name` | `bizNm` | |
| `category` | `bizClsfNm` → 비면 코드표 `biz_class[bizClsf]` | 정의서 이름이라 지어낸 값 아님 |
| `summary` | `bizExpln` | 앞 300자(넘으면 `…`), 머리말(`□ 사업개요:` 등) 제거 |
| `period` · `period_detail` | `bizPeriodSeNm` · `bizPeriodExpln` | |
| `start_date` · `end_date` | `bgngYmd` · `endYmd` | `YYYY-MM-DD` |
| `target` · `how_to_use` · `contact` | `utztnTrgtExpln` · `utztnMthdExpln` · `utztnInqInfo` | 머리말(`이용대상 :` 등) 제거 |
| `life_cycles[]` | `lifecyclNmLst` | |
| `url` | `siteUrl` | http 아니면 `null` |

- 응답의 **`"해당없음"`·`"없음"`·`"-"`·빈 값은 `null`** (11/19: 이용대상·이용방법·문의처가 모두 "해당없음"인 기관이 많음). 결과 0건 → `NO_RESULT` "이 기관은 사업정보가 등록되어 있지 않아요."
- **기준 연도**: 11/19 응답에 기준 연도 필드가 없음 → `base_year` 는 `null`(필드가 생기면 자동 표시). 대신 `meta.note` "기관이 제공한 사업정보 기준이에요. 최신 사업은 기관 홈페이지에서 확인하세요."
- **실측**: 한국수자원공사 29건 · 국립중앙의료원 12건 · 한국건강가정진흥원 8건. 없는 코드(Z9999) → `NO_RESULT`.

---

## 4. `get_job_competencies` — 직무 역량 근거 (F3004) · `tools/competencies.py`

**설명 (Agent용)**
> 공고 직무나 사용자의 희망 직무에 필요한 지식·기술·태도(NCS 능력단위)를 알아야 할 때 사용한다 (매칭 분석 근거, 자소서 역량 검토, 면접 키워드).
> keywords 에는 문장이 아니라 짧은 직무 키워드 1~3개를 넣는다 (예: ['데이터베이스', '서버']).
> 공고가 정해져 있으면 그 공고의 NCS 대분류를 ncs_major 로 넣어 다른 분야 결과를 뺀다.
> NO_MATCH_IN_FIELD 이면 키워드를 바꿔 한 번 더 부른다. 받은 문구는 고치지 말고 원문 그대로 인용한다.

| 입력 | 타입 | 필수 | 설명 |
|---|---|---|---|
| `keywords` | string[] 1~3개 | ✅ | 짧은 **업무 명사**. 공백 정리·중복 제거. **15자 초과 또는 3단어 이상이면 `INVALID_INPUT`** (호출 전에 막음) |
| `ncs_major` | string | | `R600020` 또는 `20` → 끝 두 자리로 맞춤. 주면 대분류가 다른 결과를 뺀다 |
| `limit` | int 1~10 | 기본 5 | |

**11/19 확인 (`diag_work24.py`) — 설계를 '문장 입력'에서 '키워드 입력'으로 바꾼 근거**
- 문장 `"웹 서비스 백엔드 API 서버 개발 및 데이터베이스 설계"` → `{"result": {}}` **0건**. 짧은 키워드(`데이터베이스`·`서버`·`웹 개발`·`정보보호`·`네트워크`)는 각 10건 → **글자 일치 검색**.
- `result` 는 목록이 아니라 **`{능력단위명: {...}}` 딕셔너리**, 한 번에 최대 10건.
- `웹` → 섬유(18)·건설(14)·영업판매(10)·문화콘텐츠(08) 섞임, `정보보호` → 금융·보험(03) 1건 섞임 → **대분류 필터 필요**.
- `응용SW` → 0건. **분야 이름**(`정보통신`·`사업관리`)을 키워드로 넣으면 '건축물 정보통신 배관 공사'처럼 엉뚱한 결과 → Agent 가 키워드를 고를 때 분야 이름을 버린다 (7-2).

**처리**: 키워드마다 1회 호출(최대 3회) → 능력단위 코드(`ablt_unit`)로 중복 제거(`matched_keywords` 기록) → 대분류 필터 → 정렬
- 정렬: ① 여러 키워드에 함께 걸린 것 ② 지식·기술·태도가 **있는** 것 ③ 키워드별 순위를 **번갈아** (한 키워드가 자리를 다 차지하지 않게 — 11/19 '데이터베이스'가 5자리를 다 차지했던 문제)

**출력 `data` = { `units[]`, `count` }**

| 필드 | 원본 |
|---|---|
| `unit_code` | `ablt_unit` |
| `name` · `definition` | `centerLabel` · `ablt_def` |
| `ncs_major_code` | `job_lrcl_cd` 주소 끝 두 자리 (`…/대분류/_20` → `20`) |
| `ncs_major` · `ncs_mid` · `ncs_minor` · `duty` | `job_lcfn` · `job_mcn` · `job_scfn` · `job_sdvn` |
| `knowledge[]` · `skills[]` · `attitudes[]` | `knwg_tchn_attd[]` 의 주소 경로 `/지식/` · `/기술/` · `/태도/` 로 나누고 문구는 `knwg_tchn_attd_label` **원문 그대로** (중복 제거) |
| `matched_keywords[]` | 이 능력단위가 걸린 키워드 |

**`meta`**: `source`, `license`, `requested`, `applied`, `per_keyword`(키워드별 건수, 실패 −1), `filtered_out`, (실패 시) `found_fields`

| 상황 | 결과 |
|---|---|
| 모든 키워드 0건 | `NO_RESULT` "다른 직무 키워드로 바꿔 보세요" |
| 결과는 있으나 대분류가 모두 다름 | `NO_MATCH_IN_FIELD` + `meta.found_fields` (예: `["섬유·의복(18)"]`) — 키워드를 바꿀 근거 |
| 키워드 하나만 시간 초과 | 나머지로 진행, `per_keyword` −1 · `note` 기록 |
| 모든 키워드 실패 | `UPSTREAM_ERROR` |
| 키 오류 · 한도 | 나머지 키워드도 부르지 않고 바로 실패 |

**이용 조건 (공공누리 제4유형 — 출처 표시 · 비상업적 이용 · 변경 금지)**
- 지식·기술·태도·정의 문구는 **원문 그대로** 반환하고 화면에서도 고치거나 요약하지 않는다. AI 가 쓴 글은 `explanation` 처럼 **다른 필드**에 두고 "AI 참고 설명(원문 아님)"으로 표시한다.
- 응답마다 `meta.source = "고용24 표준직무기술서(한국고용정보원)"`, `meta.license` 를 붙인다.
- `lod.work.go.kr` 세부 링크(`centerURL`, `job_*_cd` 주소 등)는 **출력에서 뺀다** (고용24 저작권정책: 세부 화면 직접 링크 금지).

---

## 5. 등록 · 실행 — F3001 · `tools/registry.py`

```python
class MyInput(BaseModel):            # 입력 스키마 = Agent 에 넘기는 JSON Schema
    q: str = Field(description="...")

@tool(name="my_tool", requirement="F30xx", input_model=MyInput,
      description="언제 쓰는지 / 언제 쓰지 않는지 / 0건이면 어떻게 하는지")
def my_tool(p: MyInput, *, client=None) -> dict:
    return ok(data, source="출처", requested=..., applied=...)   # 또는 fail(ErrorCode.NO_RESULT)
```

- 새 Tool = 함수 1개 + 입력 모델 1개 + `@tool` + `app/tools/__init__.py` 에 import 한 줄. 이름이 겹치면 시작할 때 오류.
- `registry.specs()` → OpenAI function 형식 (`GET /api/tools`). **설명 · 입력 스키마만** 넘기고 함수는 넘기지 않는다. 입력 설명에는 코드표 선택지가 자동으로 들어간다 (예: `서울(R3010), 경기(R3017) …`).
- `registry.call(name, args, **deps)`: Pydantic 검증 실패 → `INVALID_INPUT "필드: 사유"`, 함수 안 예외 → `UPSTREAM_ERROR`(원문은 키 가려 로그). 등록 안 된 이름 → `INVALID_INPUT`.
- `deps` 로 `httpx.Client` 를 넘길 수 있다 → 테스트는 `httpx.MockTransport` 로 실제 API 없이 돈다.

---

## 6. 매칭 판정 (Tool 아님 — 코드 계산, AI 는 설명만) · `agent/matching.py`

AI 가 점수를 지어내지 않도록 **항목별 결과를 코드로 계산**하고, 모델에는 이 표와 Tool 결과 이름만 넘겨 "부족한 점과 준비 방향"을 쓰게 한다.

| 항목 (있을 때만) | 계산 | 값 예 |
|---|---|---|
| 직무 | 케이스 NCS ∈ 공고 NCS | `정보통신 외 6개` (맞는 분야만 표시, 안 맞으면 전체) |
| 채용 구분 | 공고 `career_code` ∈ 사용자가 고른 코드 (11/19부터 고른 것 그대로 — 신입만 고르면 신입+경력은 제외) | `신입+경력` |
| 지역 · 고용형태 | 코드 교집합 | `부산, 경기, 경북` |
| 마감 여유 | `d_day` ≥ 케이스 최소 일수 | `11일 (기준 7일)` / `마감일 없음` |
| 키워드 | `keyword_hits` 개수 | `1 / 2 — 전산` |
| 역량 | 보유 기술 ∩ 능력단위 지식·기술 문구 (부분일치) | `1 / 1 — SQL` |
| 급여 | API 에 없음 | `공고 데이터에 없음` → **unknown** |

- 결과 값: `ok`(충족) · `fail`(불충족) · **`relaxed`**(원래 조건은 아니지만 재계획으로 넓혀 통과) · `unknown`(판단 불가).
- **점수 = ok 수 / 판단 가능한 수** (unknown 은 분모에서 뺀다). relaxed 는 충족으로 세지 않는다.
- 상태: 채용 구분 fail → `excluded`(제외 · 채용 구분) / 키워드 fail → `mismatch`(키워드 불일치) / 그 밖의 fail → `excluded` / 아니면 `pass`.
- **역량 fail 은 제외 사유가 아니다** — "보유 기술과 겹치는 부분이 적으니 준비하면 좋다"는 뜻 (모델 프롬프트에도 명시).
- 화면과 실행 로그에는 항목별 표를 그대로 남긴다 (판단 근거 = Tool 결과, F3011).

---

## 7. Agent 가 Tool 을 쓰는 방식 (F3005~F3011) · `agent/graph.py`

```
plan(모델) → search(Tool) → filter(코드) ─┬→ enrich(Tool×2) → judge(코드) → explain(모델) → respond
                ▲                          ├→ replan → search (①지역 ②고용형태: 다시 조회)      ← 사용자가 고른 조건만
                │                          │        └→ filter (③마감 여유: 다시 거르기만)
                │                          ├→ release_keywords → enrich (④키워드 해제: 다시 조회 없음)
                │                          └→ respond  0건 · 고른 조건 없음 → NEED_CONFIRM (넓힐 조건 선택지)
                │                                      더 못 넓힘 → NO_RESULT_REPLAN_DONE ("조건을 조정할까요?")
         키 오류 · 한도 · 입력 오류 ────────→ respond (재계획 안 함)
```

### 7-1. 재계획 규칙 (F3009 · `agent/replan.py`) — 11/19 피드백: **자동으로 넓히지 않고 먼저 묻는다**
- 통과 후보가 **0건일 때만**. 넓힐 수 있는 조건은 **사용자가 말한 조건만** — ① 지역 → ② 고용형태(→ 전체) → ③ 마감 여유(→ 3일), 그리고 키워드 때문에 0건이면 ④ 키워드.
- **기본 동작(묻기)**: 0건이면 그 자리에서 멈추고 `stop = {code: "NEED_CONFIRM", message: "찾는 공고가 없어요. 조건을 넓혀서 다시 찾아볼까요?", options: [{kind, relaxed, from, to}…]}` 를 돌려준다. 화면은 팝업으로 선택지를 보여 주고, 사용자가 고른 조건을 `relax: ["region", …]` 로 다시 보낸다 → **고른 조건만** 넓힌다.
- 지역은 '전국'만 있는 게 아니다: `relaxRegions: ["경기", …]` 를 주면 원래 지역에 **그 지역을 더한다** (제주 → 제주·경기). 주지 않으면 전국.
- 화면 팝업에서는 직무 · 채용 구분까지 포함해 모든 조건을 select 로 바꿔 다시 찾을 수도 있다 (그때는 새 조건으로 새 검색 — '조건 바꿈' 안내).
- `autoReplan: true` 면 예전처럼 묻지 않고 ①→②→③ 순서로 넓힌다 (테스트 · 스크립트용).
- 상한 `MAX_REPLAN`(기본 3)회. ③ 은 다시 조회하지 않지만 횟수에는 센다. ④ 는 횟수에 안 세고 결과는 `mismatch` 로 보여 준다.
- Agent 는 마감 여유 · 키워드를 **API 에 보내지 않고 받은 뒤 코드로 거른다** (`min_days_left=0`, `keywords` 없이 호출) → ③ · ④ 에 재조회가 필요 없다 (이미 받은 결과 재사용).
- 키 오류 · 한도 · 입력 오류는 재계획하지 않는다.
- 재계획 기록 `{kind, relaxed, from, to, requery, step}` — 화면 표시는 이름으로 (`정규직→전체`, `제주→제주·경기`).

### 7-2. 보강 (enrich, F3007)
- 통과 후보 **앞 3건만** 기관 사업 · 직무 역량을 붙인다 (호출 수 절약).
- `get_job_competencies.keywords` 는 **모델이 공고마다** 공고명·직무 분야·응시자격·우대사항을 읽고 고른다. 코드가 다시 확인: 15자 초과 · 3단어 이상 · **NCS 분야 이름**(`codes.json` 25개)은 버리고, 남는 게 없으면 사용자 키워드로.
- `ncs_major` 는 공고에 분야가 여러 개면(예: 02 경영 + 20 정보통신) **사용자가 고른 분야**를 쓴다 (11/19 한국마사회: 첫 분야 02 로 걸러 역량이 빠졌던 문제).
- **같은 입력은 한 번만** 부른다 (같은 기관 · 같은 키워드+분야 캐시).
- 보강 Tool 실패(`TIMEOUT` 등)는 `errors[]` 에 남기고 계속, `NO_RESULT`/`NO_MATCH_IN_FIELD` 는 "정보 없음"으로 둔다.

### 7-3. 모델이 하는 일 (`agent/gms_llm.py`, 대역 `agent/fake_llm.py`)
| 일 | 모델 | 코드가 지키는 것 |
|---|---|---|
| `plan` — 부를 Tool | GMS | 목록에 없는 이름은 버림, `search_job_postings` 는 항상 포함 |
| `competency_keywords` — 역량 Tool 입력 | GMS | 7-2 규칙 |
| `explain` — 공고별 설명 2문장 | GMS | 판정표 · Tool 결과 이름만 사용, 숫자·급여 추측 금지, 영어 표시(ok/fail) 금지, 해요체 |
| `answer` — 전체 안내 | **코드 문장** | 건수 · 넓힌 조건뿐인 사실 문장이라 모델에 맡기지 않음 (11/19 모델이 사실과 다르게 바꿔 말함) |

- GMS 호출이 실패하면 그 단계만 대역으로 이어 가고 `failures`(키 가림)에 남긴다 — 서비스는 멈추지 않는다.
- `AGENT_LLM=auto`(GMS 키 있으면 GMS) · `gms` · `fake`.

---

## 8. 확인 방법

| 무엇 | 명령 | 기대 |
|---|---|---|
| 단위 테스트 (실제 API 없음) | `python -m pytest -q` | 전부 통과 |
| F3002 실제 | `python scripts/live_check_postings.py [--raw]` | 정상 · 키워드 · 키워드만 0건 · 틀린 키(`API_KEY_INVALID`) |
| 조회 조건 쉼표 | `python scripts/diag_params.py` | 채용구분 쉼표만 0건 |
| F3003 실제 | `python scripts/live_check_institution.py` | 공고 → 기관 사업 연결 · 없는 코드 `NO_RESULT` · 형식 `INVALID_INPUT` |
| 사업정보 기관코드 | `python scripts/diag_biz.py` | 두 코드 같은 건수 |
| F3004 실제 | `python scripts/live_check_competencies.py` | 분야 필터 · `NO_RESULT` · `NO_MATCH_IN_FIELD` · 문장 `INVALID_INPUT` |
| 고용24 응답 모양 | `python scripts/diag_work24.py` | 키워드별 건수 · 첫 결과 전체 |
| Agent | `python scripts/run_agent.py [--gms] [--events]` | 대표(재계획 없음) · 재계획(지역→고용형태→마감→키워드) |
| 화면까지 한 번에 (2단계 · 3단계) | `python scripts/check_step2.py` · `check_step3.py` | 검색 → 상세 → 계획 → 자소서 검토 → 인재상 → 면접 키워드 (실제 API · GMS) |
| 일정 Tool (F3023) | `python -m pytest -q tests/test_schedule_tools.py` | 로컬 등록 · 조회 · 실패 코드 → Google 구현체도 같은 칸 → 할 일이 일정 제안 이유에 반영 |
| 그래프 구조 | `python scripts/print_graph.py [--ascii]` | 노드 · 갈림길 |
| 실행 로그 샘플 | `python scripts/export_run_logs.py [실행id …] [--replan]` | `docs/실행로그_샘플/<id>.md · .json` |
| API | `uvicorn app.main:app --reload` → `/docs` | `/api/tools` · `/api/agent/search` · `/api/runs` |

---

## 9. 로컬 Tool · 확장 (같은 방식으로 등록)

### 9-1. 로컬 Tool (외부 API 없이 이 서버의 자료로) · `tools/resume_review.py` · `tools/keywords.py`

공통: **모델이 낸 결과도 코드가 원문과 대조해 남긴다** — 원문에 없는 말 · 위치가 틀린 지적은 버리고(`dropped`), 모델이 없거나 실패하면 규칙 · 원문에서 코드로 뽑는다(대역).

| Tool | 언제 쓰는지 | 입력 | 출력 `data` | 코드 검증 |
|---|---|---|---|---|
| `review_resume` | 자소서 문항 하나를 검토할 때 | `text`(1~5000자) · `limit` · `context`{문항 · 응시자격 · 우대사항 · 기관 사업 · 역량} | `items[]`{kind: spelling·spacing·suggest, from, to, reason, start, end} · `keywords[]` · `droppedDetail[]` | 규칙표(띄어쓰기·맞춤법 · 모호한 다짐) 먼저 → 모델 지적은 `from` 이 본문에 그대로 있어야 · `from≠to` · 위치는 코드가 계산 · 겹치면 하나만 · 제안 최대 5개 |
| `extract_talent_keywords` | 공고가 원하는 인재상 키워드가 필요할 때 | 공고명 · `focus`(내 직무·키워드) · 응시자격 · 우대사항 · 직무기술서 태도·기술 | `wanted[]`{text, src} | 출처 글에 **실제로 있는 말만** (공백 무시 부분일치) · 직무가 여러 개인 공고는 내 직무 관련만 |
| `extract_interview_keywords` | **자소서 제출 완료 후** 면접 준비 | 제출 자소서 · 기관 · 기관 사업 · 역량 · `avoid`(다시 뽑기: 이전 키워드) | `keywords[]`{text, src} · `questions[]`{id, q, hint, done, memo} | 출처 글에 있는 말만 · 직무기술서 키워드 최대 2개 · 질문 hint 는 키워드 중 하나 · 다시 뽑기는 이전과 다르게(대역은 다음 것으로 돌려 씀) |

- 다시 뽑기(11/20): `GET /api/resumes/{id}/interview?refresh=true` → `avoid` 에 이전 키워드를 넣어 부른다. 같은 질문이 다시 나오면 **연습 완료 · 메모를 이어 간다** (`PUT …/interview/questions/{qid}` 로 저장).
- GMS 구조화 출력은 **dict 칸을 받지 않는다** (11/19 400 오류) → 모든 출력 모델은 칸을 정해 둔 Pydantic 모델 (`test_structured_schemas_have_no_free_dict`).

### 9-2. 공고 가져오기 (Tool 아님 — 서버 기능) · `services/posting_import.py`

API 에 없는 공고(잡코리아 · 사람인 · 기관 홈페이지)를 **링크나 PDF 로 읽어 '직접 추가' 양식을 채운다**. 저장은 사용자가 확인 · 수정한 뒤.

| 단계 | 처리 |
|---|---|
| 링크 읽기 | http/https 만 · **내부망(사설 IP · localhost · 169.254…) 거절 — 리디렉트마다 다시 검사** (SSRF 방지) · 10초 · HTML 3MB · PDF 10MB · 리디렉트 3번 |
| 본문 찾기 | `<script>/<nav>/<footer>` 글 버림 · **JSON-LD `JobPosting`** 이 있으면 기관 · 제목 · 마감 · 지역 · 고용형태를 그대로 · **상세요강을 따로 불러오는 화면도 함께 읽음** (11/20 잡코리아 `GI_Read_Comt_Ifrm` · 사람인 `view-detail` · 같은 사이트 iframe) |
| 칸 채우기 | 모델(구조화 출력 `Draft`) → **원문에 있는 말만** (기관명 · 공고명 · 자격 · 우대 줄), 선택 칸(지역 · 고용형태 · 직무)은 목록 값만 · '핵심역량 · 인재상 · 복리후생'은 우대사항에 넣지 않음 · 모델이 없으면 제목 줄 아래 몇 줄을 그대로 |
| 실패 코드 | `BAD_URL` · `PRIVATE_URL` · `FETCH_BLOCKED`(401·403·429…: "링크로는 읽을 수 없어요") · `FETCH_EMPTY`(로그인 · 화면을 띄워야 나오는 페이지) · `NOT_FOUND` · `TIMEOUT` · `UPSTREAM_ERROR` · `BAD_FILE` · `PDF_NO_TEXT`(스캔 이미지) · `NO_FIELDS` |
| 안내 | 상세요강을 못 읽으면 `notes`: "요약 정보만 채웠어요 — PDF 로 저장해 [PDF로 채우기]" |

- 막힌 사이트는 **우회하지 않는다** (사이트 약관 존중 — 사용자 요청 시 한 페이지만 읽음).

### 9-3. 일정 Tool (F3023 심화) · `tools/schedule.py` — 레지스트리에 등록 (로컬 서버 API 툴)

**입출력 형식을 먼저 정하고, 구현체 둘을 갈아 끼운다.** 출력 칸은 구현체와 상관없이 같다 (`test_schedule_tools.py` 가 대조).

| Tool | 입력 | 출력 `data` | 실패 |
|---|---|---|---|
| `list_schedule` | `start` YYYY-MM-DD(포함) · `end`(포함 안 함, 100일 이내) · `exclude_plan_id`(선택 — 다시 짜는 계획의 일정은 뺌) | `events[]{date, end, title, source: local\|google, kind: plan\|todo\|google, planId}` · `count` · `provider` | `INVALID_INPUT`(날짜 형식 · 범위) · Google 쪽 오류 코드. **일정이 없으면 실패가 아니라 `count: 0`** |
| `register_schedule` | **`plan_id` 하나만** — 제목 · 날짜는 서버가 저장소의 계획에서 읽는다 (모델이 지어낼 자리 없음) | `planId` · `events[]`(위와 같은 모양) · `count` · `provider` | `NOT_FOUND`(없는 계획) · `NOT_CONNECTED` · `GOOGLE_EXPIRED` · `GOOGLE_FORBIDDEN` · `RATE_LIMIT` · `TIMEOUT` · `UPSTREAM_ERROR` |

| 구현체 | 등록 | 조회 |
|---|---|---|
| `LocalCalendar` (먼저 확인) | 사용자별 저장소 `calendar` 에 계획의 단계 + 마감을 일정으로 (다시 부르면 덮어씀 — 중복 없음) | 등록한 일정(지운 계획 것은 제외) + **할 일**(완료 안 한 것) |
| `GoogleCalendar` (교체) | Calendar API v3 — 단계 · 마감을 종일 일정으로, `extendedProperties.private.app=jobprep` 로 표시해 **다시 보내면 고치고**, 없어진 단계는 지움. '취업준비' 캘린더 자동 생성 | 기본 캘린더의 내 일정 (우리가 보낸 일정은 뺌) |

- 고르기: `deps["provider"]` > `.env` `CALENDAR_PROVIDER` (`auto` 기본 = 연결돼 있으면 Google, 아니면 로컬 · `local` · `google`).
- 쓰는 곳: 일정 제안(`POST /api/plans/suggest`)이 `list_schedule` 을 먼저 부르고(실행 로그 tool 줄), 초안 · 검토 기간에 걸친 일정을 **이유 문장에 반영** ("할 일 12/03 토익 시험 — 그날은 분량을 줄이세요"). [Google 로 보내기] 버튼(`POST /api/plans/{id}/calendar-sync`)은 `register_schedule` 을 `provider=google` 로 부른다.
- `.ics` 내보내기(`GET /api/plans/{id}/ics`)는 Google 없이 다른 캘린더 앱으로 옮길 때.
- 연결은 **Google 로그인 한 번으로** (사용자 만들기 + 캘린더 권한, 11/20). 동의 화면에서 캘린더만 빼면 로그인은 되고 캘린더만 '연결 안 됨'.

### 9-4. 앞으로 같은 방식으로 붙일 것
- `search_labor_law`(F3022, Vector DB 검색) — `NO_INDEX` 실패 코드 · 근거 문서 · 출처 반환.

---

### 변경 기록
| 날짜 | 내용 |
|---|---|
| 11/18 | 초안 — 외부 API 3종 확정, 공통 응답 형식, 실패 코드 |
| 11/19 | 키 분리(채용정보 · 사업정보), 코드 정의서 v1.2 반영, 채용구분 코드 거르기 · 3쪽 조회, 기관코드 `pblntInstCd`, 사업정보 기준 연도 없음, 고용24 문장 → 키워드 입력, 역량 정렬, 매칭 `relaxed`, Agent 사용 방식(7장) |
| 11/19 (피드백) | 채용구분 하나씩(`career_codes`), 재계획은 묻고 나서(`NEED_CONFIRM` · `relax` · `relaxRegions`), 로컬 Tool 3개(9-1) |
| 11/20 | 공고 가져오기(링크 · PDF · 상세요강, 9-2), Google 로그인 · 사용자별 데이터, 캘린더 연동(9-3), 면접 키워드 다시 뽑기(`avoid`) |
| 11/20 (제출 정리) | 일정 Tool 2개를 레지스트리에 등록 · 로컬/Google 구현체 분리(9-3), 공통 실패 코드에 `NOT_FOUND` · `NOT_CONNECTED` · `GOOGLE_*` 추가, 재계획 마감 여유 목표값 `relaxMinDays`, 계획 Tool 이유를 이벤트에 |