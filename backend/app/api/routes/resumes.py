"""자소서 API — 화면 resumeApi.js 와 같은 주소 · 모양."""
from fastapi import APIRouter
from pydantic import BaseModel

from app.agent.events import start_run
from app.agent.llm import pick_llm
from app.api.errors import ApiError
from app.db import store
from app.services import postings as posting_svc
from app.services import resumes as svc
from app.tools import registry
from app.tools.codes import name_of

router = APIRouter(prefix="/api/resumes", tags=["resumes"])


class Create(BaseModel):
    postingId: str


class Submit(BaseModel):
    submitted: bool = True


@router.get("")
def list_resumes() -> dict:
    return {"ok": True, "data": store.list_("resume")}


@router.get("/{rid}")
def get_resume(rid: int) -> dict:
    return {"ok": True, "data": svc.get(rid)}


@router.post("", status_code=201)
def create(body: Create) -> dict:
    return {"ok": True, "data": svc.create(body.postingId)}


@router.post("/{rid}/items", status_code=201)
def add_item(rid: int, item: dict) -> dict:
    return {"ok": True, "data": svc.save_item(rid, item | {"id": None})}


@router.put("/{rid}/items/{item_id}")
def save_item(rid: int, item_id: int, item: dict) -> dict:
    return {"ok": True, "data": svc.save_item(rid, item | {"id": item_id})}


@router.post("/{rid}/items/{item_id}/review")
def review(rid: int, item_id: int) -> dict:
    """review_resume Tool — 맞춤법·띄어쓰기(🔴) + 제안(🟡). 결과는 문항별로 보관하고 실행 로그에 남긴다."""
    r = svc.get(rid)
    item = svc.item_of(r, item_id)
    if not (item.get("body") or "").strip():
        raise ApiError("INVALID_INPUT", "본문을 먼저 써 주세요.")
    llm = pick_llm()
    run_id, emit = start_run("review", f"{r['org']} 자소서 검토 · {item['title']}")
    if hasattr(llm, "emit"):
        llm.emit = emit
    args = {"text": item["body"], "limit": item.get("limit"), "context": svc.context_of(r, item)}
    emit("tool.call", tool="review_resume", args={"chars": len(item["body"]), "question": item["title"]})
    out = registry.call("review_resume", args, llm=llm)
    emit("tool.result", tool="review_resume", ok=out["ok"], code=None if out["ok"] else out["error"]["code"],
         count=len(out["data"]["items"]) if out["ok"] else None)
    emit("done", total=1, passed=1 if out["ok"] else 0, stop=None if out["ok"] else out["error"])
    if not out["ok"]:
        raise ApiError(out["error"]["code"], out["error"]["message"])
    data = out["data"] | {"runId": run_id, "version": item.get("version", 0), "model": out["meta"].get("model"),
                          "dropped": out["meta"].get("dropped", 0)}
    store.put("review", item_id, data)
    return {"ok": True, "data": data}


@router.post("/{rid}/submit")
def submit(rid: int, body: Submit) -> dict:
    return {"ok": True, "data": svc.set_submitted(rid, body.submitted)}


# ── 10-2 인재상 키워드 ──
class Mine(BaseModel):
    mine: list[str]


def _run_tool(kind: str, title: str, name: str, args: dict, summary_args: dict):
    llm = pick_llm()
    run_id, emit = start_run(kind, title)
    if hasattr(llm, "emit"):
        llm.emit = emit
    emit("tool.call", tool=name, args=summary_args)
    out = registry.call(name, args, llm=llm)
    emit("tool.result", tool=name, ok=out["ok"], code=None if out["ok"] else out["error"]["code"],
         count=len(next(iter(out["data"].values()))) if out["ok"] else None)
    emit("done", total=1, passed=1 if out["ok"] else 0, stop=None if out["ok"] else out["error"])
    if not out["ok"]:
        raise ApiError(out["error"]["code"], out["error"]["message"])
    return out["data"] | {"runId": run_id}


@router.get("/{rid}/talent")
def talent(rid: int, refresh: bool = False) -> dict:
    r = svc.get(rid)
    saved = store.get("talent", r["postingId"]) or {"wanted": None, "mine": []}
    if saved["wanted"] is None or refresh:
        p = posting_svc.peek(r["postingId"]) or {}
        comp = p.get("competencies") or {}
        units = comp["data"]["units"] if comp.get("ok") else []
        cond = p.get("_cond") or {}
        focus = [name_of("ncs", cond["ncs"]) or ""] if cond.get("ncs") else []
        focus += cond.get("keywords", [])
        args = {"title": p.get("title", ""), "focus": [f for f in focus if f],
                "qualification": p.get("qualification", ""), "preference": p.get("preference", ""),
                "attitudes": [a for u in units for a in u["attitudes"]], "skills": [x for u in units for x in u["skills"]]}
        data = _run_tool("talent", f"{r['org']} 인재상 키워드", "extract_talent_keywords", args, {"posting": r["postingId"]})
        saved["wanted"] = data["wanted"]
        store.put("talent", r["postingId"], saved)
    return {"ok": True, "data": {"wanted": saved["wanted"], "mine": saved["mine"]}}


@router.put("/{rid}/talent/mine")
def save_mine(rid: int, body: Mine) -> dict:
    r = svc.get(rid)
    saved = store.get("talent", r["postingId"]) or {"wanted": None, "mine": []}
    saved["mine"] = [m.strip() for m in body.mine if m.strip()][:10]
    store.put("talent", r["postingId"], saved)
    return {"ok": True, "data": saved}


# ── 12 면접 키워드 (제출 완료 후에만) ──
@router.get("/{rid}/interview")
def interview(rid: int, refresh: bool = False) -> dict:
    r = svc.get(rid)
    if r["status"] != "submitted":
        return {"ok": True, "data": {"locked": True, "keywords": [], "questions": [],
                                     "message": "자소서를 마치면 키워드를 뽑을 수 있어요."}}
    cached = store.get("interview", rid)
    if cached and cached.get("resumeUpdatedAt") == r["updatedAt"] and not refresh:
        return {"ok": True, "data": cached}
    old = cached or {}
    p = posting_svc.peek(r["postingId"]) or {}
    inst, comp = p.get("institution") or {}, p.get("competencies") or {}
    units = comp["data"]["units"] if comp.get("ok") else []
    args = {"resume_text": "\n\n".join(f"{i['no']}. {i['title']}\n{i['body']}" for i in r["items"] if i.get("body")) or "—",
            "inst_name": r["org"],
            "businesses": [b["name"] for b in inst["data"]["businesses"]] if inst.get("ok") else [],
            "competencies": [x for u in units for x in u["knowledge"][:1] + u["skills"][:1] + u["attitudes"][:1]],
            "avoid": [k["text"] for k in old.get("keywords", [])] if refresh else []}       # [다시 뽑기] 이전 것과 다르게
    data = _run_tool("interview", f"{r['org']} 면접 키워드", "extract_interview_keywords", args, {"resume": rid})
    practiced = {q["q"]: q for q in old.get("questions", []) if q.get("done") or q.get("memo")}
    for q in data.get("questions", []):                  # 같은 질문이 다시 나오면 연습 기록 · 메모를 이어 간다
        if q["q"] in practiced:
            q |= {"done": practiced[q["q"]].get("done", False), "memo": practiced[q["q"]].get("memo", "")}
    data |= {"locked": False, "resumeUpdatedAt": r["updatedAt"], "refreshedAt": store.now_text() if refresh else old.get("refreshedAt")}
    store.put("interview", rid, data)
    return {"ok": True, "data": data}


class QuestionNote(BaseModel):
    done: bool | None = None
    memo: str | None = None


@router.put("/{rid}/interview/questions/{qid}")
def save_question(rid: int, qid: int, body: QuestionNote) -> dict:
    """예상 질문의 연습 완료 · 답변 메모를 저장한다 (새로고침해도 남게)."""
    data = store.get("interview", rid)
    q = next((x for x in (data or {}).get("questions", []) if x["id"] == qid), None)
    if not q:
        raise ApiError("NOT_FOUND", "예상 질문을 찾을 수 없어요.", 404)
    if body.done is not None:
        q["done"] = body.done
    if body.memo is not None:
        q["memo"] = body.memo[:2000]
    store.put("interview", rid, data)
    return {"ok": True, "data": q}
