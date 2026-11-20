"""FastAPI 앱 (F3017). 라우터는 단계별로 붙인다 — 상태 확인 · Tool 목록 · Agent 실행."""
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import errors
from app.api.routes import agent, cases, google, plans, postings, resumes, status
from app.core.auth import require_user
from app.core.config import get_settings
from app.tools import registry

app = FastAPI(title="취업준비 플래너 API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,             # 로그인 쿠키
    allow_methods=["*"],
    allow_headers=["*"],
)

errors.install(app)                  # 실패도 {ok:false, error:{code, message}}
# 사용자 API 는 모두 로그인 필요 (11/20) — require_user 가 '지금 누구인지'를 정한다
for r in (agent.router, cases.router, postings.router, plans.router, resumes.router, status.router):
    app.include_router(r, dependencies=[Depends(require_user)])
app.include_router(google.router)       # 로그인 · 로그아웃 · 내 정보 (로그인 전에도 열려 있어야 함)


@app.get("/api/health")
def health() -> dict:
    s = get_settings()
    # 키 값은 절대 내보내지 않고, 설정 여부만 알려 준다
    return {
        "ok": True,
        "data": {
            "status": "up",
            "db": "postgres" if s.database_url else "sqlite",
            "keys": {
                "recruitment": bool(s.recruitment_key),
                "biz": bool(s.biz_key),
                "work24": bool(s.work24_key),
                "llm": bool(s.gms_api_key),
            },
        },
    }


@app.get("/api/tools")
def list_tools() -> dict:
    """F3001: 등록된 Tool 명세 (Agent 에 넘기는 것과 같은 이름·설명·입력 스키마)."""
    return {"ok": True, "data": registry.specs()}
