"""실행 로그 기록 (F3012) — EventBus 구독자. Agent 코드는 이 파일을 모른다 (emit 만 한다).

이벤트 → 화면 '실행 로그'(13) 한 줄 {at, node, step, input, result, ms, tone} 로 바꿔 run_events 에 저장하고,
done 이 오면 run_logs 를 마무리하고 요약(로깅 서브 Agent, summarizer.py)을 붙인다.
모든 값은 EventBus 가 이미 키를 가린 뒤라 그대로 저장해도 된다 (NF3002).
"""
import logging
from datetime import datetime

from app.db.database import connect, dumps, loads
from app.tools.codes import is_code, name_of

log = logging.getLogger("logging_agent")
NOT_ERROR = {"NO_RESULT", "NO_MATCH_IN_FIELD"}          # 0건은 오류가 아니라 재계획 사유
STOP_ERR = {"API_KEY_MISSING", "API_KEY_INVALID", "RATE_LIMIT", "INVALID_INPUT", "TIMEOUT", "UPSTREAM_ERROR"}
STEP_NAME = {"plan": "조건 분석 · Tool 선택", "judge": "매칭 계산", "filter": "코드로 거르기"}
LLM_NAME = {"Plan": "Tool 선택", "Keywords": "역량 키워드 고르기", "Text": "설명 문장", "Summary": "실행 요약",
            "Findings": "자소서 검토", "Talent": "인재상 키워드", "Interview": "면접 키워드"}


def _hm(at: str) -> str:
    """'2026-11-19T14:24:41.020+09:00' → '14:24:41.020'"""
    return at[11:23] if len(at) >= 23 else at


def _args(args: dict) -> str:
    parts = []
    for k, v in (args or {}).items():
        if v in (None, [], "", 0) and k not in ("min_days_left",):
            continue
        if isinstance(v, list):
            v = ",".join(map(str, v))
        parts.append(f"{k}={v}")
    return " · ".join(parts)


def search_title(cond: dict) -> str:
    """조건 → 사람이 읽는 제목: '정보통신 · 신입 · 서울·경기 찾기'"""
    bits = []
    if cond.get("ncs"):
        bits.append(name_of("ncs", cond["ncs"]) or cond["ncs"])
    careers = set(cond.get("careers") or [])
    bits.append("신입" if "R2010" in careers else "경력" if "R2020" in careers else "")
    regions = cond.get("regions") or []
    if regions:
        bits.append("·".join(name_of("region", r) or r if is_code(r) else r for r in regions))
    hires = cond.get("hireTypes") or []
    if hires:
        bits.append("·".join(name_of("hire_type", h) or h for h in hires))
    return " · ".join(b for b in bits if b) + " 찾기" if any(bits) else "공고 찾기"


class SqliteRecorder:
    def __init__(self, summarizer=None):
        from app.logging_agent.summarizer import template
        self.summarizer = summarizer or template   # (run: dict, rows: list[dict]) -> str
        self._calls: dict[str, dict] = {}     # run_id → 마지막 tool.call (input 을 result 줄에 합친다)

    def __call__(self, msg: dict) -> None:
        try:
            self._handle(msg)
        except Exception:                     # 기록이 실패해도 Agent 는 계속 (EventBus 도 감싸지만 로그는 남긴다)
            log.exception("실행 로그 기록 실패 (%s)", msg.get("event"))

    # ── 이벤트 → 줄 ──
    def _handle(self, msg: dict) -> None:
        ev, run_id, at, p = msg["event"], msg["run_id"], msg["at"], msg["payload"]
        if ev == "session.start":
            with connect() as db:
                db.execute("INSERT INTO run_logs (id, kind, title, conditions, started_at, user_id) VALUES (?,?,?,?,?,?) "
                           "ON CONFLICT(id) DO UPDATE SET kind=excluded.kind, title=excluded.title, "
                           "conditions=excluded.conditions, started_at=excluded.started_at, user_id=excluded.user_id",
                           (run_id, p.get("kind", "search"), p.get("title") or search_title(p.get("conditions") or {}),
                            dumps(p.get("conditions") or {}), at, p.get("user") or _cur() or ""))
            return
        if ev == "tool.call":
            self._calls[run_id] = p
            return
        row = self._row(ev, run_id, p)
        if row:
            self._insert(run_id, at, row, p)
        if ev == "done":
            self._finish(run_id, at, p)

    def _row(self, ev: str, run_id: str, p: dict) -> dict | None:
        if ev == "tool.result":
            call = self._calls.pop(run_id, {})
            if p.get("ok"):
                res, tone = f"{p.get('count') if p.get('count') is not None else '?'}건", "ok"
            else:
                code = p.get("code") or "실패"
                res, tone = (f"0건 · {code}", "warn") if code in NOT_ERROR else (code, "err")
            return {"node": "tool", "step": p["tool"], "input": _args(call.get("args", {})), "result": res,
                    "ms": p.get("ms"), "tone": tone}
        if ev == "replan":
            final = p.get("step") == "final"
            return {"node": "replan", "step": "④ 키워드 해제" if final else f"재계획 {p.get('step')}",
                    "input": f"{p.get('relaxed')}: {p.get('from')} → {p.get('to')}",
                    "result": "다시 조회" if p.get("requery") else "다시 거르기만 (조회 없음)", "ms": None, "tone": "warn"}
        if ev == "llm.call":
            return {"node": "llm", "step": LLM_NAME.get(p.get("purpose"), p.get("purpose", "LLM")),
                    "input": p.get("model", ""), "result": "성공" if p.get("ok") else "실패 → 대역",
                    "ms": p.get("ms"), "tone": "ok" if p.get("ok") else "warn"}
        if ev == "plan":
            return {"node": "planner", "step": STEP_NAME["plan"], "input": p.get("reason", ""),
                    "result": ", ".join(p.get("tools", [])), "ms": None, "tone": "ok"}
        if ev == "judge":
            return {"node": "judge", "step": STEP_NAME["judge"], "input": f"{p.get('total', 0)}건 코드 판정",
                    "result": f"통과 {p.get('passed', 0)} · 키워드 불일치 {p.get('mismatch', 0)} · 제외 {p.get('excluded', 0)}",
                    "ms": None, "tone": "ok"}
        if ev == "step.exit" and p.get("step") in ("plan", "judge"):
            self._set_last_ms(run_id, STEP_NAME[p["step"]], p.get("ms"))
            return None
        if ev == "done":
            stop = p.get("stop") or {}
            return {"node": "respond", "step": "응답", "input": "",
                    "result": stop.get("message") or f"{p.get('total', 0)}건 · 통과 {p.get('passed', 0)}",
                    "ms": None, "tone": "err" if stop.get("code") in STOP_ERR else ("warn" if stop else "ok")}
        if ev == "evidence":
            return {"node": "planner", "step": "근거 수집", "input": "",
                    "result": " · ".join(f"{k}={v}" for k, v in p.items()), "ms": None, "tone": "ok"}
        if ev == "error":
            return {"node": p.get("node", "error"), "step": p.get("step", "오류"), "input": p.get("input", ""),
                    "result": p.get("code", "오류"), "ms": None, "tone": "err"}
        return None

    def _insert(self, run_id: str, at: str, row: dict, payload: dict) -> None:
        with connect() as db:
            db.execute("INSERT INTO run_events (run_id, at, node, step, input, result, ms, tone, payload) VALUES (?,?,?,?,?,?,?,?,?)",
                       (run_id, at, row["node"], row["step"], row["input"], row["result"], row["ms"], row["tone"], dumps(payload)))

    def _set_last_ms(self, run_id: str, step: str, ms) -> None:
        with connect() as db:
            db.execute("UPDATE run_events SET ms=? WHERE id=(SELECT MAX(id) FROM run_events WHERE run_id=? AND step=?)",
                       (ms, run_id, step))

    # ── 마무리 ──
    def _finish(self, run_id: str, at: str, p: dict) -> None:
        with connect() as db:
            run = db.execute("SELECT * FROM run_logs WHERE id=?", (run_id,)).fetchone()
            if not run:
                return
            rows = [dict(r) for r in db.execute("SELECT * FROM run_events WHERE run_id=? ORDER BY id", (run_id,))]
            tool_calls = sum(r["node"] == "tool" for r in rows)
            llm_calls = sum(r["node"] == "llm" for r in rows)
            errors = sum(r["tone"] == "err" for r in rows if r["node"] != "respond")
            replans = sum(r["node"] == "replan" for r in rows)
            stop = p.get("stop") or {}
            if stop.get("code") in STOP_ERR:
                status, label = "err", stop["code"]
            elif errors:
                status, label = "warn", f"오류 {errors}"
            elif replans:
                status, label = "warn", f"재계획 {replans}"
            elif stop:
                status, label = "warn", "결과 없음"
            else:
                status, label = "ok", "성공"
            started = datetime.fromisoformat(run["started_at"])
            total_ms = int((datetime.fromisoformat(at) - started).total_seconds() * 1000)
            db.execute("""UPDATE run_logs SET status=?, status_label=?, total_ms=?, tool_calls=?, llm_calls=?, replans=?,
                          errors=?, finished_at=? WHERE id=?""",
                       (status, label, total_ms, tool_calls, llm_calls, replans, errors, at, run_id))
            run = dict(run) | {"status": status, "status_label": label, "total_ms": total_ms, "tool_calls": tool_calls,
                               "llm_calls": llm_calls, "replans": replans, "errors": errors, "result": p}
        # 요약은 DB 연결 밖에서 (LLM 이 느려도 연결을 붙잡지 않게)
        summary = ""
        if self.summarizer:
            try:
                summary = self.summarizer(run, rows)
            except Exception:
                log.exception("요약 실패")
        if summary:
            with connect() as db:
                db.execute("UPDATE run_logs SET summary=? WHERE id=?", (summary, run_id))


# ── 읽기 · 삭제 (F3013 · F3014) — 화면 logApi 모양으로 ──

def _run_out(r) -> dict:
    return {"id": r["id"], "kind": r["kind"], "at": r["started_at"][:16].replace("T", " "), "title": r["title"],
            "status": r["status"], "statusLabel": r["status_label"], "totalMs": r["total_ms"],
            "toolCalls": r["tool_calls"], "llmCalls": r["llm_calls"], "replans": r["replans"], "errors": r["errors"],
            "summary": r["summary"]}


def _cur() -> str | None:
    from app.db.store import current_user
    return current_user.get()


def _uid() -> str:
    """실행 로그는 지금 로그인한 사용자 것만 (11/20)."""
    from app.db.store import NoUser, current_user
    uid = current_user.get()
    if not uid:
        raise NoUser("실행 로그는 사용자 데이터예요.")
    return uid


def list_runs(limit: int = 50) -> list[dict]:
    with connect() as db:
        return [_run_out(r) for r in db.execute("SELECT * FROM run_logs WHERE user_id=? ORDER BY started_at DESC LIMIT ?",
                                                (_uid(), limit))]


def get_run(run_id: str) -> dict | None:
    with connect() as db:
        r = db.execute("SELECT * FROM run_logs WHERE id=? AND user_id=?", (run_id, _uid())).fetchone()
        if not r:
            return None
        events = [{"at": _hm(e["at"]), "node": e["node"], "step": e["step"], "input": e["input"], "result": e["result"],
                   "ms": e["ms"], "tone": e["tone"]}
                  for e in db.execute("SELECT * FROM run_events WHERE run_id=? ORDER BY id", (run_id,))]
    return _run_out(r) | {"conditions": loads(r["conditions"], {}) or {}, "events": events}   # 요청 조건 (F3010 비교용)


def delete_run(run_id: str) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM run_logs WHERE id=? AND user_id=?", (run_id, _uid())).rowcount > 0   # 이벤트는 ON DELETE CASCADE


def clear_runs() -> int:
    with connect() as db:
        return db.execute("DELETE FROM run_logs WHERE user_id=?", (_uid(),)).rowcount       # 이벤트는 ON DELETE CASCADE
