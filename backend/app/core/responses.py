"""공통 응답 형식 (docs/Tool_정의서.md 1장).

성공: {"ok": true,  "data": {...}, "meta": {"source", "requested", "applied", "note"}}
실패: {"ok": false, "error": {"code": "NO_RESULT", "message": "사용자에게 보여 줄 짧은 사유"}}

- Tool 은 예외를 밖으로 던지지 않는다. 모든 예외는 실패 코드로 바꾼다.
- message 에는 API 키, traceback, 요청 URL 을 넣지 않는다 (NF3002). 상세는 서버 로그에만.
"""
from enum import Enum
from typing import Any


class ErrorCode(str, Enum):
    API_KEY_MISSING = "API_KEY_MISSING"      # 환경변수에 키 없음 → 재시도·재계획 없이 설정 안내
    API_KEY_INVALID = "API_KEY_INVALID"      # 키 틀림 / 활용신청 안 됨
    INVALID_INPUT = "INVALID_INPUT"          # 필수 입력 누락·형식 오류 → Tool 호출 전 되묻기
    NO_RESULT = "NO_RESULT"                  # 0건 → 재계획 후보
    NO_MATCH_IN_FIELD = "NO_MATCH_IN_FIELD"  # (역량) 결과는 있으나 대분류가 맞는 게 없음
    RATE_LIMIT = "RATE_LIMIT"                # 하루 한도 초과 → 안내 후 중단
    TIMEOUT = "TIMEOUT"                      # 외부 API 지연
    UPSTREAM_ERROR = "UPSTREAM_ERROR"        # 외부 API 오류
    # 일정 Tool (F3023)
    NOT_FOUND = "NOT_FOUND"                  # 없는 계획 · 일정
    NOT_CONNECTED = "NOT_CONNECTED"          # Google 캘린더 연결 안 됨
    NOT_CONFIGURED = "NOT_CONFIGURED"        # 서버에 Google 설정 없음
    GOOGLE_EXPIRED = "GOOGLE_EXPIRED"        # 토큰 만료 (다시 연결)
    GOOGLE_FORBIDDEN = "GOOGLE_FORBIDDEN"    # 권한 부족


DEFAULT_MESSAGES = {
    ErrorCode.API_KEY_MISSING: "서버에 인증키가 설정되지 않았어요.",
    ErrorCode.API_KEY_INVALID: "인증키가 올바르지 않거나 해당 API 활용신청이 안 되어 있어요.",
    ErrorCode.INVALID_INPUT: "입력값을 확인해 주세요.",
    ErrorCode.NO_RESULT: "조건에 맞는 결과가 없어요.",
    ErrorCode.NO_MATCH_IN_FIELD: "이 직무 분야에서 맞는 결과를 찾지 못했어요.",
    ErrorCode.RATE_LIMIT: "오늘 조회 한도를 넘었어요.",
    ErrorCode.TIMEOUT: "외부 서버 응답이 늦어요.",
    ErrorCode.UPSTREAM_ERROR: "외부 서버에서 오류가 났어요.",
    ErrorCode.NOT_FOUND: "대상을 찾을 수 없어요.",
    ErrorCode.NOT_CONNECTED: "Google 캘린더가 연결되지 않았어요.",
    ErrorCode.NOT_CONFIGURED: "서버에 Google 연결 설정이 없어요.",
    ErrorCode.GOOGLE_EXPIRED: "Google 연결이 만료됐어요. 다시 연결해 주세요.",
    ErrorCode.GOOGLE_FORBIDDEN: "Google 캘린더 권한이 부족해요.",
}

# 재계획(F3009)으로 다시 시도해 볼 만한 실패인지. 키 오류·한도 초과는 재계획하지 않는다.
REPLANNABLE = {ErrorCode.NO_RESULT, ErrorCode.NO_MATCH_IN_FIELD}


def ok(data: Any, *, source: str = "", requested: dict | None = None,
       applied: dict | None = None, note: str | list[str] | None = None, **extra: Any) -> dict:
    meta: dict[str, Any] = {"source": source}
    if requested is not None:
        meta["requested"] = requested
    if applied is not None:
        meta["applied"] = applied
    if note:
        meta["note"] = note
    meta.update(extra)
    return {"ok": True, "data": data, "meta": meta}


def fail(code: ErrorCode, message: str | None = None) -> dict:
    return {"ok": False, "error": {"code": code.value, "message": message or DEFAULT_MESSAGES[code]}}


def is_ok(result: dict) -> bool:
    return bool(result.get("ok"))


def error_code(result: dict) -> str | None:
    return None if result.get("ok") else result.get("error", {}).get("code")
