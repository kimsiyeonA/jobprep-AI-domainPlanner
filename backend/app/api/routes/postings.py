"""공고 상세 · 질문 · 직접 추가 · 관심 공고 (05 · 05-Q · 04-3 · 04-2)"""
from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.agent.events import start_run
from app.agent.llm import pick_llm
from app.api.errors import ApiError, not_found
from app.db import store
from app.services import posting_import
from app.services import postings as svc
from app.services.views import posting_view, summary_view

router = APIRouter(prefix="/api", tags=["postings"])
DEPS: dict = {}            # 테스트가 가짜 httpx client 를 끼우는 자리


@router.get("/postings/{pid}")
def detail(pid: str) -> dict:
    p = svc.get_raw(pid)
    if svc.needs_enrich(p):
        llm = pick_llm()
        run_id, emit = start_run("detail", f"{p['inst_name']} 공고 상세 보강")
        if hasattr(llm, "emit"):
            llm.emit = emit
        p = svc.enrich(pid, llm, DEPS, emit)
        emit("done", total=1, passed=1, stop=None)
    return {"ok": True, "data": posting_view(p)}


# ── 06 공고 비교 ──
class CompareBody(BaseModel):
    ids: list[str] = Field(min_length=2, max_length=4)


@router.post("/postings/compare")
def compare(body: CompareBody) -> dict:
    """비교 순서는 코드가 정한다 (마감 가까운 순 → 판정 점수). 'AI 정리' 자리에는 그 근거를 문장으로."""
    views = [posting_view(svc.get_raw(i)) for i in body.ids]
    order = sorted(views, key=lambda v: (v["dDay"] is None, v["dDay"] if v["dDay"] is not None else 999,
                                         -(v["score"]["met"] / v["score"]["total"] if v["score"]["total"] else 0)))
    first = order[0]
    best = max(views, key=lambda v: v["score"]["met"] / v["score"]["total"] if v["score"]["total"] else 0)
    advice = f"마감이 가장 가까운 {first['org']}(D-{first['dDay']})부터 준비하세요."
    if best["id"] != first["id"]:
        advice += f" 조건이 가장 잘 맞는 공고는 {best['org']}({best['score']['met']}/{best['score']['total']})예요."
    return {"ok": True, "data": {"postings": order, "advice": advice}}


# ── 05-Q 공고 질문 ──
class Ask(BaseModel):
    question: str = Field(min_length=2, max_length=300)


@router.get("/postings/{pid}/qa")
def list_qa(pid: str) -> dict:
    return {"ok": True, "data": (store.get("qa", pid) or {}).get("items", [])}


@router.post("/postings/{pid}/qa")
def ask(pid: str, body: Ask) -> dict:
    p = svc.get_raw(pid)
    llm = pick_llm()
    run_id, emit = start_run("qa", f"공고 질문 · {p['inst_name']}")
    if hasattr(llm, "emit"):
        llm.emit = emit
    answer = llm.answer_question(p, body.question)
    emit("done", total=1, passed=1, stop=None)
    qa = store.get("qa", pid) or {"items": []}
    item = {"id": store.next_id("qa"), "q": body.question, "a": answer,
            "basis": "응시자격 · 전형 · 우대사항 · 기관 사업 (공고 자료)", "runId": run_id}
    qa["items"].append(item)
    store.put("qa", pid, qa)
    return {"ok": True, "data": item}


# ── 04-3 직접 추가 ──
# ── 04-3 공고 가져오기 (링크 · PDF → 직접 추가 양식) ──
class ImportUrl(BaseModel):
    url: str = Field(min_length=1, max_length=2000)


class ImportPdf(BaseModel):
    filename: str = ""
    data: str = Field(min_length=1, description="PDF 파일 base64 (data: URL 도 됨)")


def _import_result(res: dict) -> dict:
    if not res["ok"]:
        raise ApiError(res["error"]["code"], res["error"]["message"], res.get("status", 422))
    return {"ok": True, "data": res["data"]}


@router.post("/postings/import/url")
def import_url(body: ImportUrl) -> dict:
    """링크를 읽어 직접 추가 양식을 채운다 (저장은 안 함 — 사용자가 확인 후 저장)."""
    extra = {"check_host": DEPS["check_host"]} if "check_host" in DEPS else {}
    return _import_result(posting_import.from_url(body.url, pick_llm(), client=DEPS.get("import_client"), **extra))


@router.post("/postings/import/pdf")
def import_pdf(body: ImportPdf) -> dict:
    """PDF 를 읽어 직접 추가 양식을 채운다 (저장은 안 함)."""
    return _import_result(posting_import.from_pdf(body.data, pick_llm()))


@router.post("/postings/manual", status_code=201)
def add_manual(form: dict) -> dict:
    return {"ok": True, "data": posting_view(svc.save_manual(form))}


@router.put("/postings/manual/{pid}")
def edit_manual(pid: str, form: dict) -> dict:
    svc.get_raw(pid)
    return {"ok": True, "data": posting_view(svc.save_manual(form | {"id": pid}))}


@router.delete("/postings/manual/{pid}")
def remove_manual(pid: str) -> dict:
    svc.delete_manual(pid)
    return {"ok": True, "data": {"deleted": pid}}


# ── 04-2 관심 공고 ──
class SaveBody(BaseModel):
    postingId: str


class MemoBody(BaseModel):
    memo: str = Field(max_length=500)


@router.get("/saved")
def list_saved() -> dict:
    out = []
    for s in store.list_("saved"):
        p = svc.peek(s["postingId"])
        if p:
            out.append(summary_view(p) | {"memo": s["memo"], "savedAt": s["savedAt"]})
    return {"ok": True, "data": out}


@router.post("/saved", status_code=201)
def save(body: SaveBody) -> dict:
    svc.get_raw(body.postingId)
    if not store.get("saved", body.postingId):
        store.put("saved", body.postingId, {"postingId": body.postingId, "memo": "", "savedAt": store.today()})
    return {"ok": True, "data": store.get("saved", body.postingId)}


@router.delete("/saved/{pid}")
def unsave(pid: str) -> dict:
    if not store.delete("saved", pid):
        raise not_found("관심 공고")
    return {"ok": True, "data": {"deleted": pid}}


@router.patch("/saved/{pid}")
def memo(pid: str, body: MemoBody) -> dict:
    s = store.get("saved", pid)
    if not s:
        raise not_found("관심 공고")
    return {"ok": True, "data": store.put("saved", pid, s | {"memo": body.memo})}
