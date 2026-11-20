"""진짜 모델 (SSAFY GMS) — 가이드 step4 처럼 가짜 모델 자리에 끼우기만 한다. 그래프는 그대로.

주소(base_url) · 키 · 모델 세 가지만 GMS 용이고 나머지는 OpenAI 라이브러리 그대로.
모델이 하는 일은 셋뿐이다:
  plan                — 어떤 Tool 을 쓸지
  competency_keywords — 공고마다 직무 역량 Tool 에 넣을 짧은 키워드 (Tool 입력 고르기)
  explain             — 판정표 · Tool 결과만 보고 공고별 설명 2문장
  (answer 는 건수 · 넓힌 조건만 있는 사실 문장이라 코드가 쓴다 — 아래 answer 주석)
계산 · 거르기 · 재계획 · 판정은 코드가 한다. 모델이 실패하면 대역(FakeLLM)으로 이어 간다 (서비스는 멈추지 않는다).
"""
import logging
import time

from pydantic import BaseModel, Field

from app.agent.fake_llm import FakeLLM
from app.core.config import get_settings
from app.core.security import mask_text
from app.tools.codes import table

log = logging.getLogger("agent.llm")
REQUIRED_TOOL = "search_job_postings"
# NCS 대분류 이름 (점·가운뎃점 없앤 모양도) — 역량 키워드로 쓰면 다른 분야가 섞인다
FIELD_NAMES = {v for n in table()["ncs"].values() for v in (n, n.replace(".", ""), n.replace(".", "·"))}   # 후보 조회는 항상 한다 (그래프가 search 부터 시작)


class Plan(BaseModel):
    """모델이 채울 계획서 양식 — description 이 곧 지시문 (가이드 step4 의 Plan)."""
    tools: list[str] = Field(description="부를 Tool 이름. Tool 목록에 있는 이름만. 후보 공고 조회는 항상 포함")
    reason: str = Field(description="왜 이 Tool 들을 고르는지 한 문장")


class Keywords(BaseModel):
    keywords: list[str] = Field(
        description="이 공고의 직무를 나타내는 짧은 키워드 1~3개 (각 2~10자, 예: '데이터베이스', '서버', '정보보호'). 문장 금지")


class Text(BaseModel):
    text: str = Field(description="한국어 2문장 이내")


class GmsLLM:
    name = "gms"

    def __init__(self, chat=None):
        s = get_settings()
        if chat is None:
            if not s.gms_api_key:
                raise RuntimeError("GMS_API_KEY 가 .env 에 없어요.")
            from langchain_openai import ChatOpenAI
            chat = ChatOpenAI(model=s.llm_model, api_key=s.gms_api_key, base_url=s.gms_base_url,
                              temperature=0, timeout=s.http_timeout * 2, max_retries=1)
        self.chat = chat
        self.fallback = FakeLLM()
        self.failures: list[str] = []      # 대역으로 넘어간 이유 (실행 로그에 남길 것)
        self.model = getattr(chat, "model_name", "") or get_settings().llm_model
        self.emit = lambda *a, **k: None   # run_search 가 실행 로그 emit 으로 바꿔 끼운다

    # 구조화 출력 한 번. 실패하면 None → 부르는 쪽이 대역으로
    def _ask(self, schema, prompt: str):
        t0 = time.perf_counter()
        try:
            out = self.chat.with_structured_output(schema).invoke(prompt)
            self.emit("llm.call", purpose=schema.__name__, model=self.model, ok=True,
                      ms=round((time.perf_counter() - t0) * 1000))
            return out
        except Exception as e:   # 네트워크 · 401 · 형식 오류 등 — 원문은 로그에만 (키 가림)
            msg = mask_text(f"{type(e).__name__}: {e}")[:200]
            log.warning("GMS 호출 실패 → 대역 사용: %s", msg)
            self.failures.append(msg)
            self.emit("llm.call", purpose=schema.__name__, model=self.model, ok=False,
                      ms=round((time.perf_counter() - t0) * 1000), error=msg)
            return None

    def plan(self, conditions: dict, catalog: list[dict]) -> dict:
        tools_text = "\n".join(f"- {t['function']['name']}: {t['function']['description']}" for t in catalog)
        p = self._ask(Plan, f"""너는 취업 준비를 돕는 Agent 의 계획 담당이다.
Tool 목록:
{tools_text}

사용자 조건(JSON): {conditions}

공고 후보를 찾고, 통과한 공고의 기관 사업과 직무 역량을 근거로 보여 주려 한다. 부를 Tool 을 골라라.""")
        if p is None:
            return self.fallback.plan(conditions, catalog)
        names = {t["function"]["name"] for t in catalog}
        tools = [t for t in p.tools if t in names]          # 목록에 없는 이름은 버린다
        if REQUIRED_TOOL not in tools:
            tools.insert(0, REQUIRED_TOOL)
        return {"tools": tools, "reason": p.reason,
                "competency_keywords": self.fallback.plan(conditions, catalog)["competency_keywords"]}

    def competency_keywords(self, posting: dict, conditions: dict) -> list[str]:
        k = self._ask(Keywords, f"""공고의 직무를 고용24 표준직무기술서에서 찾으려 한다. 검색은 글자 일치라서
문장을 넣으면 0건이 나온다. 이 공고에서 **실제로 하는 업무**를 나타내는 짧은 키워드 1~3개만 골라라.
규칙:
- 직무 분야 이름(정보통신, 경영회계사무, 사업관리 등)이나 고용형태·지역은 넣지 않는다 — 엉뚱한 결과가 나온다.
- 업무 명사로 쓴다 (예: 데이터베이스, 서버, 정보보호, 네트워크, 전산운영, 웹 개발).
- 사용자가 원하는 키워드 중 공고와 관련 있는 것을 먼저 쓴다.
공고명: {posting['title']}
직무 분야: {', '.join(n['name'] for n in posting['ncs'])}
응시자격(앞부분): {posting['qualification'][:300]}
우대사항(앞부분): {posting.get('preference', '')[:200]}
사용자가 원하는 키워드: {conditions.get('keywords', [])}""")
        if k is None:
            return self.fallback.competency_keywords(posting, conditions)
        out = []
        for x in k.keywords:
            x = x.strip()
            if x in FIELD_NAMES:                       # 분야 이름은 모델이 넣어도 버린다 (11/19 '정보통신' → 배관 공사)
                continue
            if x and len(x) <= 15 and len(x.split()) <= 2 and x not in out:   # Tool 입력 규칙을 미리 지킨다
                out.append(x)
        return out[:3] or self.fallback.competency_keywords(posting, conditions)

    def explain(self, posting: dict, verdict: list[dict]) -> str:
        rows = "\n".join(f"- {r['label']}: {r['value']} → {r['result']}" for r in verdict)
        inst = posting.get("institution") or {}
        comp = posting.get("competencies") or {}
        biz = ", ".join(b["name"] for b in inst["data"]["businesses"][:3]) if inst.get("ok") else "없음"
        units = ", ".join(u["name"] for u in comp["data"]["units"][:3]) if comp.get("ok") else "없음"
        t = self._ask(Text, f"""공고: {posting['inst_name']} | {posting['title']}
판정표 (ok=충족 fail=불충족 relaxed=조건을 넓혀서 통과 unknown=판단 불가):
{rows}
※ '역량' 행은 지원 자격이 아니다. 사용자의 보유 기술이 이 직무의 능력단위와 얼마나 겹치는지이고,
  fail 이면 '보유 기술과 겹치는 부분이 적으니 이 부분을 준비하면 좋다'는 뜻이다 (지원 불가가 아님).
기관 사업(Tool 결과): {biz}
관련 능력단위(Tool 결과): {units}

위 값만 사용해서 해요체로 2문장 이내로 써라.
- 첫 문장: fail · relaxed 항목만 짚는다 (모두 ok 면 '조건은 모두 맞아요'). 항목 값을 나열하지 않는다.
- 둘째 문장: 기관 사업이나 능력단위 중 하나를 골라 자소서·면접 준비 방향 한 가지.
- 위에 없는 숫자·사실·급여 추측은 쓰지 않는다.
- ok·fail·relaxed 같은 영어 표시와 '판정표'라는 말은 쓰지 않는다 (사용자는 그 표를 모른다).""")
        return t.text if t else self.fallback.explain(posting, verdict)

    def structured(self, schema, prompt: str):
        """키워드 Tool 들이 부른다 (출처 검증은 Tool 코드가)."""
        return self._ask(schema, prompt)

    def review(self, schema, prompt: str):
        """자소서 검토 (review_resume Tool 이 부른다) — 결과 검증은 Tool 코드가."""
        return self._ask(schema, prompt)

    def answer_question(self, posting: dict, question: str) -> str:
        """공고 질문(05-Q) — 공고 칸 · Tool 결과만 근거로. 없으면 '공고에 없어요'."""
        inst = posting.get("institution") or {}
        biz = ", ".join(b["name"] for b in inst["data"]["businesses"][:5]) if inst.get("ok") else "없음"
        t = self._ask(Text, f"""아래 공고 자료만 보고 질문에 해요체 3문장 이내로 답해라. 자료에 없으면 '공고 자료에 없어요. 원문 공고문을 확인해 주세요'라고 답한다.
급여는 자료에 없으니 추측하지 않는다.
[기관] {posting.get('inst_name')}  [공고] {posting.get('title')}  [마감] {posting.get('end_date')}
[응시자격] {posting.get('qualification', '')[:1200]}
[전형] {posting.get('screening', '')[:800]}
[우대] {posting.get('preference', '')[:600]}
[기관 사업] {biz}
질문: {question}""")
        return t.text if t else self.fallback.answer_question(posting, question)

    def answer(self, summary: dict) -> str:
        """전체 안내는 건수 · 넓힌 조건뿐인 사실 문장이라 코드 문장을 그대로 쓴다.
        (11/19 GMS 결과: '키워드 해제 이후에도 키워드가 들어간 공고는 없었다' 처럼 사실과 다르게 바꿔 말함)"""
        return self.fallback.answer(summary)
