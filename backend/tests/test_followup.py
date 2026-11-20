"""후속 요청 (F3010) — 말한 조건만 바뀌고 나머지는 그대로."""
from fastapi.testclient import TestClient

from app.agent.followup import apply, mentioned
from app.main import app

c = TestClient(app)
PREV = {"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["서울", "경기"], "hireTypes": [], "minDays": 7,
        "keywords": ["전산"], "skills": ["SQL"]}


def test_only_region_changes():
    out = apply(PREV, "지역만 부산으로")
    assert out["conditions"] == PREV | {"regions": ["부산"]}
    assert [x["label"] for x in out["changes"]] == ["지역"] and out["changes"][0]["to"] == "부산"
    assert set(out["kept"]) == {"직무", "채용 구분", "고용 형태", "마감 여유", "키워드"}


def test_add_drop_and_any():
    assert apply(PREV, "부산도 추가해 줘")["conditions"]["regions"] == ["서울", "경기", "부산"]
    assert apply(PREV, "경기는 빼고")["conditions"]["regions"] == ["서울"]
    assert apply(PREV, "전국으로")["conditions"]["regions"] == []
    assert apply(PREV, "마감 3일 이상")["conditions"]["minDays"] == 3
    assert apply(PREV, "마감은 상관없어")["conditions"]["minDays"] == 0
    assert apply(PREV, "키워드 빼고")["conditions"]["keywords"] == []
    assert apply(PREV, "키워드 정보보안 추가")["conditions"]["keywords"] == ["전산", "정보보안"]
    assert apply(PREV, "키워드는 데이터베이스로")["conditions"]["keywords"] == ["데이터베이스"]
    assert apply(PREV, "정규직만")["conditions"]["hireTypes"] == ["R1010"]
    assert apply(PREV, "비정규직만")["conditions"]["hireTypes"] == ["R1040"]
    assert apply(PREV, "경력으로 바꿔")["conditions"]["careers"] == ["R2020"]


def test_two_changes_others_kept():
    out = apply(PREV, "부산으로 바꾸고 마감 10일")
    assert out["conditions"] == PREV | {"regions": ["부산"], "minDays": 10}
    assert {x["label"] for x in out["changes"]} == {"지역", "마감 여유"}


def test_nothing_recognized_is_not_guessed():
    assert mentioned("음 좀 더 좋은 걸로") == {}
    r = c.post("/api/agent/followup", json={"text": "음 좀 더 좋은 걸로", "conditions": PREV}).json()
    assert r["ok"] is False and r["error"]["code"] == "INVALID_INPUT"


def test_api():
    r = c.post("/api/agent/followup", json={"text": "지역만 부산으로", "conditions": PREV}).json()["data"]
    assert r["conditions"]["regions"] == ["부산"] and r["conditions"]["keywords"] == ["전산"]
