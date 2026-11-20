"""후속 요청 (F3010) — "지역만 부산으로", "마감 3일 이상", "키워드 빼고" 같은 문장에서 **말한 조건만** 바꾼다.

- 규칙 방식 (코드표 이름 · 숫자 · 정해진 말). 모델을 부르지 않는다 → 말하지 않은 조건이 바뀔 일이 없다.
- 직전 조건(화면이 기억한 조건)을 받아, 말한 칸만 갱신하고 나머지는 그대로 돌려준다.
- 무엇이 바뀌고 무엇이 유지됐는지(changes · kept)를 함께 돌려줘 화면과 실행 로그에 남긴다.
"""
from __future__ import annotations

import re

from app.tools.codes import table

LABEL = {"ncs": "직무", "careers": "채용 구분", "regions": "지역", "hireTypes": "고용 형태", "minDays": "마감 여유",
         "keywords": "키워드"}
ANY = r"(?:상관\s*없|무관|전체|아무|다\s*괜찮)"
DROP = r"(?:빼|제외|없이|지워|해제)"
ADD = r"(?:추가|더해|더\s|도\s|도$|포함)"


def _names(kind: str) -> dict[str, str]:
    return table()[kind]


def _found(kind: str, t: str) -> list[str]:
    """문장에 들어 있는 코드표 이름 → 코드 (긴 이름 먼저: '청년인턴(체험형)' 이 '청년인턴' 보다 먼저)."""
    out = []
    for c, n in sorted(_names(kind).items(), key=lambda x: -len(x[1])):
        parts = {n, n.replace(".", ""), n.split(".")[0]}
        if any(p and p in t for p in parts) and c not in out:
            out.append(c)
    return out


def mentioned(text: str) -> dict:
    """문장에서 **말한 조건만** {칸: 값 또는 ('add'|'drop', 값)} 로. 말하지 않은 칸은 키가 없다."""
    t = text.strip()
    out: dict = {}
    ncs = _found("ncs", t)
    if re.search(r"직무.{0,4}" + ANY, t):
        out["ncs"] = ""
    elif ncs:
        out["ncs"] = ncs[0]

    if re.search(r"(?:채용\s*구분|신입|경력).{0,6}" + ANY, t):
        out["careers"] = []
    else:
        careers = (["R2010"] if "신입" in t else []) + (["R2020"] if "경력" in t else [])
        if len(careers) == 2 or "신입+경력" in t.replace(" ", ""):
            careers = sorted(set(careers) | {"R2030"})
        if careers:
            out["careers"] = careers

    regions = [_names("region")[c] for c in _found("region", t) if c != "R3027"]
    if "전국" in t or re.search(r"지역.{0,4}" + ANY, t):
        out["regions"] = []
    elif regions:
        drop = [r for r in regions if re.search(re.escape(r) + r"\s*(?:은|는|을|를)?\s*" + DROP, t)]
        if drop:
            out["regions"] = ("drop", drop)
        elif re.search(ADD, t):
            out["regions"] = ("add", regions)
        else:
            out["regions"] = regions

    hires = [h for h in _found("hire_type", t) if not (h == "R1010" and not re.search(r"(?<!비)정규직", t))]
    if re.search(r"고용\s*형태.{0,4}" + ANY, t):
        out["hireTypes"] = []
    elif hires:
        out["hireTypes"] = hires

    if re.search(r"마감.{0,6}" + ANY, t):
        out["minDays"] = 0
    elif (d := re.search(r"(\d+)\s*일", t)):
        out["minDays"] = int(d.group(1))

    ncs_names = set(_names("ncs").values())
    if re.search(r"키워드.{0,6}(?:" + DROP + "|" + ANY + ")", t):
        out["keywords"] = []
    elif (m := re.search(r"키워드(?:는|를|에|도)?\s*([가-힣A-Za-z0-9+#]+(?:\s*[,·]\s*[가-힣A-Za-z0-9+#]+)*)", t)):
        words = [w for w in re.split(r"\s*[,·]\s*", m.group(1)) if w and not re.fullmatch(r"(?:추가|로|으로|만)", w)]
        words = [re.sub(r"(?:으로|로|만|도)$", "", w) for w in words]
        words = [w for w in words if w]
        if words:
            out["keywords"] = ("add", words) if re.search(ADD, t) else words
    else:
        kw = [k for k in re.findall(r"([가-힣A-Za-z]{2,10})\s*(?:관련|쪽|분야)", t) if k not in ncs_names]
        if kw:
            out["keywords"] = ("add", kw[:3]) if re.search(ADD, t) else kw[:3]
    return out


def _show(field: str, v) -> str:
    if field == "ncs":
        return _names("ncs").get(v, v) if v else "전체"
    if field == "careers":
        return " · ".join(_names("career").get(c, c) for c in v) or "상관없음"
    if field == "hireTypes":
        return " · ".join(_names("hire_type").get(c, c) for c in v) or "상관없음"
    if field == "regions":
        return "·".join(v) or "전국"
    if field == "minDays":
        return f"{v}일 이상" if v else "상관없음"
    if field == "keywords":
        return " · ".join(v) or "없음"
    return str(v)


def apply(prev: dict, text: str) -> dict:
    """직전 조건 + 후속 문장 → {conditions, changes[{field,label,from,to}], kept[label]}"""
    want = mentioned(text)
    new = dict(prev)
    for field, v in want.items():
        old = prev.get(field) or ([] if field in ("careers", "regions", "hireTypes", "keywords") else None)
        if isinstance(v, tuple):
            mode, vals = v
            new[field] = [x for x in old if x not in vals] if mode == "drop" else old + [x for x in vals if x not in old]
        else:
            new[field] = v
    changes, kept = [], []
    for field, label in LABEL.items():
        a, b = prev.get(field), new.get(field)
        same = (a or None) == (b or None) if field != "minDays" else (a or 0) == (b or 0)
        if same:
            kept.append(label)
        else:
            changes.append({"field": field, "label": label, "from": _show(field, a or ([] if field != "ncs" else "")),
                            "to": _show(field, b if b is not None else [])})
    return {"conditions": new, "changes": changes, "kept": kept}
