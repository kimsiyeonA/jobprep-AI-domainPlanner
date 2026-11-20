"""같은 질문을 GMS 에 두 번 보낸다 (Tool 없이, 모델의 기억만으로)

실행 (2일차 폴더에서. .env 의 GMS_API_KEY = GMS 키):
    python step1_ask_twice.py
    python step1_ask_twice.py "어제 박스오피스 3위 영화 러닝타임 알려줘"     질문을 바꿀 때
"""
import os
import sys

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI

load_dotenv()

QUESTION = "어제 박스오피스 1위 영화와 러닝타임 알려줘"      # 슬라이드와 같은 질문

key = os.getenv("GMS_API_KEY")
if not key:
    sys.exit("GMS_API_KEY 가 없습니다. .env 위치(실행 폴더)와 이름을 확인하세요.")

llm = ChatOpenAI(
    model="gpt-5.4-nano",
    api_key=key,                                            # GMS 키
    base_url="https://gms.ssafy.io/gmsapi/api.openai.com/v1",
    timeout=30, max_retries=1,                              # 막히면 오래 기다리지 않는다
)

def ask(question: str) -> str:
    return llm.invoke(question).content                     # Tool 도, 검색도 없다 // 진짜 발사

if __name__ == "__main__":
    question = " ".join(sys.argv[1:]) or QUESTION
    print("질문:", question)
    for i in (1, 2):
        try:
            answer = ask(question)
        except Exception as e:                              # 오류 원문은 화면에 띄우지 않는다
            print(f"\n[{i}번째] GMS 호출 실패 ({type(e).__name__}) — 슬라이드 예시로 설명합니다.")
            break
        print(f"\n[{i}번째 답]\n{answer}")
