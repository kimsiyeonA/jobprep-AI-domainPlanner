"""이벤트 발행 · 구독 (가이드 step5) — Agent 쪽에는 emit(...) 만 있고, 누가 듣는지 모른다.

로깅(F3012~F3014)은 subscribe 한 줄로 붙는다 → logging_agent/recorder.py 가 SQLite(run_logs · run_events)에 저장하고,
실행이 끝나면 logging_agent/summarizer.py(로깅 서브 Agent)가 요약 한 문단을 붙인다.
"""
import json
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.core.security import mask_text

KST = timezone(timedelta(hours=9), "KST")


class EventBus:
    def __init__(self):
        self._subs = []

    def subscribe(self, fn) -> None:
        self._subs.append(fn)

    def publish(self, event: str, run_id: str, **payload) -> dict:
        msg = {"event": event, "run_id": run_id,
               "at": datetime.now(KST).isoformat(timespec="milliseconds"),
               "payload": json.loads(mask_text(json.dumps(payload, ensure_ascii=False, default=str)))}  # 키 가림
        for fn in list(self._subs):
            try:
                fn(msg)
            except Exception:
                pass          # 구독자가 고장 나도 Agent 는 계속 (NF3003)
        return msg


bus = EventBus()


def _summarize(run: dict, rows: list[dict]) -> str:
    from app.logging_agent.summarizer import default_summarizer
    return default_summarizer()(run, rows)


def _attach_recorder() -> None:
    from app.logging_agent.recorder import SqliteRecorder
    bus.subscribe(SqliteRecorder(summarizer=_summarize))   # 이 한 줄이 연결의 전부 — 빼도 Agent 는 그대로 돈다


_attach_recorder()


def new_run_id() -> str:
    return datetime.now(KST).strftime("run-%m%d-%H%M%S-") + uuid.uuid4().hex[:4]


def emitter(run_id: str):
    """run_search(emit=...) 에 넘길 함수. 단계 · Tool 마다 걸린 시간(ms)도 붙인다."""
    started: dict[str, float] = {}

    def emit(event: str, **payload):
        now = time.perf_counter()
        if event == "step.enter":
            started["step:" + payload["step"]] = now
        elif event == "step.exit" and "step:" + payload.get("step", "") in started:
            payload["ms"] = round((now - started.pop("step:" + payload["step"])) * 1000)
        elif event == "tool.call":
            started["tool:" + payload["tool"]] = now
        elif event == "tool.result" and "tool:" + payload.get("tool", "") in started:
            payload["ms"] = round((now - started.pop("tool:" + payload["tool"])) * 1000)
        bus.publish(event, run_id, **payload)
    return emit


def start_run(kind: str, title: str, conditions: dict | None = None) -> tuple[str, callable]:
    """실행 하나를 연다 → (run_id, emit). 끝날 때 emit('done', ...) 을 꼭 부른다."""
    run_id = new_run_id()
    emit = emitter(run_id)
    from app.db.store import current_user           # 누구의 실행인지 (11/20 로그인 — 실행 로그도 사용자별)
    emit("session.start", kind=kind, title=title, conditions=conditions or {}, user=current_user.get() or "")
    return run_id, emit
