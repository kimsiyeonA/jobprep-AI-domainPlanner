"""이벤트 발행과 구독 

실행:
    python step5_events.py           구독 없이 한 번, 구독하고 한 번
    python step5_events.py --fake    KOBIS 를 연습용 응답으로

핵심 둘
    1. 에이전트 쪽에는 emit(…) 만 있다. 누가 듣는지 모른다
    2. 구독 한 줄(bus.subscribe)을 빼도 에이전트는 그대로 돈다. 기록만 안 쌓인다
"""
import uuid
from datetime import datetime

class EventBus:
    def __init__(self):
        self._subs = []

    def subscribe(self, fn):
        self._subs.append(fn)

    def publish(self, event, session_id, **payload):
        msg = {"event": event, "session_id": session_id,
               "ts": datetime.now().isoformat(timespec="seconds"),
               "payload": payload}
        for fn in list(self._subs):
            try:
                fn(msg)
            except Exception:
                pass            # 구독자가 고장 나도 메인 흐름은 계속
        return msg

bus = EventBus()

def run(app, user):
    sid = uuid.uuid4().hex[:8]                       # 세션 번호
    emit = lambda event, **p: bus.publish(event, sid, **p)
    emit("session.start", user=user)
    out = app(emit).invoke({"user": user})
    emit("session.end", answer=out["answer"][:40])
    return sid, out

if __name__ == "__main__":
    import sys
    if "--fake" in sys.argv:                     # 키 · 네트워크 없이 연습할 때
        import fake_kobis; fake_kobis.install()
    from step3_agent import make_graph, fake_plan, fake_answer
    build = lambda emit: make_graph(fake_plan, fake_answer, emit)
    sid, out = run(build, "안녕")                     # 구독자 0명
    print("구독 없음:", out["answer"])
    log = []
    bus.subscribe(log.append)                        # 이 한 줄이 연결의 전부
    sid, out = run(build, "오늘 밤 11시 전에 끝나는 영화 있어?")
    for m in log:
        print(m["event"], m["payload"])

