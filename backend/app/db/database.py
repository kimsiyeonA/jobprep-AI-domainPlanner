"""저장소 — 내 PC 는 SQLite 파일, 배포(Render 무료)는 Postgres(Neon 무료).

- DATABASE_URL 이 있으면 Postgres (psycopg 3 + 연결 풀), 없으면 SQLite (파이썬 기본 sqlite3 — 설치할 것 없음).
  Render 무료 서버는 파일이 재시작마다 지워지므로 배포에서는 Postgres 를 쓴다 (docs/배포_가이드.md).
- 쿼리는 한 벌: `?` 자리표시 · `ON CONFLICT … DO UPDATE` · 표준 SQL 만 쓰고, Postgres 에서는 `?` → `%s` 로 바꿔 보낸다.
- 파일: backend/data/app.db (.gitignore 의 *.db 로 git 에 안 올라감). 테스트는 DB_PATH 로 임시 파일.
- 표는 서버가 처음 연결할 때 만든다 (CREATE TABLE IF NOT EXISTS). 실행 로그 2개 + 나머지(records) 1개.
- 화면에 그대로 내보낼 값은 JSON 문자열 칸(data/payload)에 둔다 — 표 구조를 단순하게.
"""
import json
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS run_logs (
    id          TEXT PRIMARY KEY,           -- run-1119-142439-0de6
    kind        TEXT NOT NULL DEFAULT 'search',  -- search · review · plan · ...
    title       TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'running', -- running · ok · warn · err
    status_label TEXT NOT NULL DEFAULT '실행 중',
    total_ms    INTEGER NOT NULL DEFAULT 0,
    tool_calls  INTEGER NOT NULL DEFAULT 0,
    llm_calls   INTEGER NOT NULL DEFAULT 0,
    replans     INTEGER NOT NULL DEFAULT 0,
    errors      INTEGER NOT NULL DEFAULT 0,
    summary     TEXT NOT NULL DEFAULT '',
    conditions  TEXT NOT NULL DEFAULT '{}', -- JSON
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    user_id     TEXT NOT NULL DEFAULT ''     -- 누구의 실행인지 (11/20 로그인)
);
CREATE TABLE IF NOT EXISTS run_events (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id  TEXT NOT NULL REFERENCES run_logs(id) ON DELETE CASCADE,
    at      TEXT NOT NULL,
    node    TEXT NOT NULL,                  -- planner · tool · replan · judge · llm · respond
    step    TEXT NOT NULL,
    input   TEXT NOT NULL DEFAULT '',       -- 키는 **** 로 가린 뒤 저장
    result  TEXT NOT NULL DEFAULT '',
    ms      INTEGER,
    tone    TEXT NOT NULL DEFAULT 'ok',     -- ok · warn · err
    payload TEXT NOT NULL DEFAULT '{}'      -- 원래 이벤트 (JSON)
);
CREATE INDEX IF NOT EXISTS idx_run_events_run ON run_events(run_id);

-- 케이스 · 공고(조회 결과 보관 · 직접 추가) · 관심 공고 · 지원 계획 · 할 일 · 자소서 · 인재상 키워드
-- 모두 같은 모양: (종류, id, 화면에 보낼 JSON). 가이드 1일차 store.py 의 dict 를 파일로 옮긴 것과 같다.
CREATE TABLE IF NOT EXISTS records (
    kind       TEXT NOT NULL,   -- case · posting · saved · plan · todo · resume · talent · qa
    id         TEXT NOT NULL,
    data       TEXT NOT NULL,   -- JSON
    updated_at TEXT NOT NULL,
    PRIMARY KEY (kind, id)
);
"""

# Postgres 판 — 같은 표 · 같은 칸. 차이: 자동 번호(BIGSERIAL), records 의 넣은 순서 칸(seq — SQLite 의 rowid 대신)
PG_SCHEMA = """
CREATE TABLE IF NOT EXISTS run_logs (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL DEFAULT 'search', title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'running', status_label TEXT NOT NULL DEFAULT '실행 중',
    total_ms INTEGER NOT NULL DEFAULT 0, tool_calls INTEGER NOT NULL DEFAULT 0, llm_calls INTEGER NOT NULL DEFAULT 0,
    replans INTEGER NOT NULL DEFAULT 0, errors INTEGER NOT NULL DEFAULT 0, summary TEXT NOT NULL DEFAULT '',
    conditions TEXT NOT NULL DEFAULT '{}', started_at TEXT NOT NULL, finished_at TEXT, user_id TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS run_events (
    id BIGSERIAL PRIMARY KEY, run_id TEXT NOT NULL REFERENCES run_logs(id) ON DELETE CASCADE,
    at TEXT NOT NULL, node TEXT NOT NULL, step TEXT NOT NULL, input TEXT NOT NULL DEFAULT '',
    result TEXT NOT NULL DEFAULT '', ms INTEGER, tone TEXT NOT NULL DEFAULT 'ok', payload TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_run_events_run ON run_events(run_id);
CREATE TABLE IF NOT EXISTS records (
    kind TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL, updated_at TEXT NOT NULL,
    seq BIGSERIAL, PRIMARY KEY (kind, id)
);
"""
ORDER_COL = {"sqlite": "rowid", "pg": "seq"}       # records 를 넣은 순서로 읽을 때


def db_file() -> Path:
    p = get_settings().db_path
    return Path(p) if p else BACKEND_DIR / "data" / "app.db"


def dialect() -> str:
    return "pg" if get_settings().database_url else "sqlite"


_ready: set[str] = set()


@contextmanager
def connect():
    """with connect() as db: db.execute(...) — 끝나면 commit, 오류면 rollback."""
    if dialect() == "pg":
        with _pg_connect() as con:
            yield con
        return
    path = db_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")      # 실행 로그를 지우면 이벤트도 함께 (F3014)
    if str(path) not in _ready:
        con.executescript(SCHEMA)
        cols = {r["name"] for r in con.execute("PRAGMA table_info(run_logs)")}
        if "user_id" not in cols:                 # 로그인 전에 만든 DB → 칸만 더한다 (기존 로그는 그대로)
            con.execute("ALTER TABLE run_logs ADD COLUMN user_id TEXT NOT NULL DEFAULT ''")
        con.commit()
        _ready.add(str(path))
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


# ── Postgres (배포) ─────────────────────────────────────
_pool = None
_pool_lock = threading.Lock()
_QMARK = re.compile(r"\?")


class _PgConn:
    """sqlite3 연결처럼 쓰게 하는 얇은 껍데기: execute(sql, params) — `?` → `%s`, 글자 `%` → `%%`."""

    def __init__(self, con):
        self.con = con

    def execute(self, sql: str, params=()):
        return self.con.execute(_QMARK.sub("%s", sql.replace("%", "%%")), tuple(params))


class _Row(dict):
    """sqlite3.Row 처럼 이름(row["n"])과 순서(row[0]) 둘 다로 꺼낸다."""

    def __getitem__(self, k):
        return list(self.values())[k] if isinstance(k, int) else super().__getitem__(k)


def _row_factory(cursor):
    names = [c.name for c in cursor.description or []]
    return lambda values: _Row(zip(names, values))


def _get_pool():
    global _pool
    with _pool_lock:
        if _pool is None:
            from psycopg_pool import ConnectionPool
            url = get_settings().database_url
            # Neon 무료는 쉬면 잠든다 → 꺼낼 때마다 살아 있는지 확인(check), 오래된 연결은 버림
            # prepare_threshold=None: Neon 의 pooled 주소(PgBouncer)에서도 되도록 서버 쪽 prepared statement 를 쓰지 않음
            _pool = ConnectionPool(url, min_size=1, max_size=5, open=True, check=ConnectionPool.check_connection,
                                   max_idle=240, kwargs={"row_factory": _row_factory, "autocommit": False,
                                           "prepare_threshold": None})
            with _pool.connection() as con:
                con.execute(PG_SCHEMA)
                con.execute("ALTER TABLE run_logs ADD COLUMN IF NOT EXISTS user_id TEXT NOT NULL DEFAULT ''")
    return _pool


@contextmanager
def _pg_connect():
    with _get_pool().connection() as con:          # 블록이 끝나면 commit, 예외면 rollback (psycopg_pool)
        yield _PgConn(con)


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


def dumps(v) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


def loads(s: str | None, default=None):
    try:
        return json.loads(s) if s else default
    except ValueError:
        return default
