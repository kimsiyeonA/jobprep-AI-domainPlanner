"""공공데이터포털(재정경제부 채용정보 · 사업정보) 공통 호출 + 실패 코드 변환.

11/18 실제로 확인한 응답 → 실패 코드 (docs/Tool_정의서.md 1장):
  resultCode 200, totalCount 0                       → NO_RESULT  (호출한 쪽이 판단)
  OpenAPI_ServiceResponse returnReasonCode 20         → API_KEY_MISSING
  returnReasonCode 30 (SERVICE_KEY_IS_NOT_REGISTERED) → API_KEY_INVALID
  returnReasonCode 12 (NO_OPENAPI_SERVICE)            → UPSTREAM_ERROR (주소 설정 오류, 로그에 기록)
  returnReasonCode 22 (한도 초과)                      → RATE_LIMIT
  연결 실패 / 시간 초과                                 → UPSTREAM_ERROR / TIMEOUT
"""
import logging
import re
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.responses import ErrorCode
from app.core.security import mask_params, mask_text

log = logging.getLogger("tools.datagokr")

REASON_TO_CODE = {
    "20": ErrorCode.API_KEY_MISSING,
    "30": ErrorCode.API_KEY_INVALID,
    "31": ErrorCode.API_KEY_INVALID,   # 기한 만료 키
    "32": ErrorCode.API_KEY_INVALID,   # 등록되지 않은 IP
    "12": ErrorCode.UPSTREAM_ERROR,
    "22": ErrorCode.RATE_LIMIT,
}
# XML(<returnReasonCode>30</returnReasonCode>) · JSON("returnReasonCode": "30") 둘 다 읽는다
_REASON = re.compile(r"returnReasonCode\W{0,4}\s*(\d+)")
_AUTH_MSG = re.compile(r"returnAuthMsg\W{0,4}\s*([A-Z_]+)")
# 숫자를 못 읽었을 때 메시지 글자로 판단
AUTH_MSG_TO_CODE = {
    "SERVICE_KEY_IS_NOT_REGISTERED_ERROR": ErrorCode.API_KEY_INVALID,
    "SERVICE_KEY_EXPIRED_ERROR": ErrorCode.API_KEY_INVALID,
    "UNREGISTERED_IP_ERROR": ErrorCode.API_KEY_INVALID,
    "SERVICE_ACCESS_DENIED_ERROR": ErrorCode.API_KEY_INVALID,
    "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR": ErrorCode.RATE_LIMIT,
    "NO_OPENAPI_SERVICE_ERROR": ErrorCode.UPSTREAM_ERROR,
}

@dataclass
class ApiFailure(Exception):
    code: ErrorCode
    detail: str = ""  # 서버 로그용 (키 가림)


def get_json(url: str, params: dict[str, Any], *, client: httpx.Client | None = None, timeout: float = 15.0) -> dict:
    """GET 후 JSON 본문을 돌려준다. 실패는 ApiFailure 로 던진다 (Tool 함수가 받아서 fail() 로 바꾼다)."""
    safe = mask_params(params)
    own = client is None
    c = client or httpx.Client(timeout=timeout)
    try:
        resp = c.get(url, params=params)
    except httpx.TimeoutException:
        raise ApiFailure(ErrorCode.TIMEOUT, f"timeout {url} {safe}")
    except httpx.HTTPError as e:
        raise ApiFailure(ErrorCode.UPSTREAM_ERROR, mask_text(f"{type(e).__name__}: {e}"))
    finally:
        if own:
            c.close()

    text = resp.text or ""
    # 인증·한도 오류는 HTTP 200 이어도 XML(OpenAPI_ServiceResponse)로 온다
    if "OpenAPI_ServiceResponse" in text or "returnReasonCode" in text:
        m = _REASON.search(text)
        reason = m.group(1) if m else ""
        am = _AUTH_MSG.search(text)
        auth = am.group(1).strip() if am else ""
        code = REASON_TO_CODE.get(reason) or AUTH_MSG_TO_CODE.get(auth, ErrorCode.UPSTREAM_ERROR)
        # 처음 보는 모양이면 본문 앞부분을 (키 가려서) 로그에 남겨 다음에 매핑을 추가한다
        head = "" if reason or auth else " body=" + mask_text(text[:300]).replace("\n", " ")
        raise ApiFailure(code, f"returnReasonCode={reason} {auth} {url}{head}")

    if resp.status_code == 429:
        raise ApiFailure(ErrorCode.RATE_LIMIT, f"HTTP 429 {url}")
    if resp.status_code in (401, 403):
        raise ApiFailure(ErrorCode.API_KEY_INVALID, f"HTTP {resp.status_code} {url}")
    if resp.status_code >= 400:
        raise ApiFailure(ErrorCode.UPSTREAM_ERROR, f"HTTP {resp.status_code} {url} {mask_text(text[:200])}")

    try:
        body = resp.json()
    except ValueError:
        raise ApiFailure(ErrorCode.UPSTREAM_ERROR, f"JSON 아님 {url}: {mask_text(text[:200])}")

    rc = str(body.get("resultCode", "200"))
    if rc not in ("200", "00"):
        raise ApiFailure(ErrorCode.UPSTREAM_ERROR, f"resultCode={rc} {body.get('resultMsg', '')} {url}")
    return body
