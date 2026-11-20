"""재계획 규칙 (F3009, A안 — docs/Tool_정의서.md 1장 · 대표시나리오_추적.md)

- 통과 후보가 0건일 때만. **11/19 피드백: 기본은 묻는다** — 0건이면 넓힐 수 있는 조건을 돌려주고(NEED_CONFIRM)
  사용자가 팝업에서 고른 조건(relax)만 넓혀 다시 찾는다. autoReplan=true 면 예전처럼 묻지 않고 넓힌다.
- 사용자가 **말한 조건만** ① 지역 → ② 고용형태 → ③ 마감 여유(→ 3일) 순서로 한 단계씩. 말하지 않은 조건은 건너뛴다.
- 상한 MAX_REPLAN(기본 3)회. ③ 은 받은 결과를 다시 거르기만 하므로 재조회는 없지만 횟수에는 센다.
- 그래도 키워드 때문에 0건이면 ④ 키워드 해제 — 재조회 없음, 횟수에 안 셈 (nodes.release_keywords).
- 키 오류 · 한도 초과 · 입력 오류는 재계획하지 않는다 (graph.route_after_search).
"""
from app.agent.conditions import Conditions
from app.tools.codes import is_code, name_of


def _names(kind: str, values: list[str]) -> str:
    """화면에 보일 이름 ('R1010' → '정규직'). 이름이면 그대로."""
    return "·".join((name_of(kind, v) or v) if is_code(v) else v for v in values)

ORDER = ("region", "hire_type", "deadline")
DEADLINE_FLOOR = 3


def next_relaxation(cond: Conditions, done: list[str], allowed: set[str] | None = None) -> tuple[Conditions, dict] | None:
    """다음으로 넓힐 조건 하나. allowed 를 주면 그 안에서만 (사용자가 팝업에서 고른 것). 없으면 None."""
    for step in ORDER:
        if step in done or (allowed is not None and step not in allowed):
            continue
        if step == "region" and cond.regions:
            # 11/19 피드백: 제주 → 전국은 의미 없을 수 있음 → 팝업에서 더할 지역을 고르면 그 지역만 더한다 (안 고르면 전국)
            extra = [r for r in cond.relax_regions if r not in cond.regions]
            new = cond.regions + extra if extra else []
            return cond.model_copy(update={"regions": new, "relax_regions": []}), {
                "kind": "region", "relaxed": "지역", "from": _names("region", cond.regions),
                "to": _names("region", new) if new else "전국", "requery": True}
        if step == "hire_type" and cond.hire_types:
            return cond.model_copy(update={"hire_types": []}), {
                "kind": "hire_type", "relaxed": "고용형태", "from": _names("hire_type", cond.hire_types), "to": "전체", "requery": True}
        target = cond.relax_min_days if cond.relax_min_days is not None else DEADLINE_FLOOR   # 팝업에서 고른 값 (없으면 3일)
        if step == "deadline" and cond.min_days and cond.min_days > target:
            return cond.model_copy(update={"min_days": target, "relax_min_days": None}), {
                "kind": "deadline", "relaxed": "마감 여유", "from": f"{cond.min_days}일",
                "to": f"{target}일" if target else "상관없음", "requery": False}
    return None


def options(cond: Conditions, done: list[str]) -> list[dict]:
    """지금 넓힐 수 있는 조건 전부 (팝업 선택지) — 순서는 ORDER."""
    out, cur, d = [], cond, list(done)
    while (nxt := next_relaxation(cur, d)):
        cur, step = nxt
        out.append({k: step[k] for k in ("kind", "relaxed", "from", "to")})
        d.append(step["kind"])
    return out
