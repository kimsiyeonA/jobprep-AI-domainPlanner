"""인재상 키워드 · 면접 키워드 Tool (로컬 Tool — LLM + 코드 검증).

공통 규칙: 키워드마다 출처(src)를 붙이고, **그 출처 글에 실제로 들어 있는 말만** 남긴다 (공백 무시 부분일치).
  → 모델이 그럴듯한 키워드를 지어내도 코드가 버린다. 직무기술서(고용24) 문구는 원문 그대로라 이용 조건에도 맞다.
모델이 없거나 실패하면 출처 글에서 코드로 뽑는다 (대역).
"""
import re

from pydantic import BaseModel, Field

from app.core.responses import ok
from app.tools.registry import tool


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "").lower()


def _in(text: str, source: str) -> bool:
    return bool(text) and _norm(text) in _norm(source)


def _match_src(text: str, src_name: str, sources: dict[str, str]) -> str | None:
    """모델이 쓴 출처 이름이 조금 달라도('직무기술서(태도)' 등) 맞추고, 그래도 안 맞으면 말이 실제로 들어 있는 출처로."""
    name = src_name.replace(" ", "")
    for key in sources:
        if key.replace(" ", "") == name:
            return key if _in(text, sources[key]) else None
    hint = {"우대": "우대사항", "자격": "응시자격", "태도": "직무기술서 태도", "기술": "직무기술서 기술",
            "자소서": "자소서", "사업": "기관 사업", "직무": "직무기술서"}
    for w, key in hint.items():
        if w in name and key in sources and _in(text, sources[key]):
            return key
    return next((k for k, v in sources.items() if _in(text, v)), None)


def _bullets(text: str, max_len: int = 28) -> list[str]:
    """'- 정보처리기사 소지자' 같은 **글머리표 줄**만 짧게 꺼낸다.
    제목 줄('<직무별 우대사항>', '(1) 출발보조', '[공통]'), '※' 안내 줄, '해당사항 없음'은 뺀다 (11/19 한국마사회)."""
    out = []
    for raw in re.split(r"[\r\n]+", text or ""):
        line = raw.strip()
        if not re.match(r"^[-–ㅇ○•·▶]\s*", line):
            continue
        line = re.sub(r"^[-–ㅇ○•·▶]\s*", "", line).strip()
        if line.startswith(("※", "<", "[", "(")) or "해당사항 없음" in line or "해당없음" in line:
            continue
        if 3 <= len(line) <= max_len and line not in out:
            out.append(line)
    return out


# ── 인재상 키워드 (10-2) ──────────────────────

class TalentInput(BaseModel):
    title: str = ""
    focus: list[str] = Field(default_factory=list,
                             description="내 직무 · 키워드 (예: ['정보통신', '전산']). 한 공고에 직무가 여러 개면 이와 관련된 우대사항만")
    qualification: str = ""
    preference: str = ""
    attitudes: list[str] = Field(default_factory=list, description="직무기술서 태도 (고용24 원문)")
    skills: list[str] = Field(default_factory=list, description="직무기술서 기술 (고용24 원문)")


class TalentItem(BaseModel):
    text: str = Field(description="짧은 키워드 (출처 글에 있는 말 그대로, 2~15자)")
    src: str = Field(description="'우대사항' · '응시자격' · '직무기술서 태도' · '직무기술서 기술' 중 하나")


class Talent(BaseModel):
    """GMS(OpenAI) 구조화 출력은 dict 칸을 받지 않는다 (11/19 400 오류) → 칸을 모두 정해 둔 모델로."""
    items: list[TalentItem] = Field(description="6개 이내")


def talent_sources(p: TalentInput) -> dict[str, str]:
    return {"우대사항": p.preference, "응시자격": p.qualification,
            "직무기술서 태도": "\n".join(p.attitudes), "직무기술서 기술": "\n".join(p.skills)}


@tool(
    name="extract_talent_keywords",
    requirement="추가 기능 (인재상 키워드)",
    input_model=TalentInput,
    description="공고가 원하는 인재상 키워드(우대사항·응시자격·직무기술서 원문에서)가 필요할 때 사용한다. 자소서 검토에는 review_resume.",
)
def extract_talent_keywords(p: TalentInput, *, llm=None, client=None) -> dict:
    src = talent_sources(p)
    picked: list[dict] = []
    used_model = False
    if llm is not None and hasattr(llm, "structured"):
        out = llm.structured(Talent, f"""공고가 원하는 인재상 키워드를 6개 이내로 뽑아라.
각 키워드는 아래 출처 글에 **실제로 있는 말 그대로** 짧게 (2~15자). 출처 이름을 src 에 적는다. 없는 말을 만들지 마라.
공고 하나에 여러 직무(예: 출발보조 · 아나운서 · 전산시스템개발)가 있으면 **내 직무와 관련된 직무의 우대사항만** 고른다.
[내 직무 · 키워드] {', '.join(p.focus) or '—'}
[공고] {p.title}
[우대사항] {p.preference[:800]}
[응시자격] {p.qualification[:800]}
[직무기술서 태도] {', '.join(p.attitudes[:8])}
[직무기술서 기술] {', '.join(p.skills[:8])}""")
        if out is not None:
            used_model = True
            picked = [{"text": x.text.strip(), "src": x.src.strip()} for x in out.items]
    if not used_model:      # 대역: 출처 글에서 코드로
        picked = ([{"text": t, "src": "우대사항"} for t in _bullets(p.preference)[:3]]
                  + [{"text": t, "src": "직무기술서 태도"} for t in p.attitudes[:2]]
                  + [{"text": t, "src": "직무기술서 기술"} for t in p.skills[:1]])
    def keep(items):
        out, seen = [], set()
        for x in items:
            key = _match_src(x["text"], x["src"], src)                      # 출처 글에 있는 말만
            if key and _norm(x["text"]) not in seen:
                out.append({"text": x["text"], "src": key})
                seen.add(_norm(x["text"]))
        return out

    wanted = keep(picked)
    if not wanted:                    # 모델 키워드가 모두 버려지면 출처 글에서 코드로 (빈 화면 대신)
        picked_fallback = ([{"text": t, "src": "우대사항"} for t in _bullets(p.preference)[:3]]
                           + [{"text": t, "src": "직무기술서 태도"} for t in p.attitudes[:2]]
                           + [{"text": t, "src": "직무기술서 기술"} for t in p.skills[:1]])
        wanted = keep(picked_fallback)
    return ok({"wanted": wanted[:6]}, source="공고 우대사항 · 응시자격 · 고용24 표준직무기술서(원문)",
              model=used_model, dropped=len(picked) - len(wanted))


# ── 면접 키워드 · 예상 질문 (12) ──────────────

class InterviewInput(BaseModel):
    resume_text: str = Field(min_length=1, description="제출 완료한 자소서 전체 본문")
    inst_name: str = ""
    businesses: list[str] = Field(default_factory=list)
    competencies: list[str] = Field(default_factory=list, description="직무기술서 지식·기술·태도 (원문)")
    avoid: list[str] = Field(default_factory=list, description="[다시 뽑기] 이전에 뽑은 키워드 — 가능하면 다른 것으로")


class InterviewKeyword(BaseModel):
    text: str = Field(description="출처 글에 있는 말 그대로 (2~15자)")
    src: str = Field(description="'자소서' · '기관 사업' · '직무기술서' 중 하나")


class InterviewQuestion(BaseModel):
    q: str = Field(description="예상 질문 (면접관 말투)")
    hint: str = Field(description="keywords 중 하나의 text")


class Interview(BaseModel):
    keywords: list[InterviewKeyword] = Field(description="6개 이내")
    questions: list[InterviewQuestion] = Field(description="6개 이내")


@tool(
    name="extract_interview_keywords",
    requirement="추가 기능 (면접 키워드)",
    input_model=InterviewInput,
    description="자소서를 제출 완료한 뒤 면접 준비용 키워드와 예상 질문이 필요할 때 사용한다. 제출 전에는 쓰지 않는다.",
)
def extract_interview_keywords(p: InterviewInput, *, llm=None, client=None) -> dict:
    src = {"자소서": p.resume_text, "기관 사업": "\n".join(p.businesses), "직무기술서": "\n".join(p.competencies)}
    kws: list[dict] = []
    qs: list[dict] = []
    used_model = False
    if llm is not None and hasattr(llm, "structured"):
        out = llm.structured(Interview, f"""공공기관 면접 준비를 돕는다. 아래 자료로 면접 키워드 6개 이내와 예상 질문 6개 이내를 만들어라.
키워드 text 는 출처 글에 있는 말 그대로(3~15자). **자소서 경험 2~3개 · 기관 사업 1~2개 · 직무기술서 1~2개**로 고르게.
'물리적' 같은 한 단어 대신 뜻이 통하는 말로. 질문의 hint 는 키워드 중 하나. 자료에 없는 경험·수치를 만들지 마라.
{('[이미 뽑은 키워드 — 이번에는 되도록 다른 키워드 · 다른 질문으로] ' + ', '.join(p.avoid)) if p.avoid else ''}
[기관] {p.inst_name}
[기관 사업] {', '.join(p.businesses[:8]) or '—'}
[직무기술서] {', '.join(p.competencies[:10]) or '—'}
[자소서]
{p.resume_text[:3000]}""")
        if out is not None:
            used_model = True
            kws = [{"text": x.text.strip(), "src": x.src.strip()} for x in out.keywords]
            qs = [{"q": x.q.strip(), "hint": x.hint.strip()} for x in out.questions]
    keywords, seen, per_src = [], set(), {}
    for x in kws:
        key = _match_src(x["text"], x["src"], src)
        if not key or _norm(x["text"]) in seen or len(_norm(x["text"])) < 3:
            continue
        if key == "직무기술서" and per_src.get(key, 0) >= 2:   # 직무기술서 단어만 잔뜩 나오지 않게 (11/19 '물리적' '기술적')
            continue
        keywords.append({"text": x["text"], "src": key})
        seen.add(_norm(x["text"]))
        per_src[key] = per_src.get(key, 0) + 1
    if p.avoid and keywords and all(_norm(k["text"]) in {_norm(a) for a in p.avoid} for k in keywords):
        keywords = []           # 다시 뽑았는데 전부 이전과 같으면 아래 대역에서 다른 것으로
    if not keywords:        # 대역 (또는 모델 키워드가 모두 버려짐) — 다시 뽑기면 이전 것을 건너뛰고 다음 것
        avoid = {_norm(a) for a in p.avoid}
        biz = [b for b in p.businesses if _norm(b) not in avoid] or p.businesses
        comp = [c for c in p.competencies if _norm(c) not in avoid] or p.competencies
        keywords = ([{"text": b, "src": "기관 사업"} for b in biz[:2]] + [{"text": c, "src": "직무기술서"} for c in comp[:2]])
    hints = {k["text"] for k in keywords}
    questions = [q for q in qs if q["q"] and q["hint"] in hints][:6]
    if not questions:
        questions = [{"q": f"'{k['text']}' 관련 경험이나, 입사 후 기여할 수 있는 점은 무엇인가요?", "hint": k["text"]}
                     for k in keywords[:4]]
        questions.append({"q": "입사 후 첫 3개월 동안 이루고 싶은 목표는 무엇인가요?", "hint": "입사 후 포부"})
    questions = [q | {"id": i, "done": False, "memo": ""} for i, q in enumerate(questions, 1)]
    return ok({"keywords": keywords[:6], "questions": questions},
              source="제출한 자소서 · 기관 사업정보 · 고용24 표준직무기술서", model=used_model)
