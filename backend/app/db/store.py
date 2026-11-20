"""records 표 읽기 · 쓰기 — 케이스 · 공고 · 관심 공고 · 계획 · 할 일 · 자소서가 모두 이 다섯 함수를 쓴다.

사용자별 데이터 (11/20 로그인): SCOPED 종류는 저장할 때 종류 이름 뒤에 '@사용자id' 를 붙인다 (예: case@1123…).
  → 함수를 쓰는 쪽은 바뀌지 않고, 지금 로그인한 사용자(current_user)의 데이터만 읽고 쓴다.
  → 사용자가 정해지지 않았는데 SCOPED 종류를 건드리면 오류 (남의 데이터가 섞이지 않게 막는 안전장치).
공고 원본(posting) · 사용자(user) · 로그인(session · oauth_state)은 모두가 같이 쓰는 공용.
"""
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone

from app.db.database import ORDER_COL, connect, dialect, dumps, loads

SCOPED = {"case", "saved", "plan", "todo", "resume", "talent", "interview", "settings", "google", "qa", "review",
          "pview", "manual", "seq", "calendar"}
current_user: ContextVar[str | None] = ContextVar("current_user", default=None)


class NoUser(RuntimeError):
    """로그인한 사용자 없이 사용자 데이터를 건드림 — 코드 실수를 바로 드러낸다."""


def set_user(uid: str | None):
    return current_user.set(uid)


def _k(kind: str) -> str:
    if kind not in SCOPED:
        return kind
    uid = current_user.get()
    if not uid:
        raise NoUser(f"'{kind}' 는 사용자 데이터예요 — 로그인한 사용자가 필요해요.")
    return f"{kind}@{uid}"

KST = timezone(timedelta(hours=9), "KST")


def now_text() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M")


def today() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d")


def get(kind: str, id) -> dict | None:
    with connect() as db:
        r = db.execute("SELECT data FROM records WHERE kind=? AND id=?", (_k(kind), str(id))).fetchone()
    return loads(r["data"]) if r else None


def list_(kind: str) -> list[dict]:
    with connect() as db:
        rows = db.execute(f"SELECT data FROM records WHERE kind=? ORDER BY {ORDER_COL[dialect()]}", (_k(kind),)).fetchall()
    return [loads(r["data"]) for r in rows]


def put(kind: str, id, data: dict) -> dict:
    with connect() as db:
        db.execute("INSERT INTO records (kind, id, data, updated_at) VALUES (?,?,?,?) "
                   "ON CONFLICT(kind, id) DO UPDATE SET data=excluded.data, updated_at=excluded.updated_at",
                   (_k(kind), str(id), dumps(data), now_text()))
    return data


def delete(kind: str, id) -> bool:
    with connect() as db:
        return db.execute("DELETE FROM records WHERE kind=? AND id=?", (_k(kind), str(id))).rowcount > 0


def next_id(kind: str) -> int:
    """숫자 id (케이스 · 계획 · 할 일 · 자소서 · 문항). 종류마다 1부터, 지운 번호는 다시 주지 않는다."""
    n = (get("seq", kind) or {}).get("n", 0) + 1
    put("seq", kind, {"n": n})
    return n


def _rename_kind(db, src: str, dst: str) -> int:
    """종류 이름을 바꾼다 — 받는 쪽에 같은 id 가 이미 있으면 그 줄은 그대로 둔다 (SQLite UPDATE OR IGNORE 와 같은 결과, 두 DB 공통 SQL)."""
    return db.execute("UPDATE records SET kind=? WHERE kind=? AND id NOT IN (SELECT id FROM records WHERE kind=?)",
                      (dst, src, dst)).rowcount


def move_user(src: str, dst: str) -> int:
    """src 사용자의 데이터를 dst 로 옮긴다 (DEV_USER 로 쓰다가 Google 로 처음 로그인했을 때)."""
    n = 0
    with connect() as db:
        for kind in SCOPED:
            n += _rename_kind(db, f"{kind}@{src}", f"{kind}@{dst}")
        n += db.execute("UPDATE run_logs SET user_id=? WHERE user_id=?", (dst, src)).rowcount
    return n


def adopt_legacy(uid: str) -> int:
    """로그인 전에 쓰던 데이터(사용자 표시 없음)를 첫 사용자에게 넘긴다. 넘긴 줄 수를 돌려준다."""
    n = 0
    with connect() as db:
        for kind in SCOPED:
            n += _rename_kind(db, kind, f"{kind}@{uid}")
        n += db.execute("UPDATE run_logs SET user_id=? WHERE user_id=''", (uid,)).rowcount
    return n
