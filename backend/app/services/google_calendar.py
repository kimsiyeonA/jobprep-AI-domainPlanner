"""Google 로그인 + 캘린더 연결 (F3023 심화 · 11/20 로그인) — OAuth · 토큰 보관/갱신 · 계획 일정 등록(register_schedule) · 내 일정 보기(list_schedule).

- Google 로그인 한 번으로 '사용자 만들기 + 캘린더 권한'을 함께 받는다. 사용자 id = 'g' + Google sub(바뀌지 않는 계정 번호).
- 동의 화면에서 캘린더 권한만 빼고 로그인할 수도 있다 → 로그인은 되고 캘린더 기능만 '연결 안 됨'.

- 라이브러리 없이 httpx 로 Google REST API 를 부른다 (테스트는 httpx.MockTransport).
- 토큰은 SQLite(records kind='google')에만 둔다 — app.db 는 git 에 올리지 않는다. 화면 · 로그에는 토큰을 내보내지 않는다.
- 권한(scope): 일정 읽기·쓰기(calendar.events) + 이 앱이 만든 캘린더 관리(calendar.app.created) + 계정 이메일 표시(openid email).
- 우리 앱이 만든 일정에는 extendedProperties.private.app = 'jobprep' 을 붙여, 다시 보낼 때 고치고(중복 없이) 내 일정 보기에서는 뺀다.
"""
from __future__ import annotations

import base64
import json
import secrets
import time
from datetime import date, timedelta
from urllib.parse import urlencode

import httpx

from app.api.errors import ApiError
from app.core.config import get_settings
from app.db import store

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
API = "https://www.googleapis.com/calendar/v3"
CAL_SCOPE = "https://www.googleapis.com/auth/calendar.events"
SCOPES = ["openid", "email", "profile", CAL_SCOPE, "https://www.googleapis.com/auth/calendar.app.created"]
APP_TAG = "jobprep"
CAL_NAME = "취업준비"
DEPS: dict = {}          # 테스트가 가짜 httpx client 를 끼우는 자리 ({'client': httpx.Client})

KIND = "google"


def _client() -> httpx.Client:
    return DEPS.get("client") or httpx.Client(timeout=15.0)


def configured() -> bool:
    s = get_settings()
    return bool(s.google_client_id and s.google_client_secret)


def token() -> dict | None:
    return store.get(KIND, "token")


def connected() -> bool:
    """캘린더를 쓸 수 있는지 — 토큰이 있고 일정 권한을 받았을 때."""
    t = token()
    return bool(t) and CAL_SCOPE in (t.get("scope") or CAL_SCOPE)


def account() -> str:
    return (token() or {}).get("email", "")


# ── OAuth ─────────────────────────────────

def auth_url(next_path: str = "/") -> str:
    if not configured():
        raise ApiError("NOT_CONFIGURED", "Google 연결 설정이 없어요. .env 에 GOOGLE_CLIENT_ID · GOOGLE_CLIENT_SECRET 을 넣어 주세요.", 409)
    s = get_settings()
    state = secrets.token_urlsafe(24)
    nxt = next_path if next_path.startswith("/") and not next_path.startswith("//") else "/"   # 다른 사이트로 보내기 금지
    store.put("oauth_state", state, {"at": time.time(), "next": nxt})        # CSRF 방지: 돌아올 때 같은 state 인지 확인
    return AUTH_URL + "?" + urlencode({
        "client_id": s.google_client_id, "redirect_uri": s.google_redirect_uri, "response_type": "code",
        "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent", "include_granted_scopes": "true",
        "state": state})


def _claims(id_token: str) -> dict:
    """id_token 가운데 부분(base64) — sub · email · name · picture.
    토큰 주소(oauth2.googleapis.com)에서 TLS 로 직접 받은 토큰이라 서명 검증을 따로 하지 않는다 (OpenID Connect 3.1.3.7)."""
    try:
        part = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return {}


def finish_login(code: str, state: str) -> tuple[str, str, bool]:
    """콜백: state 확인 → code 를 토큰으로 → 사용자 만들기/고치기 → 토큰 보관. (사용자 id, 돌아갈 화면, 새 사용자인지)."""
    from app.core import auth
    saved = store.get("oauth_state", state) if state else None
    if saved:
        store.delete("oauth_state", state)
    if not saved or time.time() - saved.get("at", 0) > 600:
        raise ApiError("INVALID_STATE", "로그인 요청이 만료됐어요. 다시 로그인해 주세요.", 400)
    s = get_settings()
    r = _client().post(TOKEN_URL, data={"code": code, "client_id": s.google_client_id, "client_secret": s.google_client_secret,
                                        "redirect_uri": s.google_redirect_uri, "grant_type": "authorization_code"})
    if r.status_code != 200:
        raise ApiError("GOOGLE_AUTH_FAILED", "Google 로그인에 실패했어요. 다시 연결해 주세요.", 400)
    t = r.json()
    c = _claims(t.get("id_token", ""))
    if not c.get("sub"):
        raise ApiError("GOOGLE_AUTH_FAILED", "Google 계정 정보를 받지 못했어요. 다시 로그인해 주세요.", 400)
    uid = f"g{c['sub']}"
    first = auth.is_first_user()
    _, created = auth.upsert_user(uid, c.get("email", ""), c.get("name", ""), c.get("picture", ""))
    if first:
        store.adopt_legacy(uid)                     # 로그인 전에 쓰던 데이터를 첫 사용자에게
    token_ = store.set_user(uid)
    try:
        old = token() or {}
        store.put(KIND, "token", {"access_token": t["access_token"],
                                  "refresh_token": t.get("refresh_token") or old.get("refresh_token", ""),
                                  "expires_at": time.time() + int(t.get("expires_in", 3600)), "email": c.get("email", ""),
                                  "scope": t.get("scope", ""), "calendar_id": old.get("calendar_id", "")})
    finally:
        store.current_user.reset(token_)
    return uid, saved.get("next", "/"), created


def disconnect() -> None:
    t = token()
    if t:
        try:
            _client().post(REVOKE_URL, params={"token": t.get("refresh_token") or t["access_token"]})
        except httpx.HTTPError:
            pass                                     # 해제는 토큰을 지우는 것이 핵심 — Google 쪽 실패는 무시
    store.delete(KIND, "token")


def _access_token() -> str:
    t = token()
    if not t:
        raise ApiError("NOT_CONNECTED", "Google 캘린더가 연결되지 않았어요. 설정에서 연결하거나 .ics 내보내기를 써 주세요.", 409)
    if time.time() < t["expires_at"] - 60:
        return t["access_token"]
    s = get_settings()
    r = _client().post(TOKEN_URL, data={"client_id": s.google_client_id, "client_secret": s.google_client_secret,
                                        "refresh_token": t.get("refresh_token", ""), "grant_type": "refresh_token"})
    if r.status_code != 200:                          # 사용자가 권한을 거둬 갔거나 토큰이 만료됨
        store.delete(KIND, "token")
        raise ApiError("GOOGLE_EXPIRED", "Google 연결이 만료됐어요. 설정에서 다시 연결해 주세요.", 401)
    n = r.json()
    t |= {"access_token": n["access_token"], "expires_at": time.time() + int(n.get("expires_in", 3600))}
    store.put(KIND, "token", t)
    return t["access_token"]


def _call(method: str, path: str, **kw) -> dict:
    headers = {"Authorization": f"Bearer {_access_token()}"}
    try:
        r = _client().request(method, API + path, headers=headers, **kw)
    except httpx.TimeoutException:
        raise ApiError("TIMEOUT", "Google 캘린더 응답이 늦어요. 잠시 뒤 다시 해 주세요.", 504) from None
    except httpx.HTTPError:
        raise ApiError("UPSTREAM_ERROR", "Google 캘린더에 연결하지 못했어요.", 502) from None
    if r.status_code in (200, 201):
        return r.json()
    if r.status_code in (204, 404, 410) and method == "DELETE":
        return {}
    if r.status_code == 401:
        store.delete(KIND, "token")
        raise ApiError("GOOGLE_EXPIRED", "Google 연결이 만료됐어요. 설정에서 다시 연결해 주세요.", 401)
    if r.status_code == 403:
        raise ApiError("GOOGLE_FORBIDDEN", "Google 캘린더 권한이 부족해요. 연결을 해제하고 다시 연결해 주세요.", 403)
    if r.status_code in (404, 410):
        raise ApiError("NOT_FOUND", "Google 캘린더에서 일정을 찾을 수 없어요.", 404)
    if r.status_code == 429:
        raise ApiError("RATE_LIMIT", "Google 캘린더 호출이 너무 많아요. 잠시 뒤 다시 해 주세요.", 429)
    raise ApiError("UPSTREAM_ERROR", "Google 캘린더에서 오류가 났어요.", 502)


# ── 캘린더 고르기 ─────────────────────────────

def calendar_id(name: str) -> str:
    """설정의 캘린더: '기본 캘린더' → primary, '취업준비' → 없으면 만들어서 그 id (토큰 기록에 보관)."""
    if name != CAL_NAME:
        return "primary"
    t = token() or {}
    if t.get("calendar_id"):
        return t["calendar_id"]
    cal = _call("POST", "/calendars", json={"summary": CAL_NAME, "timeZone": "Asia/Seoul",
                                            "description": "취업준비 플래너가 만든 캘린더 (지원 계획 일정)"})
    t = token() or {}
    store.put(KIND, "token", t | {"calendar_id": cal["id"]})
    return cal["id"]


# ── register_schedule: 계획 → 일정 ───────────────

def _all_day(start: str, end: str | None = None) -> dict:
    last = date.fromisoformat(end or start) + timedelta(days=1)           # 종일 일정의 end 는 '다음 날'(포함 안 함)
    return {"start": {"date": start}, "end": {"date": last.isoformat()}}


def _events_of(plan: dict, remind: bool) -> dict[str, dict]:
    """계획 → {키: 일정}. 키가 같으면 다시 보낼 때 고친다(중복 없음)."""
    out = {}
    head = f"공고: {plan.get('title', '')}\n상태: {plan.get('status', '')}\n(취업준비 플래너에서 보냄)"
    for i, s in enumerate(plan.get("steps", [])):
        if not s.get("start"):
            continue
        out[f"step{i}"] = _all_day(s["start"], s.get("end")) | {
            "summary": f"[취준] {plan.get('org', '')} · {s['name']}", "description": head + f"\n단계: {s['name']} ({s.get('state', '')})"}
    if plan.get("deadline"):
        ev = _all_day(plan["deadline"]) | {"summary": f"[취준] ◆ {plan.get('org', '')} 마감", "description": head}
        if remind:
            ev["reminders"] = {"useDefault": False, "overrides": [{"method": "popup", "minutes": 15 * 60}]}   # 전날 09:00
        out["deadline"] = ev
    for k, ev in out.items():
        ev["extendedProperties"] = {"private": {"app": APP_TAG, "planId": str(plan.get("id")), "key": k}}
    return out


def sync_plan(plan: dict, settings: dict) -> dict:
    """계획의 단계 · 마감을 Google 캘린더에 넣는다. 있던 일정은 고치고, 없어진 단계의 일정은 지운다."""
    cal = calendar_id(settings.get("calendar", CAL_NAME))
    if plan.get("googleCalendarId") and plan["googleCalendarId"] != cal:     # 캘린더를 바꿨으면 예전 일정은 지운다
        remove_plan(plan)
    ids: dict = dict(plan.get("googleEventIds") or {}) if plan.get("googleCalendarId") == cal else {}
    want = _events_of(plan, bool(settings.get("remindDayBefore")))
    for k, ev in want.items():
        if ids.get(k):
            try:
                _call("PATCH", f"/calendars/{cal}/events/{ids[k]}", json=ev)
                continue
            except ApiError as e:
                if e.code != "NOT_FOUND":                 # 사용자가 Google 에서 지운 일정이면 새로 만든다
                    raise
        ids[k] = _call("POST", f"/calendars/{cal}/events", json=ev)["id"]
    for k in [k for k in ids if k not in want]:
        _call("DELETE", f"/calendars/{cal}/events/{ids.pop(k)}")
    for i, s in enumerate(plan.get("steps", [])):
        s["synced"] = f"step{i}" in ids
    return plan | {"googleEventIds": ids, "googleCalendarId": cal, "syncedAt": store.now_text()}


def remove_plan(plan: dict) -> None:
    cal = plan.get("googleCalendarId")
    for eid in (plan.get("googleEventIds") or {}).values():
        if cal:
            _call("DELETE", f"/calendars/{cal}/events/{eid}")


# ── list_schedule: 내 일정 (우리 앱이 만든 일정은 뺌) ─────────

def list_events(start: str, end: str) -> list[dict]:
    """[start, end) 기간의 기본 캘린더 일정 → [{date, title, end}] (종일 · 시간 일정 모두 날짜로)."""
    data = _call("GET", "/calendars/primary/events", params={
        "timeMin": f"{start}T00:00:00+09:00", "timeMax": f"{end}T00:00:00+09:00", "singleEvents": "true",
        "orderBy": "startTime", "maxResults": 250})
    out = []
    for ev in data.get("items", []):
        if (ev.get("extendedProperties", {}).get("private", {}) or {}).get("app") == APP_TAG or ev.get("status") == "cancelled":
            continue
        st = ev.get("start", {})
        d = st.get("date") or (st.get("dateTime") or "")[:10]
        if d:
            out.append({"date": d, "title": ev.get("summary") or "(제목 없음)"})
    return out
