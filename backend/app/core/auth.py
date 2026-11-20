"""로그인 · 세션 (11/20) — Google 로그인으로 사용자를 만들고, 쿠키(sid)로 '지금 누가 쓰는지'를 정한다.

- 세션 쿠키 sid: HttpOnly(스크립트가 못 읽음) · SameSite=Lax(다른 사이트에서 보낸 요청엔 안 붙음) · 배포는 Secure.
- DB 에는 sid 를 그대로 두지 않고 SHA-256 값만 둔다 (DB 가 새어도 세션을 가로챌 수 없게).
- 모든 사용자 API 는 require_user 를 거친다 → store.current_user 가 정해져서 그 사람 데이터만 읽고 쓴다.
- DEV_USER: Google 설정 없이 내 PC 에서 쓸 때만. 배포에서는 비워 둔다.
"""
import hashlib
import secrets
import time

from fastapi import Request, Response

from app.api.errors import ApiError
from app.core.config import get_settings
from app.db import store

COOKIE = "sid"


def _h(sid: str) -> str:
    return hashlib.sha256(sid.encode()).hexdigest()


def upsert_user(uid: str, email: str = "", name: str = "", picture: str = "") -> tuple[dict, bool]:
    """사용자를 만들거나 고친다 → (사용자, 처음인지)."""
    old = store.get("user", uid)
    u = (old or {"id": uid, "createdAt": store.now_text()}) | {"email": email or (old or {}).get("email", ""),
                                                               "name": name or (old or {}).get("name", ""),
                                                               "picture": picture or (old or {}).get("picture", ""),
                                                               "lastLoginAt": store.now_text()}
    store.put("user", uid, u)
    return u, old is None


def is_first_user() -> bool:
    from app.db.database import connect
    with connect() as db:
        return db.execute("SELECT COUNT(*) n FROM records WHERE kind='user' AND id NOT LIKE 'script-%'").fetchone()["n"] == 0


def create_session(uid: str) -> str:
    sid = secrets.token_urlsafe(32)
    store.put("session", _h(sid), {"uid": uid, "exp": time.time() + get_settings().session_days * 86400})
    return sid


def set_cookie(resp: Response, sid: str) -> None:
    s = get_settings()
    resp.set_cookie(COOKIE, sid, max_age=s.session_days * 86400, httponly=True, samesite="lax",
                    secure=s.cookie_secure, path="/")


def end_session(request: Request, resp: Response) -> None:
    sid = request.cookies.get(COOKIE)
    if sid:
        store.delete("session", _h(sid))
    resp.delete_cookie(COOKIE, path="/")


def user_of(request: Request) -> str | None:
    sid = request.cookies.get(COOKIE)
    if sid:
        sess = store.get("session", _h(sid))
        if sess and sess["exp"] > time.time():
            return sess["uid"]
        if sess:
            store.delete("session", _h(sid))           # 만료된 세션은 지운다
    dev = get_settings().dev_user.strip()
    if dev:
        uid = f"dev-{dev}"
        if not store.get("user", uid):
            first = is_first_user()
            upsert_user(uid, name=dev)
            if first:
                store.adopt_legacy(uid)                   # 로그인 전에 쓰던 데이터를 첫 사용자에게
        return uid
    return None


async def require_user(request: Request) -> str:
    """사용자 API 의 문지기 — 로그인 안 했으면 401 AUTH_REQUIRED. (async 라서 정한 사용자가 이 요청 끝까지 이어진다)"""
    uid = user_of(request)
    if not uid:
        raise ApiError("AUTH_REQUIRED", "로그인이 필요해요.", 401)
    store.set_user(uid)
    return uid
