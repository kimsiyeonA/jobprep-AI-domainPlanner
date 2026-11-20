"""가짜 모델 (대역 배우) — 키 · 네트워크 없이 그래프를 확인한다 (가이드 step3 의 fake_plan · fake_answer).

진짜 모델(2단계, gms_llm.py)도 같은 두 메서드만 가지면 그래프는 한 글자도 안 바뀐다.
"""


class FakeLLM:
    name = "fake"

    def plan(self, conditions: dict, catalog: list[dict]) -> dict:
        """무엇을 부를지만 정한다. 계산·호출은 코드가 한다."""
        names = [t["function"]["name"] for t in catalog]
        tools = [n for n in ("search_job_postings", "get_institution_info", "get_job_competencies") if n in names]
        # 역량 키워드: 진짜 모델은 공고·조건을 보고 짧은 직무 키워드를 고른다. 대역은 사용자 키워드를 그대로
        kws = [k for k in conditions.get("keywords", []) if len(k) <= 15][:3]
        reason = "규칙(대역): 후보 공고 조회는 항상, 통과한 공고는 기관 사업 · 직무 역량으로 근거를 보강"
        return {"tools": tools, "reason": reason, "competency_keywords": kws}

    def competency_keywords(self, posting: dict, conditions: dict) -> list[str]:
        """공고마다 직무 역량 Tool 에 넣을 키워드. 대역은 사용자 키워드를 그대로 (진짜 모델은 공고를 읽고 고른다)."""
        return [k for k in conditions.get("keywords", []) if len(k) <= 15][:3]

    def explain(self, posting: dict, verdict: list[dict]) -> str:
        """판정표에 있는 값만으로 한 줄. 숫자를 새로 만들지 않는다."""
        bad = [r["label"] for r in verdict if r["result"] in ("fail", "relaxed")]
        if not bad:
            return f"{posting['inst_name']} 공고는 판단 가능한 조건을 모두 충족해요."
        return f"{posting['inst_name']} 공고는 {' · '.join(bad)} 항목을 확인해 보세요."

    def answer(self, summary: dict) -> str:
        if summary.get("stop"):
            return summary["stop"]["message"]
        steps = summary.get("replans", [])
        widened = " · ".join(f"{r['relaxed']}({r['from']}→{r['to']})" for r in steps)
        head = f"조건을 넓혀서 찾았어요: {widened}. " if steps else ""
        if summary["passed"]:
            return head + f"조건에 맞는 공고 {summary['passed']}건이에요 (전체 {summary['total']}건)."
        if any(r["kind"] == "keyword" for r in steps):
            return head + f"키워드가 들어간 공고는 없어서, 키워드를 빼고 {summary['total']}건을 보여 드려요."
        return head + f"모든 조건을 충족한 공고는 없어요. 가까운 공고 {summary['total']}건을 보여 드려요."

    def answer_question(self, posting: dict, question: str) -> str:
        """공고 질문(05-Q) — 대역은 질문에 맞는 공고 칸을 그대로 보여 준다."""
        q = question
        if any(w in q for w in ("자격", "조건", "지원")):
            return f"응시자격 원문이에요: {posting.get('qualification', '')[:300]}"
        if any(w in q for w in ("우대", "가점")):
            return f"우대사항 원문이에요: {posting.get('preference', '')[:300] or '공고에 우대사항이 없어요.'}"
        if any(w in q for w in ("전형", "절차", "면접", "필기")):
            return f"전형 절차 원문이에요: {posting.get('screening', '')[:300] or '공고에 전형 절차가 없어요.'}"
        if any(w in q for w in ("급여", "연봉", "월급")):
            return "급여는 공고 데이터에 없어요. 원문 공고문에서 확인해 주세요."
        return "공고 데이터에서 답을 찾지 못했어요. 원문 공고문을 확인해 주세요."

    def review(self, schema, prompt: str):
        """자소서 검토 — 대역은 모델 지적 없음 (규칙표만 쓰게 None)."""
        return None

    def structured(self, schema, prompt: str):
        """키워드 Tool — 대역은 None (Tool 이 출처 글에서 코드로 뽑게)."""
        return None
