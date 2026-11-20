"""API 실패도 Tool 과 같은 모양 {ok:false, error:{code, message}} 으로 — 화면 http.js 가 그대로 읽는다."""
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class ApiError(Exception):
    def __init__(self, code: str, message: str, status: int = 400):
        self.code, self.message, self.status = code, message, status


def not_found(what: str = "대상") -> ApiError:
    return ApiError("NOT_FOUND", f"{what} 정보를 찾을 수 없어요.", 404)


def _body(code: str, message: str) -> dict:
    return {"ok": False, "error": {"code": code, "message": message}}


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def _api(_: Request, e: ApiError):
        return JSONResponse(_body(e.code, e.message), status_code=e.status)

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, e: StarletteHTTPException):
        return JSONResponse(_body("NOT_FOUND" if e.status_code == 404 else "HTTP_ERROR", str(e.detail)), status_code=e.status_code)

    @app.exception_handler(RequestValidationError)
    async def _invalid(_: Request, e: RequestValidationError):
        first = e.errors()[0] if e.errors() else {}
        field = ".".join(str(x) for x in first.get("loc", ())[1:]) or "입력"
        return JSONResponse(_body("INVALID_INPUT", f"{field}: {first.get('msg', '형식 오류')}"), status_code=422)
