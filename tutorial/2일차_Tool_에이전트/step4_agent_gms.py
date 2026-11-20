"""[강사용] 2일차 — 가짜 모델 자리에 GMS 끼우기      

준비:
    .env.example 을 복사해 .env 로 만들고 GMS_API_KEY(GMS 키) · KOBIS_API_KEY 를 붙여넣는다
    .env 는 git · 제출물 · 화면 공유에 올리지 않는다

실행:
    python step4_agent_gms.py

step3_agent.py 의 그래프는 그대로이고, fake_plan · fake_answer 자리에
진짜 모델을 부르는 llm_plan · llm_answer 를 끼우기만 한다.

■ 이 파일로 보여 줄 것
  1. 주소(base_url) · 키 · 모델 세 가지만 GMS 용이다
  2. 계획서 양식(Plan)이 모델의 출력을 묶는다
  3. 그래프는 한 글자도 바꾸지 않고, 가짜 함수 두 개만 진짜로 바뀐다

■ 시연 순서
  ① (전날) 진짜 GMS 키로 한 번 실행해 출력 화면을 캡처해 둔다 — 수업 중 GMS 가 막히면 그 화면으로 설명
  ② 같은 질문을 두 번 보내 계획(tools · deadline)이 같은지 본다

■ 비유
  같은 통화 앱에서 전화번호만 바꿔 다른 사람에게 거는 것 — 라이브러리는 그대로, 주소와 키만 GMS.

■ 질문 거리
  Q. OpenAI 키를 써도 되나요?
     → 이 과정은 SSAFY GMS 키를 쓴다. 키는 .env 에만
  Q. 결과가 매번 다른데요?
     → 모델의 계획은 흔들릴 수 있다. 그래서 계산 · 판단은 코드에 두었다

■ 막히면
  · 401  →  키 문제 — 오타 · 만료
  · 404  →  주소 문제 — base_url
  · KeyError: 'GMS_API_KEY'  →  .env 위치(실행 폴더) · load_dotenv()
"""
import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field

from step3_agent import make_graph
from step2_tools import catalog

load_dotenv()

# [설명] 주소(base_url) · 키 · 모델 세 가지만 GMS 용. 나머지는 OpenAI 라이브러리 그대로.
llm = ChatOpenAI(
    model="gpt-5.4-nano",
    api_key=os.environ["GMS_API_KEY"],             # GMS 키
    base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
)

# [설명] 모델이 채울 계획서 양식. 1일차 Pydantic 이 요청 본문을 선언한 것과 같다. description 이 곧 지시문.
class Plan(BaseModel):                                # 모델이 채울 계획서 양식
    tools: list[str] = Field(description="부를 Tool 이름 순서대로. 없으면 []")
    deadline: str | None = Field(None, description="끝날 시각 HH:MM. 말 안 했으면 비움")

planner = llm.with_structured_output(Plan)

# [설명] catalog() — 이름 · 설명 · 입력 규격만 넘긴다. 모델은 이 문장만 보고 Tool 을 고른다.
def llm_plan(user: str) -> dict:
    p = planner.invoke(f"Tool 목록: {catalog()}\n요청: {user}")
    return p.model_dump()

# [설명] '이 값만 사용' — 판단 결과 밖의 숫자를 지어내지 않게.
def llm_answer(user: str, judged: list) -> str:
    lines = "\n".join(f"- {j}" for j in judged) or "(Tool 결과 없음)"
    prompt = (f"요청: {user}\n판단 결과(이 값만 사용):\n{lines}\n"
              "제외된 영화는 이유를 함께, 세 문장 이내로 답해.")
    return llm.invoke(prompt).content

if __name__ == "__main__":
    app = make_graph(llm_plan, llm_answer)            # 그래프는 그대로
    print(app.invoke({"user": "오늘 밤 11시 전에 끝나는 영화 있어?"})["answer"])


# ── 직접 바꿔 보기 ─────────────────────────────────────────
#  · 같은 질문을 두 번 보내 보세요 → 계획(tools · deadline)이 매번 같은가요?
#  · 질문을 "내일 저녁 9시 전에 끝나는 영화" 로 바꿔 보세요 → deadline 이 "21:00" 으로 채워지나요
#  · Plan 의 description 문장을 지우면 모델이 무엇을 못 채우게 되나요?
#  (강사) 언제 시킬지: 모두 GMS 가 되는 학생에게. 안 되는 학생은 step3_agent.py --fake 의 직접 바꿔 보기로.
