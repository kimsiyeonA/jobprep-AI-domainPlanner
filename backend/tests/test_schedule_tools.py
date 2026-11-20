"""일정 Tool (F3023) — 입출력 형식을 먼저 정하고, 로컬 구현체로 확인 → Google 구현체로 바꿔도 형식이 같다 → 제안에 반영."""
from app.tools import registry
from tests.test_api_records import c, searched  # noqa: F401
from tests.test_google_calendar import _plan, google, login  # noqa: F401
from tests.test_google_calendar import c as gclient

KEYS = {"events", "count", "provider"}
EV_KEYS = {"date", "end", "title", "source", "kind", "planId"}


def test_specs_registered():
    names = {t["function"]["name"]: t["function"] for t in registry.specs()}
    assert set(names["register_schedule"]["parameters"]["properties"]) == {"plan_id"}      # 계획 id 하나만
    assert {"start", "end"} <= set(names["list_schedule"]["parameters"]["required"])


def test_local_register_list_and_failures(searched):  # noqa: F811
    plan = _plan(searched)
    r = registry.call("register_schedule", {"plan_id": plan["id"]}, provider="local")
    assert r["ok"] and r["data"]["provider"] == "local" and r["data"]["count"] == len(plan["steps"]) + 1   # 단계 + 마감
    assert r["data"]["events"][0]["title"].startswith(f"[취준] {plan['org']}")                          # 제목은 계획에서
    again = registry.call("register_schedule", {"plan_id": plan["id"]}, provider="local")
    assert again["data"]["count"] == r["data"]["count"]                                                    # 다시 불러도 중복 없음

    c.post("/api/todos", json={"text": "토익 시험", "date": plan["steps"][0]["start"], "tag": ""})
    start = plan["steps"][0]["start"]
    lst = registry.call("list_schedule", {"start": start, "end": _after(plan["deadline"])}, provider="local")
    assert lst["ok"] and set(lst["data"]) == KEYS and all(set(e) == EV_KEYS for e in lst["data"]["events"])
    kinds = {e["kind"] for e in lst["data"]["events"]}
    assert kinds == {"plan", "todo"}
    ex = registry.call("list_schedule", {"start": start, "end": _after(plan["deadline"]), "exclude_plan_id": plan["id"]}, provider="local")
    assert {e["kind"] for e in ex["data"]["events"]} == {"todo"}                                          # 그 계획 일정은 뺌

    assert registry.call("register_schedule", {"plan_id": 999}, provider="local")["error"]["code"] == "NOT_FOUND"
    assert registry.call("list_schedule", {"start": "2026-13-01", "end": "2026-12-01"})["error"]["code"] == "INVALID_INPUT"
    assert registry.call("list_schedule", {"start": "2026-12-01", "end": "2026-11-01"})["error"]["code"] == "INVALID_INPUT"
    c.delete(f"/api/plans/{plan['id']}")
    gone = registry.call("list_schedule", {"start": start, "end": _after(plan["deadline"])}, provider="local")
    assert {e["kind"] for e in gone["data"]["events"]} == {"todo"}                                        # 지운 계획 일정도 사라짐


def _after(d: str) -> str:
    from datetime import date, timedelta
    return (date.fromisoformat(d) + timedelta(days=1)).isoformat()


def test_google_same_shape_and_not_connected(google, searched):  # noqa: F811
    plan = _plan(searched)
    assert registry.call("register_schedule", {"plan_id": plan["id"]}, provider="google")["error"]["code"] == "NOT_CONNECTED"
    login()                                                                     # DEV 사용자 데이터가 Google 사용자에게로
    from app.db import store
    tok = store.set_user("g111")
    try:
        r = registry.call("register_schedule", {"plan_id": plan["id"]})        # auto → 연결돼 있으니 Google
        assert r["ok"] and r["data"]["provider"] == "google" and set(r["data"]) == {"planId", "events", "count", "provider"}
        assert gclient.get(f"/api/plans/{plan['id']}").json()["data"]["googleEventIds"]
        lst = registry.call("list_schedule", {"start": "2026-12-01", "end": "2026-12-31"})
    finally:
        store.current_user.reset(tok)
    assert lst["ok"] and set(lst["data"]) == KEYS and lst["data"]["provider"] == "google"
    assert all(set(e) == EV_KEYS for e in lst["data"]["events"]) and [e["title"] for e in lst["data"]["events"]] == ["동아리 MT", "치과"]


def test_suggest_uses_listed_schedule(searched):  # noqa: F811
    """로컬 구현체: 초안 기간의 할 일이 일정 제안의 이유에 들어간다 (조회한 일정 → 제약 판단)."""
    first = c.post("/api/plans/suggest", json={"postingId": "1"}).json()["data"]
    day = first["steps"][1]["start"]
    c.post("/api/todos", json={"text": "토익 시험", "date": day, "tag": ""})
    sug = c.post("/api/plans/suggest", json={"postingId": "1"}).json()["data"]
    assert any("할 일" in r and "토익 시험" in r for r in sug["reasons"])
    assert sug["evidence"]["googleEvents"] == 1
