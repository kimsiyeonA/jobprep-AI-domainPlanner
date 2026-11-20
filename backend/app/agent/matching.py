"""항목별 판정 (Tool 아님 — 코드로 계산, AI 는 이 표만 보고 설명한다). docs/Tool_정의서.md 5장.

row = {label, value, result}  result: ok · fail · relaxed(원래 조건은 아니지만 재계획으로 넓혀 통과) · unknown(판단 불가)
종합 = ok 수 / 판단 가능한 수 (unknown 은 분모에서 뺀다).
"""
from app.agent.conditions import Conditions
from app.tools.codes import expand_regions, to_code
from app.tools.job_postings import keyword_hits


def _codes(kind: str, values: list[str]) -> set[str]:
    out = []
    for v in values:
        try:
            out.append(to_code(kind, v))
        except ValueError:
            pass
    return set(expand_regions(out) if kind == "region" else out)


def _row(label, value, result):
    return {"label": label, "value": value, "result": result}


def judge(p: dict, original: Conditions, current: Conditions, competencies: dict | None = None) -> dict:
    rows = []

    if original.ncs:
        hit = next((n for n in p["ncs"] if n["code"] == original.ncs), None)
        others = len(p["ncs"]) - (1 if hit else 0)
        if hit:   # 공고에 분야가 여러 개면 맞는 분야만 보여 준다 (예: '정보통신 외 6개')
            value = hit["name"] + (f" 외 {others}개" if others else "")
        else:
            value = ", ".join(n["name"] for n in p["ncs"]) or "—"
        rows.append(_row("직무", value, "ok" if hit else "fail"))

    if original.careers:
        rows.append(_row("채용 구분", p["career"] or "—", "ok" if p["career_code"] in original.careers else "fail"))

    if original.regions:
        hit = bool(_codes("region", original.regions) & set(p["region_codes"]))
        widened = not current.regions or bool(_codes("region", current.regions) & set(p["region_codes"]))
        rows.append(_row("지역", ", ".join(p["regions"]) or "—", "ok" if hit else ("relaxed" if widened else "fail")))

    if original.hire_types:
        hit = bool(_codes("hire_type", original.hire_types) & set(p["hire_type_codes"]))
        rows.append(_row("고용형태", ", ".join(p["hire_types"]) or "—", "ok" if hit else ("relaxed" if not current.hire_types else "fail")))

    if original.min_days:
        if p["d_day"] is None:
            rows.append(_row("마감 여유", "마감일 없음", "unknown"))
        else:
            want, now = original.min_days, current.min_days or 0
            res = "ok" if p["d_day"] >= want else ("relaxed" if p["d_day"] >= now else "fail")
            rows.append(_row("마감 여유", f"{p['d_day']}일 (기준 {want}일)", res))

    if original.keywords:
        hits = keyword_hits(p, original.keywords)
        value = f"{len(hits)} / {len(original.keywords)}" + (f" — {' · '.join(hits)}" if hits else "")
        rows.append(_row("키워드", value, "ok" if hits else "fail"))

    if original.skills and competencies and competencies.get("units"):
        labels = [x for u in competencies["units"] for x in u["knowledge"] + u["skills"]]
        overlap = [s for s in original.skills if any(s.lower() in l.lower() for l in labels)]
        rows.append(_row("역량", f"{len(overlap)} / {len(original.skills)}" + (f" — {' · '.join(overlap)}" if overlap else ""),
                         "ok" if overlap else "fail"))

    rows.append(_row("급여", "공고 데이터에 없음", "unknown"))   # API 에 급여 필드 없음 → 점수에서 뺀다

    judgeable = [r for r in rows if r["result"] != "unknown"]
    score = {"ok": sum(r["result"] == "ok" for r in judgeable), "of": len(judgeable)}
    by = {r["label"]: r["result"] for r in rows}
    if by.get("채용 구분") == "fail":
        status, label = "excluded", "제외 · 채용 구분"
    elif by.get("키워드") == "fail":
        status, label = "mismatch", "키워드 불일치"
    elif any(r["result"] == "fail" for r in rows if r["label"] != "역량"):   # 역량 부족은 제외 사유가 아님
        status, label = "excluded", "제외"
    else:
        status, label = "pass", "통과"
    return {"verdict": rows, "score": score, "status": status, "statusLabel": label}
