"""Agent 그래프 (1단계: 가짜 모델) — 실제 API · GMS 없이 흐름만 확인한다.

가짜 외부 API 3종을 MockTransport 하나로 흉내 낸다 (주소로 구분).
"""
from datetime import datetime, timedelta, timezone

import httpx

from app.agent.graph import run_search

KST = timezone(timedelta(hours=9))


def ymd(days: int) -> str:
    """오늘(KST)에서 days 일 뒤 — 'YYYYMMDD'. 날짜를 고정하지 않아 언제 돌려도 같은 D-day 가 나온다."""
    return (datetime.now(KST).date() + timedelta(days=days)).strftime("%Y%m%d")


def post(sn, *, rgn=("R3010", "서울"), hire=("R1040", "비정규직"), se=("R2010", "신입"), end=None,
         title="전산직 채용", qual="", pref="", inst="C0221"):
    end = end or ymd(21)
    return {"recrutPblntSn": sn, "recrutPbancTtl": title, "instNm": f"기관{sn}", "pblntInstCd": inst,
            "pbadmsStdInstCd": "B500001", "ncsCdLst": "R600020", "ncsCdNmLst": "정보통신",
            "workRgnLst": rgn[0], "workRgnNmLst": rgn[1], "hireTypeLst": hire[0], "hireTypeNmLst": hire[1],
            "recrutSe": se[0], "recrutSeNm": se[1], "pbancBgngYmd": "20261110", "pbancEndYmd": end,
            "aplyQlfcCn": qual, "prefCn": pref, "srcUrl": "https://x.go.kr"}


def ok_body(items):
    return {"resultCode": 200, "totalCount": len(items), "result": items}


class FakeApis:
    """recruitment(조건별 응답 함수) · biz · work24 를 흉내 내고 호출을 기록한다."""

    def __init__(self, recruit, biz=None, work24=None):
        self.recruit, self.biz, self.work24 = recruit, biz, work24
        self.calls: list[tuple[str, dict]] = []

    def handler(self, req: httpx.Request):
        q = dict(req.url.params)
        path = req.url.path
        if "recruitment" in path:
            self.calls.append(("recruit", q))
            return httpx.Response(200, json=ok_body(self.recruit(q)))
        if "biz" in path:
            self.calls.append(("biz", q))
            return self.biz(q) if self.biz else httpx.Response(200, json=ok_body([
                {"bizSn": 1, "instCd": q["instCd"], "instNm": "기관", "bizNm": "수도사업", "bizExpln": "광역상수도"}]))
        self.calls.append(("work24", q))
        return self.work24(q) if self.work24 else httpx.Response(200, json={"result": {
            "DB 운영관리": {"ablt_unit": "2001030108", "centerLabel": "DB 운영관리", "job_lcfn": "정보통신",
                          "job_lrcl_cd": "http://lod.work.go.kr/task/대분류/_20",
                          "knwg_tchn_attd": [{"knwg_tchn_attd": "http://lod.work.go.kr/task/기술/SQL", "knwg_tchn_attd_label": "SQL 작성 기술"}]}}})

    def deps(self):
        return {"client": httpx.Client(transport=httpx.MockTransport(self.handler))}

    def count(self, kind):
        return sum(1 for k, _ in self.calls if k == kind)


BASE = {"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["서울", "경기"], "minDays": 7,
        "keywords": ["전산"], "skills": ["SQL"]}


def test_happy_path_enrich_and_judge():
    apis = FakeApis(lambda q: [post(1), post(2, title="사무직", end=ymd(16)), post(3, se=("R2020", "경력"))])
    events = []
    r = run_search(BASE, emit=lambda e, **p: events.append(e), deps=apis.deps())
    assert r["replans"] == [] and r["stop"] is None
    assert [p["posting_id"] for p in r["postings"]] == ["1"]          # 2 는 키워드 없음, 3 은 경력 → 조회 단계에서 빠짐
    p = r["postings"][0]
    assert p["status"] == "pass"
    rows = {v["label"]: v for v in p["verdict"]}
    assert rows["직무"]["result"] == "ok" and rows["지역"]["result"] == "ok" and rows["키워드"]["value"].startswith("1 / 1")
    assert rows["역량"]["result"] == "ok" and rows["급여"]["result"] == "unknown"
    assert p["institution"]["ok"] and p["competencies"]["ok"]
    assert apis.count("recruit") == 1 and apis.count("biz") == 1 and apis.count("work24") == 1
    assert r["toolCalls"] == 3
    # 앞 결과 → 뒤 입력 (F3007)
    biz_q = [q for k, q in apis.calls if k == "biz"][0]
    w24_q = [q for k, q in apis.calls if k == "work24"][0]
    assert biz_q["instCd"] == "C0221" and w24_q["jobCont"] == "전산"
    assert events[0] == "step.enter" and "plan" in events and events[-2:] == ["done", "step.exit"]


def test_replan_region_then_found():
    apis = FakeApis(lambda q: [] if "workRgnLst" in q else [post(1, rgn=("R3014", "부산"))])
    r = run_search(BASE | {"autoReplan": True}, deps=apis.deps())
    assert [s["relaxed"] for s in r["replans"]] == ["지역"]
    assert r["replans"][0]["requery"] is True
    assert apis.count("recruit") == 2
    rows = {v["label"]: v["result"] for v in r["postings"][0]["verdict"]}
    assert rows["지역"] == "relaxed" and r["postings"][0]["status"] == "pass"


def test_deadline_relax_without_requery():
    apis = FakeApis(lambda q: [post(1, end=ymd(5))])                 # D-5
    r = run_search({"ncs": "R600020", "minDays": 7, "autoReplan": True}, deps=apis.deps())
    assert [s["kind"] for s in r["replans"]] == ["deadline"] and r["replans"][0]["requery"] is False
    assert apis.count("recruit") == 1                                     # 다시 부르지 않음
    assert {v["label"]: v["result"] for v in r["postings"][0]["verdict"]}["마감 여유"] == "relaxed"


def test_keyword_release_last_and_free():
    apis = FakeApis(lambda q: [post(1, title="사무직")])
    r = run_search({"ncs": "R600020", "regions": ["서울"], "keywords": ["블록체인"], "autoReplan": True}, deps=apis.deps())
    assert [s["kind"] for s in r["replans"]] == ["region", "keyword"]      # 지역 먼저, 키워드는 마지막
    assert r["replans"][-1]["step"] == "final"
    assert r["postings"][0]["status"] == "mismatch"


def test_exhausted_asks_user():
    apis = FakeApis(lambda q: [])
    r = run_search({"ncs": "R600020", "regions": ["서울"], "hireTypes": ["R1010"], "minDays": 7, "autoReplan": True}, deps=apis.deps())
    assert [s["kind"] for s in r["replans"]] == ["region", "hire_type", "deadline"]
    assert apis.count("recruit") == 3                                     # 처음 + 지역 + 고용형태 (마감은 재조회 없음)
    assert r["stop"]["code"] == "NO_RESULT_REPLAN_DONE" and r["postings"] == []


def test_unstated_conditions_skipped():
    apis = FakeApis(lambda q: [])
    r = run_search({"ncs": "R600020"}, deps=apis.deps())                  # 지역·고용형태·마감 말 안 함
    assert r["replans"] == [] and apis.count("recruit") == 1 and r["stop"]["code"] == "NO_RESULT_REPLAN_DONE"


def test_max_replan_cap(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("MAX_REPLAN", "1")
    get_settings.cache_clear()
    apis = FakeApis(lambda q: [])
    r = run_search({"regions": ["서울"], "hireTypes": ["R1010"], "minDays": 7, "autoReplan": True}, deps=apis.deps())
    assert len(r["replans"]) == 1


def test_key_error_no_replan():
    t = "<OpenAPI_ServiceResponse><returnReasonCode>30</returnReasonCode></OpenAPI_ServiceResponse>"
    apis = FakeApis(None)
    apis.handler = lambda req: httpx.Response(200, text=t)
    r = run_search(BASE, deps=apis.deps())
    assert r["stop"]["code"] == "API_KEY_INVALID" and r["replans"] == []


def test_enrich_failure_recorded_and_continues():
    def slow(q):
        raise httpx.ReadTimeout("slow")
    apis = FakeApis(lambda q: [post(1)], biz=slow)
    r = run_search(BASE, deps=apis.deps())
    assert r["postings"][0]["status"] == "pass"
    assert r["errors"][0]["code"] == "TIMEOUT" and r["errors"][0]["tool"] == "institution"


def test_frontend_shape_accepted():
    apis = FakeApis(lambda q: [post(1)])
    r = run_search({"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["전국"], "hireTypes": [],
                    "minDays": 7, "salary": 3000, "keywords": [], "skills": [], "education": "학사"}, deps=apis.deps())
    q = [q for k, q in apis.calls if k == "recruit"][0]
    assert "workRgnLst" not in q                                          # '전국' = 지역 조건 없음
    assert r["conditions"]["minDays"] == 7 and r["passed"] == 1
    assert apis.count("work24") == 0                                      # 역량 키워드 없으면 대역은 안 부름


def test_competency_major_prefers_case_ncs():
    apis = FakeApis(lambda q: [post(1) | {"ncsCdLst": "R600002,R600020", "ncsCdNmLst": "경영.회계.사무,정보통신"}])
    r = run_search(BASE, deps=apis.deps())
    # 공고 NCS 가 02·20 이면 사용자가 고른 20 으로 거른다 (예전엔 02 로 걸러 NO_MATCH_IN_FIELD → 역량 행이 빠졌음)
    p = r["postings"][0]
    assert p["competencies"]["ok"] is True
    assert "역량" in {v["label"] for v in p["verdict"]}


def test_replan_shows_names_and_answer_after_keyword_release():
    apis = FakeApis(lambda q: [] if ("workRgnLst" in q or "hireTypeLst" in q) else [post(1, title="사무직")])
    r = run_search({"ncs": "R600020", "regions": ["제주"], "hireTypes": ["R1010"], "keywords": ["블록체인"], "autoReplan": True}, deps=apis.deps())
    assert [s["from"] for s in r["replans"][:2]] == ["제주", "정규직"]
    assert "키워드를 빼고" in r["answer"] and "0건" not in r["answer"]


def test_same_inputs_called_once():
    apis = FakeApis(lambda q: [post(1), post(2), post(3)])               # 같은 기관 · 같은 키워드 3건
    r = run_search(BASE, deps=apis.deps())
    assert len(r["postings"]) == 3
    assert apis.count("biz") == 1 and apis.count("work24") == 1           # 캐시 — 1번씩만
    assert all(p["institution"]["ok"] for p in r["postings"])


def test_job_row_shows_matched_field_only():
    apis = FakeApis(lambda q: [post(1) | {"ncsCdLst": "R600002,R600020,R600025", "ncsCdNmLst": "경영.회계.사무,정보통신,연구"}])
    r = run_search(BASE, deps=apis.deps())
    row = next(v for v in r["postings"][0]["verdict"] if v["label"] == "직무")
    assert row == {"label": "직무", "value": "정보통신 외 2개", "result": "ok"}


def test_competency_retry_with_user_keywords_when_model_keywords_empty():
    class KwLLM(__import__("app.agent.fake_llm", fromlist=["FakeLLM"]).FakeLLM):
        def competency_keywords(self, posting, conditions):
            return ["JAVA"]
    apis = FakeApis(lambda q: [post(1)],
                    work24=lambda q: httpx.Response(200, json={"result": {}}) if q["jobCont"] == "JAVA" else
                    httpx.Response(200, json={"result": {"DB 운영관리": {"ablt_unit": "1", "centerLabel": "DB 운영관리",
                        "job_lcfn": "정보통신", "job_lrcl_cd": "http://lod.work.go.kr/task/대분류/_20", "knwg_tchn_attd": []}}}))
    r = run_search(BASE, llm=KwLLM(), deps=apis.deps())
    assert [q["jobCont"] for k, q in apis.calls if k == "work24"] == ["JAVA", "전산"]
    assert r["postings"][0]["competencies"]["ok"] is True


# ── 11/19 피드백: 0건이면 묻는다 (자동으로 넓히지 않음) ──

def test_zero_asks_with_options_instead_of_auto():
    apis = FakeApis(lambda q: [])
    r = run_search({"ncs": "R600020", "regions": ["서울"], "hireTypes": ["R1010"], "minDays": 7}, deps=apis.deps())
    assert r["replans"] == [] and apis.count("recruit") == 1                # 다시 부르지 않음
    assert r["stop"]["code"] == "NEED_CONFIRM" and "넓혀서" in r["stop"]["message"]
    assert [o["kind"] for o in r["stop"]["options"]] == ["region", "hire_type", "deadline"]
    assert r["stop"]["options"][0] == {"kind": "region", "relaxed": "지역", "from": "서울", "to": "전국"}


def test_relax_only_chosen():
    apis = FakeApis(lambda q: [] if "hireTypeLst" in q else [post(1)])
    r = run_search({"ncs": "R600020", "regions": ["서울"], "hireTypes": ["R1010"], "minDays": 7, "relax": ["hire_type"]},
                   deps=apis.deps())
    assert [s["kind"] for s in r["replans"]] == ["hire_type"] and r["passed"] == 1


def test_keyword_option_when_keyword_blocked():
    apis = FakeApis(lambda q: [post(1, title="사무직")])
    r = run_search({"ncs": "R600020", "keywords": ["블록체인"]}, deps=apis.deps())
    assert r["stop"]["code"] == "NEED_CONFIRM" and [o["kind"] for o in r["stop"]["options"]] == ["keyword"]
    r = run_search({"ncs": "R600020", "keywords": ["블록체인"], "relax": ["keyword"]}, deps=apis.deps())
    assert [s["kind"] for s in r["replans"]] == ["keyword"] and r["postings"][0]["status"] == "mismatch"


def test_careers_exact_codes():
    apis = FakeApis(lambda q: [post(1, se=("R2010", "신입")), post(2, se=("R2030", "신입+경력"))])
    r = run_search({"ncs": "R600020", "careers": ["R2030"]}, deps=apis.deps())
    passed = [p["career_code"] for p in r["postings"] if p["status"] == "pass"]
    assert passed == ["R2030"]                                            # 신입+경력만 골랐으면 신입 공고는 통과 아님


def test_region_relax_to_chosen_regions():
    apis = FakeApis(lambda q: [post(1, rgn=("R3014", "부산"))] if "R3014" in q.get("workRgnLst", "") else [])
    r = run_search({"ncs": "R600020", "regions": ["제주"], "relax": ["region"], "relaxRegions": ["부산"]}, deps=apis.deps())
    assert r["replans"][0]["to"] == "제주·부산" and r["passed"] == 1
    assert {v["label"]: v["result"] for v in r["postings"][0]["verdict"]}["지역"] == "relaxed"


def test_deadline_relax_to_chosen_days():
    """팝업에서 마감 여유를 고른 값(1일)으로 — 다시 부르지 않고 받은 결과만 다시 거른다 (F3009 결과 재사용)."""
    apis = FakeApis(lambda q: [post(1, end=ymd(2))])                 # D-2
    r = run_search({"ncs": "R600020", "minDays": 7, "relax": ["deadline"], "relaxMinDays": 1}, deps=apis.deps())
    assert r["replans"][0]["to"] == "1일" and r["passed"] == 1 and apis.count("recruit") == 1
    r = run_search({"ncs": "R600020", "minDays": 7, "relax": ["deadline"]}, deps=apis.deps())   # 값 없으면 3일 → D-2 는 안 됨
    assert r["passed"] == 0 and r["stop"]["code"] in ("NEED_CONFIRM", "NO_RESULT_REPLAN_DONE")
