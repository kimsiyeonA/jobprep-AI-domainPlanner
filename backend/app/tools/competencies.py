"""F3004 직무 역량 Tool — get_job_competencies (고용24 표준직무기술서, 한국고용정보원).

11/19 diag_work24 로 확인한 것
- 문장("웹 서비스 백엔드 API 서버 개발 …")은 0건, 짧은 키워드("데이터베이스", "웹 개발")는 결과 있음
  → 입력은 문장 대신 **짧은 키워드 1~3개**, 키워드마다 한 번씩 부르고 합친다.
- result 는 목록이 아니라 {능력단위명: {...}} 딕셔너리. 한 번에 최대 10건.
- "웹" 에는 섬유(18)·건설(14)·영업판매(10) 등이 섞인다 → 공고의 NCS 대분류(job_lrcl_cd 끝 두 자리)로 거른다.
- 지식·기술·태도는 knwg_tchn_attd[] 의 주소 경로(/지식/ /기술/ /태도/)로 나뉘고, 문구는 *_label.

이용 조건 (공공누리 제4유형): 문구는 원문 그대로 · 출처 표시 · 변경 금지 · lod.work.go.kr 세부 링크는 내보내지 않는다.
"""
import logging
import re

import httpx
from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.core.responses import ErrorCode, fail, ok
from app.tools.datagokr import ApiFailure, get_json
from app.tools.registry import tool

log = logging.getLogger("tools.competencies")
SOURCE = "고용24 표준직무기술서(한국고용정보원)"
LICENSE = "공공누리 제4유형 — 출처 표시 · 비상업적 이용 · 변경 금지 (지식·기술·태도 문구는 원문 그대로)"
MAX_KEYWORDS = 3
KIND = {"지식": "knowledge", "기술": "skills", "태도": "attitudes"}
_KIND_IN_URI = re.compile(r"/task/(지식|기술|태도)/")


class GetJobCompetenciesInput(BaseModel):
    keywords: list[str] = Field(
        min_length=1, max_length=MAX_KEYWORDS,
        description="직무를 나타내는 짧은 키워드 1~3개 (예: ['데이터베이스', '서버', '정보보호']). 문장은 0건이 나오므로 쓰지 않는다",
    )
    ncs_major: str | None = Field(
        None, description="공고의 NCS 대분류 — 'R600020' 또는 끝 두 자리 '20'. 주면 대분류가 다른 결과를 뺀다",
    )
    limit: int = Field(5, ge=1, le=10)

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for x in v:
            x = (x or "").strip()
            if not x or x in out:
                continue
            if len(x) > 15 or len(x.split()) > 2:
                raise ValueError(f"'{x[:20]}' 는 너무 길어요. 문장 대신 짧은 키워드로 (예: '데이터베이스', '웹 개발')")
            out.append(x)
        if not out:
            raise ValueError("키워드가 비어 있어요.")
        return out

    @field_validator("ncs_major")
    @classmethod
    def _major(cls, v: str | None) -> str | None:
        if not v:
            return None
        d = re.sub(r"\D", "", v)[-2:]
        if len(d) != 2:
            raise ValueError(f"NCS 대분류 형식이 아니에요: '{v}' (예: R600020 또는 20)")
        return d


def _tail(uri) -> str:
    """'http://lod.work.go.kr/task/대분류/_20' → '20'"""
    return str(uri or "").rsplit("_", 1)[-1] if "_" in str(uri or "") else ""


def normalize_unit(name: str, u: dict) -> dict:
    ksa: dict[str, list[str]] = {"knowledge": [], "skills": [], "attitudes": []}
    for e in u.get("knwg_tchn_attd") or []:
        m = _KIND_IN_URI.search(str(e.get("knwg_tchn_attd", "")))
        label = (e.get("knwg_tchn_attd_label") or "").strip()   # 원문 그대로 (고치지 않음)
        if m and label and label not in ksa[KIND[m.group(1)]]:
            ksa[KIND[m.group(1)]].append(label)
    return {
        "unit_code": str(u.get("ablt_unit") or _tail(u.get("centerURL"))),
        "name": (u.get("centerLabel") or name).strip(),
        "definition": (u.get("ablt_def") or "").strip() or None,
        "ncs_major_code": _tail(u.get("job_lrcl_cd")),
        "ncs_major": u.get("job_lcfn") or None,
        "ncs_mid": u.get("job_mcn") or None,
        "ncs_minor": u.get("job_scfn") or None,
        "duty": u.get("job_sdvn") or None,
        **ksa,
        # lod.work.go.kr 링크(centerURL 등)는 내보내지 않는다 — 고용24 저작권정책
    }


def _call(s, keyword: str, client: httpx.Client | None) -> dict:
    """키워드 하나 조회 → {능력단위명: 원본}. 실패는 ApiFailure."""
    params = {"authKey": s.work24_key, "jobCont": keyword, "limit": 10, "returnType": "JSON"}
    body = get_json(s.work24_job_url, params, client=client, timeout=s.http_timeout)
    # 고용24 고유 오류 (11/18·11/19 확인)
    if body.get("message_cd") == "011":
        raise ApiFailure(ErrorCode.INVALID_INPUT, "work24 message_cd=011 키워드 없음")
    if "error" in body:
        msg = str(body.get("error"))
        code = ErrorCode.API_KEY_INVALID if ("서비스" in msg or "인증" in msg) else ErrorCode.UPSTREAM_ERROR
        raise ApiFailure(code, f"work24 error={msg[:80]}")
    r = body.get("result")
    return r if isinstance(r, dict) else {}


@tool(
    name="get_job_competencies",
    requirement="F3004",
    input_model=GetJobCompetenciesInput,
    description="""
공고 직무나 사용자의 희망 직무에 필요한 지식·기술·태도(NCS 능력단위)를 알아야 할 때 사용한다
(매칭 분석 근거, 자소서 역량 검토, 면접 키워드).
keywords 에는 문장이 아니라 짧은 직무 키워드 1~3개를 넣는다 (예: ['데이터베이스', '서버']).
공고가 정해져 있으면 그 공고의 NCS 대분류를 ncs_major 로 넣어 다른 분야 결과를 뺀다.
NO_MATCH_IN_FIELD 이면 키워드를 바꿔 한 번 더 부른다. 받은 문구는 고치지 말고 원문 그대로 인용한다.
""",
)
def get_job_competencies(p: GetJobCompetenciesInput, *, client: httpx.Client | None = None) -> dict:
    s = get_settings()
    if not s.work24_key:
        return fail(ErrorCode.API_KEY_MISSING)

    merged: dict[str, dict] = {}       # unit_code → unit (+ matched_keywords)
    order: dict[str, tuple[int, int]] = {}
    per_keyword: dict[str, int] = {}
    notes: list[str] = []
    for kw in p.keywords:
        try:
            raw = _call(s, kw, client)
        except ApiFailure as e:
            log.warning("get_job_competencies '%s' %s: %s", kw, e.code.value, e.detail)
            if e.code in (ErrorCode.API_KEY_MISSING, ErrorCode.API_KEY_INVALID, ErrorCode.RATE_LIMIT):
                return fail(e.code)                       # 키·한도 문제는 나머지 키워드도 똑같이 실패
            per_keyword[kw] = -1
            notes.append(f"'{kw}' 조회는 실패했어요 ({e.code.value}).")
            continue
        per_keyword[kw] = len(raw)
        for i, (name, u) in enumerate(raw.items()):
            unit = normalize_unit(name, u)
            key = unit["unit_code"] or unit["name"]
            if key in merged:
                merged[key]["matched_keywords"].append(kw)
            else:
                merged[key] = unit | {"matched_keywords": [kw]}
                order[key] = (i, len(order))   # (그 키워드 결과 안에서 몇 번째, 처음 나온 순서)

    meta = {"source": SOURCE, "license": LICENSE, "requested": p.model_dump(exclude_none=True), "per_keyword": per_keyword}
    if all(n == -1 for n in per_keyword.values()):
        return fail(ErrorCode.UPSTREAM_ERROR) | {"meta": meta}
    if not merged:
        return fail(ErrorCode.NO_RESULT, "이 키워드로 찾은 능력단위가 없어요. 다른 직무 키워드로 바꿔 보세요.") | {"meta": meta}

    units = list(merged.values())
    filtered_out = 0
    if p.ncs_major:
        kept = [u for u in units if u["ncs_major_code"] == p.ncs_major]
        filtered_out = len(units) - len(kept)
        if not kept:
            fields = sorted({f"{u['ncs_major']}({u['ncs_major_code']})" for u in units if u["ncs_major"]})
            return fail(ErrorCode.NO_MATCH_IN_FIELD,
                        "결과는 있지만 공고 직무 분야와 맞는 능력단위가 없어요.") | {
                "meta": meta | {"filtered_out": filtered_out, "found_fields": fields}}
        units = kept

    # 정렬: ① 여러 키워드에 함께 걸린 것 ② 지식·기술·태도가 있는 것 ③ 키워드별 순위를 번갈아 (한 키워드가 다 차지하지 않게)
    def rank(u: dict) -> tuple:
        key = u["unit_code"] or u["name"]
        empty = not (u["knowledge"] or u["skills"] or u["attitudes"])
        return (-len(u["matched_keywords"]), empty, *order[key])
    units.sort(key=rank)
    return ok(
        {"units": units[: p.limit], "count": min(len(units), p.limit)},
        source=SOURCE,
        requested=meta["requested"],
        applied={"jobCont": p.keywords, "ncs_major": p.ncs_major},
        note=notes or None,
        license=LICENSE,
        per_keyword=per_keyword,
        filtered_out=filtered_out,
    )
