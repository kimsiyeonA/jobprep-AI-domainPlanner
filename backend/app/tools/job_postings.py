"""F3002 후보 조회 Tool — search_job_postings (재정경제부_공공기관 채용정보 조회서비스).

흐름: 입력 검증 → 코드 조건으로 API 1회 조회(진행 중 공고만) → 내부 필드로 변환
      → 마감 지난 공고 제외 → 키워드 부분일치 거르기(코드) → limit 만큼 반환.
키워드 때문에 0건이면 NO_RESULT 와 함께 meta.keyword_only_zero=True 를 남겨,
재계획(F3009)이 마지막 단계(④ 키워드 해제)를 '재조회 없이' 할 수 있게 한다.
"""
import logging
import re
from datetime import date, datetime, timedelta, timezone
from typing import Literal

import httpx
from pydantic import BaseModel, Field, field_validator

from app.core.config import get_settings
from app.core.responses import ErrorCode, fail, ok
from app.tools.codes import ANYWHERE, CAREER_QUERY, choices_text, expand_regions, ncs_major_digits, to_code
from app.tools.datagokr import ApiFailure, get_json
from app.tools.registry import tool


def today_kst() -> date:
    """오늘 (한국 시간 UTC+9). config.py 버전과 상관없이 쓰도록 여기 둔다 (11/19 ImportError)."""
    return datetime.now(timezone(timedelta(hours=9))).date()


log = logging.getLogger("tools.job_postings")
SOURCE = "재정경제부 공공기관 채용정보(공공데이터포털)"


class SearchJobPostingsInput(BaseModel):
    ncs_codes: list[str] = Field(default_factory=list, description=f"NCS 직무 대분류 — 코드나 이름. 예: {choices_text('ncs')}")
    regions: list[str] = Field(default_factory=list, description=f"근무지 — 코드나 이름. 비우면 전국. 예: {choices_text('region')}")
    hire_types: list[str] = Field(default_factory=list, description=f"고용형태 — 코드나 이름. 비우면 상관없음. 예: {choices_text('hire_type')}")
    career: Literal["신입", "경력", "무관"] = Field("무관", description="신입이면 신입+경력 공고도 함께 조회")
    career_codes: list[str] = Field(default_factory=list,
                                    description="채용구분을 하나씩 고를 때 — 코드나 이름 (R2010 신입 · R2030 신입+경력 · R2020 경력). 주면 career 대신 이것만")
    keywords: list[str] = Field(default_factory=list, description="공고명·응시자격·우대사항에 하나라도 들어 있으면 통과 (부분일치)")
    min_days_left: int = Field(0, ge=0, le=60, description="마감까지 최소 남은 일수 (0이면 오늘 마감까지 포함)")
    salary_wanted: int | None = Field(None, description="희망 급여(만 원). API에 급여가 없어 조건에는 쓰지 않고 meta.note 에 남김")
    base_date: date | None = Field(None, description="기준일. 비우면 오늘(KST)")
    limit: int = Field(20, ge=1, le=100)

    @staticmethod
    def _resolve(kind: str, v: list[str]) -> list[str]:
        out: list[str] = []
        for x in v:
            if not x or not x.strip() or x.strip() in ANYWHERE:  # '전국' = 조건 없음
                continue
            if (c := to_code(kind, x)) not in out:  # 이름 → 코드, 중복 제거
                out.append(c)
        return expand_regions(out) if kind == "region" else out

    @field_validator("ncs_codes")
    @classmethod
    def _ncs(cls, v):
        return cls._resolve("ncs", v)

    @field_validator("regions")
    @classmethod
    def _rgn(cls, v):
        return cls._resolve("region", v)

    @field_validator("hire_types")
    @classmethod
    def _hire(cls, v):
        return cls._resolve("hire_type", v)

    @field_validator("career_codes")
    @classmethod
    def _career(cls, v):
        return cls._resolve("career", v)

    @field_validator("keywords")
    @classmethod
    def _kw(cls, v: list[str]) -> list[str]:
        return [x.strip() for x in v if x and x.strip()]


# ── 변환 도우미 ──────────────────────────────

def _split(v) -> list[str]:
    """'R3010,R3017' 또는 리스트 → ['R3010','R3017']"""
    if not v:
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [x.strip() for x in str(v).split(",") if x.strip()]


def _date(v) -> date | None:
    """'20261202' / '2026-12-02' / '2026.12.02' → date"""
    if not v:
        return None
    digits = re.sub(r"\D", "", str(v))[:8]
    try:
        return datetime.strptime(digits, "%Y%m%d").date()
    except ValueError:
        return None


def _url(v) -> str | None:
    s = str(v or "").strip()
    return s if s.startswith(("http://", "https://")) else None  # "없음" 등은 링크 없음


def normalize(item: dict, today: date) -> dict:
    """API 원본 한 건 → 내부 필드 (docs/Tool_정의서.md 2장 출력 표)."""
    ncs_codes = _split(item.get("ncsCdLst"))
    ncs_names = _split(item.get("ncsCdNmLst"))
    end = _date(item.get("pbancEndYmd"))
    return {
        "posting_id": str(item.get("recrutPblntSn", "")),
        "title": (item.get("recrutPbancTtl") or "").strip(),
        "inst_name": (item.get("instNm") or "").strip(),
        "inst_code": (item.get("pblntInstCd") or "").strip(),          # 공시기관 코드 (예: C1070) → get_institution_info
        "std_inst_code": (item.get("pbadmsStdInstCd") or "").strip(),  # 행정표준기관코드 (예: 7008173)
        "ncs": [{"code": c, "name": ncs_names[i] if i < len(ncs_names) else ""} for i, c in enumerate(ncs_codes)],
        "ncs_majors": sorted({ncs_major_digits(c) for c in ncs_codes}),  # → get_job_competencies.ncs_major
        "regions": _split(item.get("workRgnNmLst")),                    # 이름은 응답을 믿는다
        "region_codes": _split(item.get("workRgnLst")),
        "hire_types": _split(item.get("hireTypeNmLst")),
        "hire_type_codes": _split(item.get("hireTypeLst")),
        "career": (item.get("recrutSeNm") or "").strip(),
        "career_code": (item.get("recrutSe") or "").strip(),
        "education": _split(item.get("acbgCondNmLst")),
        "start_date": (d.isoformat() if (d := _date(item.get("pbancBgngYmd"))) else None),
        "end_date": end.isoformat() if end else None,
        "d_day": (end - today).days if end else None,                  # API decimalDay 대신 기준일로 직접 계산
        "deadline_unknown": end is None,
        "qualification": (item.get("aplyQlfcCn") or "").strip(),
        "screening": (item.get("scrnprcdrMthdExpln") or "").strip(),
        "preference": (item.get("prefCn") or "").strip(),
        "pref_condition": (item.get("prefCondCn") or "").strip(),      # 우대 조건 (장애인·지역인재 등)
        "recruit_count": item.get("recrutNope"),                        # 채용 인원 (없으면 None)
        "replacement": item.get("replmprYn") == "Y",                    # 대체인력 채용 여부
        "url": _url(item.get("srcUrl")),
    }


def keyword_hits(p: dict, keywords: list[str]) -> list[str]:
    """부분일치: 공고명·응시자격·우대사항·우대조건 중 어디든 키워드가 들어 있으면 그 키워드를 돌려준다."""
    text = f"{p['title']} {p['qualification']} {p['preference']} {p['pref_condition']}".lower()
    return [k for k in keywords if k.lower() in text]


def _items(body: dict) -> list[dict]:
    r = body.get("result")
    if isinstance(r, list):
        return r
    if isinstance(r, dict):
        return [r]
    return []


# ── Tool ────────────────────────────────────

@tool(
    name="search_job_postings",
    requirement="F3002",
    input_model=SearchJobPostingsInput,
    description="""
사용자가 원하는 직무·지역·경력 조건에 맞는 지원 가능한 공공기관 채용공고 후보가 필요할 때 사용한다.
이미 정한 공고의 기관 사업이나 직무 역량을 알고 싶을 때는 쓰지 않는다.
결과가 0건(NO_RESULT)이면 사용자가 말한 조건만 지역 → 고용형태 → 마감 여유 순서로 넓혀 다시 호출한다.
""",
)
def search_job_postings(p: SearchJobPostingsInput, *, client: httpx.Client | None = None) -> dict:
    s = get_settings()
    if not s.recruitment_key:
        return fail(ErrorCode.API_KEY_MISSING)

    today = p.base_date or today_kst()
    careers = p.career_codes or CAREER_QUERY[p.career]     # 하나씩 고른 게 있으면 그것만 (11/19 피드백)
    page_size = 100  # 채용구분·키워드는 받은 뒤 코드로 거르므로 넉넉히 받는다
    max_pages = 3    # 최대 300건까지 (호출 3번)

    params = {
        "serviceKey": s.recruitment_key,
        "resultType": "json",
        "ongoingYn": "Y",
        "pageNo": 1,
        "numOfRows": page_size,
    }
    # 목록 조건은 쉼표로 이어 한 번에 (OR) — workRgnLst 는 11/18·11/19 확인
    if p.ncs_codes:
        params["ncsCdLst"] = ",".join(p.ncs_codes)
    if p.regions:
        params["workRgnLst"] = ",".join(p.regions)
    if p.hire_types:
        params["hireTypeLst"] = ",".join(p.hire_types)
    # 채용구분(recrutSe)은 API로 보내지 않는다 — 쉼표로 여러 개 보내면 0건 (11/19 diag_params F·H)
    #   신입 = R2010 + R2030 이 필요하므로 받은 뒤 코드로 거른다

    applied = {k: v for k, v in params.items() if k != "serviceKey"}
    requested = p.model_dump(mode="json", exclude_none=True)
    notes: list[str] = []
    if p.salary_wanted:
        notes.append("급여는 채용정보 API에 없어 조건에서 제외했어요 (판정표에 '확인 불가'로 표시).")

    raw: list[dict] = []
    total = 0
    for page in range(1, max_pages + 1):
        try:
            body = get_json(s.recruitment_url, params | {"pageNo": page}, client=client, timeout=s.http_timeout)
        except ApiFailure as e:
            log.warning("search_job_postings %s: %s", e.code.value, e.detail)
            if not raw:          # 첫 쪽부터 실패면 실패로 돌려준다
                return fail(e.code)
            notes.append(f"{page}쪽부터는 가져오지 못했어요.")
            break
        total = int(body.get("totalCount") or 0)
        items = _items(body)
        raw.extend(items)
        if len(raw) >= total or len(items) < page_size:
            break
    postings = [normalize(x, today) for x in raw]

    # 채용구분 (코드로 거름)
    before_career = len(postings)
    if careers:
        postings = [x for x in postings if x["career_code"] in careers]
    career_filtered = before_career - len(postings)

    # 마감 여유: 마감일이 있는 공고만 거른다 (마감일 없음은 남기고 deadline_unknown 표시)
    before_deadline = len(postings)
    postings = [x for x in postings if x["d_day"] is None or x["d_day"] >= p.min_days_left]
    deadline_filtered = before_deadline - len(postings)

    if not postings:
        return fail(ErrorCode.NO_RESULT, "조건에 맞는 진행 중 공고가 없어요.") | {
            "meta": {"source": SOURCE, "requested": requested, "applied": applied, "total_count": total, "keyword_only_zero": False}
        }

    # 키워드 부분일치 (2차 거름 — 코드)
    keyword_filtered = 0
    if p.keywords:
        for x in postings:
            x["keyword_hits"] = keyword_hits(x, p.keywords)
        matched = [x for x in postings if x["keyword_hits"]]
        keyword_filtered = len(postings) - len(matched)
        if not matched:
            # API 결과는 있는데 키워드 때문에 0건 → 재계획 ④(키워드 해제)는 재조회 없이 가능
            return fail(ErrorCode.NO_RESULT, "키워드가 들어간 공고가 없어요.") | {
                "meta": {
                    "source": SOURCE, "requested": requested, "applied": applied, "total_count": total,
                    "keyword_only_zero": True, "candidates_without_keyword": len(postings),
                }
            }
        postings = matched

    postings.sort(key=lambda x: (x["d_day"] is None, x["d_day"] if x["d_day"] is not None else 0))
    if total > len(raw):
        notes.append(f"전체 {total}건 중 앞 {len(raw)}건에서 골랐어요.")

    return ok(
        {"postings": postings[: p.limit], "count": min(len(postings), p.limit)},
        source=SOURCE,
        requested=requested,
        applied=applied,
        note=notes or None,
        total_count=total,
        career_filtered=career_filtered,
        deadline_filtered=deadline_filtered,
        keyword_filtered=keyword_filtered,
        base_date=today.isoformat(),
    )