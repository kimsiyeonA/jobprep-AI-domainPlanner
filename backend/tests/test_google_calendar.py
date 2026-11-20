"""Google 로그인 + 캘린더 (F3023 · 11/20) — 가짜 Google(MockTransport) 로 로그인 · 일정 보내기 · 내 일정 보기 · 해제 · 사용자별 데이터."""
import base64
import json
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db import store
from app.main import app
from app.services import google_calendar as gc
from tests.test_api_records import searched  # noqa: F401
from tests.test_resume_review import TEXT

c = TestClient(app, follow_redirects=False)


def jwt(claims: dict) -> str:
    return "x." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".y"


class FakeGoogle:
    """토큰 · 캘린더 · 일정 API 를 흉내 낸다. 받은 요청을 기록한다."""

    def __init__(self):
        self.events: dict[str, dict] = {}
        self.calendars: list[str] = []
        self.calls: list[tuple[str, str]] = []
        self.token_ok = True
        self.n = 0
        self.who = {"sub": "111", "email": "me@gmail.com", "name": "나"}
        self.scope = "openid email profile https://www.googleapis.com/auth/calendar.events"

    def __call__(self, req: httpx.Request):
        path = req.url.path
        self.calls.append((req.method, path))
        if req.url.host == "oauth2.googleapis.com":
            if path == "/token":
                if not self.token_ok:
                    return httpx.Response(400, json={"error": "invalid_grant"})
                return httpx.Response(200, json={"access_token": f"AT{self.n}", "refresh_token": "RT", "expires_in": 3600,
                                                 "id_token": jwt(self.who), "scope": self.scope})
            return httpx.Response(200)                                       # revoke
        if path == "/calendar/v3/calendars" and req.method == "POST":
            self.calendars.append(json.loads(req.content)["summary"])
            return httpx.Response(200, json={"id": "cal-jobprep"})
        if path.endswith("/events") and req.method == "GET":
            mine = [{"id": k, "summary": v["summary"], "start": v["start"], "extendedProperties": v["extendedProperties"]} for k, v in self.events.items()]
            other = [{"id": "o1", "summary": "동아리 MT", "start": {"date": "2026-12-03"}},
                     {"id": "o2", "summary": "치과", "start": {"dateTime": "2026-12-04T15:00:00+09:00"}}]
            return httpx.Response(200, json={"items": other + mine})
        if path.endswith("/events") and req.method == "POST":
            self.n += 1
            eid = f"ev{self.n}"
            self.events[eid] = json.loads(req.content)
            return httpx.Response(200, json={"id": eid})
        eid = path.rsplit("/", 1)[-1]
        if req.method == "PATCH":
            if eid not in self.events:
                return httpx.Response(404)
            self.events[eid] |= json.loads(req.content)
            return httpx.Response(200, json={"id": eid})
        if req.method == "DELETE":
            self.events.pop(eid, None)
            return httpx.Response(204)
        return httpx.Response(500)


@pytest.fixture
def google(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "cid.apps.googleusercontent.com")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    get_settings.cache_clear()
    g = FakeGoogle()
    monkeypatch.setitem(gc.DEPS, "client", httpx.Client(transport=httpx.MockTransport(g)))
    return g


def login(client=c, next="/"):
    r = client.get("/api/auth/google/start", params={"next": next})
    q = parse_qs(urlparse(r.headers["location"]).query)
    assert r.status_code == 302 and q["access_type"] == ["offline"] and "calendar.events" in q["scope"][0]
    return client.get("/api/auth/google/callback", params={"code": "CODE", "state": q["state"][0]})


def test_not_configured_goes_back_with_error(monkeypatch):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    get_settings.cache_clear()
    r = c.get("/api/auth/google/start")
    assert r.status_code == 302 and r.headers["location"].endswith("/login?error=NOT_CONFIGURED")
    s = c.get("/api/settings").json()["data"]["google"]
    assert s["configured"] is False and s["connected"] is False


def test_login_state_check_and_settings(google):
    bad = c.get("/api/auth/google/callback", params={"code": "C", "state": "forged"})
    assert "INVALID_STATE" in bad.headers["location"]                       # 다른 곳에서 만든 요청은 거절
    back = login(next="/plans")
    assert back.headers["location"] == "http://localhost:5173/plans"        # 로그인 뒤 원래 보던 화면으로
    ck = back.headers["set-cookie"]
    assert "sid=" in ck and "HttpOnly" in ck and "SameSite=lax" in ck.replace("Lax", "lax")
    me = c.get("/api/auth/me").json()["data"]
    assert me["id"] == "g111" and me["email"] == "me@gmail.com" and me["calendar"] is True
    s = c.get("/api/settings").json()["data"]["google"]
    assert s["connected"] is True and s["account"] == "me@gmail.com" and s["configured"] is True
    assert "access_token" not in json.dumps(c.get("/api/settings").json())    # 토큰은 화면에 나가지 않음
    st = next(x for x in c.get("/api/status").json()["data"]["connections"] if x["key"] == "google")
    assert st["state"] == "ok" and st["src"] == "me@gmail.com"


def _plan(searched):  # noqa: F811
    draft = c.post("/api/plans/draft", json={"postingId": "1"}).json()["data"]
    return c.post("/api/plans", json=draft).json()["data"]


def test_sync_creates_then_updates_without_duplicates(google, searched):  # noqa: F811
    login()
    plan = _plan(searched)
    p = c.post(f"/api/plans/{plan['id']}/calendar-sync").json()["data"]
    n = len(p["steps"]) + 1                                                  # 단계 + 마감
    assert len(google.events) == n and google.calendars == ["취업준비"] and all(s["synced"] for s in p["steps"])
    ev = next(iter(google.events.values()))
    assert ev["summary"].startswith("[취준] ") and ev["extendedProperties"]["private"]["app"] == "jobprep"
    assert ev["end"]["date"] > ev["start"]["date"]                            # 종일 일정: 끝 날짜는 다음 날

    p["steps"] = p["steps"][:-1]                                             # 단계 하나 지우고 다시 보내기
    c.put(f"/api/plans/{plan['id']}", json=p)
    p = c.post(f"/api/plans/{plan['id']}/calendar-sync").json()["data"]
    assert len(google.events) == n - 1 and len(p["googleEventIds"]) == n - 1   # 고치고 · 지움 (중복 없음)
    assert c.get("/api/runs").json()["data"][0]["kind"] == "calendar"          # 실행 로그에 남음

    google.events.pop(p["googleEventIds"]["deadline"])                       # Google 에서 직접 지운 일정 → 다시 만듦
    c.post(f"/api/plans/{plan['id']}/calendar-sync")
    assert len(google.events) == n - 1

    c.delete(f"/api/plans/{plan['id']}")                                      # 계획을 지우면 일정도 지움
    assert google.events == {}


def test_list_events_excludes_ours(google, searched):  # noqa: F811
    login()
    plan = _plan(searched)
    c.post(f"/api/plans/{plan['id']}/calendar-sync")
    ev = c.get("/api/calendar/google-events", params={"month": "2026-12"}).json()["data"]
    assert ev == [{"date": "2026-12-03", "title": "동아리 MT"}, {"date": "2026-12-04", "title": "치과"}]


def test_not_connected_and_expired(google, searched):  # noqa: F811
    plan = _plan(searched)
    r = c.post(f"/api/plans/{plan['id']}/calendar-sync")
    assert r.status_code == 409 and r.json()["error"]["code"] == "NOT_CONNECTED"
    assert c.get("/api/calendar/google-events").json()["data"] == []
    login()
    # DEV_USER(tester)로 만든 계획은 처음 로그인한 Google 계정으로 옮겨진다 → 같은 계획을 그대로 쓴다
    tok = store.set_user("g111")
    t = store.get("google", "token")
    store.put("google", "token", t | {"expires_at": time.time() - 10})       # 만료 → 갱신 실패
    store.current_user.reset(tok)
    google.token_ok = False
    r = c.post(f"/api/plans/{plan['id']}/calendar-sync")
    assert r.status_code == 401 and r.json()["error"]["code"] == "GOOGLE_EXPIRED"
    assert c.get("/api/settings").json()["data"]["google"]["connected"] is False


def test_disconnect_revokes_and_forgets(google):
    login()
    assert c.post("/api/auth/google/disconnect").json()["data"]["connected"] is False
    assert ("POST", "/revoke") in google.calls
    assert c.get("/api/auth/me").json()["data"]["calendar"] is False        # 캘린더만 해제 · 로그인은 유지


# ── 면접 키워드 다시 뽑기 ──

def test_interview_refresh_avoids_previous_and_keeps_practice(searched):  # noqa: F811
    r = c.post("/api/resumes", json={"postingId": "1"}).json()["data"]
    it = r["items"][0]
    c.put(f"/api/resumes/{r['id']}/items/{it['id']}", json=it | {"body": TEXT})
    c.post(f"/api/resumes/{r['id']}/submit", json={"submitted": True})
    d = c.get(f"/api/resumes/{r['id']}/interview").json()["data"]
    last = d["questions"][-1]                                                # '입사 후 포부'는 다시 뽑아도 같은 질문
    q = c.put(f"/api/resumes/{r['id']}/interview/questions/{last['id']}", json={"done": True, "memo": "3개월 목표"}).json()["data"]
    assert q["done"] is True and q["memo"] == "3개월 목표"
    assert c.get(f"/api/resumes/{r['id']}/interview").json()["data"]["questions"][-1]["memo"] == "3개월 목표"   # 저장됨
    d2 = c.get(f"/api/resumes/{r['id']}/interview", params={"refresh": True}).json()["data"]
    assert d2["runId"] != d["runId"] and d2["refreshedAt"]
    same = next(x for x in d2["questions"] if x["q"] == last["q"])
    assert same["done"] is True and same["memo"] == "3개월 목표"             # 같은 질문은 연습 기록을 이어 감
    run = c.get(f"/api/runs/{d2['runId']}").json()["data"]
    assert run["kind"] == "interview"
    assert c.put(f"/api/resumes/{r['id']}/interview/questions/999", json={"done": True}).status_code == 404


def test_interview_avoid_rotates_fallback():
    from app.tools import registry
    args = {"resume_text": TEXT, "businesses": ["재활사업", "고용지원", "직업훈련"], "competencies": ["상담 기법", "문서 작성", "일정 관리"]}
    first = registry.call("extract_interview_keywords", args)["data"]["keywords"]
    again = registry.call("extract_interview_keywords", args | {"avoid": [k["text"] for k in first]})["data"]["keywords"]
    assert {k["text"] for k in first} != {k["text"] for k in again}


# ── 로그인 · 사용자별 데이터 (11/20) ──

@pytest.fixture
def no_dev(monkeypatch):
    monkeypatch.setenv("DEV_USER", "")
    get_settings.cache_clear()


def test_login_required(no_dev):
    r = TestClient(app).get("/api/cases")
    assert r.status_code == 401 and r.json()["error"]["code"] == "AUTH_REQUIRED"
    assert TestClient(app).get("/api/auth/me").status_code == 401
    assert TestClient(app).get("/api/health").status_code == 200                 # 상태 확인은 열려 있음


def test_calendar_scope_can_be_declined(google, no_dev):
    google.scope = "openid email profile"                                    # 동의 화면에서 캘린더 권한만 뺌
    a = TestClient(app, follow_redirects=False)
    login(a)
    me = a.get("/api/auth/me").json()["data"]
    assert me["id"] == "g111" and me["calendar"] is False                     # 로그인은 되고 캘린더만 '연결 안 됨'


def test_two_users_see_only_their_data(google, no_dev):
    a, b = TestClient(app, follow_redirects=False), TestClient(app, follow_redirects=False)
    login(a)
    google.who = {"sub": "222", "email": "friend@gmail.com", "name": "친구"}
    login(b)
    assert a.get("/api/auth/me").json()["data"]["email"] == "me@gmail.com"
    assert b.get("/api/auth/me").json()["data"]["email"] == "friend@gmail.com"

    case = {"name": "A 케이스", "ncs": "R600020", "careers": ["R2010"], "regions": ["서울"], "hireTypes": [], "minDays": 7,
            "keywords": [], "skills": [], "education": "학사"}
    a.post("/api/cases", json=case)
    a.post("/api/postings/manual", json={"org": "A만 아는 기관", "title": "A 공고", "deadline": "2026-12-30", "srcUrl": "https://a.example.com"})
    assert [x["name"] for x in a.get("/api/cases").json()["data"]] == ["A 케이스"]
    assert b.get("/api/cases").json()["data"] == []                                   # B 는 A 의 케이스를 못 봄
    assert b.get("/api/saved").json()["data"] == []                                   # 관심 공고도
    assert b.get("/api/postings/M-1").status_code == 404                               # A 가 직접 추가한 공고도
    assert b.get("/api/runs").json()["data"] == [] or all(r["kind"] != "search" for r in b.get("/api/runs").json()["data"])
    assert a.get("/api/postings/M-1").json()["data"]["org"] == "A만 아는 기관"


def test_logout_and_legacy_adopted(google, no_dev):
    # 로그인 전(사용자 표시 없이) 쓰던 데이터 → 첫 로그인한 사람에게
    from app.db.database import connect
    from app.db.database import dumps
    with connect() as db:
        db.execute("INSERT INTO records (kind, id, data, updated_at) VALUES ('case','7',?, 'x')", (dumps({"id": 7, "name": "예전 케이스"}),))
    a = TestClient(app, follow_redirects=False)
    login(a)
    assert [x["name"] for x in a.get("/api/cases").json()["data"]] == ["예전 케이스"]
    a.post("/api/auth/logout")
    assert a.get("/api/cases").status_code == 401


def test_dev_user_data_moves_to_first_google_login(google):
    # DEV_USER=tester 로 쓰던 케이스 → 같은 PC 에서 Google 로 처음 로그인하면 그 계정으로 옮겨짐
    a = TestClient(app, follow_redirects=False)
    case = {"name": "개발 중 케이스", "ncs": "R600020", "careers": [], "regions": [], "hireTypes": [], "minDays": 0,
            "keywords": [], "skills": [], "education": ""}
    a.post("/api/cases", json=case)
    login(a)
    me = a.get("/api/auth/me").json()["data"]
    assert me["id"] == "g111" and [x["name"] for x in a.get("/api/cases").json()["data"]] == ["개발 중 케이스"]
