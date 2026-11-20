"""[강사용] 2일차 — 미니 에이전트 (분석 → 실행 → 판단 → 응답)     

실행:
    python step3_agent.py            진짜 KOBIS + 가짜 모델(대역 배우)
    python step3_agent.py --fake     KOBIS 도 연습용 응답으로 — 키 · 네트워크 없이 돈다

이 파일의 순서
    1. State · latest_start    — 노드끼리 주고받는 쪽지, 계산은 코드가 한다
    2. make_graph              — 작업대 넷(analyze · dispatch · judge · respond)과 컨베이어(엣지)
    3. fake_plan · fake_answer — 진짜 모델 자리에 끼우는 대역 (step4_agent_gms.py 에서 진짜로 바꾼다)

■ 이 파일로 보여 줄 것
  1. 모델은 무엇을 부를지 고르고, 부르는 일과 계산은 우리 코드가 한다
  2. 노드는 쪽지(State) 한 장을 주고받고, 바꾼 칸만 돌려준다
  3. 가짜 모델로 그래프를 먼저 확인한다 — GMS 가 막혀도 여기까지는 모두 따라온다

■ 수업 흐름 (PPT 쪽 · 시각)
  ┌ State · latest_start     31쪽 · 10:06~10:09   쪽지 · 계산은 코드가
  ├ analyze · dispatch       32쪽 · 10:09~10:15   앞 결과 → 뒤 입력
  ├ judge · respond          33쪽 · 10:15~10:19   실패도 사유를 남긴다
  ├ 엣지                       34쪽 · 10:19~10:23   Tool 이 필요 없으면 건너뛴다
  └ fake_plan · fake_answer  35쪽 · 10:23~10:27   python step3_agent.py --fake

■ 시연 순서
  ① python step3_agent.py --fake → 영화 A 20:18 · 영화 B 20:09 · 영화 C 제외 + '안녕' 한 줄
  ② fake_plan 의 deadline 을 바꿔 다시 실행 — 계산이 코드에서 일어나는 것을 확인

■ 비유
  공장 라인의 작업대 넷 — 1번(모델)은 주문서를 읽는 사람, 2 · 3번(코드)은 기계, 4번(모델)은 포장해 내보내는 사람. 쪽지는 릴레이 바통.

■ 질문 거리
  Q. 왜 모델이 Tool 을 직접 실행하지 않나요?
     → 모델은 부탁(계획)만 한다. 실행을 코드가 해야 실패를 값으로 다루고 기록할 수 있다
  Q. 왜 latest_start 는 Tool 이 아니죠?
     → 계산은 코드가 — 모델에게 맡기면 틀려도 근거를 댈 수 없다 (29쪽)

■ 막히면
  · 응답이 비어 있다  →  END 로 가는 엣지가 빠졌는지
  · ImportError: TypedDict  →  from typing import TypedDict
  · {'실패': 'KOBIS_API_KEY가 없습니다.'}  →  .env 가 없거나 비었다 → --fake 로 먼저
"""
from datetime import datetime, timedelta
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from step2_tools import TOOLS, fail

# [설명] 노드끼리 주고받는 쪽지. 노드는 바꾼 칸만 dict 로 돌려준다.
class State(TypedDict, total=False):
    user: str        # 사용자 요청
    plan: dict       # {"tools": [...], "deadline": "23:00"}
    results: dict    # Tool 이름 → 결과
    judged: list     # 판단 결과 (코드가 계산)
    answer: str      # 최종 답변

# [설명] 계산은 코드가 — 23:00 − (148 + 30) = 20:02. 모델에게 시키면 틀려도 근거를 댈 수 없다.
BUFFER_MIN = 30      # 광고 · 입장 시간

def latest_start(deadline: str, show_tm: int) -> str:
    """마감에서 거꾸로 센다 — 계산은 코드가 한다."""
    end = datetime.strptime(deadline, "%H:%M")
    return (end - timedelta(minutes=show_tm + BUFFER_MIN)).strftime("%H:%M")

# [설명] llm_plan · llm_answer 를 '꽂는' 구조. 가짜를 꽂으면 리허설, GMS 를 꽂으면 실전 (37쪽).
# [연결] emit 은 오후 로깅의 자리. 기본값이 아무것도 안 하는 함수라 지금은 조용하다 (40쪽).
def make_graph(llm_plan, llm_answer, emit=lambda *a, **k: None):
    # [설명] ① 모델은 '무엇을 부를지' 만 정한다. 계획서 모양: {"tools": [...], "deadline": "23:00"}
    def analyze(s):                                  # ① 모델: 무엇을 부를까
        plan = llm_plan(s["user"])
        emit("plan", tools=plan["tools"], deadline=plan.get("deadline"))
        return {"plan": plan}

    # [설명] Tool 호출 앞뒤로 외친다(tool.call · tool.result). 없는 Tool 이름도 NOT_FOUND 값으로.
    def run_tool(name, **args):    # 호출 앞뒤로 기록
        emit("tool.call", tool=name, args=args)
        tool = TOOLS.get(name)
        out = tool.run(**args) if tool else fail("NOT_FOUND", "없는 Tool")
        emit("tool.result", tool=name, ok=out["ok"])
        return out

    def dispatch(s):                                 # ② 코드: Tool 실행
        results = {}
        for name in s["plan"]["tools"]:
            # [설명] 앞 결과 → 뒤 입력 (F3007). 박스오피스의 movie_cd 로 상세를 부른다.
            if name == "get_movie_detail":          # 앞 결과 → 뒤 입력
                box = results.get("get_box_office", {})
                movies = box.get("data", {}).get("movies", [])
                results[name] = [run_tool(name, movie_cd=m["movie_cd"])
                                for m in movies]
            else:
                results[name] = run_tool(name)
        return {"results": results}

    # [설명] ③ 제약 판단은 코드가. 실패 · 제외도 사유를 남겨 답변에 넣는다 (F3011).
    def judge(s):                                    # ③ 코드: 제약 판단
        deadline = s["plan"].get("deadline")
        judged = [{"실패": r["error"]["message"]}       # 실패도 사유를 남긴다
                  for r in s["results"].values() if isinstance(r, dict) and not r["ok"]]
        for r in s["results"].get("get_movie_detail", []):
            if not r["ok"]:
                judged.append({"제외": r["error"]["message"]})
            elif deadline:
                d = r["data"]
                judged.append({"영화": d["movie_nm"], "러닝타임": d["show_tm"],
                               "늦어도 시작": latest_start(deadline, d["show_tm"])})
        return {"judged": judged}

    # [설명] ④ 모델은 judged 만 보고 문장을 만든다. 숫자를 새로 만들지 않게 프롬프트로 막는다 (step4_agent_gms.py).
    def respond(s):                                  # ④ 모델: 문장으로
        return {"answer": llm_answer(s["user"], s.get("judged", []))}

    # [설명] 노드를 고치지 않고 감싸서 step.enter · step.exit 를 외친다.
    def traced(name, fn):     # 단계 진입 · 종료 기록
        def run(s):
            emit("step.enter", step=name)
            out = fn(s)
            emit("step.exit", step=name)
            return out
        return run

    g = StateGraph(State)
    for name, fn in [("analyze", analyze), ("dispatch", dispatch),
                     ("judge", judge), ("respond", respond)]:
        g.add_node(name, traced(name, fn))
    g.add_edge(START, "analyze")
    # [설명] Tool 이 필요 없는 요청("안녕")은 dispatch · judge 를 건너뛴다.
    g.add_conditional_edges("analyze",               # Tool이 필요 없으면
        lambda s: "dispatch" if s["plan"]["tools"] else "respond")
    g.add_edge("dispatch", "judge")
    g.add_edge("judge", "respond")
    g.add_edge("respond", END)
    return g.compile()

# ── 대역 배우(가짜 LLM)로 리허설 ─────────────────────────────
# [설명] 대역 배우. 문장을 읽지 않고 '안녕' 만 구분한다.
def fake_plan(user):
    if "안녕" in user:
        return {"tools": [], "deadline": None}
    return {"tools": ["get_box_office", "get_movie_detail"],
            "deadline": "23:00"}

def fake_answer(user, judged):
    if not judged:
        return "(Tool 없이 답함) 안녕하세요!"
    return "\n".join(str(j) for j in judged)

if __name__ == "__main__":
    import sys
    if "--fake" in sys.argv:                     # 키 · 네트워크 없이 연습할 때
        import fake_kobis; fake_kobis.install()
    app = make_graph(fake_plan, fake_answer)
    print(app.invoke({"user": "오늘 밤 11시 전에 끝나는 영화 있어?"})["answer"])
    print(app.invoke({"user": "안녕"})["answer"])


# ── 직접 바꿔 보기 ─────────────────────────────────────────
#  · fake_plan 의 deadline 을 "21:00" 으로 바꾸면? → '늦어도 시작' 이 어떻게 바뀌나요
#  · fake_plan 의 tools 에서 "get_box_office" 를 빼면? → dispatch 가 영화 코드를 어디서 받나요
#  · 질문을 "내일 저녁 9시 전에 끝나는 영화" 로 바꿔 보세요 → 가짜 모델은 문장을 읽지 않습니다. 진짜 모델이 필요한 이유
#  (강사) 언제 시킬지: 첫째는 리허설 직후 모두에게, 셋째는 GMS 로 넘어가기 직전의 질문으로.
