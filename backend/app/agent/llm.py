"""모델 고르기 — AGENT_LLM=auto(GMS 키 있으면 GMS) · gms · fake. 키가 없다고 서버가 멈추지 않게."""
import logging

from app.agent.fake_llm import FakeLLM
from app.core.config import get_settings

log = logging.getLogger("agent.llm")


def pick_llm():
    s = get_settings()
    if s.agent_llm == "fake" or (s.agent_llm == "auto" and not s.gms_api_key):
        return FakeLLM()
    try:
        from app.agent.gms_llm import GmsLLM
        return GmsLLM()
    except Exception as e:
        log.warning("GMS 준비 실패 → 대역 사용: %s", type(e).__name__)
        return FakeLLM()
