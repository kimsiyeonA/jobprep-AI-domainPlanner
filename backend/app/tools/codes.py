"""재정경제부 채용정보 코드표 — app/tools/data/codes.json 에서 읽는다.

- 표 채우기: `python scripts/collect_codes.py` (실제 응답의 코드·이름 쌍을 모아 codes.json 에 합친다)
- Tool 입력은 코드('R3010')와 이름('서울') 둘 다 받는다. 이름은 이 표로 코드로 바꾼다.
- 코드 정의서(v1.2, 2023.11)를 기준으로 채웠고, 정의서에 없는 코드는 collect_codes.py 로 응답에서 찾아 추가한다.
- 화면·매칭에는 응답의 '이름' 필드(workRgnNmLst 등)를 그대로 쓴다.
  코드 정의서(2023)에 없는 R3027(전남광주)이 응답에 나온 적이 있어서, 이름은 응답을 믿는다.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

CODES_FILE = Path(__file__).resolve().parent / "data" / "codes.json"
# 채용정보(F3002) 코드 + 기관·사업정보(F3003) 코드 — 출처: 코드 정의서 MOEF_NKOD_DB_05 v1.2
KINDS = ("region", "hire_type", "career", "ncs", "education",
         "inst_type", "inst_class", "ministry", "biz_class", "life_cycle", "period", "service_class")
KIND_LABEL = {"region": "근무지", "hire_type": "고용형태", "career": "채용구분", "ncs": "NCS 직무", "education": "학력",
              "inst_type": "기관유형", "inst_class": "기관분류", "ministry": "주무부처", "biz_class": "사업분류",
              "life_cycle": "생애주기", "period": "기간형식", "service_class": "편의서비스분류"}

# 지역을 고르면 같이 넣을 코드 — R3027(전남광주)은 정의서에 없지만 응답에 나오는 묶음 지역 (11/18 확인)
REGION_ALSO = {"R3015": ["R3027"], "R3023": ["R3027"]}
ANYWHERE = {"전국", "전체", "상관없음"}
_CODE = re.compile(r"^R\d{4,6}$")

# 응답 필드 (코드 목록, 이름 목록) — collect_codes.py 와 normalize 에서 같이 쓴다
RESPONSE_FIELDS = {
    "region": ("workRgnLst", "workRgnNmLst"),
    "hire_type": ("hireTypeLst", "hireTypeNmLst"),
    "career": ("recrutSe", "recrutSeNm"),
    "ncs": ("ncsCdLst", "ncsCdNmLst"),
    "education": ("acbgCondLst", "acbgCondNmLst"),
}

# 신입이면 신입+경력(R2030)도 함께 — R2010 만 넣으면 신입+경력 공고가 빠진다 (11/18 확인)
CAREER_QUERY = {
    "신입": ["R2010", "R2030"],
    "경력": ["R2020", "R2030"],
    "무관": [],
}


@lru_cache
def table() -> dict[str, dict[str, str]]:
    raw = json.loads(CODES_FILE.read_text(encoding="utf-8"))
    return {k: dict(raw.get(k, {})) for k in KINDS}


def reload() -> None:
    table.cache_clear()


def _norm(s: str) -> str:
    return re.sub(r"[\s·,./()]", "", s or "")


def is_code(v: str) -> bool:
    return bool(_CODE.match(v or ""))


def name_of(kind: str, code: str) -> str | None:
    return table()[kind].get(code)


def to_code(kind: str, value: str) -> str:
    """'R3010' → 'R3010', '서울' → 'R3010'. 모르는 이름이면 ValueError (Tool 은 INVALID_INPUT 으로 돌려준다).
    표에 없는 R코드는 그대로 통과 — 표가 아직 다 안 채워졌을 수 있다."""
    v = (value or "").strip()
    if is_code(v):
        return v
    t = table()[kind]
    by_name = {_norm(n): c for c, n in t.items()}
    if (c := by_name.get(_norm(v))):
        return c
    known = ", ".join(t.values()) or "(비어 있음)"
    raise ValueError(f"{KIND_LABEL[kind]} '{v}'는 코드표에 없어요. 코드표: {known}")


def expand_regions(codes: list[str]) -> list[str]:
    """광주·전남을 고르면 묶음 코드 R3027(전남광주)도 함께 조회한다."""
    out = list(codes)
    for c in codes:
        for extra in REGION_ALSO.get(c, []):
            if extra not in out:
                out.append(extra)
    return out


def choices_text(kind: str, limit: int = 30) -> str:
    """Agent 에 넘길 입력 설명용: '서울(R3010), 경기(R3017) …'"""
    items = [(c, n) for c, n in table()[kind].items() if not (kind == "region" and c in sum(REGION_ALSO.values(), []))]
    s = ", ".join(f"{n}({c})" for c, n in items[:limit])
    return s + (" …" if len(items) > limit else "")


def ncs_major_digits(ncs_code: str) -> str:
    """'R600020' → '20' (고용24 직무기술서 job_lrcl_cd 의 끝 두 자리와 맞춘다)."""
    return ncs_code[-2:] if ncs_code else ""
