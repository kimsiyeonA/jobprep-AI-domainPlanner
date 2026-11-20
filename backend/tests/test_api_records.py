"""케이스 · 공고 상세 · 관심 공고 · 직접 추가 · 지원 계획 · 할 일 API (임시 SQLite · 가짜 외부 API)."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

import app.api.routes.agent as agent_route
import app.api.routes.postings as postings_route
from app.agent.graph import run_search
from app.main import app
from tests.test_agent import BASE, FakeApis, post, ymd

c = TestClient(app)
CASE = BASE | {"name": "A · 정보통신 신입"}


@pytest.fixture
def searched(monkeypatch):
    """검색 한 번 → 공고 3건 보관 (앞 3건 보강)."""
    apis = FakeApis(lambda q: [post(1), post(2, inst="C0002"), post(3, inst="C0003"), post(4, inst="C0004")])
    monkeypatch.setattr(agent_route, "run_search", lambda cond, llm, emit: run_search(cond, llm=llm, emit=emit, deps=apis.deps()))
    monkeypatch.setattr(postings_route, "DEPS", apis.deps())
    d = c.post("/api/agent/search", json=BASE).json()["data"]
    return d, apis


# ── 케이스 ──
def test_cases_crud_and_max_4():
    ids = [c.post("/api/cases", json=CASE | {"name": f"케이스{i}"}).json()["data"]["id"] for i in range(4)]
    r = c.post("/api/cases", json=CASE)
    assert r.status_code == 400 and r.json() == {"ok": False, "error": {"code": "INVALID_INPUT", "message": "케이스는 4개까지 저장할 수 있어요."}}
    up = c.put(f"/api/cases/{ids[0]}", json=CASE | {"name": "바꾼 이름", "minDays": 3}).json()["data"]
    assert up["name"] == "바꾼 이름" and up["minDays"] == 3 and up["id"] == ids[0]
    c.delete(f"/api/cases/{ids[1]}")
    assert len(c.get("/api/cases").json()["data"]) == 3
    assert c.post("/api/cases", json=CASE).json()["data"]["id"] == 5          # 지운 번호를 다시 주지 않음
    assert c.post("/api/cases", json=CASE | {"name": " "}).status_code == 400
    assert c.post("/api/cases", json=CASE | {"minDays": "많이"}).status_code == 422


# ── 검색 결과 → 화면 모양 · 상세 보강 ──
def test_search_returns_view_shape(searched):
    d, _ = searched
    p = d["postings"][0]
    assert {"id", "org", "title", "region", "career", "hireType", "deadline", "status", "verdict", "score", "saved"} <= p.keys()
    assert "institution" not in p                                             # 목록은 가볍게
    assert p["srcUrl"] == "https://x.go.kr" and p["score"]["total"] >= 1


def test_detail_enriches_4th_posting_once(searched):
    d, apis = searched
    before = apis.count("biz")
    v = c.get("/api/postings/4").json()["data"]                              # 검색 때 앞 3건만 보강 → 4번은 상세에서
    assert v["institution"]["businesses"] == ["수도사업"] and v["enriched"] is True
    assert v["competencies"]["skills"] == ["SQL 작성 기술"] and "제4유형" in v["competencies"]["license"]
    assert apis.count("biz") == before + 1
    c.get("/api/postings/4")
    assert apis.count("biz") == before + 1                                   # 두 번째는 보관본 (다시 안 부름)
    assert c.get("/api/postings/nope").json()["error"]["code"] == "NOT_FOUND"


def test_qa_answers_from_posting(searched):
    a = c.post("/api/postings/1/qa", json={"question": "급여는 얼마예요?"}).json()["data"]
    assert "급여는 공고 데이터에 없어요" in a["a"] and a["runId"].startswith("run-")
    assert [x["q"] for x in c.get("/api/postings/1/qa").json()["data"]] == ["급여는 얼마예요?"]


# ── 관심 공고 ──
def test_saved_flow(searched):
    assert c.post("/api/saved", json={"postingId": "1"}).status_code == 201
    c.post("/api/saved", json={"postingId": "1"})                            # 두 번 저장해도 하나
    c.patch("/api/saved/1", json={"memo": "재활사업 연결"})
    s = c.get("/api/saved").json()["data"]
    assert len(s) == 1 and s[0]["memo"] == "재활사업 연결" and s[0]["saved"] is True
    assert c.delete("/api/saved/1").status_code == 200 and c.get("/api/saved").json()["data"] == []
    assert c.post("/api/saved", json={"postingId": "없는공고"}).status_code == 404


# ── 직접 추가 (판정은 케이스와 비교) ──
def test_manual_posting_judged_against_case():
    cid = c.post("/api/cases", json=CASE).json()["data"]["id"]
    deadline = (date.today() + timedelta(days=10)).isoformat()
    form = {"org": "가상기관", "title": "전산직 채용", "region": "부산", "career": "신입", "hireType": "",
            "ncs": "R600020", "deadline": deadline, "qualification": "", "srcUrl": "https://x.go.kr/1", "caseId": cid}
    v = c.post("/api/postings/manual", json=form).json()["data"]
    rows = {r["label"]: r["result"] for r in v["verdict"]}
    assert rows == {"직무": "ok", "채용 구분": "ok", "지역": "fail", "고용형태": "unknown", "마감 여유": "ok",
                    "키워드": "ok", "급여": "unknown"}
    assert v["source"] == "manual" and v["saved"] is True and v["statusLabel"] == "직접 추가"
    assert c.post("/api/postings/manual", json=form | {"srcUrl": "x.go.kr"}).json()["error"]["code"] == "INVALID_INPUT"
    c.delete(f"/api/postings/manual/{v['id']}")
    assert c.get("/api/saved").json()["data"] == []


# ── 지원 계획 ──
def test_plan_draft_suggest_save(searched):
    d, _ = searched
    draft = c.post("/api/plans/draft", json={"postingId": "1"}).json()["data"]
    assert [s["name"] for s in draft["steps"]] == ["공고·기관 확인", "자소서 초안", "서류 제출"]
    deadline = date.fromisoformat(d["postings"][0]["deadline"])
    assert draft["steps"][-1]["start"] == (deadline - timedelta(days=1)).isoformat()   # 제출 = 마감-1

    sug = c.post("/api/plans/suggest", json={"postingId": "1"}).json()["data"]
    names = [s["name"] for s in sug["steps"]]
    assert names == ["공고·기관 확인", "자소서 초안", "맞춤법·제안 반영", "서류 제출"]
    assert any("문항 3개" in r for r in sug["reasons"]) and sug["runId"].startswith("run-")

    plan = c.post("/api/plans", json=draft | {"steps": sug["steps"]}).json()["data"]
    assert c.get("/api/saved").json()["data"][0]["id"] == "1"                 # 계획 → 관심 자동 저장
    assert c.post("/api/plans", json=draft).json()["error"]["code"] == "INVALID_INPUT"   # 같은 공고 두 번
    assert c.get("/api/postings/1").json()["data"]["hasPlan"] is True

    # 다른 공고 계획을 같은 기간으로 → 겹침 이유
    other = c.post("/api/plans/suggest", json={"postingId": "2"}).json()["data"]
    assert any("겹쳐요" in r for r in other["reasons"])

    # F3015: 같은 날짜에 겹치는 계획 — 저장은 되고, 겹치는 계획을 저장 결과와 함께 알린다
    assert plan["createdAt"] and plan["overlaps"] == []
    d2 = c.post("/api/plans/draft", json={"postingId": "2"}).json()["data"]
    p2 = c.post("/api/plans", json=d2 | {"steps": sug["steps"]}).json()
    assert p2["ok"] and p2["data"]["id"]
    ov = p2["data"]["overlaps"]
    assert ov and ov[0]["planId"] == plan["id"] and ov[0]["start"] <= ov[0]["end"]
    assert "overlaps" not in c.get(f"/api/plans/{p2['data']['id']}").json()["data"]   # 저장소에는 안 넣음
    c.delete(f"/api/plans/{p2['data']['id']}")

    ics = c.get(f"/api/plans/{plan['id']}/ics")
    assert ics.headers["content-type"].startswith("text/calendar") and ics.text.count("BEGIN:VEVENT") == 4
    upd = c.put(f"/api/plans/{plan['id']}", json={"memo": "원문 서류 확인"}).json()["data"]
    assert upd["memo"] == "원문 서류 확인" and len(upd["steps"]) == 4
    assert c.post(f"/api/plans/{plan['id']}/calendar-sync").json()["error"]["code"] == "NOT_CONNECTED"
    c.delete(f"/api/plans/{plan['id']}")
    assert c.get("/api/plans").json()["data"] == []


def test_plan_logged_as_run(searched):
    c.post("/api/plans/suggest", json={"postingId": "1"})
    runs = c.get("/api/runs").json()["data"]
    assert runs[0]["kind"] == "plan" and runs[0]["title"].endswith("일정 제안")
    ev = c.get(f"/api/runs/{runs[0]['id']}").json()["data"]["events"]
    assert ev[0]["step"] == "list_schedule" and ev[0]["node"] == "tool"           # F3023: 일정 Tool 을 먼저 부른다
    assert ev[1]["step"] == "근거 수집" and "items=3" in ev[1]["result"] and "provider=local" in ev[1]["result"]


# ── 할 일 ──
def test_todos_soft_delete_restore_purge():
    t = c.post("/api/todos", json={"text": "기관 사업 확인", "date": "2026-11-19", "tag": "근로복지"}).json()["data"]
    c.post("/api/todos", json={"text": "다른 날", "date": "2026-11-20"})
    assert [x["text"] for x in c.get("/api/todos", params={"date": "2026-11-19"}).json()["data"]] == ["기관 사업 확인"]
    assert c.patch(f"/api/todos/{t['id']}", json={"deleted": True}).json()["data"]["deleted"] is True    # 지우기
    assert c.patch(f"/api/todos/{t['id']}", json={"deleted": False}).json()["data"]["deleted"] is False  # 되살리기
    assert c.delete(f"/api/todos/{t['id']}").status_code == 200                                          # 완전 삭제
    assert c.post("/api/todos", json={"text": ""}).json()["error"]["code"] == "INVALID_INPUT"


def test_ymd_helper_used():
    assert len(ymd(0)) == 8


def test_detail_retries_failed_competencies_with_user_keywords(monkeypatch):
    """검색 때 모델 키워드(JAVA)로 0건 → 상세를 열면 사용자 키워드(전산)로 한 번 더 (11/19 한국마사회)."""
    import httpx
    from app.services import postings as svc
    from app.db import store
    work24 = lambda q: (httpx.Response(200, json={"result": {}}) if q["jobCont"] != "전산" else
                        httpx.Response(200, json={"result": {"DB 운영관리": {"ablt_unit": "1", "centerLabel": "DB 운영관리",
                            "job_lcfn": "정보통신", "job_lrcl_cd": "http://lod.work.go.kr/task/대분류/_20",
                            "knwg_tchn_attd": [{"knwg_tchn_attd": "http://lod.work.go.kr/task/기술/SQL", "knwg_tchn_attd_label": "SQL 구현 능력"}]}}}))
    apis = FakeApis(lambda q: [post(1)], work24=work24)
    monkeypatch.setattr(postings_route, "DEPS", apis.deps())
    p = post_raw = None
    from app.tools.job_postings import normalize
    from datetime import date as _d
    p = normalize(post(1), _d.today())
    p |= {"institution": {"ok": True, "data": {"businesses": [{"name": "수도사업"}], "base_year": None}},
          "competencies": {"ok": False, "error": {"code": "NO_RESULT", "message": ""},
                           "meta": {"requested": {"keywords": ["JAVA"]}}}}
    svc.remember([p], BASE)
    v = c.get("/api/postings/1").json()["data"]
    assert v["competencies"]["skills"] == ["SQL 구현 능력"]
    assert [q["jobCont"] for k, q in apis.calls if k == "work24"] == ["전산"]
    c.get("/api/postings/1")
    assert apis.count("work24") == 1                                # 다시 열어도 또 부르지 않음
    assert store.get("posting", "1")["_comp_retried"] is True


def test_compare_orders_by_deadline(searched):
    d = c.post("/api/postings/compare", json={"ids": ["1", "2"]}).json()["data"]
    assert len(d["postings"]) == 2 and "부터 준비하세요" in d["advice"]
    assert c.post("/api/postings/compare", json={"ids": ["1"]}).json()["error"]["code"] == "INVALID_INPUT"
