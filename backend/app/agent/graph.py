"""Agent 그래프 (LangGraph) — 가이드 step3 의 make_graph 와 같은 모양.

  plan ─▶ search ─▶ filter ─┬─▶ enrich ─▶ judge ─▶ explain ─▶ respond ─▶ END
   (모델)   (Tool)    (코드)  │
                ▲            ├─▶ replan ──(재조회 필요)──▶ search      ① 지역 ② 고용형태
                │            │      └────(재판정만)──────▶ filter      ③ 마감 여유
                │            ├─▶ release_keywords ─▶ enrich           ④ 키워드 해제 (재조회 없음)
                │            └─▶ respond  (더 못 넓힘 → 되묻기)
           키 오류·한도 ─────────▶ respond  (재계획 안 함)

- 모델(llm)은 무엇을 부를지(plan)와 문장(explain·answer)만. Tool 실행 · 거르기 · 재계획 · 판정은 코드.
- emit(event, **payload) 는 저녁 로깅 Agent(F3012~)가 구독할 자리. 기본값은 아무것도 안 한다 (가이드 step5).
"""
from langgraph.graph import END, START, StateGraph

from app.agent.conditions import Conditions
from app.agent.matching import judge as judge_posting
from app.agent.replan import next_relaxation, options as relax_options
from app.agent.state import AgentState
from app.core.config import get_settings
from app.core.responses import ErrorCode, fail
from app.tools import registry
from app.tools.job_postings import keyword_hits

SEARCH_TOOLS = ("search_job_postings", "get_institution_info", "get_job_competencies")
ENRICH_TOP = 3   # 보강(기관 사업 · 직무 역량)은 통과 후보 앞 3건만 — 호출 수를 줄인다
NO_REPLAN = {ErrorCode.API_KEY_MISSING.value, ErrorCode.API_KEY_INVALID.value,
             ErrorCode.RATE_LIMIT.value, ErrorCode.INVALID_INPUT.value}


def _pick_major(case_ncs: str | None, posting_majors: list[str]) -> str | None:
    """직무 역량을 거를 NCS 대분류. 공고에 여러 개면(예: 02 경영 + 20 정보통신) 사용자가 고른 직무를 쓴다."""
    want = (case_ncs or "")[-2:]
    if want and want in posting_majors:
        return want
    return posting_majors[0] if posting_majors else None


def make_graph(llm, emit=lambda *a, **k: None, deps: dict | None = None):
    deps = deps or {}
    max_replan = get_settings().max_replan

    def run_tool(s: AgentState, name: str, args: dict) -> tuple[dict, int]:
        """Tool 호출 앞뒤로 외친다 (tool.call · tool.result). 결과는 공통 응답 형식 그대로."""
        if name not in registry.names():
            return fail(ErrorCode.INVALID_INPUT, f"없는 Tool: {name}"), s.get("tool_calls", 0)
        emit("tool.call", tool=name, args=args)
        out = registry.call(name, args, **deps)
        emit("tool.result", tool=name, ok=out["ok"],
             code=None if out["ok"] else out["error"]["code"],
             count=(out.get("data") or {}).get("count"))
        return out, s.get("tool_calls", 0) + 1

    # ① 모델: 무엇을 부를까
    def plan(s: AgentState):
        catalog = [t for t in registry.specs() if t["function"]["name"] in SEARCH_TOOLS]   # 공고 찾기에 쓰는 Tool 만
        p = llm.plan(s["request"], catalog)
        emit("plan", tools=p["tools"], reason=p.get("reason", ""),            # F3012: 모델의 판단과 이유
             competency_keywords=p.get("competency_keywords", []))
        return {"plan": p, "cond": s["request"], "replans": [], "replan_done": [], "tool_calls": 0,
                "errors": [], "keyword_released": False, "stop": None}

    # ② 코드: 후보 조회
    def search(s: AgentState):
        cond = Conditions.model_validate(s["cond"])
        out, n = run_tool(s, "search_job_postings", cond.search_args())
        pool = out["data"]["postings"] if out["ok"] else []
        return {"search": out, "pool": pool, "tool_calls": n}

    # ③ 코드: 마감 여유 · 키워드로 거르기 (Tool 결과를 다시 부르지 않고)
    def filter_(s: AgentState):
        cond = Conditions.model_validate(s["cond"])
        within = [p for p in s.get("pool", []) if p["d_day"] is None or p["d_day"] >= (cond.min_days or 0)]
        if cond.keywords and not s.get("keyword_released"):
            for p in within:
                p["keyword_hits"] = keyword_hits(p, cond.keywords)
            cands = [p for p in within if p["keyword_hits"]]
        else:
            cands = within
        return {"candidates": cands}

    def _keyword_blocked(s: AgentState) -> bool:
        cond = Conditions.model_validate(s["cond"])
        within = [p for p in s.get("pool", []) if p["d_day"] is None or p["d_day"] >= (cond.min_days or 0)]
        return bool(cond.keywords) and not s.get("keyword_released") and bool(within)

    # ④ 코드: 재계획 — 말한 조건 하나만 넓힌다
    def replan(s: AgentState):
        cond = Conditions.model_validate(s["cond"])
        new, step = next_relaxation(cond, s.get("replan_done", []), _allowed(s))
        step = step | {"step": len(s.get("replans", [])) + 1}
        emit("replan", **step)
        return {"cond": new.model_dump(by_alias=True), "replans": s.get("replans", []) + [step],
                "replan_done": s.get("replan_done", []) + [step["kind"]]}

    def release_keywords(s: AgentState):
        cond = Conditions.model_validate(s["cond"])
        within = [p for p in s.get("pool", []) if p["d_day"] is None or p["d_day"] >= (cond.min_days or 0)]
        step = {"kind": "keyword", "relaxed": "키워드", "from": "·".join(cond.keywords), "to": "해제",
                "requery": False, "step": "final"}   # 횟수에 안 셈
        emit("replan", **step)
        return {"candidates": within, "keyword_released": True, "replans": s.get("replans", []) + [step]}

    # ⑤ 코드: 앞 결과 → 뒤 입력 (F3007) — inst_code → 기관 사업, NCS 대분류 → 직무 역량
    def enrich(s: AgentState):
        tools = s["plan"]["tools"]
        enriched, errors, n = {}, list(s.get("errors", [])), s.get("tool_calls", 0)
        cache: dict[str, dict] = {}     # 같은 입력이면 다시 부르지 않는다 (같은 기관 · 같은 키워드)
        for p in s["candidates"][:ENRICH_TOP]:
            e = {}
            if "get_institution_info" in tools and p["inst_code"]:
                args = {"inst_code": p["inst_code"], "limit": 5}
                key = f"inst:{p['inst_code']}"
                if key not in cache:
                    cache[key], n = run_tool(s | {"tool_calls": n}, "get_institution_info", args)
                e["institution"] = cache[key]
            if "get_job_competencies" in tools:
                kws = llm.competency_keywords(p, s["request"])        # 모델이 공고를 보고 Tool 입력을 고른다
                if kws:
                    args = {"keywords": kws, "limit": 5}
                    major = _pick_major(s["request"].get("ncs"), p["ncs_majors"])
                    if major:
                        args["ncs_major"] = major
                    key = f"comp:{','.join(kws)}:{major}"
                    if key not in cache:
                        cache[key], n = run_tool(s | {"tool_calls": n}, "get_job_competencies", args)
                    out = cache[key]
                    # 모델 키워드가 0건이면(예: 'JAVA', 'Oracle DB' — 글자 일치 검색이라 영어 약어는 잘 안 나옴)
                    # 사용자 키워드로 한 번만 더 (11/19 한국마사회)
                    user_kws = [k for k in s["request"].get("keywords", []) if len(k) <= 15][:3]
                    if not out["ok"] and out["error"]["code"] == "NO_RESULT" and user_kws and user_kws != kws:
                        key2 = f"comp:{','.join(user_kws)}:{major}"
                        if key2 not in cache:
                            cache[key2], n = run_tool(s | {"tool_calls": n}, "get_job_competencies", args | {"keywords": user_kws})
                        out = cache[key2]
                    e["competencies"] = out
            for k, out in e.items():
                if not out["ok"] and out["error"]["code"] not in ("NO_RESULT", "NO_MATCH_IN_FIELD"):
                    errors.append({"posting_id": p["posting_id"], "tool": k, **out["error"]})   # 사유 남기고 계속 (NF3003)
            enriched[p["posting_id"]] = e
        return {"enriched": enriched, "errors": errors, "tool_calls": n}

    # ⑥ 코드: 항목별 판정 (F3011 판단 근거 = Tool 결과)
    def judge(s: AgentState):
        original = Conditions.model_validate(s["request"])
        current = Conditions.model_validate(s["cond"])
        results = []
        for p in s["candidates"]:
            e = s.get("enriched", {}).get(p["posting_id"], {})
            comp = e.get("competencies")
            v = judge_posting(p, original, current, comp["data"] if comp and comp["ok"] else None)
            results.append(p | v | {
                "institution": e.get("institution"),
                "competencies": comp,
            })
        order = {"pass": 0, "mismatch": 1, "excluded": 2}
        results.sort(key=lambda r: order[r["status"]])
        count = lambda st: sum(r["status"] == st for r in results)
        emit("judge", total=len(results), passed=count("pass"), mismatch=count("mismatch"), excluded=count("excluded"))
        return {"results": results}

    # ⑦ 모델: 판정표만 보고 설명 (숫자를 새로 만들지 않게 — 2단계 프롬프트에서 막는다)
    def explain(s: AgentState):
        out = []
        for i, r in enumerate(s["results"]):
            r = dict(r)
            r["explanation"] = llm.explain(r, r["verdict"]) if i < ENRICH_TOP else ""
            out.append(r)
        return {"results": out}

    def respond(s: AgentState):
        stop = s.get("stop")
        res = s.get("search") or {}
        if not s.get("results"):
            if not res.get("ok", True) and res["error"]["code"] not in ("NO_RESULT",):
                stop = {"code": res["error"]["code"], "message": res["error"]["message"]}
            elif not stop:
                cond = Conditions.model_validate(s["cond"])
                opts = relax_options(cond, s.get("replan_done", [])) if len(s.get("replan_done", [])) < max_replan else []
                if _keyword_blocked(s):
                    opts.append({"kind": "keyword", "relaxed": "키워드", "from": "·".join(cond.keywords), "to": "해제"})
                if opts and not s["request"].get("autoReplan"):
                    stop = {"code": "NEED_CONFIRM", "options": opts,
                            "message": "찾는 공고가 없어요. 조건을 넓혀서 다시 찾아볼까요?"}
                else:
                    stop = {"code": "NO_RESULT_REPLAN_DONE",
                            "message": "조건을 넓혀 봐도 맞는 공고가 없어요. 조건을 조정할까요?"}
        results = s.get("results", [])
        summary = {"total": len(results), "passed": sum(r["status"] == "pass" for r in results), "stop": stop,
                   "replans": s.get("replans", [])}
        answer = llm.answer(summary)
        emit("done", total=summary["total"], passed=summary["passed"], stop=stop,
             replans=len(summary["replans"]), tool_calls=s.get("tool_calls", 0))
        return {"stop": stop, "answer": answer}

    # ── 갈림길 ──
    def after_search(s: AgentState) -> str:
        r = s["search"]
        if not r["ok"] and r["error"]["code"] in NO_REPLAN:
            return "respond"                          # 키 오류 · 한도 · 입력 오류 → 재계획 안 함
        if not r["ok"] and r["error"]["code"] != "NO_RESULT":
            return "respond"                          # 시간 초과 · 외부 오류 → 사유만 남기고 끝
        return "filter"

    def _allowed(s: AgentState) -> set[str] | None:
        req = s["request"]
        return None if req.get("autoReplan") else set(req.get("relax") or [])

    def after_filter(s: AgentState) -> str:
        if s["candidates"]:
            return "enrich"
        cond = Conditions.model_validate(s["cond"])
        allowed = _allowed(s)
        if len(s.get("replan_done", [])) < max_replan and next_relaxation(cond, s.get("replan_done", []), allowed):
            return "replan"
        if _keyword_blocked(s) and (allowed is None or "keyword" in allowed):
            return "release_keywords"                 # ④ 마지막
        return "respond"

    def after_replan(s: AgentState) -> str:
        return "search" if s["replans"][-1]["requery"] else "filter"

    def traced(name, fn):
        def run(s):
            emit("step.enter", step=name)
            out = fn(s)
            emit("step.exit", step=name)
            return out
        return run

    g = StateGraph(AgentState)
    for name, fn in [("plan", plan), ("search", search), ("filter", filter_), ("replan", replan),
                     ("release_keywords", release_keywords), ("enrich", enrich), ("judge", judge),
                     ("explain", explain), ("respond", respond)]:
        g.add_node(name, traced(name, fn))
    g.add_edge(START, "plan")
    g.add_edge("plan", "search")
    g.add_conditional_edges("search", after_search, ["filter", "respond"])
    g.add_conditional_edges("filter", after_filter, ["enrich", "replan", "release_keywords", "respond"])
    g.add_conditional_edges("replan", after_replan, ["search", "filter"])
    g.add_edge("release_keywords", "enrich")
    g.add_edge("enrich", "judge")
    g.add_edge("judge", "explain")
    g.add_edge("explain", "respond")
    g.add_edge("respond", END)
    return g.compile()


def run_search(conditions: dict, llm=None, emit=lambda *a, **k: None, deps: dict | None = None) -> dict:
    """조건 한 번으로 재계획까지 포함한 결과. API(/api/agent/search)와 테스트가 이 함수를 부른다."""
    from app.agent.fake_llm import FakeLLM
    request = Conditions.model_validate(conditions).model_dump(by_alias=True)
    llm = llm or FakeLLM()
    if hasattr(llm, "emit"):
        llm.emit = emit          # 모델 호출도 실행 로그에 (llm.call)
    app = make_graph(llm, emit, deps)
    s = app.invoke({"request": request})
    results = s.get("results", [])
    return {
        "conditions": request,
        "applied": s.get("cond"),
        "replans": s.get("replans", []),
        "postings": results,
        "total": len(results),
        "passed": sum(r["status"] == "pass" for r in results),
        "toolCalls": s.get("tool_calls", 0),
        "errors": s.get("errors", []),
        "stop": s.get("stop"),
        "answer": s.get("answer", ""),
    }
