"""설정: 프로젝트 루트(.env) → backend/.env 순서로 읽는다. 키는 코드에 쓰지 않는다 (NF3001)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # 외부 API 키
    # 공공데이터포털은 API(활용신청)마다 키가 다르다 — 둘 다 Decoding 키
    recruitment_key: str = ""  # 재정경제부_공공기관 채용정보 조회서비스 (F3002)
    biz_key: str = ""          # 재정경제부_공공기관 사업정보 조회서비스 (F3003)
    work24_key: str = ""       # 고용24 표준직무기술서

    # LLM (SSAFY GMS)
    gms_api_key: str = ""      # .env 이름: GMS_API_KEY (가이드 코드와 같은 이름)
    llm_model: str = "gpt-5.4-nano"
    gms_base_url: str = "https://gms.ssafy.io/gmsapi/api.openai.com/v1"

    # Google 캘린더 (F3023 심화) — Google Cloud 콘솔에서 만든 OAuth 클라이언트(웹 애플리케이션)
    google_client_id: str = ""
    google_client_secret: str = ""
    # 화면(5173)의 /api 프록시를 거쳐 돌아오게 한다 → 로그인 쿠키가 화면 주소에 붙는다. 콘솔의 '승인된 리디렉션 URI'와 같아야 함
    google_redirect_uri: str = "http://localhost:5173/api/auth/google/callback"
    frontend_url: str = "http://localhost:5173"                                  # 로그인 뒤 돌아갈 화면

    # 로그인 (11/20 — Google 로그인 · 사용자별 데이터)
    dev_user: str = ""          # 내 PC 에서 Google 설정 없이 쓸 때만: 이 이름의 사용자로 로그인한 것처럼 (배포 서버에서는 비워 둔다)
    session_days: int = 14      # 로그인 유지 기간
    cookie_secure: bool = False # 배포(https)에서는 True

    # 실행 설정
    max_replan: int = 3
    calendar_provider: str = "auto"   # 일정 Tool 구현체 (F3023): auto(연결돼 있으면 Google) · local · google
    db_path: str = ""          # 비우면 backend/data/app.db (SQLite 파일 — git 에 올리지 않음)
    database_url: str = ""     # 배포: Neon 등 Postgres 주소 (postgresql://…?sslmode=require). 있으면 SQLite 대신 이걸 쓴다
    agent_llm: str = "auto"
    http_timeout: float = 15.0
    timezone: str = "Asia/Seoul"

    # 외부 API 주소 (11/18 확인한 주소)
    recruitment_url: str = "https://apis.data.go.kr/1051000/recruitment/list"
    biz_url: str = "https://apis.data.go.kr/1051000/biz/list"
    work24_job_url: str = "https://www.work24.go.kr/cm/openApi/call/wk/callOpenApiSvcInfo215L01.do"


@lru_cache
def get_settings() -> Settings:
    return Settings()
