"""SQLite 저장소 (파이썬 기본 sqlite3 — 설치할 것 없음).

- 파일: backend/data/app.db (.gitignore 의 *.db 로 git 에 안 올라감). 테스트는 DB_PATH 로 임시 파일.
- 표는 서버가 처음 연결할 때 만든다 (CREATE TABLE IF NOT EXISTS). 실행 로그 2개 + 나머지(records) 1개.
- 화면에 그대로 내보낼 값은 JSON 문자열 칸(data/payload)에 둔다 — 표 구조를 단순하게.
"""
import json
import sqlite3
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


def db_file() -> Path:
    p = get_settings().db_path
    return Path(p) if p else BACKEND_DIR / "data" / "app.db"


_ready: set[str] = set()


@contextmanager
def connect():
    """with connect() as db: db.execute(...) — 끝나면 commit, 오류면 rollback."""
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


def dumps(v) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


def loads(s: str | None, default=None):
    try:
        return json.loads(s) if s else default
    except ValueError:
        return default
