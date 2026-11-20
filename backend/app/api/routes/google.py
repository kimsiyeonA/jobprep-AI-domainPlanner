"""로그인 · Google 연결 (11/20) — Google 로그인 시작 · 돌아오기 · 내 정보 · 로그아웃 · 캘린더 연결 해제.

Google 로그인 한 번으로 사용자 만들기 + 캘린더 권한을 함께 받는다. 일정 보내기/보기는 plans.py.
"""
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import RedirectResponse

from app.api.errors import ApiError
from app.core import auth
from app.core.config import get_settings
from app.db import store
from app.services import google_calendar as gc

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _to(path: str, **q) -> RedirectResponse:
    url = f"{get_settings().frontend_url}{path}"
    return RedirectResponse(url + (("&" if "?" in url else "?") + urlencode(q) if q else ""), status_code=302)


@router.get("/google/start")
def start(next: str = "/") -> RedirectResponse:
    """[Google 계정으로 시작하기] → Google 로그인 · 권한 동의 화면으로."""
    try:
        return RedirectResponse(gc.auth_url(next), status_code=302)
    except ApiError as e:
        return _to("/login", error=e.code)


@router.get("/google/callback")
def callback(request: Request, code: str = "", state: str = "", error: str = "") -> RedirectResponse:
    if error:                                           # 동의 화면에서 취소
        return _to("/login", error="CANCELLED")
    before = auth.user_of(request)                      # DEV_USER 로 쓰던 중인지
    try:
        uid, nxt, created = gc.finish_login(code, state)
    except ApiError as e:
        return _to("/login", error=e.code)
    if created and before and before.startswith("dev-"):
        store.move_user(before, uid)                    # 내 PC 에서 DEV_USER 로 쓰던 데이터를 처음 로그인한 Google 계정으로
    resp = _to(nxt)
    auth.set_cookie(resp, auth.create_session(uid))
    return resp


@router.get("/me")
def me(request: Request) -> dict:
    """지금 로그인한 사용자. 없으면 401 — 화면은 로그인 페이지로 보낸다."""
    uid = auth.user_of(request)
    if not uid:
        raise ApiError("AUTH_REQUIRED", "로그인이 필요해요.", 401)
    u = store.get("user", uid) or {"id": uid}
    store.set_user(uid)
    return {"ok": True, "data": {"id": uid, "email": u.get("email", ""), "name": u.get("name", ""), "picture": u.get("picture", ""),
                                 "dev": uid.startswith("dev-"), "calendar": gc.connected(), "googleConfigured": gc.configured()}}


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    auth.end_session(request, response)
    return {"ok": True, "data": {"loggedOut": True}}


@router.post("/google/disconnect", dependencies=[Depends(auth.require_user)])
def disconnect() -> dict:
    """캘린더 연결만 해제 (로그인은 유지). 다시 연결하려면 Google 로그인을 한 번 더 하면 된다."""
    gc.disconnect()
    return {"ok": True, "data": {"connected": False}}
