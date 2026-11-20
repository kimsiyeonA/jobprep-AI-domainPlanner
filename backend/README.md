# backend — 취업준비 플래너 API (FastAPI)

## 실행
```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp ../.env.example ../.env    # 키를 넣는다 (.env 는 절대 커밋하지 않음)
uvicorn app.main:app --reload --port 8000
```
- `GET /api/health` — 서버 상태 + 키 **설정 여부만**(true/false)
- `GET /api/tools` — 등록된 Tool 명세 (Agent 에 넘기는 것과 같음)

## 테스트
```bash
python -m pytest -q                         # 실제 API 호출 없음 (MockTransport)
python scripts/live_check_postings.py       # 실제 API 확인 (내 PC, .env 필요)
python scripts/live_check_postings.py --raw # 원본 필드 이름까지 출력
python scripts/collect_codes.py --dry       # 코드표에 새로 들어갈 코드 미리 보기
python scripts/collect_codes.py             # 실제 응답에서 코드표(codes.json) 채우기
```

## 키 (.env — 루트)
| 변수 | API | 쓰는 Tool |
|---|---|---|
| `RECRUITMENT_KEY` | 재정경제부_공공기관 채용정보 조회서비스 | F3002 search_job_postings |
| `BIZ_KEY` | 재정경제부_공공기관 사업정보 조회서비스 | F3003 get_institution_info |
| `WORK24_KEY` | 고용24 표준직무기술서 | F3004 get_job_competencies |
| `GMS_API_KEY` · `LLM_MODEL` | SSAFY GMS | Agent |

공공데이터포털 키는 활용신청한 API마다 따로 받은 **Decoding** 키를 넣는다.

## 구조
```
app/
  core/
    config.py      설정 (.env 읽기, 키는 코드에 없음)
    responses.py   공통 응답 ok()/fail() + 실패 코드
    security.py    로그·메시지 키 가림
  tools/
    registry.py    F3001 Tool 등록 (@tool) · 실행(call) · 명세(specs)
    datagokr.py    공공데이터포털 공통 호출 + 실패 코드 변환
    codes.py       코드표 읽기 · 이름→코드 변환
    data/codes.json  코드표 (collect_codes.py 로 채움)
    job_postings.py  F3002 search_job_postings
  main.py          FastAPI
tests/             pytest
scripts/           실제 API 확인 스크립트
```

## Tool 추가 방법
```python
class MyInput(BaseModel):
    q: str

@tool(name="my_tool", requirement="F30xx", input_model=MyInput,
      description="언제 쓰는지 / 언제 쓰지 않는지 / 0건이면 어떻게 하는지")
def my_tool(p: MyInput, *, client=None) -> dict:
    ...
    return ok(data, source="출처", requested=..., applied=...)   # 또는 fail(ErrorCode.NO_RESULT)
```
그리고 `app/tools/__init__.py` 에 import 한 줄 추가.

## 규칙
- Tool 은 예외를 던지지 않는다 → 항상 `{ok:true,data,meta}` / `{ok:false,error:{code,message}}`
- 실패 메시지에 키·URL·traceback 을 넣지 않는다. 상세는 서버 로그(키 가림)에만.
- 키워드는 API 로 보내지 않고 받은 뒤 코드로 부분일치 (공고명·응시자격·우대사항).
- 신입 = R2010 + R2030 (신입·경력 공고 포함).
- 지역·고용형태·NCS 입력은 코드('R3010')와 이름('서울') 둘 다 받는다. 모르는 이름은 INVALID_INPUT.
