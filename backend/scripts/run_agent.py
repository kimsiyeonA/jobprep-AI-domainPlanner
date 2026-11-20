"""Agent 를 실제 API + 가짜 모델로 한 번 돌려 본다 (내 PC에서 실행).

    python scripts/run_agent.py            # 대표 시나리오: 정보통신 · 신입 · 서울/경기 · 마감 7일 이상
    python scripts/run_agent.py --events   # 노드 · Tool 이벤트도 출력 (저녁 로깅이 받을 내용)
    python scripts/run_agent.py --gms      # 가짜 모델 대신 GMS (.env 의 GMS_API_KEY · LLM_MODEL)
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.graph import run_search  # noqa: E402
from app.core.security import mask_text  # noqa: E402

SCENARIOS = {
    "대표": {"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["서울", "경기"], "minDays": 7,
             "keywords": ["전산", "정보보안", "데이터베이스"], "skills": ["SQL", "Linux"]},
    "재계획": {"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["제주"], "hireTypes": ["R1010"],
               "minDays": 14, "keywords": ["블록체인"], "autoReplan": True},   # 묻지 않고 넓혀 상한(3회)까지 — S3
}


def main() -> None:
    show_events = "--events" in sys.argv
    llm = None
    if "--gms" in sys.argv:
        from app.agent.gms_llm import GmsLLM
        llm = GmsLLM()
    for name, cond in SCENARIOS.items():
        events = []
        r = run_search(cond, llm=llm, emit=lambda e, **p: events.append((e, p)))
        print(f"\n==================== {name} ====================")
        print("조건:", json.dumps(cond, ensure_ascii=False))
        steps = [f"{s['relaxed']} {s['from']}→{s['to']}" for s in r["replans"]]
        print(f"Tool 호출 {r['toolCalls']}회 · 재계획 {steps}")
        print("멈춘 이유:", r["stop"], "| 답변:", r["answer"])
        for p in r["postings"][:5]:
            rows = " · ".join(f"{v['label']}={v['result']}" for v in p["verdict"])
            print(f"  [{p['status']:8}] D-{p['d_day']} {p['inst_name']} | {p['title'][:30]}")
            print(f"      {rows}  (점수 {p['score']['ok']}/{p['score']['of']})")
            inst = p.get("institution") or {}
            if inst.get("ok"):
                print(f"      기관 사업: {', '.join(b['name'] for b in inst['data']['businesses'][:3])}")
            comp = p.get("competencies") or {}
            if comp:
                kws = (comp.get("meta") or {}).get("requested", {}).get("keywords")
                got = ", ".join(u["name"] for u in comp["data"]["units"][:3]) if comp.get("ok") else comp["error"]["code"]
                print(f"      역량 {kws}: {got}")
            if p.get("explanation"):
                print(f"      설명: {p['explanation']}")
        if r["errors"]:
            print("  남긴 오류:", r["errors"])
        plan_ev = next((p for e, p in events if e == "plan"), {})
        print("  계획한 Tool:", plan_ev.get("tools"))
        if llm and llm.failures:
            print("  GMS 실패 → 대역으로 이어 감:", llm.failures[-3:])
        if show_events:
            print("  -- 이벤트 --")
            for e, p in events:
                print("   ", e, mask_text(json.dumps(p, ensure_ascii=False))[:150])


if __name__ == "__main__":
    main()
