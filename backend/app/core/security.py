"""로그·메시지에서 인증키를 가린다 (NF3001·NF3002). 실행 로그(run_events)도 이 함수를 거친다."""
import re

# 쿼리스트링·딕셔너리에서 키 값을 가릴 이름들
SECRET_PARAMS = ("serviceKey", "servicekey", "authKey", "authkey", "api_key", "apikey", "gms_api_key", "key", "token")
_QS = re.compile(r"(?i)\b(" + "|".join(SECRET_PARAMS) + r")=([^&\s\"']+)")


def _secret_values() -> list[str]:
    from app.core.config import get_settings  # 순환 import 피하기
    s = get_settings()
    return [v for v in (s.recruitment_key, s.biz_key, s.work24_key, s.gms_api_key) if v and len(v) >= 8]


def mask_text(text: str) -> str:
    """값으로 한 번, 이름(serviceKey= 등)으로 한 번 가린다 — 하나만 하면 샌다 (가이드 step2 ⑤)."""
    text = str(text or "")
    for v in _secret_values():
        text = text.replace(v, "****")
        if "%" not in v:  # URL 인코딩된 모양도
            from urllib.parse import quote
            text = text.replace(quote(v, safe=""), "****")
    return _QS.sub(lambda m: f"{m.group(1)}=****", text)


def mask_params(params: dict) -> dict:
    return {k: ("****" if k.lower() in {p.lower() for p in SECRET_PARAMS} else v) for k, v in params.items()}
