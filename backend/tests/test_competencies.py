"""F3004 get_job_competencies 단위 테스트 (실제 API 호출 없음)."""
import json

import httpx

from app.tools import registry


def unit(name, major="20", lcfn="정보통신", code=None, ksa=None):
    """11/19 diag_work24 실제 응답 '데이터베이스 시스템 관리' 모양."""
    code = code or str(abs(hash(name)) % 10**10)
    ksa = ksa if ksa is not None else [("지식", "DB Optimizer 동작원리(RBO/CBO/Hybrid)"), ("기술", "SQL 및 DB Script 작성/수정 기술"),
                ("태도", "데이터 표준을 수립하고 준수하려는 의지")]
    return {
        "ablt_def": f"{name}이란 … 능력이다.",
        "job_scfn": "정보기술개발", "job_mcn": "정보기술", "job_lcfn": lcfn, "job_sdvn": "정보시스템운영",
        "centerLabel": name, "centerURL": f"http://lod.work.go.kr/task/업무/_{code}",
        "job_lrcl_cd": f"http://lod.work.go.kr/task/대분류/_{major}",
        "knwg_tchn_attd": [{"knwg_tchn_attd": f"http://lod.work.go.kr/task/{k}/{v.replace(' ', '_')}",
                            "knwg_tchn_attd_label": v} for k, v in ksa],
        "ablt_unit": code,
    }


def by_keyword(table):
    """jobCont 별로 다른 응답을 돌려주는 가짜 고용24."""
    def h(req):
        kw = req.url.params["jobCont"]
        v = table.get(kw, {})
        if isinstance(v, httpx.Response):
            return v
        if callable(v):
            return v(req)
        return httpx.Response(200, json={"result": v})
    return h


def run(handler, **args):
    reqs = []

    def h(req):
        reqs.append(req)
        return handler(req)

    r = registry.call("get_job_competencies", args, client=httpx.Client(transport=httpx.MockTransport(h)))
    return r, reqs


def test_success_ksa_split_and_no_lod_links():
    r, reqs = run(by_keyword({"데이터베이스": {"데이터베이스 시스템 관리": unit("데이터베이스 시스템 관리", code="2003030312")}}),
                  keywords=["데이터베이스"])
    assert r["ok"] is True
    u = r["data"]["units"][0]
    assert u["unit_code"] == "2003030312" and u["name"] == "데이터베이스 시스템 관리"
    assert u["knowledge"] == ["DB Optimizer 동작원리(RBO/CBO/Hybrid)"]       # 원문 그대로
    assert u["skills"] == ["SQL 및 DB Script 작성/수정 기술"]
    assert u["attitudes"] == ["데이터 표준을 수립하고 준수하려는 의지"]
    assert u["ncs_major_code"] == "20" and u["ncs_major"] == "정보통신"
    assert "lod.work.go.kr" not in json.dumps(r, ensure_ascii=False)          # 세부 링크 안 내보냄
    assert r["meta"]["source"].startswith("고용24") and "제4유형" in r["meta"]["license"]
    q = dict(reqs[0].url.params)
    assert q["authKey"] == "TEST-W24-KEY" and q["returnType"] == "JSON"


def test_ncs_major_filter_and_R_code():
    table = {"웹": {"습식 웹 생산": unit("습식 웹 생산", major="18", lcfn="섬유·의복"),
                    "네트워크 프로그래밍": unit("네트워크 프로그래밍")}}
    r, _ = run(by_keyword(table), keywords=["웹"], ncs_major="R600020")
    assert [u["name"] for u in r["data"]["units"]] == ["네트워크 프로그래밍"]
    assert r["meta"]["filtered_out"] == 1


def test_no_match_in_field():
    table = {"웹": {"습식 웹 생산": unit("습식 웹 생산", major="18", lcfn="섬유·의복")}}
    r, _ = run(by_keyword(table), keywords=["웹"], ncs_major="20")
    assert r["error"]["code"] == "NO_MATCH_IN_FIELD"
    assert r["meta"]["found_fields"] == ["섬유·의복(18)"]


def test_multiple_keywords_merged_and_ranked():
    shared = unit("네트워크 프로그래밍", code="111")
    table = {"웹": {"네트워크 프로그래밍": shared, "A": unit("A", code="222")},
             "서버": {"네트워크 프로그래밍": shared, "B": unit("B", code="333")}}
    r, reqs = run(by_keyword(table), keywords=["웹", "서버"])
    names = [u["name"] for u in r["data"]["units"]]
    assert names[0] == "네트워크 프로그래밍" and sorted(names) == ["A", "B", "네트워크 프로그래밍"]
    assert r["data"]["units"][0]["matched_keywords"] == ["웹", "서버"]
    assert len(reqs) == 2 and r["meta"]["per_keyword"] == {"웹": 2, "서버": 2}


def test_sentence_rejected_before_call():
    r, reqs = run(by_keyword({}), keywords=["웹 서비스 백엔드 API 서버 개발 및 데이터베이스 설계"])
    assert r["error"]["code"] == "INVALID_INPUT" and "짧은 키워드" in r["error"]["message"]
    assert reqs == []


def test_too_many_or_empty_keywords():
    assert run(by_keyword({}), keywords=["a", "b", "c", "d"])[0]["error"]["code"] == "INVALID_INPUT"
    assert run(by_keyword({}), keywords=[" "])[0]["error"]["code"] == "INVALID_INPUT"
    assert run(by_keyword({}), keywords=[])[0]["error"]["code"] == "INVALID_INPUT"


def test_empty_result_is_no_result():
    r, _ = run(by_keyword({}), keywords=["응용SW"])
    assert r["error"]["code"] == "NO_RESULT" and r["meta"]["per_keyword"] == {"응용SW": 0}


def test_one_keyword_timeout_others_ok():
    def slow(req):
        raise httpx.ReadTimeout("slow", request=req)
    table = {"서버": slow, "데이터베이스": {"DB 운영관리": unit("DB 운영관리")}}
    r, _ = run(by_keyword(table), keywords=["서버", "데이터베이스"])
    assert r["ok"] and r["data"]["count"] == 1
    assert r["meta"]["per_keyword"]["서버"] == -1 and "실패" in r["meta"]["note"][0]


def test_all_timeout_is_upstream():
    def slow(req):
        raise httpx.ReadTimeout("slow", request=req)
    r, _ = run(by_keyword({"서버": slow}), keywords=["서버"])
    assert r["error"]["code"] == "UPSTREAM_ERROR"


def test_work24_error_shapes():
    bad_key = httpx.Response(200, json={"error": "신청하신 OpenApi 서비스가 존재하지 않습니다"})
    r, reqs = run(by_keyword({"서버": bad_key, "웹": bad_key}), keywords=["서버", "웹"])
    assert r["error"]["code"] == "API_KEY_INVALID" and len(reqs) == 1   # 키 문제면 나머지는 안 부른다
    empty = httpx.Response(200, json={"message_cd": "011", "message": "키워드가 입력되지 않았습니다."})
    r, _ = run(by_keyword({"서버": empty}), keywords=["서버"])
    assert r["error"]["code"] == "UPSTREAM_ERROR"   # 키워드는 검증을 통과했으므로 서버 쪽 이상으로 본다


def test_key_missing(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("WORK24_KEY", "")
    get_settings.cache_clear()
    r, reqs = run(by_keyword({}), keywords=["서버"])
    assert r["error"]["code"] == "API_KEY_MISSING" and reqs == []


def test_limit():
    table = {"서버": {f"U{i}": unit(f"U{i}", code=str(i)) for i in range(10)}}
    r, _ = run(by_keyword(table), keywords=["서버"], limit=3)
    assert r["data"]["count"] == 3



def test_ranking_interleaves_keywords_and_puts_empty_ksa_last():
    table = {"데이터베이스": {"D1": unit("D1", code="1"), "D2": unit("D2", code="2", ksa=[]), "D3": unit("D3", code="3")},
            "서버": {"S1": unit("S1", code="4"), "S2": unit("S2", code="5")}}
    r, _ = run(by_keyword(table), keywords=["데이터베이스", "서버"], limit=4)
    assert [u["name"] for u in r["data"]["units"]] == ["D1", "S1", "S2", "D3"]   # D2(지식·기술·태도 없음)는 뒤로