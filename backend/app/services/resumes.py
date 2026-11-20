"""자소서 (10-1 · 10-2 · 11 · 11-2 · 12) — 문항 저장 · 검토 · 제출 잠금.

검토(review_resume)에는 공고 응시자격·우대사항 · 기관 사업 · 직무 역량을 근거로 넘긴다 (상세에서 보강한 보관본).
"""
from app.api.errors import ApiError, not_found
from app.db import store
from app.services import postings as posting_svc

KIND = "resume"


def get(rid: int) -> dict:
    r = store.get(KIND, rid)
    if not r:
        raise not_found("자소서")
    return r


def create(posting_id: str) -> dict:
    p = posting_svc.get_raw(posting_id)
    exist = next((r for r in store.list_(KIND) if r["postingId"] == posting_id), None)
    if exist:
        return exist                                       # 공고 하나에 자소서 하나
    rid = store.next_id(KIND)
    r = {"id": rid, "postingId": posting_id, "org": p["inst_name"], "title": p["title"], "deadline": p.get("end_date"),
         "status": "empty", "updatedAt": store.now_text(),
         "items": [{"id": store.next_id("item"), "no": 1, "title": "지원동기", "limit": 800, "body": "", "state": "empty", "version": 0}]}
    return store.put(KIND, rid, r)


def save_item(rid: int, item: dict) -> dict:
    r = get(rid)
    if r["status"] == "submitted":
        raise ApiError("LOCKED", "제출 완료한 자소서는 고칠 수 없어요. 제출 완료를 해제한 뒤 고쳐 주세요.", 409)
    items = r["items"]
    if item.get("id"):
        i = next((k for k, x in enumerate(items) if x["id"] == item["id"]), None)
        if i is None:
            raise not_found("문항")
        items[i] = items[i] | item
    else:
        items.append({"no": len(items) + 1, "title": "새 문항", "limit": 800, "body": "", "state": "empty", "version": 0}
                     | item | {"id": store.next_id("item")})
    for x in items:
        x["state"] = x.get("state") if x.get("state") == "done" else ("writing" if x.get("body") else "empty")
    r["status"] = "writing" if any(x.get("body") for x in items) else "empty"
    r["updatedAt"] = store.now_text()
    return store.put(KIND, rid, r)


def item_of(r: dict, item_id: int) -> dict:
    it = next((x for x in r["items"] if x["id"] == item_id), None)
    if not it:
        raise not_found("문항")
    return it


def context_of(r: dict, item: dict) -> dict:
    """검토 근거 — 공고 · 기관 사업 · 직무 역량 (Tool 결과 원문)."""
    p = posting_svc.peek(r["postingId"]) or {}
    inst = p.get("institution") or {}
    comp = p.get("competencies") or {}
    units = comp["data"]["units"] if comp.get("ok") else []
    return {
        "question": item.get("title", ""),
        "qualification": p.get("qualification", ""),
        "preference": p.get("preference", ""),
        "businesses": [b["name"] for b in inst["data"]["businesses"]] if inst.get("ok") else [],
        "competencies": [u["name"] for u in units] + [x for u in units for x in u["skills"][:2]],
    }


def set_submitted(rid: int, submitted: bool) -> dict:
    r = get(rid)
    r["status"] = "submitted" if submitted else ("writing" if any(x.get("body") for x in r["items"]) else "empty")
    r["updatedAt"] = store.now_text()
    store.put(KIND, rid, r)
    # 계획의 '제출' 단계 · 상태도 함께 (화면 규칙 · 11/19: 제출 완료면 계획 상태 '지원 완료')
    for plan in store.list_("plan"):
        if plan.get("postingId") == r["postingId"]:
            for st in plan.get("steps", []):
                if "제출" in st["name"]:
                    st["state"] = "완료" if submitted else "예정"
            if submitted and plan.get("status") in (None, "관심", "준비 중"):
                plan["status"] = "지원 완료"
            elif not submitted and plan.get("status") == "지원 완료":
                plan["status"] = "준비 중"
            store.put("plan", plan["id"], plan)
    return r
