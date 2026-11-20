"""조건 케이스 (02 · 02-1 · 03) — 최대 4개. 화면 caseStore 모양 그대로 저장한다."""
from fastapi import APIRouter
from pydantic import ValidationError

from app.agent.conditions import Conditions
from app.api.errors import ApiError, not_found
from app.db import store

router = APIRouter(prefix="/api/cases", tags=["cases"])
MAX_CASES = 4


@router.get("")
def list_cases() -> dict:
    return {"ok": True, "data": store.list_("case")}


def _clean(body: dict) -> dict:
    try:
        Conditions.model_validate(body)      # 조건 모양 검사 (minDays 숫자 등)
    except ValidationError as e:
        first = e.errors()[0]
        raise ApiError("INVALID_INPUT", f"{'.'.join(map(str, first['loc']))}: {first['msg']}", 422)
    if not (body.get("name") or "").strip():
        raise ApiError("INVALID_INPUT", "케이스 이름을 넣어 주세요.")
    return body | {"name": body["name"].strip(), "updatedAt": store.now_text()}


@router.post("", status_code=201)
def create_case(body: dict) -> dict:
    body = _clean(body)
    if len(store.list_("case")) >= MAX_CASES:
        raise ApiError("INVALID_INPUT", f"케이스는 {MAX_CASES}개까지 저장할 수 있어요.")
    c = body | {"id": store.next_id("case")}
    return {"ok": True, "data": store.put("case", c["id"], c)}


@router.put("/{case_id}")
def update_case(case_id: int, body: dict) -> dict:
    if not store.get("case", case_id):
        raise not_found("케이스")
    c = _clean(body) | {"id": case_id}
    return {"ok": True, "data": store.put("case", case_id, c)}


@router.delete("/{case_id}")
def delete_case(case_id: int) -> dict:
    if not store.delete("case", case_id):
        raise not_found("케이스")
    return {"ok": True, "data": {"deleted": case_id}}
