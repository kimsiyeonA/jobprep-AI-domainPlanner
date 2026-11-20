"""Agent 실행 · 실행 로그 API (F3017 · F3012~F3014)

POST   /api/agent/search   body = 케이스 조건 (화면 caseStore 모양) → 결과 + runId (postings 는 화면 모양)
GET    /api/runs           실행 로그 목록 (13)
GET    /api/runs/{runId}   실행 하나 + 이벤트 줄
DELETE /api/runs/{runId}   1건 삭제 (이벤트도 함께)
DELETE /api/runs           전체 비우기
"""
import re

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.agent.conditions import Conditions
from app.agent.events import start_run
from app.agent.graph import run_search
from app.agent.llm import pick_llm
from app.logging_agent import recorder
from app.logging_agent.recorder import search_title
from app.services.postings import remember
from app.services.views import summary_view
from app.tools.codes import table

router = APIRouter(prefix="/api", tags=["agent"])


@router.post("/agent/search")
def agent_search(cond: Conditions) -> dict:
    c = cond.model_dump(by_alias=True)
    llm = pick_llm()
    run_id, emit = start_run("search", search_title(c), c)
    result = run_search(c, llm=llm, emit=emit)
    remember(result["postings"], c)                         # 상세 · 관심 · 계획에서 다시 쓴다 (다시 조회 안 함)
    views = [summary_view(p) for p in result["postings"]]
    return {"ok": True, "data": {"runId": run_id, **result, "postings": views, "llm": llm.name,
                                 "llmFallbacks": len(getattr(llm, "failures", []))}}


class ParseBody(BaseModel):
    text: str = Field(min_length=2, max_length=300)


@router.post("/agent/parse-conditions")
def parse_conditions(body: ParseBody) -> dict:
    """문장 → 조건 (03 '조건으로 바꾸기'). 코드표 이름 · 숫자만 찾는 규칙 방식 — 모르는 말은 비워 둔다 (지어내지 않음)."""
    t = body.text
    table_ = table()
    pick = lambda kind: [c for c, n in table_[kind].items() if n.replace(".", "") and any(
        part and part in t for part in {n, n.replace(".", ""), n.split(".")[0]})]
    ncs = pick("ncs")
    regions = [table_["region"][c] for c in pick("region") if c != "R3027"]
    hires = [h for h in pick("hire_type") if not (h == "R1010" and not re.search(r"(?<!비)정규직", t))]   # '비정규직' 안의 '정규직' 제외
    careers = (["R2010"] if "신입" in t else []) + (["R2020"] if "경력" in t else [])
    if len(careers) == 2 or "신입+경력" in t.replace(" ", ""):
        careers = sorted(set(careers) | {"R2030"})            # 둘 다 말하면 신입+경력 공고도
    days = re.search(r"(\d+)\s*일", t)
    kw = re.findall(r"([가-힣A-Za-z]{2,10})\s*(?:관련|쪽|분야)", t)
    return {"ok": True, "data": {"ncs": ncs[0] if ncs else "", "careers": careers, "regions": regions,
                                 "hireTypes": hires, "minDays": int(days.group(1)) if days else 7,
                                 "keywords": [k for k in kw if k not in {n for n in table_["ncs"].values()}][:3]}}


@router.get("/runs")
def list_runs() -> dict:
    return {"ok": True, "data": recorder.list_runs()}


@router.get("/runs/{run_id}")
def get_run(run_id: str) -> dict:
    run = recorder.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="그런 실행 기록이 없어요.")
    return {"ok": True, "data": run}


@router.delete("/runs/{run_id}")
def delete_run(run_id: str) -> dict:
    if not recorder.delete_run(run_id):
        raise HTTPException(status_code=404, detail="그런 실행 기록이 없어요.")
    return {"ok": True, "data": {"deleted": run_id}}


@router.delete("/runs")
def clear_runs() -> dict:
    return {"ok": True, "data": {"deleted": recorder.clear_runs()}}
