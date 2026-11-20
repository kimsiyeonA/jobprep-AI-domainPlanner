"""메인 Agent 그래프 구조 출력 (검증 4.2 — 분석 → 계획 → 실행 → 판단 → 응답 노드 확인).

    python scripts/print_graph.py           # Mermaid 글 (docs/Agent_설계.md 에 붙인 그림과 같은 것)
    python scripts/print_graph.py --ascii   # 노드 · 갈림길 목록
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.fake_llm import FakeLLM  # noqa: E402
from app.agent.graph import make_graph  # noqa: E402

g = make_graph(FakeLLM()).get_graph()
if "--ascii" in sys.argv:
    for e in g.edges:
        print(f"{e.source:>18} → {e.target}" + ("   (갈림길)" if e.conditional else ""))
else:
    print(g.draw_mermaid())
