"""로깅 서브 Agent (F3013) — 실행이 끝나면 기록(run_events)만 보고 요약 한 문단을 쓴다.

- 입력은 이미 키가 가려진 기록 줄뿐. 기록에 없는 사실을 만들지 않게 한다.
- GMS 가 없거나 실패하면 코드 문장(template)으로 — 요약이 비어 있지 않게.
"""
import logging
import time

from pydantic import BaseModel, Field

log = logging.getLogger("logging_agent.summary")


def template(run: dict, rows: list[dict]) -> str:
    """코드로 만드는 요약 (대역이자 GMS 실패 시 대신)."""
    parts = []
    reps = [r for r in rows if r["node"] == "replan"]
    if reps:
        parts.append("조건을 " + " → ".join(r["input"] for r in reps) + " 순서로 넓혀 다시 찾았어요")
    res = run.get("result") or {}
    stop = res.get("stop") or {}
    if stop:
        parts.append(f"결과: {stop.get('message', stop.get('code'))}")
    elif run.get("kind") == "search":
        parts.append(f"{res.get('total', 0)}건 중 {res.get('passed', 0)}건이 통과했어요")
    errs = [r for r in rows if r["tone"] == "err" and r["node"] != "respond"]
    if errs:
        listed = ", ".join(r["step"] + " " + r["result"] for r in errs[:3])
        parts.append(f"오류 {len(errs)}건({listed})")
    else:
        parts.append("오류는 없었어요")
    slow = max((r for r in rows if r.get("ms")), key=lambda r: r["ms"], default=None)
    if slow:
        parts.append(f"가장 오래 걸린 단계는 {slow['step']}({slow['ms']}ms)")
    head = f"Tool {run.get('tool_calls', 0)}회 · LLM {run.get('llm_calls', 0)}회 · {run.get('total_ms', 0)/1000:.1f}초. "
    return head + ". ".join(parts) + "."


class Summary(BaseModel):
    text: str = Field(description="한국어 해요체 2~3문장")


class Summarizer:
    """GMS 로 요약. chat 은 GmsLLM 과 같은 ChatOpenAI (테스트에서는 가짜)."""

    def __init__(self, chat=None):
        self.chat = chat

    def __call__(self, run: dict, rows: list[dict]) -> str:
        if self.chat is None:
            return template(run, rows)
        lines = "\n".join(f"- [{r['node']}] {r['step']} | {r['input']} | {r['result']} | {r['ms'] or '-'}ms" for r in rows)
        prompt = f"""아래는 취업 준비 Agent 한 번 실행의 기록이다. 이 기록만 보고 해요체 2~3문장으로 요약해라.
무엇을 조회했는지, 재계획을 했다면 무엇을 왜 넓혔는지, 오류·지연이 있었는지를 쓴다. 기록에 없는 사실은 쓰지 않는다.
- 재계획은 [replan] 줄만 재계획이다. [replan] 줄이 없으면 "재계획은 없었어요"라고 쓴다.
  공고마다 get_institution_info · get_job_competencies 를 따로 부른 것은 재계획이 아니다.
- 0건 · NO_RESULT 는 오류가 아니라 '결과 없음'이다. 문장은 해요체("~했어요")로.
제목: {run.get('title')} / 상태: {run.get('status_label')} / Tool {run.get('tool_calls')}회 / 총 {run.get('total_ms')}ms
{lines}"""
        t0 = time.perf_counter()
        try:
            out = self.chat.with_structured_output(Summary).invoke(prompt)
            log.info("요약 %dms", (time.perf_counter() - t0) * 1000)
            return out.text
        except Exception as e:
            log.warning("요약 GMS 실패 → 코드 문장: %s", type(e).__name__)
            return template(run, rows)


def default_summarizer():
    """AGENT_LLM / GMS 키에 따라 고른다 (Agent 와 같은 규칙)."""
    from app.core.config import get_settings
    s = get_settings()
    if s.agent_llm == "fake" or not s.gms_api_key:
        return Summarizer(chat=None)
    try:
        from app.agent.gms_llm import GmsLLM
        return Summarizer(chat=GmsLLM().chat)
    except Exception:
        return Summarizer(chat=None)
