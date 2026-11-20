"""F3002 search_job_postings 단위 테스트 (실제 API 호출 없음)."""
import json
from datetime import date

import httpx

from app.tools import registry

BASE = date(2026, 11, 19)


def item(**over):
    """11/18 실제 응답에서 모양만 따온 가짜 공고 한 건."""
    x = {
        "recrutPblntSn": 285001,
        "recrutPbancTtl": "2026년 하반기 신입사원(정보기술) 채용",
        "instNm": "한국가상공사",
        "pblntInstCd": "C0001",
        "pbadmsStdInstCd": "7008173",
        "prefCondCn": "비수도권 지역인재",
        "recrutNope": 3,
        "replmprYn": "N",
        "ncsCdLst": "R600020",
        "ncsCdNmLst": "정보통신",
        "workRgnLst": "R3010,R3017",
        "workRgnNmLst": "서울,경기",
        "hireTypeLst": "R1010",
        "hireTypeNmLst": "정규직",
        "recrutSe": "R2010",
        "recrutSeNm": "신입",
        "acbgCondNmLst": "학력무관",
        "pbancBgngYmd": "20261110",
        "pbancEndYmd": "20261202",
        "decimalDay": 99,
        "aplyQlfcCn": "정보처리기사 소지자",
        "scrnprcdrMthdExpln": "서류-필기-면접",
        "prefCn": "클라우드 운영 경험 우대",
        "srcUrl": "https://job.example.go.kr/1",
    }
    x.update(over)
    return x


def ok_body(items, total=None):
    return {"resultCode": 200, "resultMsg": "성공", "totalCount": len(items) if total is None else total, "result": items}


def json_resp(body):
    return lambda req: httpx.Response(200, json=body)


def xml_resp(reason, msg="SERVICE ERROR"):
    text = (
        "<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE ERROR</errMsg>"
        f"<returnAuthMsg>{msg}</returnAuthMsg><returnReasonCode>{reason}</returnReasonCode>"
        "</cmmMsgHeader></OpenAPI_ServiceResponse>"
    )
    return lambda req: httpx.Response(200, text=text, headers={"Content-Type": "text/xml"})


def run(api, **args):
    args.setdefault("base_date", BASE.isoformat())
    return registry.call("search_job_postings", args, client=api.client())


# ── 성공 · 변환 ─────────────────────────────

def test_success_normalizes_fields(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    r = run(api, ncs_codes=["R600020"])
    assert r["ok"] is True
    p = r["data"]["postings"][0]
    assert p["posting_id"] == "285001"
    assert p["title"].startswith("2026년")
    assert p["inst_code"] == "C0001" and p["std_inst_code"] == "7008173"
    assert p["recruit_count"] == 3 and p["replacement"] is False
    assert p["ncs"] == [{"code": "R600020", "name": "정보통신"}]
    assert p["regions"] == ["서울", "경기"]
    assert p["region_codes"] == ["R3010", "R3017"]
    assert p["end_date"] == "2026-12-02"
    assert p["d_day"] == 13                 # decimalDay(99)가 아니라 기준일로 계산
    assert p["deadline_unknown"] is False
    assert p["url"] == "https://job.example.go.kr/1"
    assert r["meta"]["source"].startswith("재정경제부")
    assert r["meta"]["base_date"] == "2026-11-19"


def test_query_params_and_key_hidden_in_meta(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    r = run(api, ncs_codes=["R600020"], regions=["R3010", "R3017"], hire_types=["R1010"], career="신입")
    q = api.last_params
    assert q["serviceKey"] == "TEST-KEY-1234"
    assert q["ongoingYn"] == "Y"
    assert q["resultType"] == "json"
    assert q["workRgnLst"] == "R3010,R3017"      # 쉼표로 이어 OR
    assert q["hireTypeLst"] == "R1010"
    assert "recrutSe" not in q                   # 신입 = 신입 + 신입·경력
    applied = json.dumps(r["meta"]["applied"])
    assert "TEST-KEY" not in applied and "serviceKey" not in applied
    assert "TEST-KEY" not in json.dumps(r, ensure_ascii=False)

def test_career_filtered_in_code(mock_api):
    items = [item(recrutPblntSn=1, recrutSe="R2010"), item(recrutPblntSn=2, recrutSe="R2030"),
             item(recrutPblntSn=3, recrutSe="R2020")]
    api = mock_api(json_resp(ok_body(items)))
    r = run(api, career="신입")
    assert sorted(p["posting_id"] for p in r["data"]["postings"]) == ["1", "2"]   # 신입 + 신입+경력
    assert r["meta"]["career_filtered"] == 1
    r = run(api, career="경력")
    assert sorted(p["posting_id"] for p in r["data"]["postings"]) == ["2", "3"]


def test_paging_up_to_3(mock_api):
    def h(req):
        page = int(req.url.params["pageNo"])
        return httpx.Response(200, json=ok_body([item(recrutPblntSn=page * 1000 + i) for i in range(100)], total=450))
    api = mock_api(h)
    r = run(api, limit=100)
    assert len(api.requests) == 3                  # 450건이어도 3쪽(300건)까지만
    assert any("300건" in n for n in r["meta"]["note"])

def test_career_무관_sends_no_recrutSe(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    run(api)
    assert "recrutSe" not in api.last_params


def test_src_url_없음_becomes_null(mock_api):
    api = mock_api(json_resp(ok_body([item(srcUrl="없음")])))
    assert run(api)["data"]["postings"][0]["url"] is None


def test_deadline_unknown_kept(mock_api):
    api = mock_api(json_resp(ok_body([item(pbancEndYmd="")])))
    p = run(api)["data"]["postings"][0]
    assert p["deadline_unknown"] is True and p["d_day"] is None


def test_dash_date_format(mock_api):
    api = mock_api(json_resp(ok_body([item(pbancEndYmd="2026-11-25")])))
    assert run(api)["data"]["postings"][0]["d_day"] == 6


def test_past_deadline_and_min_days_left(mock_api):
    items = [
        item(recrutPblntSn=1, pbancEndYmd="20261118"),  # 어제 마감 → 제외
        item(recrutPblntSn=2, pbancEndYmd="20261121"),  # D-2
        item(recrutPblntSn=3, pbancEndYmd="20261130"),  # D-11
    ]
    api = mock_api(json_resp(ok_body(items)))
    r = run(api)
    assert [p["posting_id"] for p in r["data"]["postings"]] == ["2", "3"]  # 마감 가까운 순
    r = run(api, min_days_left=7)
    assert [p["posting_id"] for p in r["data"]["postings"]] == ["3"]
    assert r["meta"]["deadline_filtered"] == 2


def test_single_result_as_dict(mock_api):
    body = ok_body([]) | {"totalCount": 1, "result": item()}
    api = mock_api(json_resp(body))
    assert run(api)["data"]["count"] == 1


def test_limit(mock_api):
    items = [item(recrutPblntSn=i) for i in range(30)]
    api = mock_api(json_resp(ok_body(items)))
    r = run(api, limit=5)
    assert r["data"]["count"] == 5 and len(r["data"]["postings"]) == 5
    assert api.last_params["numOfRows"] == "100"


def test_salary_note(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    r = run(api, salary_wanted=4000)
    assert any("급여" in n for n in r["meta"]["note"])


# ── 키워드 부분일치 ──────────────────────────

def test_keyword_partial_match(mock_api):
    items = [
        item(recrutPblntSn=1, recrutPbancTtl="전산직 채용", aplyQlfcCn="", prefCn=""),
        item(recrutPblntSn=2, recrutPbancTtl="사무직 채용", aplyQlfcCn="", prefCn="AWS 클라우드 경험"),
        item(recrutPblntSn=3, recrutPbancTtl="시설직 채용", aplyQlfcCn="전기기사", prefCn=""),
    ]
    api = mock_api(json_resp(ok_body(items)))
    r = run(api, keywords=["클라우드", "전산"])
    ids = {p["posting_id"]: p["keyword_hits"] for p in r["data"]["postings"]}
    assert ids == {"1": ["전산"], "2": ["클라우드"]}
    assert r["meta"]["keyword_filtered"] == 1
    assert "keywords" not in api.last_params  # 키워드는 API로 보내지 않고 코드로 거른다


def test_keyword_case_insensitive(mock_api):
    api = mock_api(json_resp(ok_body([item(prefCn="aws 경험")])))
    assert run(api, keywords=["AWS"])["ok"] is True


def test_keyword_only_zero(mock_api):
    api = mock_api(json_resp(ok_body([item(), item(recrutPblntSn=2)])))
    r = run(api, keywords=["블록체인"])
    assert r["ok"] is False and r["error"]["code"] == "NO_RESULT"
    assert r["meta"]["keyword_only_zero"] is True          # 재계획 ④: 재조회 없이 키워드만 해제
    assert r["meta"]["candidates_without_keyword"] == 2


# ── 실패 코드 ───────────────────────────────

def test_total_zero_is_no_result(mock_api):
    api = mock_api(json_resp(ok_body([], total=0)))
    r = run(api)
    assert r["error"]["code"] == "NO_RESULT"
    assert r["meta"]["keyword_only_zero"] is False


def test_key_missing(monkeypatch, mock_api):
    from app.core.config import get_settings
    monkeypatch.setenv("RECRUITMENT_KEY", "")
    get_settings.cache_clear()
    api = mock_api(json_resp(ok_body([item()])))
    r = run(api)
    assert r["error"]["code"] == "API_KEY_MISSING"
    assert api.requests == []  # 키가 없으면 호출하지 않는다


def test_xml_reason_codes(mock_api):
    cases = {"20": "API_KEY_MISSING", "30": "API_KEY_INVALID", "31": "API_KEY_INVALID",
             "22": "RATE_LIMIT", "12": "UPSTREAM_ERROR", "99": "UPSTREAM_ERROR"}
    for reason, code in cases.items():
        r = run(mock_api(xml_resp(reason)))
        assert r["error"]["code"] == code, reason

def test_reason_code_in_json_or_auth_msg_only(mock_api):
    j = lambda req: httpx.Response(200, json={"response": {"header": {"returnReasonCode": "30"}}})
    assert run(mock_api(j))["error"]["code"] == "API_KEY_INVALID"
    t = "<OpenAPI_ServiceResponse><returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR</returnAuthMsg></OpenAPI_ServiceResponse>"
    assert run(mock_api(lambda req: httpx.Response(200, text=t)))["error"]["code"] == "API_KEY_INVALID"

def test_timeout(mock_api):
    def h(req):
        raise httpx.ReadTimeout("slow", request=req)
    assert run(mock_api(h))["error"]["code"] == "TIMEOUT"


def test_connect_error_message_has_no_key(mock_api):
    def h(req):
        raise httpx.ConnectError(f"fail {req.url}", request=req)
    r = run(mock_api(h))
    assert r["error"]["code"] == "UPSTREAM_ERROR"
    assert "TEST-KEY" not in json.dumps(r, ensure_ascii=False)


def test_http_errors(mock_api):
    assert run(mock_api(lambda r: httpx.Response(429)))["error"]["code"] == "RATE_LIMIT"
    assert run(mock_api(lambda r: httpx.Response(401)))["error"]["code"] == "API_KEY_INVALID"
    assert run(mock_api(lambda r: httpx.Response(500, text="err")))["error"]["code"] == "UPSTREAM_ERROR"


def test_not_json(mock_api):
    assert run(mock_api(lambda r: httpx.Response(200, text="<html>")))["error"]["code"] == "UPSTREAM_ERROR"


def test_result_code_not_200(mock_api):
    r = run(mock_api(json_resp({"resultCode": 500, "resultMsg": "DB 오류"})))
    assert r["error"]["code"] == "UPSTREAM_ERROR"


def test_secret_masked_in_logs(mock_api, caplog):
    def h(req):
        raise httpx.ConnectError(f"fail {req.url}", request=req)
    with caplog.at_level("WARNING"):
        run(mock_api(h))
    assert "TEST-KEY-1234" not in caplog.text


# ── 코드표 (이름 ↔ 코드) ─────────────────────

def test_names_converted_to_codes(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    run(api, regions=["서울", "R3017", "서울"], hire_types=["정규직"], ncs_codes=["정보통신"])
    q = api.last_params
    assert q["workRgnLst"] == "R3010,R3017"   # 이름 → 코드, 중복 제거
    assert q["hireTypeLst"] == "R1010"
    assert q["ncsCdLst"] == "R600020"


def test_unknown_code_passes_unknown_name_fails(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    assert run(api, regions=["R3099"])["ok"] is True       # 표에 없는 코드는 그대로 보냄
    r = run(api, regions=["화성시"])
    assert r["error"]["code"] == "INVALID_INPUT"
    assert "코드표" in r["error"]["message"]


def test_choices_in_spec():
    desc = registry.get("search_job_postings").spec()["function"]["parameters"]["properties"]["regions"]["description"]
    assert "서울(R3010)" in desc


def test_full_code_table_from_definition_doc(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    run(api, regions=["부산", "제주"], hire_types=["청년인턴(체험형)", "계약직"], ncs_codes=["경영·회계·사무", "건설"])
    q = api.last_params
    assert q["workRgnLst"] == "R3014,R3025"
    assert q["hireTypeLst"] == "R1060,R1020"
    assert q["ncsCdLst"] == "R600002,R600014"


def test_전국_means_no_region(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    run(api, regions=["전국"])
    assert "workRgnLst" not in api.last_params


def test_광주_also_queries_전남광주(mock_api):
    api = mock_api(json_resp(ok_body([item()])))
    run(api, regions=["광주"])
    assert api.last_params["workRgnLst"] == "R3015,R3027"


def test_inst_and_biz_tables_loaded():
    from app.tools.codes import name_of, table
    assert name_of("inst_type", "A2001") == "공기업(시장형)"
    assert name_of("ministry", "A1044") == "과학기술정보통신부"
    assert name_of("biz_class", "B090201") == "취업ㆍ직업 > 취업/직장생활 > 고용정보"
    assert len(table()["region"]) == 19 and len(table()["ncs"]) == 25
