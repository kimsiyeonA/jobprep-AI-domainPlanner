"""지원 계획 · 할 일 (07 · 08 · 09)

날짜 계산 · 겹침 검사는 services/plan_service.py (코드). 일정 제안은 실행 로그(kind=plan)에 남긴다.
"""
from fastapi import APIRouter
from fastapi.responses import Response
from pydantic import BaseModel

from app.agent.events import start_run
from app.api.errors import ApiError, not_found
from app.db import store
from app.services import google_calendar as gc
from app.services import plan_service
from app.services.postings import get_raw
from app.services.views import summary_view
from app.tools import registry

router = APIRouter(prefix="/api", tags=["plans"])


def _posting(pid: str) -> dict:
    return summary_view(get_raw(pid))


class PostingRef(BaseModel):
    postingId: str
    planId: int | None = None


@router.get("/plans")
def list_plans() -> dict:
    return {"ok": True, "data": store.list_("plan")}


@router.get("/plans/{plan_id}")
def get_plan(plan_id: int) -> dict:
    p = store.get("plan", plan_id)
    if not p:
        raise not_found("지원 계획")
    return {"ok": True, "data": p}


@router.post("/plans/draft")
def draft(body: PostingRef) -> dict:
    return {"ok": True, "data": plan_service.draft(_posting(body.postingId))}


@router.post("/plans/suggest")
def suggest(body: PostingRef) -> dict:
    """Agent 일정 제안 — 근거(문항 수 · 다른 계획 · Google 일정)를 모아 코드가 역산하고 이유를 붙인다."""
    posting = _posting(body.postingId)
    run_id, emit = start_run("plan", f"{posting['org']} 일정 제안")
    resume = next((r for r in store.list_("resume") if r.get("postingId") == body.postingId), None)
    items = len(resume["items"]) if resume else 3
    others = [p for p in store.list_("plan") if p.get("id") != body.planId and p.get("postingId") != body.postingId]
    events, source = [], ""
    if posting.get("deadline") and posting["deadline"] > store.today():   # list_schedule Tool: 마감까지 내 일정 → 겹침 판단 (F3023)
        args = {"start": store.today(), "end": posting["deadline"], "exclude_plan_id": body.planId}
        emit("tool.call", tool="list_schedule", args=args)
        r = registry.call("list_schedule", args)
        emit("tool.result", tool="list_schedule", ok=r["ok"], code=None if r["ok"] else r["error"]["code"],
             count=(r.get("data") or {}).get("count"))
        if r["ok"]:
            source = r["data"]["provider"]
            events = [e for e in r["data"]["events"] if e["kind"] != "plan"]   # 다른 계획은 아래 others 로 따로 본다
    emit("evidence", items=items, other_plans=len(others), schedule_events=len(events), provider=source or "-")
    out = plan_service.suggest(posting, items, others, google_events=events)
    emit("done", total=len(out["steps"]), passed=len(out["steps"]), stop=None)
    return {"ok": True, "data": out | {"runId": run_id}}


def _with_overlaps(plan: dict) -> dict:
    """저장 결과에 겹치는 계획을 붙인다 (F3015 — 저장은 하고 알린다). 저장소에는 넣지 않는다."""
    return plan | {"overlaps": plan_service.find_overlaps(plan, store.list_("plan"))}


@router.post("/plans", status_code=201)
def create_plan(plan: dict) -> dict:
    if not plan.get("postingId"):
        raise ApiError("INVALID_INPUT", "어느 공고의 계획인지 postingId 가 필요해요.")
    get_raw(plan["postingId"])
    if any(p.get("postingId") == plan["postingId"] for p in store.list_("plan")):
        raise ApiError("INVALID_INPUT", "이 공고는 이미 지원 계획이 있어요.")
    plan = {k: v for k, v in plan.items() if k != "overlaps"}
    plan = plan | {"id": store.next_id("plan"), "createdAt": store.now_text(), "updatedAt": store.now_text()}
    store.put("plan", plan["id"], plan)
    if not store.get("saved", plan["postingId"]):     # 규칙: 계획을 만들면 관심 공고에 자동 저장
        store.put("saved", plan["postingId"], {"postingId": plan["postingId"], "memo": "", "savedAt": store.today()})
    return {"ok": True, "data": _with_overlaps(plan)}


@router.put("/plans/{plan_id}")
def update_plan(plan_id: int, plan: dict) -> dict:
    old = store.get("plan", plan_id)
    if not old:
        raise not_found("지원 계획")
    plan = old | plan | {"id": plan_id, "updatedAt": store.now_text()}
    plan.pop("overlaps", None)
    return {"ok": True, "data": _with_overlaps(store.put("plan", plan_id, plan))}


@router.delete("/plans/{plan_id}")
def delete_plan(plan_id: int) -> dict:
    p = store.get("plan", plan_id)
    if p and p.get("googleEventIds") and gc.connected():   # Google 에 보낸 일정도 함께 지운다
        try:
            gc.remove_plan(p)
        except ApiError:
            pass                                          # 캘린더 쪽 실패는 계획 삭제를 막지 않는다
    if not store.delete("plan", plan_id):
        raise not_found("지원 계획")
    store.delete("calendar", f"plan-{plan_id}")             # 로컬 일정 Tool 이 등록한 일정도
    return {"ok": True, "data": {"deleted": plan_id}}


@router.get("/plans/{plan_id}/ics")
def plan_ics(plan_id: int) -> Response:
    p = store.get("plan", plan_id)
    if not p:
        raise not_found("지원 계획")
    return Response(plan_service.ics(p), media_type="text/calendar; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="plan-{plan_id}.ics"'})


@router.post("/plans/{plan_id}/calendar-sync")
def calendar_sync(plan_id: int) -> dict:
    """register_schedule — 계획의 단계 · 마감을 Google 캘린더에 넣는다 (다시 보내면 고침 · 중복 없음)."""
    p = store.get("plan", plan_id)
    if not p:
        raise not_found("지원 계획")
    run_id, emit = start_run("calendar", f"{p.get('org', '')} 일정 → Google 캘린더")
    args = {"plan_id": plan_id}                       # 계획 id 만 — 제목 · 날짜는 Tool 이 저장소에서 읽는다
    emit("tool.call", tool="register_schedule", args=args)
    r = registry.call("register_schedule", args, provider="google")   # 이 버튼은 'Google 로 보내기'
    emit("tool.result", tool="register_schedule", ok=r["ok"], code=None if r["ok"] else r["error"]["code"],
         count=(r.get("data") or {}).get("count", 0))
    if not r["ok"]:
        err = r["error"]
        emit("done", total=1, passed=0, stop=err)
        raise ApiError(err["code"], err["message"], SYNC_STATUS.get(err["code"], 502))
    emit("done", total=1, passed=1, stop=None)
    return {"ok": True, "data": store.get("plan", plan_id)}


SYNC_STATUS = {"NOT_CONNECTED": 409, "NOT_CONFIGURED": 409, "GOOGLE_EXPIRED": 401, "GOOGLE_FORBIDDEN": 403,
               "NOT_FOUND": 404, "RATE_LIMIT": 429, "TIMEOUT": 504}


@router.get("/calendar/google-events")
def google_events(month: str | None = None) -> dict:
    """list_schedule — 그 달의 내 Google 일정 (우리가 보낸 일정은 뺌). 연결 안 됐으면 빈 목록."""
    if not gc.connected():
        return {"ok": True, "data": []}
    y, m = (int(x) for x in (month or store.today()[:7]).split("-")[:2])
    start = f"{y:04d}-{m:02d}-01"
    end = f"{y + (m == 12):04d}-{m % 12 + 1:02d}-01"
    return {"ok": True, "data": gc.list_events(start, end)}


# ── 할 일 (08) ──
@router.get("/todos")
def list_todos(date: str | None = None) -> dict:
    return {"ok": True, "data": [t for t in store.list_("todo") if not date or t.get("date") == date]}


@router.post("/todos", status_code=201)
def create_todo(t: dict) -> dict:
    if not (t.get("text") or "").strip():
        raise ApiError("INVALID_INPUT", "할 일 내용을 넣어 주세요.")
    t = {"done": False, "deleted": False, "tag": "", "date": store.today()} | t | {"id": store.next_id("todo")}
    return {"ok": True, "data": store.put("todo", t["id"], t)}


@router.patch("/todos/{todo_id}")
def update_todo(todo_id: int, t: dict) -> dict:
    old = store.get("todo", todo_id)
    if not old:
        raise not_found("할 일")
    return {"ok": True, "data": store.put("todo", todo_id, old | t | {"id": todo_id})}   # 지우기 = deleted:true, 되살리기 = false


@router.delete("/todos/{todo_id}")
def delete_todo(todo_id: int) -> dict:
    if not store.delete("todo", todo_id):
        raise not_found("할 일")
    return {"ok": True, "data": {"deleted": todo_id}}
