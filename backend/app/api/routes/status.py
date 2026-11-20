"""서비스 상태 (15) · 설정 (14) — 실행 로그(run_events)에서 연결별 호출 수 · 평균 시간 · 최근 오류를 계산한다."""
from fastapi import APIRouter

from app.core.config import get_settings
from app.db import store
from app.db.database import connect
from app.services import google_calendar as gc

router = APIRouter(prefix="/api", tags=["status"])

CONNECTIONS = [  # (key, 이름, 출처, run_events 의 node/step, 키 이름)
    ("postings", "공고 조회", "재정경제부 채용정보", ("tool", "search_job_postings"), "recruitment_key"),
    ("institution", "기관 사업", "재정경제부 사업정보", ("tool", "get_institution_info"), "biz_key"),
    ("competency", "직무 역량", "고용24 표준직무기술서", ("tool", "get_job_competencies"), "work24_key"),
    ("llm", "AI 응답", "LLM (GMS)", ("llm", None), "gms_api_key"),
]


@router.get("/status")
def status() -> dict:
    s = get_settings()
    out, errors = [], []
    with connect() as db:
        for key, name, src, (node, step), key_name in CONNECTIONS:
            where, args = ("node=? AND step=?", (node, step)) if step else ("node=?", (node,))
            row = db.execute(f"SELECT COUNT(*) n, AVG(ms) a FROM run_events WHERE {where}", args).fetchone()
            last = db.execute(f"SELECT tone FROM run_events WHERE {where} ORDER BY id DESC LIMIT 1", args).fetchone()
            has_key = bool(getattr(s, key_name))
            state = "err" if not has_key else ("warn" if last and last["tone"] == "err" else "ok")
            out.append({"key": key, "name": name, "src": src, "state": state,
                        "avgMs": round(row["a"]) if row["a"] is not None else None, "count": row["n"],
                        "note": "" if has_key else "키가 설정되지 않았어요 (.env)"})
        for e in db.execute("""SELECT e.at, e.step, e.result, e.tone, e.run_id, r.title FROM run_events e
                               JOIN run_logs r ON r.id = e.run_id WHERE e.tone='err' AND e.node!='respond' AND r.user_id=?
                               ORDER BY e.id DESC LIMIT 10""", (store.current_user.get() or "",)):
            errors.append({"at": e["at"][5:16].replace("T", " "), "code": e["result"], "tool": e["step"],
                           "desc": e["title"], "tone": "err", "runId": e["run_id"]})
    g_on = gc.connected()
    out.append({"key": "google", "name": "Google 캘린더", "src": gc.account() if g_on else "연결 안 됨",
                "state": "ok" if g_on else "warn", "avgMs": None, "count": _google_calls(),
                "note": "" if g_on else ("설정에서 연결할 수 있어요 · 대신 .ics 내보내기" if gc.configured()
                                         else ".env 에 GOOGLE_CLIENT_ID · GOOGLE_CLIENT_SECRET 이 없어요 · 대신 .ics 내보내기")})
    usage = [{"name": c["name"], "used": c["count"], "limit": 1000} for c in out if c["key"] in ("postings", "competency")]
    return {"ok": True, "data": {"checkedAt": store.now_text()[11:], "connections": out, "usage": usage,
                                 "recentErrors": errors}}


DEFAULT_SETTINGS = {"google": {"connected": False, "account": "", "calendar": "취업준비", "autoSync": False,
                               "showGoogleEvents": False, "remindDayBefore": False}}


def _google_calls() -> int:
    with connect() as db:
        return db.execute("SELECT COUNT(*) n FROM run_logs WHERE kind='calendar' AND user_id=?",
                          (store.current_user.get() or "",)).fetchone()["n"]


def _with_google(cur: dict) -> dict:
    """연결 상태 · 계정은 토큰으로 정한다 (화면이 바꿀 수 없음). configured = .env 에 OAuth 설정이 있는지."""
    g = DEFAULT_SETTINGS["google"] | (cur.get("google") or {})
    return cur | {"google": g | {"connected": gc.connected(), "account": gc.account() if gc.connected() else "",
                                 "configured": gc.configured()}}


@router.get("/settings")
def get_settings_() -> dict:
    return {"ok": True, "data": _with_google(store.get("settings", "me") or DEFAULT_SETTINGS)}


@router.put("/settings")
def save_settings(body: dict) -> dict:
    cur = store.get("settings", "me") or DEFAULT_SETTINGS
    keep = {k: v for k, v in (body.get("google") or {}).items() if k not in ("connected", "account", "configured")}
    cur = cur | {"google": (cur.get("google") or DEFAULT_SETTINGS["google"]) | keep}
    store.put("settings", "me", cur)
    return {"ok": True, "data": _with_google(cur)}