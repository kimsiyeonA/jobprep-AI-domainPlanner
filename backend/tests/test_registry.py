from app.tools import registry


def test_search_job_postings_registered():
    assert "search_job_postings" in registry.names()
    spec = registry.get("search_job_postings").spec()
    assert spec["type"] == "function"
    fn = spec["function"]
    assert "채용공고" in fn["description"]
    assert "ncs_codes" in fn["parameters"]["properties"]


def test_unknown_tool_returns_fail():
    r = registry.call("no_such_tool", {})
    assert r == {"ok": False, "error": {"code": "INVALID_INPUT", "message": "등록되지 않은 Tool: no_such_tool"}}


def test_invalid_input_returns_fail_not_exception():
    r = registry.call("search_job_postings", {"regions": ["화성시"]})
    assert r["ok"] is False
    assert r["error"]["code"] == "INVALID_INPUT"
    assert "regions" in r["error"]["message"]


def test_limit_range():
    r = registry.call("search_job_postings", {"limit": 0})
    assert r["error"]["code"] == "INVALID_INPUT"


def test_exception_inside_tool_is_caught(monkeypatch):
    t = registry.get("search_job_postings")

    def boom(*a, **k):
        raise RuntimeError("serviceKey=SECRET 터짐")

    monkeypatch.setitem(registry._TOOLS, "search_job_postings", t.__class__(t.name, t.description, t.input_model, boom))
    r = registry.call("search_job_postings", {})
    assert r == {"ok": False, "error": {"code": "UPSTREAM_ERROR", "message": "외부 서버에서 오류가 났어요."}}


def test_duplicate_name_rejected():
    import pytest
    from pydantic import BaseModel

    class In(BaseModel):
        pass

    with pytest.raises(ValueError):
        registry.tool("search_job_postings", "x", In)(lambda p: {})


def test_mask_by_value_and_by_name():
    from app.core.security import mask_text
    s = mask_text("오류: TEST-KEY-1234 / https://x?serviceKey=abc&authKey=zz")
    assert "TEST-KEY-1234" not in s and "abc" not in s and "zz" not in s
