"""F3001 Tool 등록 · 조회.

새 Tool 추가 = 함수 1개 + 입력 모델(Pydantic) 1개 + @tool 데코레이터.
Agent 에는 이름 · 설명 · 입력 스키마만 넘긴다 (specs()). 설명은 "언제 쓰는지"를 적는다.
"""
import logging
from dataclasses import dataclass
from typing import Callable

from pydantic import BaseModel, ValidationError

from app.core.responses import ErrorCode, fail
from app.core.security import mask_text

log = logging.getLogger("tools")


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_model: type[BaseModel]
    func: Callable[..., dict]
    requirement: str = ""  # 요구사항 번호 (F3002 등) — 문서·로그용

    def spec(self) -> dict:
        """OpenAI·LangChain tool calling 형식."""
        schema = self.input_model.model_json_schema()
        schema.pop("title", None)
        return {"type": "function", "function": {"name": self.name, "description": self.description, "parameters": schema}}


_TOOLS: dict[str, Tool] = {}


def tool(name: str, description: str, input_model: type[BaseModel], requirement: str = ""):
    """함수를 Tool 로 등록하는 데코레이터."""
    def wrap(func: Callable[..., dict]) -> Callable[..., dict]:
        if name in _TOOLS:
            raise ValueError(f"Tool 이름 중복: {name}")
        _TOOLS[name] = Tool(name, description.strip(), input_model, func, requirement)
        return func
    return wrap


def get(name: str) -> Tool | None:
    return _TOOLS.get(name)


def names() -> list[str]:
    return list(_TOOLS)


def specs() -> list[dict]:
    return [t.spec() for t in _TOOLS.values()]


def call(name: str, args: dict | None = None, **deps) -> dict:
    """이름으로 Tool 을 실행한다. 입력 검증 실패·예외도 공통 실패 형식으로 돌려준다 (Tool 은 예외를 던지지 않는다)."""
    t = _TOOLS.get(name)
    if t is None:
        return fail(ErrorCode.INVALID_INPUT, f"등록되지 않은 Tool: {name}")
    try:
        params = t.input_model.model_validate(args or {})
    except ValidationError as e:
        first = e.errors()[0]
        field = ".".join(str(p) for p in first.get("loc", ())) or "입력"
        msg = str(first.get("msg", "형식 오류")).removeprefix("Value error, ")
        return fail(ErrorCode.INVALID_INPUT, f"{field}: {msg}")
    try:
        return t.func(params, **deps)
    except Exception as e:  # 마지막 안전망 — 원인은 서버 로그에만 (키 가림)
        log.exception("tool %s 실패: %s", name, mask_text(str(e)))
        return fail(ErrorCode.UPSTREAM_ERROR)
