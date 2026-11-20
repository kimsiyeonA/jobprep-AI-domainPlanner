"""F3003 get_institution_info 단위 테스트 (실제 API 호출 없음)."""
import httpx

from app.tools import registry


def biz(**over):
    """11/19 diag_biz 실제 응답 첫 건 모양."""
    x = {
        "bizSn": 754, "instCd": "C0221", "pbadmsStdInstCd": "B500001", "instNm": "한국수자원공사",
        "bizNm": "수탁사업", "bizClsf": None, "bizClsfNm": None,
        "bizExpln": "지방상수도 현대화사업(지자체 위탁관리), 관로이설 등",
        "bizPeriodSe": "01", "bizPeriodSeNm": "상시", "bgngYmd": None, "endYmd": None,
        "utztnTrgtExpln": "해당없음", "utztnMthdExpln": "해당없음", "utztnInqInfo": "해당없음",
        "siteUrl": None, "lifecyclLst": None, "lifecyclNmLst": "", "bizPeriodExpln": None,
        "srvcClsf": None, "srvcClsfNm": None,
    }
    x.update(over)
    return x


def body(items, total=None):
    return {"resultCode": 200, "resultMsg": "성공", "totalCount": len(items) if total is None else total, "result": items}


def run(handler, **args):
    reqs = []

    def h(req):
        reqs.append(req)
        return handler(req)

    args.setdefault("inst_code", "C0221")
    r = registry.call("get_institution_info", args, client=httpx.Client(transport=httpx.MockTransport(h)))
    return r, reqs


def test_success_and_empty_values_not_filled():
    r, reqs = run(lambda q: httpx.Response(200, json=body([biz()])))
    assert r["ok"] is True
    d = r["data"]
    assert d["inst_name"] == "한국수자원공사" and d["inst_code"] == "C0221" and d["std_inst_code"] == "B500001"
    b = d["businesses"][0]
    assert b["name"] == "수탁사업" and b["period"] == "상시"
    assert b["target"] is None and b["how_to_use"] is None and b["contact"] is None   # "해당없음" → None
    assert b["category"] is None and b["url"] is None and b["life_cycles"] == []
    q = dict(reqs[0].url.params)
    assert q["instCd"] == "C0221" and q["serviceKey"] == "TEST-BIZ-5678"   # BIZ_KEY 를 쓴다
    assert "serviceKey" not in r["meta"]["applied"]


def test_category_from_code_table_when_name_missing():
    r, _ = run(lambda q: httpx.Response(200, json=body([biz(bizClsf="B090201")])))
    assert r["data"]["businesses"][0]["category"] == "취업ㆍ직업 > 취업/직장생활 > 고용정보"


def test_summary_cut_and_dates():
    r, _ = run(lambda q: httpx.Response(200, json=body([biz(bizExpln="가" * 400, bgngYmd="20260101", endYmd="2026-12-31",
                                                             lifecyclNmLst="청년,중장년", siteUrl="https://x.go.kr")])))
    b = r["data"]["businesses"][0]
    assert len(b["summary"]) == 301 and b["summary"].endswith("…")
    assert b["start_date"] == "2026-01-01" and b["end_date"] == "2026-12-31"
    assert b["life_cycles"] == ["청년", "중장년"] and b["url"] == "https://x.go.kr"


def test_std_code_also_accepted_and_lowercase():
    r, reqs = run(lambda q: httpx.Response(200, json=body([biz()])), inst_code="b500001")
    assert r["ok"] and dict(reqs[0].url.params)["instCd"] == "B500001"


def test_invalid_code():
    r, reqs = run(lambda q: httpx.Response(200, json=body([biz()])), inst_code="한국수자원공사")
    assert r["error"]["code"] == "INVALID_INPUT" and reqs == []


def test_no_result():
    r, _ = run(lambda q: httpx.Response(200, json=body([], total=0)))
    assert r["error"]["code"] == "NO_RESULT"
    assert "등록" in r["error"]["message"]


def test_keyword_filter():
    items = [biz(bizSn=1, bizNm="수탁사업"), biz(bizSn=2, bizNm="댐 관리", bizExpln="다목적댐 운영")]
    r, _ = run(lambda q: httpx.Response(200, json=body(items)), keyword="댐")
    assert [b["biz_id"] for b in r["data"]["businesses"]] == ["2"]
    assert r["meta"]["keyword_filtered"] == 1
    r, _ = run(lambda q: httpx.Response(200, json=body(items)), keyword="반도체")
    assert r["error"]["code"] == "NO_RESULT" and r["meta"]["keyword_only_zero"] is True


def test_limit_and_count():
    items = [biz(bizSn=i) for i in range(29)]
    r, _ = run(lambda q: httpx.Response(200, json=body(items)), limit=5)
    assert r["data"]["count"] == 5 and r["data"]["business_count"] == 29


def test_base_year_when_present_else_none():
    r, _ = run(lambda q: httpx.Response(200, json=body([biz()])))
    assert r["data"]["base_year"] is None
    r, _ = run(lambda q: httpx.Response(200, json=body([biz(baseYear="2021")])))
    assert r["data"]["base_year"] == "2021"


def test_key_missing(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("BIZ_KEY", "")
    get_settings.cache_clear()
    r, reqs = run(lambda q: httpx.Response(200, json=body([biz()])))
    assert r["error"]["code"] == "API_KEY_MISSING" and reqs == []


def test_wrong_key_xml():
    t = "<OpenAPI_ServiceResponse><returnReasonCode>30</returnReasonCode></OpenAPI_ServiceResponse>"
    r, _ = run(lambda q: httpx.Response(200, text=t))
    assert r["error"]["code"] == "API_KEY_INVALID"



def test_label_prefix_removed():
    r, _ = run(lambda q: httpx.Response(200, json=body([biz(bizExpln="□ 사업개요: 응급의료기관 평가",
                                                            utztnTrgtExpln="이용대상 : 전국민")])))
    b = r["data"]["businesses"][0]
    assert b["summary"] == "응급의료기관 평가" and b["target"] == "전국민"