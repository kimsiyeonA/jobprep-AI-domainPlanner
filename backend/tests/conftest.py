"""테스트는 실제 API를 부르지 않는다. httpx.MockTransport 로 응답을 흉내 낸다."""
import sys
from pathlib import Path

import os

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402


@pytest.fixture(autouse=True)
def fake_keys(monkeypatch, tmp_path):
    # 진짜 .env 가 있어도 테스트용 가짜 키로 덮는다
    monkeypatch.setenv("RECRUITMENT_KEY", "TEST-KEY-1234")
    monkeypatch.setenv("BIZ_KEY", "TEST-BIZ-5678")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))   # 테스트마다 빈 DB (진짜 app.db 를 건드리지 않음)
    monkeypatch.setenv("AGENT_LLM", "fake")                    # 테스트는 GMS 를 부르지 않는다
    monkeypatch.setenv("WORK24_KEY", "TEST-W24-KEY")
    monkeypatch.setenv("DEV_USER", "tester")                     # 기존 테스트는 한 사용자로 (로그인 테스트는 따로 비움)
    for k in ("GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET"):        # 내 PC .env 의 Google 설정이 테스트에 섞이지 않게
        monkeypatch.setenv(k, "")
    # Postgres 로도 같은 테스트: TEST_DATABASE_URL=postgresql://… python -m pytest -q  (없으면 SQLite 임시 파일)
    monkeypatch.setenv("DATABASE_URL", os.environ.get("TEST_DATABASE_URL", ""))
    get_settings.cache_clear()
    if os.environ.get("TEST_DATABASE_URL"):
        from app.db.database import connect
        with connect() as db:                                     # 테스트마다 빈 DB
            db.execute("TRUNCATE run_events, run_logs, records RESTART IDENTITY CASCADE")
    from app.db import store
    tok = store.set_user("dev-tester")                           # API 를 거치지 않고 부르는 테스트도 같은 사용자로
    yield
    store.current_user.reset(tok)
    get_settings.cache_clear()


class Recorder:
    """응답을 돌려주면서 어떤 쿼리로 불렸는지 기록한다."""

    def __init__(self, handler):
        self.handler = handler
        self.requests: list[httpx.Request] = []

    def client(self) -> httpx.Client:
        def h(req: httpx.Request):
            self.requests.append(req)
            return self.handler(req)
        return httpx.Client(transport=httpx.MockTransport(h))

    @property
    def last_params(self) -> dict:
        return dict(self.requests[-1].url.params)


@pytest.fixture
def mock_api():
    def make(handler):
        return Recorder(handler)
    return make
