"""/api/agent/search · /api/runs (F3012~F3014) — 가짜 외부 API · 가짜 모델 · 임시 SQLite."""
from fastapi.testclient import TestClient

import app.api.routes.agent as route
from app.agent.graph import run_search
from app.main import app
from tests.test_agent import BASE, FakeApis, post

c = TestClient(app)


def use_fake(monkeypatch, apis):
    monkeypatch.setattr(route, "run_search", lambda cond, llm, emit: run_search(cond, llm=llm, emit=emit, deps=apis.deps()))


def search(monkeypatch, recruit, body=BASE):
    use_fake(monkeypatch, FakeApis(recruit))
    return c.post("/api/agent/search", json=body).json()["data"]


def test_search_saved_to_sqlite_with_events(monkeypatch):
    d = search(monkeypatch, lambda q: [] if "workRgnLst" in q else [post(1)], BASE | {"relax": ["region"]})
    assert d["runId"].startswith("run-") and d["llm"] == "fake" and d["passed"] == 1

    runs = c.get("/api/runs").json()["data"]
    r = runs[0]
    assert r["id"] == d["runId"] and r["title"] == "정보통신 · 신입 · 서울·경기 찾기"
    assert r["status"] == "warn" and r["statusLabel"] == "재계획 1"
    assert r["toolCalls"] == d["toolCalls"] == 4 and r["replans"] == 1 and r["errors"] == 0
    assert "지역: 서울·경기 → 전국" in r["summary"] and "오류는 없었어요" in r["summary"]   # 로깅 서브 Agent (대역 = 코드 문장)

    ev = c.get(f"/api/runs/{d['runId']}").json()["data"]["events"]
    nodes = [e["node"] for e in ev]
    assert nodes[0] == "planner" and nodes.count("tool") == 4 and "replan" in nodes and "judge" in nodes and nodes[-1] == "respond"
    first_tool = next(e for e in ev if e["node"] == "tool")
    assert first_tool["step"] == "search_job_postings" and "regions=서울,경기" in first_tool["input"]
    assert first_tool["result"] == "0건 · NO_RESULT" and first_tool["tone"] == "warn" and isinstance(first_tool["ms"], int)
    rep = next(e for e in ev if e["node"] == "replan")
    assert rep["step"] == "재계획 1" and rep["input"] == "지역: 서울·경기 → 전국" and rep["tone"] == "warn"
    assert "TEST-KEY" not in str(ev) and len(ev[0]["at"]) == 12            # '14:24:41.020'


def test_key_error_run_is_err(monkeypatch):
    import httpx
    apis = FakeApis(None)
    t = "<OpenAPI_ServiceResponse><returnReasonCode>30</returnReasonCode></OpenAPI_ServiceResponse>"
    apis.handler = lambda req: httpx.Response(200, text=t)
    use_fake(monkeypatch, apis)
    d = c.post("/api/agent/search", json=BASE).json()["data"]
    r = c.get(f"/api/runs/{d['runId']}").json()["data"]
    assert r["status"] == "err" and r["statusLabel"] == "API_KEY_INVALID" and r["errors"] == 1
    assert any(e["tone"] == "err" and e["result"] == "API_KEY_INVALID" for e in r["events"])


def test_delete_one_and_clear(monkeypatch):
    a = search(monkeypatch, lambda q: [post(1)])["runId"]
    b = search(monkeypatch, lambda q: [post(2)])["runId"]
    assert {r["id"] for r in c.get("/api/runs").json()["data"]} == {a, b}

    assert c.delete(f"/api/runs/{a}").json()["data"] == {"deleted": a}
    assert c.get(f"/api/runs/{a}").status_code == 404
    assert [r["id"] for r in c.get("/api/runs").json()["data"]] == [b]
    assert c.delete(f"/api/runs/{a}").status_code == 404                 # 두 번 지우면 404

    from app.db.database import connect
    with connect() as db:                                                # 이벤트도 함께 지워짐 (CASCADE)
        assert db.execute("SELECT COUNT(*) FROM run_events WHERE run_id=?", (a,)).fetchone()[0] == 0

    assert c.delete("/api/runs").json()["data"] == {"deleted": 1}
    assert c.get("/api/runs").json()["data"] == []
    with connect() as db:
        assert db.execute("SELECT COUNT(*) FROM run_events").fetchone()[0] == 0


def test_bad_body_422():
    assert c.post("/api/agent/search", json={"minDays": "많이"}).status_code == 422


def test_auto_without_gms_key_uses_fake(monkeypatch):
    monkeypatch.setenv("AGENT_LLM", "auto")
    monkeypatch.setenv("GMS_API_KEY", "")
    from app.core.config import get_settings
    get_settings.cache_clear()
    assert route.pick_llm().name == "fake"


def test_parse_conditions_rule_based():
    d = c.post("/api/agent/parse-conditions", json={"text": "정보통신 신입으로 서울이랑 경기, 정규직, 마감 10일 이상 남은 전산 관련 공고"}).json()["data"]
    assert d["ncs"] == "R600020" and d["careers"] == ["R2010"] and d["regions"] == ["서울", "경기"]
    assert d["hireTypes"] == ["R1010"] and d["minDays"] == 10 and d["keywords"] == ["전산"]
    d = c.post("/api/agent/parse-conditions", json={"text": "신입이나 경력 둘 다"}).json()["data"]
    assert d["careers"] == ["R2010", "R2020", "R2030"]
    d = c.post("/api/agent/parse-conditions", json={"text": "비정규직도 괜찮아요"}).json()["data"]
    assert d["hireTypes"] == ["R1040"]
