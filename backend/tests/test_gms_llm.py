"""GmsLLM — 진짜 GMS 없이 '모델 답을 코드가 어떻게 다루는지'만 확인한다."""
import pytest

from app.agent.gms_llm import GmsLLM, Keywords, Plan, Text
from app.tools import registry


class FakeChat:
    """with_structured_output(schema).invoke(prompt) 흉내. answers[schema] 를 돌려주거나 예외."""

    def __init__(self, answers=None, error=None):
        self.answers, self.error, self.prompts = answers or {}, error, []

    def with_structured_output(self, schema):
        chat = self

        class R:
            def invoke(self, prompt):
                chat.prompts.append(prompt)
                if chat.error:
                    raise chat.error
                return chat.answers[schema]
        return R()


POSTING = {"inst_name": "기관", "title": "전산직 채용", "ncs": [{"code": "R600020", "name": "정보통신"}],
           "qualification": "정보처리기사"}
COND = {"keywords": ["전산"]}


def test_plan_drops_unknown_tools_and_keeps_search():
    llm = GmsLLM(chat=FakeChat({Plan: Plan(tools=["get_institution_info", "delete_everything"], reason="r")}))
    p = llm.plan(COND, registry.specs())
    assert p["tools"] == ["search_job_postings", "get_institution_info"]


def test_keywords_follow_tool_rules():
    long = "웹 서비스 백엔드 API 서버 개발"
    llm = GmsLLM(chat=FakeChat({Keywords: Keywords(keywords=["정보통신", "데이터베이스", long, "서버", "데이터베이스", "정보보호"])}))
    assert llm.competency_keywords(POSTING, COND) == ["데이터베이스", "서버", "정보보호"]   # 분야 이름 · 문장 · 중복 버림


def test_field_names_only_falls_back_to_user_keywords():
    llm = GmsLLM(chat=FakeChat({Keywords: Keywords(keywords=["경영회계사무", "사업관리"])}))
    assert llm.competency_keywords(POSTING, COND) == ["전산"]


def test_failure_falls_back_to_fake_and_masks_key():
    llm = GmsLLM(chat=FakeChat(error=RuntimeError("401 api_key=SECRET123")))
    assert llm.plan(COND, registry.specs())["tools"][0] == "search_job_postings"
    assert llm.competency_keywords(POSTING, COND) == ["전산"]
    assert "기관" in llm.explain(POSTING, [{"label": "직무", "value": "정보통신", "result": "ok"}])
    assert "SECRET123" not in " ".join(llm.failures) and len(llm.failures) == 3


def test_explain_prompt_has_only_verdict_and_tool_values():
    chat = FakeChat({Text: Text(text="좋아요.")})
    llm = GmsLLM(chat=chat)
    posting = POSTING | {"institution": {"ok": True, "data": {"businesses": [{"name": "수도사업"}]}},
                         "competencies": {"ok": False, "error": {"code": "NO_RESULT"}}}
    out = llm.explain(posting, [{"label": "급여", "value": "공고 데이터에 없음", "result": "unknown"}])
    prompt = chat.prompts[0]
    assert out == "좋아요." and "위 값만 사용" in prompt and "급여: 공고 데이터에 없음" in prompt
    assert "기관 사업(Tool 결과): 수도사업" in prompt and "관련 능력단위(Tool 결과): 없음" in prompt


def test_answer_is_code_sentence():
    llm = GmsLLM(chat=FakeChat(error=AssertionError("부르면 안 됨")))
    a = llm.answer({"total": 29, "passed": 0, "stop": None,
                    "replans": [{"kind": "keyword", "relaxed": "키워드", "from": "블록체인", "to": "해제"}]})
    assert "키워드를 빼고 29건" in a and llm.failures == []


def test_stop_message_not_rewritten():
    llm = GmsLLM(chat=FakeChat(error=AssertionError("부르면 안 됨")))
    assert llm.answer({"stop": {"code": "X", "message": "조건을 조정할까요?"}}) == "조건을 조정할까요?"
    assert llm.failures == []


def test_missing_key_raises(monkeypatch):
    from app.core.config import get_settings
    monkeypatch.setenv("GMS_API_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        GmsLLM()