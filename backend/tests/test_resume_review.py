"""review_resume (맞춤법·제안) + 자소서 API."""
from fastapi.testclient import TestClient

from app.main import app
from app.tools import registry
from app.tools.resume_review import Finding, Findings, validate
from tests.test_api_records import searched  # noqa: F401  (검색 fixture 재사용)

TEXT = "저는 민원 응대를 할수 있습니다. 어떤 일이든 열심히 하겠습니다. 결과가 좋게 되요."


class FakeReviewLLM:
    name = "fake-review"

    def __init__(self, findings):
        self.findings = findings

    def review(self, schema, prompt):
        self.prompt = prompt
        return self.findings


def F(kind, frm, to="", reason="r"):
    return Finding(kind=kind, **{"from": frm}, to=to, reason=reason)


def test_rules_only_without_model():
    r = registry.call("review_resume", {"text": TEXT})
    items = r["data"]["items"]
    fixes = [i for i in items if i["kind"] != "suggest"]
    assert [(i["kind"], i["from"], i["to"]) for i in fixes] == [("spacing", "할수", "할 수"), ("spelling", "되요", "돼요")]
    assert TEXT[fixes[0]["start"]:fixes[0]["end"]] == "할수"                 # 위치는 코드가
    sug = [i for i in items if i["kind"] == "suggest"]                       # 모델이 없어도 막연한 다짐은 노란 줄
    assert [i["target"] for i in sug] == ["어떤 일이든 열심히 하겠습니다."] and "근거" in sug[0]["text"]
    assert r["meta"]["model"] is False and "규칙표" in r["meta"]["note"][0]


def test_model_findings_validated():
    llm = FakeReviewLLM(Findings(items=[
        F("spelling", "되요", "돼요"),                                       # 규칙표와 겹침 → 하나만
        F("spelling", "없는 말", "없는 말!"),                                 # 본문에 없음 → 버림
        F("spelling", "민원", "민원"),                                       # 바뀐 게 없음 → 버림
        F("spacing", "열심히", "열심이"),                                    # 공백 말고 바뀜 → 맞춤법으로
        F("suggest", "어떤 일이든 열심히 하겠습니다.", "", "근거 없는 다짐이에요. 직무 역량 하나로 바꿔 보세요."),
        F("suggest", "민원 응대", "", ""),                                   # 이유 없는 제안 → 버림
    ], keywords=["민원 응대", "리더십"]))
    r = registry.call("review_resume", {"text": TEXT, "context": {"businesses": ["재활사업"]}}, llm=llm)
    d = r["data"]
    kinds = [(i["kind"], i.get("from") or i.get("target")) for i in d["items"]]
    assert ("spelling", "되요") in kinds and kinds.count(("spelling", "되요")) == 1
    assert ("spelling", "열심히") in kinds
    assert ("suggest", "어떤 일이든 열심히 하겠습니다.") in kinds and len(kinds) == 4
    assert d["keywords"] == ["민원 응대"]                                   # 본문에 없는 '리더십'은 버림
    assert r["meta"]["dropped"] >= 3 and "재활사업" in llm.prompt and "그대로 복사" in llm.prompt
    assert [i["id"] for i in d["items"]] == [1, 2, 3, 4] and d["stats"]["fix"] == 3


def test_suggest_limit_and_overlap():
    text = "가나다라마바사아자차카타파하"
    many = [F("suggest", text[i:i + 2], "", f"제안{i}") for i in range(0, 14, 2)]
    items = validate(text, [f.model_dump(by_alias=True) for f in many])
    assert len(items) == 5                                                 # 제안은 최대 5개
    over = validate("할수 할수", [{"kind": "spacing", "from": "할수", "to": "할 수"}, {"kind": "spacing", "from": "할수", "to": "할 수"}])
    assert [(i["start"], i["end"]) for i in over] == [(0, 2), (3, 5)]       # 같은 말 두 곳 → 다른 위치


def test_length_over_limit():
    r = registry.call("review_resume", {"text": "가" * 30, "limit": 20})
    assert any("10자 넘었어요" in i["text"] for i in r["data"]["items"] if i["kind"] == "suggest")


def test_empty_text_invalid():
    assert registry.call("review_resume", {"text": "   "})["error"]["code"] == "INVALID_INPUT"


# ── 자소서 API ──
c = TestClient(app)


def test_resume_flow_review_submit_lock(searched):  # noqa: F811
    r = c.post("/api/resumes", json={"postingId": "1"}).json()["data"]
    assert r["status"] == "empty" and r["items"][0]["title"] == "지원동기"
    assert c.post("/api/resumes", json={"postingId": "1"}).json()["data"]["id"] == r["id"]   # 공고당 하나
    item = r["items"][0]
    assert c.post(f"/api/resumes/{r['id']}/items/{item['id']}/review").json()["error"]["code"] == "INVALID_INPUT"

    r = c.put(f"/api/resumes/{r['id']}/items/{item['id']}", json=item | {"body": TEXT}).json()["data"]
    assert r["status"] == "writing" and r["items"][0]["state"] == "writing"
    rv = c.post(f"/api/resumes/{r['id']}/items/{item['id']}/review").json()["data"]
    assert rv["stats"]["fix"] == 2 and rv["runId"].startswith("run-")
    run = c.get(f"/api/runs/{rv['runId']}").json()["data"]
    assert run["kind"] == "review" and run["events"][0]["step"] == "review_resume" and run["events"][0]["result"] == f"{len(rv['items'])}건"

    r = c.post(f"/api/resumes/{r['id']}/items", json={"title": "직무 관련 경험", "limit": 600}).json()["data"]
    assert [x["no"] for x in r["items"]] == [1, 2]

    # 계획이 있으면 제출 단계도 함께 완료
    draft = c.post("/api/plans/draft", json={"postingId": "1"}).json()["data"]
    c.post("/api/plans", json=draft)
    s = c.post(f"/api/resumes/{r['id']}/submit", json={"submitted": True}).json()["data"]
    assert s["status"] == "submitted"
    plan = c.get("/api/plans").json()["data"][0]
    assert plan["steps"][-1]["state"] == "완료" and plan["status"] == "지원 완료"     # 11/19: 상태도 함께
    locked = c.put(f"/api/resumes/{r['id']}/items/{item['id']}", json={"body": "고침"})
    assert locked.status_code == 409 and locked.json()["error"]["code"] == "LOCKED"
    c.post(f"/api/resumes/{r['id']}/submit", json={"submitted": False})
    assert c.get("/api/plans").json()["data"][0]["status"] == "준비 중"
    assert c.put(f"/api/resumes/{r['id']}/items/{item['id']}", json={"body": "고침"}).status_code == 200


# ── 인재상 · 면접 키워드 ──
from app.tools.keywords import Interview, Talent  # noqa: E402


class FakeStructuredLLM:
    name = "fake-structured"

    def __init__(self, answers):
        self.answers = answers

    def structured(self, schema, prompt):
        return self.answers.get(schema)


def test_talent_keeps_only_words_in_source():
    llm = FakeStructuredLLM({Talent: Talent(items=[
        {"text": "정보처리기사", "src": "응시자격"},
        {"text": "Oracle 관련 자격증", "src": "우대사항"},
        {"text": "리더십", "src": "우대사항"},                       # 우대사항에 없음 → 버림
        {"text": "정보처리기사", "src": "우대사항"},                  # 출처가 틀림 → 버림
    ])})
    r = registry.call("extract_talent_keywords", {"qualification": "정보처리기사 자격증 보유자",
                                                  "preference": "- Oracle 관련 자격증 소지자"}, llm=llm)
    assert r["data"]["wanted"] == [{"text": "정보처리기사", "src": "응시자격"}, {"text": "Oracle 관련 자격증", "src": "우대사항"}]
    assert r["meta"]["dropped"] == 2


def test_talent_fallback_from_sources():
    r = registry.call("extract_talent_keywords", {"preference": "<직무별 우대사항>\n- Oracle 관련 자격증 소지자\n- IT 전문교육과정 수료자",
                                                  "attitudes": ["데이터 표준을 준수하려는 의지"]})
    texts = [w["text"] for w in r["data"]["wanted"]]
    assert "Oracle 관련 자격증 소지자" in texts and "데이터 표준을 준수하려는 의지" in texts and r["meta"]["model"] is False


def test_interview_hints_must_be_keywords():
    llm = FakeStructuredLLM({Interview: Interview(
        keywords=[{"text": "민원 응대", "src": "자소서"}, {"text": "해외 봉사", "src": "자소서"}],
        questions=[{"q": "민원 응대에서 어려웠던 점은?", "hint": "민원 응대"}, {"q": "해외 봉사 경험은?", "hint": "해외 봉사"}])})
    r = registry.call("extract_interview_keywords", {"resume_text": TEXT, "businesses": ["재활사업"]}, llm=llm)
    d = r["data"]
    assert d["keywords"] == [{"text": "민원 응대", "src": "자소서"}]                 # 자소서에 없는 '해외 봉사' 버림
    assert [q["q"] for q in d["questions"]] == ["민원 응대에서 어려웠던 점은?"] and d["questions"][0]["done"] is False


def test_interview_api_locked_until_submitted(searched):  # noqa: F811
    r = c.post("/api/resumes", json={"postingId": "1"}).json()["data"]
    it = r["items"][0]
    c.put(f"/api/resumes/{r['id']}/items/{it['id']}", json=it | {"body": TEXT})
    lk = c.get(f"/api/resumes/{r['id']}/interview").json()["data"]
    assert lk["locked"] is True and "자소서를 마치면" in lk["message"]
    c.post(f"/api/resumes/{r['id']}/submit", json={"submitted": True})
    d = c.get(f"/api/resumes/{r['id']}/interview").json()["data"]
    assert d["locked"] is False and d["questions"] and d["runId"].startswith("run-")
    assert c.get(f"/api/resumes/{r['id']}/interview").json()["data"]["runId"] == d["runId"]   # 보관본

    t = c.get(f"/api/resumes/{r['id']}/talent").json()["data"]
    assert "wanted" in t and t["mine"] == []
    assert c.put(f"/api/resumes/{r['id']}/talent/mine", json={"mine": ["민원 응대", " "]}).json()["data"]["mine"] == ["민원 응대"]


def test_status_and_settings(searched, monkeypatch):  # noqa: F811
    from app.core.config import get_settings
    monkeypatch.setenv("GMS_API_KEY", "")            # 내 PC .env 에 GMS 키가 있어도 '키 없음' 상태를 확인
    get_settings.cache_clear()
    st = c.get("/api/status").json()["data"]
    pg = next(x for x in st["connections"] if x["key"] == "postings")
    assert pg["count"] >= 1 and pg["state"] == "ok" and isinstance(pg["avgMs"], int)
    assert next(x for x in st["connections"] if x["key"] == "llm")["state"] == "err"      # 키 없음 → err
    s = c.put("/api/settings", json={"google": {"autoSync": True, "connected": True}}).json()["data"]
    assert s["google"]["autoSync"] is True and s["google"]["connected"] is False


def test_suggest_found_even_if_model_changes_punctuation_or_kind_name():
    raw = [{"kind": "제안", "from": "어떤 일이든 열심히 하겠습니다", "reason": "근거 없는 다짐이에요."},   # 마침표 빠짐 · 한국어 종류
           {"kind": "suggest", "from": "저는 민원 응대를 할수 있어요", "reason": "앞 12자로 찾아 그 문장 끝까지"},
           {"kind": "suggest", "from": "전혀 없는 문장입니다", "reason": "버려져야 함"}]
    items = validate(TEXT, raw)
    targets = [i["target"] for i in items]
    assert targets == ["저는 민원 응대를 할수 있습니다.", "어떤 일이든 열심히 하겠습니다"]
    assert all(TEXT[i["start"]:i["end"]] == i["target"] for i in items)


def test_bullets_skip_headings_and_notes():
    from app.tools.keywords import _bullets
    pref = ("※ 취업지원(보훈) 대상자는 관계법령에 따라 우대함\n\n<직무별 우대사항>\n(1) 출발보조\n- TRP 자격 또는 말조련사 소지자\n"
            "(2) 불법경마단속\n- 해당사항 없음\n(4) 전산시스템개발(휴직대체)\n- Oracle 관련 자격증 소지자\n- IT 전문교육과정 수료자")
    assert _bullets(pref) == ["TRP 자격 또는 말조련사 소지자", "Oracle 관련 자격증 소지자", "IT 전문교육과정 수료자"]


def test_structured_schemas_have_no_free_dict():
    """GMS(OpenAI) 구조화 출력은 칸이 정해지지 않은 dict 를 거부한다 — 11/19 Talent · Interview 400 오류."""
    from app.agent.gms_llm import Keywords, Plan, Text
    from app.logging_agent.summarizer import Summary

    def free_objects(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" not in node:
                yield node
            for v in node.values():
                yield from free_objects(v)
        elif isinstance(node, list):
            for v in node:
                yield from free_objects(v)

    for schema in (Plan, Keywords, Text, Summary, Findings, Talent, Interview):
        assert not list(free_objects(schema.model_json_schema())), schema.__name__


def test_dropped_reasons_reported():
    llm = FakeReviewLLM(Findings(items=[F("spelling", "없는 말", "있는 말"), F("suggest", "어떤 일이든", "", "")]))
    d = registry.call("review_resume", {"text": TEXT}, llm=llm)["data"]
    whys = {x["why"] for x in d["droppedDetail"]}
    assert "본문에 없는 말" in whys and d["droppedDetail"]


def test_talent_src_name_variants_and_fallback():
    llm = FakeStructuredLLM({Talent: Talent(items=[{"text": "Oracle 관련 자격증", "src": "우대 사항"},      # 출처 이름이 조금 다름
                                                     {"text": "데이터 표준", "src": "직무기술서(태도)"}])})
    r = registry.call("extract_talent_keywords", {"preference": "- Oracle 관련 자격증 소지자",
                                                  "attitudes": ["데이터 표준을 준수하려는 의지"]}, llm=llm)
    assert r["data"]["wanted"] == [{"text": "Oracle 관련 자격증", "src": "우대사항"}, {"text": "데이터 표준", "src": "직무기술서 태도"}]
    none = FakeStructuredLLM({Talent: Talent(items=[{"text": "리더십", "src": "우대사항"}])})          # 모두 버려지면 대역
    r = registry.call("extract_talent_keywords", {"preference": "- Oracle 관련 자격증 소지자"}, llm=none)
    assert r["data"]["wanted"] == [{"text": "Oracle 관련 자격증 소지자", "src": "우대사항"}]


def test_talent_prompt_has_focus():
    class Spy(FakeStructuredLLM):
        def structured(self, schema, prompt):
            self.prompt = prompt
            return None
    spy = Spy({})
    registry.call("extract_talent_keywords", {"focus": ["정보통신", "전산"], "preference": "- 전산 관련 자격"}, llm=spy)
    assert "[내 직무 · 키워드] 정보통신, 전산" in spy.prompt and "내 직무와 관련된" in spy.prompt
