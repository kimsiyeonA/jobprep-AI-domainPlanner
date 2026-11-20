"""보강 Tool 실패 안내 (F3019 · NF3003) — 결과는 그대로, 화면에 '불러오지 못했어요', 상세를 열면 한 번 더."""
import httpx

from app.agent.graph import run_search
from app.api.routes import agent as agent_route, postings as postings_route
from tests.test_agent import FakeApis, post
from tests.test_api_records import BASE, c


def test_failed_institution_is_explained_and_retried(monkeypatch):
    state = {"fail": True}
    apis = FakeApis(lambda q: [post(1)],
                    biz=lambda q: httpx.Response(500) if state["fail"] else httpx.Response(200, json={
                        "resultCode": 200, "totalCount": 1,
                        "result": [{"bizSn": 1, "instCd": q["instCd"], "instNm": "기관", "bizNm": "수도사업", "bizExpln": "x"}]}))
    monkeypatch.setattr(agent_route, "run_search", lambda cond, llm, emit: run_search(cond, llm=llm, emit=emit, deps=apis.deps()))
    monkeypatch.setattr(postings_route, "DEPS", apis.deps())
    d = c.post("/api/agent/search", json=BASE).json()["data"]
    assert d["passed"] == 1 and d["errors"][0]["tool"] == "institution" and d["errors"][0]["code"] == "UPSTREAM_ERROR"

    state["fail"] = False                                     # 상세를 열면 한 번 더 → 이번엔 성공
    v = c.get("/api/postings/1").json()["data"]
    assert v["institution"]["businesses"] == ["수도사업"] and v["institution"]["failed"] is False
    assert apis.count("biz") == 2


def test_failed_note_when_still_failing(monkeypatch):
    apis = FakeApis(lambda q: [post(1)], biz=lambda q: httpx.Response(500))
    monkeypatch.setattr(agent_route, "run_search", lambda cond, llm, emit: run_search(cond, llm=llm, emit=emit, deps=apis.deps()))
    monkeypatch.setattr(postings_route, "DEPS", apis.deps())
    c.post("/api/agent/search", json=BASE)
    v = c.get("/api/postings/1").json()["data"]
    assert v["institution"]["failed"] is True and v["institution"]["note"].startswith("기관 사업 정보를 불러오지 못했어요")
    assert "..)" not in v["institution"]["note"] and ".)" not in v["institution"]["note"]
    c.get("/api/postings/1")
    assert apis.count("biz") == 2                             # 다시 열어도 재시도는 한 번만
