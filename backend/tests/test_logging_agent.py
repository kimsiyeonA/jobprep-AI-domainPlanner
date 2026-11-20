"""로깅 서브 Agent · 기록기 단위 테스트."""
from app.agent.events import EventBus
from app.logging_agent.recorder import SqliteRecorder, get_run, search_title
from app.logging_agent.summarizer import Summarizer, template


def test_title_from_conditions():
    assert search_title({"ncs": "R600020", "careers": ["R2010"], "regions": ["R3010"], "hireTypes": ["R1010"]}) \
        == "정보통신 · 신입 · 서울 · 정규직 찾기"
    assert search_title({}) == "공고 찾기"


def test_recorder_masks_and_survives_bad_event():
    bus = EventBus()
    bus.subscribe(SqliteRecorder())
    bus.publish("session.start", "r1", kind="search", title="t", conditions={})
    bus.publish("tool.call", "r1", tool="x", args={"q": "serviceKey=SECRET1234"})
    bus.publish("tool.result", "r1", tool="x", ok=False, code="TIMEOUT", ms=15000)
    bus.publish("weird.event", "r1")                                    # 모르는 이벤트는 무시
    bus.publish("done", "r1", total=0, passed=0, stop=None)
    r = get_run("r1")
    tool = r["events"][0]
    assert "SECRET1234" not in tool["input"] and tool["tone"] == "err" and tool["ms"] == 15000
    assert r["status"] == "warn" and r["statusLabel"] == "오류 1"
    assert "TIMEOUT" in r["summary"] and "가장 오래 걸린 단계는 x(15000ms)" in r["summary"]


def test_llm_rows_counted():
    bus = EventBus()
    bus.subscribe(SqliteRecorder())
    bus.publish("session.start", "r2", title="t")
    bus.publish("llm.call", "r2", purpose="Keywords", model="gpt-5.4-nano", ok=True, ms=900)
    bus.publish("llm.call", "r2", purpose="Text", model="gpt-5.4-nano", ok=False, ms=30)
    bus.publish("done", "r2", total=1, passed=1, stop=None)
    r = get_run("r2")
    assert r["llmCalls"] == 2 and [e["step"] for e in r["events"][:2]] == ["역량 키워드 고르기", "설명 문장"]
    assert r["events"][1]["result"] == "실패 → 대역"


class FakeChat:
    def __init__(self, text=None, error=None):
        self.text, self.error, self.prompt = text, error, ""

    def with_structured_output(self, schema):
        chat = self

        class R:
            def invoke(self, prompt):
                chat.prompt = prompt
                if chat.error:
                    raise chat.error
                return schema(text=chat.text)
        return R()


ROWS = [{"node": "tool", "step": "search_job_postings", "input": "ncs_codes=R600020", "result": "0건", "ms": 600, "tone": "ok"},
        {"node": "replan", "step": "재계획 1", "input": "지역: 서울 → 전국", "result": "다시 조회", "ms": None, "tone": "warn"}]
RUN = {"title": "t", "status_label": "재계획 1", "tool_calls": 1, "llm_calls": 0, "total_ms": 700, "kind": "search",
       "result": {"total": 3, "passed": 1}}


def test_summarizer_uses_only_records_and_falls_back():
    chat = FakeChat(text="지역을 넓혀 찾았어요.")
    assert Summarizer(chat)(RUN, ROWS) == "지역을 넓혀 찾았어요."
    assert "재계획 1 | 지역: 서울 → 전국" in chat.prompt and "기록에 없는 사실은 쓰지 않는다" in chat.prompt
    out = Summarizer(FakeChat(error=RuntimeError("401")))(RUN, ROWS)
    assert out == template(RUN, ROWS) and "3건 중 1건이 통과" in out
