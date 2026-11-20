"""F3003 기관 맥락 Tool — get_institution_info (재정경제부_공공기관 사업정보 조회서비스).

흐름: 기관코드 검증 → 사업정보 API 1회 조회(instCd) → 사업 목록을 내부 필드로 변환 → 반환.
- instCd 에는 공시기관 코드(C0221)와 행정표준기관코드(B500001) 둘 다 된다 (11/19 diag_biz 확인: 둘 다 29건).
- 응답의 "해당없음" · 빈 값은 채우지 않고 None 으로 둔다 (기관 사업을 지어내지 않는다).
"""
import logging
import re

import httpx
from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.core.responses import ErrorCode, fail, ok
from app.tools.codes import name_of
from app.tools.datagokr import ApiFailure, get_json
from app.tools.registry import tool

log = logging.getLogger("tools.institution")
SOURCE = "재정경제부 공공기관 사업정보(공공데이터포털)"
SUMMARY_LEN = 300
_INST = re.compile(r"^[A-Z]\d{4,7}$")          # C0221 · B500001
_EMPTY = {"", "해당없음", "없음", "-", "null"}
# 기준 연도 후보 필드 — 11/19 응답 첫 건에서는 아직 확인 못 함. 있으면 쓰고 없으면 None
_YEAR_FIELDS = ("baseYear", "baseYr", "crtrYr", "bsnsYr", "bizYr")


class GetInstitutionInfoInput(BaseModel):
    inst_code: str = Field(description="search_job_postings 결과의 inst_code 를 그대로 (예: C0221). 행정표준기관코드(B500001)도 된다")
    keyword: str | None = Field(None, description="사업 이름·설명에 이 글자가 들어 있는 사업만 (부분일치). 비우면 전체")
    limit: int = Field(10, ge=1, le=50)

    @field_validator("inst_code")
    @classmethod
    def _code(cls, v: str) -> str:
        v = (v or "").strip().upper()
        if not _INST.match(v):
            raise ValueError(f"기관코드 형식이 아니에요: '{v}' (예: C0221)")
        return v


def _clean(v) -> str | None:
    s = str(v).strip() if v is not None else ""
    return None if s in _EMPTY else s

# 설명 앞에 붙은 머리말 ("□ 사업개요:", "이용대상 :") 은 떼어 낸다 — 내용은 바꾸지 않는다
_LABEL = re.compile(r"^\s*[□■○●\-·]?\s*(사업개요|사업내용|이용대상|이용방법|문의처?)\s*[:：]\s*")

def _unlabel(v: str | None) -> str | None:
    return _LABEL.sub("", v).strip() or None if v else v

def _split(v) -> list[str]:
    s = _clean(v)
    return [x.strip() for x in s.split(",") if x.strip()] if s else []


def _ymd(v) -> str | None:
    d = re.sub(r"\D", "", str(v or ""))[:8]
    return f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else None


def _url(v) -> str | None:
    s = _clean(v) or ""
    return s if s.startswith(("http://", "https://")) else None


def normalize_biz(x: dict) -> dict:
    expl = _unlabel(_clean(x.get("bizExpln")))
    code = _clean(x.get("bizClsf"))
    return {
        "biz_id": str(x.get("bizSn", "")),
        "name": _clean(x.get("bizNm")),
        # 분류 이름이 비어 있으면 코드표(codes.json biz_class)로 채운다 — 코드 정의서에 있는 이름이라 지어낸 값이 아님
        "category": _clean(x.get("bizClsfNm")) or (name_of("biz_class", code) if code else None),
        "summary": (expl[:SUMMARY_LEN] + "…") if expl and len(expl) > SUMMARY_LEN else expl,
        "period": _clean(x.get("bizPeriodSeNm")),
        "period_detail": _clean(x.get("bizPeriodExpln")),
        "start_date": _ymd(x.get("bgngYmd")),
        "end_date": _ymd(x.get("endYmd")),
        "target": _unlabel(_clean(x.get("utztnTrgtExpln"))),
        "how_to_use": _unlabel(_clean(x.get("utztnMthdExpln"))),
        "contact": _unlabel(_clean(x.get("utztnInqInfo"))),
        "life_cycles": _split(x.get("lifecyclNmLst")),
        "url": _url(x.get("siteUrl")),
    }


def _base_year(items: list[dict]) -> str | None:
    for x in items:
        for f in _YEAR_FIELDS:
            if (y := re.sub(r"\D", "", str(x.get(f) or ""))[:4]) and len(y) == 4:
                return y
    return None


def _items(body: dict) -> list[dict]:
    r = body.get("result")
    return r if isinstance(r, list) else [r] if isinstance(r, dict) else []


@tool(
    name="get_institution_info",
    requirement="F3003",
    input_model=GetInstitutionInfoInput,
    description="""
후보 공고의 기관이 실제로 어떤 사업을 하는지 알아야 할 때 사용한다 (지원동기·자소서 검토, 인재상 키워드, 기관 비교).
공고를 찾을 때는 쓰지 않는다 — 그때는 search_job_postings.
inst_code 는 search_job_postings 결과의 inst_code 를 그대로 넣는다.
결과가 0건(NO_RESULT)이면 기관 사업을 지어내지 말고 '등록된 사업정보 없음'으로 답한다.
""",
)
def get_institution_info(p: GetInstitutionInfoInput, *, client: httpx.Client | None = None) -> dict:
    s = get_settings()
    if not s.biz_key:
        return fail(ErrorCode.API_KEY_MISSING)

    params = {"serviceKey": s.biz_key, "resultType": "json", "pageNo": 1, "numOfRows": 100, "instCd": p.inst_code}
    applied = {k: v for k, v in params.items() if k != "serviceKey"}
    requested = p.model_dump(exclude_none=True)

    try:
        body = get_json(s.biz_url, params, client=client, timeout=s.http_timeout)
    except ApiFailure as e:
        log.warning("get_institution_info %s: %s", e.code.value, e.detail)
        return fail(e.code)

    total = int(body.get("totalCount") or 0)
    raw = _items(body)
    if not raw:
        return fail(ErrorCode.NO_RESULT, "이 기관은 사업정보가 등록되어 있지 않아요.")

    first = raw[0]
    institution = {
        "inst_code": _clean(first.get("instCd")) or p.inst_code,
        "std_inst_code": _clean(first.get("pbadmsStdInstCd")),
        "inst_name": _clean(first.get("instNm")),
    }
    businesses = [normalize_biz(x) for x in raw]

    keyword_filtered = 0
    if p.keyword:
        k = p.keyword.lower()
        matched = [b for b in businesses if k in f"{b['name'] or ''} {b['summary'] or ''}".lower()]
        keyword_filtered = len(businesses) - len(matched)
        if not matched:
            return fail(ErrorCode.NO_RESULT, f"'{p.keyword}'가 들어간 사업이 없어요.") | {
                "meta": {"source": SOURCE, "requested": requested, "applied": applied,
                         "total_count": total, "keyword_only_zero": True}
            }
        businesses = matched

    notes = ["기관이 제공한 사업정보 기준이에요. 최신 사업은 기관 홈페이지에서 확인하세요."]
    base_year = _base_year(raw)
    if total > len(raw):
        notes.append(f"전체 {total}건 중 앞 {len(raw)}건에서 골랐어요.")

    return ok(
        {**institution, "base_year": base_year, "business_count": total,
         "businesses": businesses[: p.limit], "count": min(len(businesses), p.limit)},
        source=SOURCE,
        requested=requested,
        applied=applied,
        note=notes,
        total_count=total,
        keyword_filtered=keyword_filtered,
    )
