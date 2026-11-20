"""자소서 검토 Tool — review_resume (로컬 Tool: 외부 API 없이 LLM + 코드 검증).

맞춤법·띄어쓰기(빨간 줄) + 제안(노란 줄).
- 공식 무료 맞춤법 API 가 없어서(11/19 확인) 모델이 찾고 **코드가 검증**한다.
    ① from 이 본문에 **그대로 있어야** 한다 (없으면 지어낸 지적 → 버림)
    ② 맞춤법·띄어쓰기는 from ≠ to, 띄어쓰기는 공백만 다른지 확인 (아니면 맞춤법으로 바꿈)
    ③ 위치(start · end)는 모델이 아니라 코드가 계산
    ④ 같은 곳 중복 · 겹침 제거, 제안은 최대 5개
- 모델이 없거나 실패해도 **자주 틀리는 표현 규칙표**(RULES)로 맞춤법은 잡는다 (대역).
- 제안은 공고 응시자격·우대사항 · 기관 사업 · 직무 역량(원문)을 근거로 넘긴다 — 근거 없는 조언을 줄이려고.
"""
import re

from pydantic import BaseModel, Field, field_validator

from app.core.responses import ok
from app.tools.registry import tool

SOURCE = "자소서 검토 (LLM 제안 + 코드 검증, 맞춤법은 참고용)"
MAX_SUGGEST = 5
LABEL = {"spelling": "맞춤법", "spacing": "띄어쓰기", "suggest": "제안"}

# 자주 틀리는 표현 (틀린 말 → 고친 말). 모델이 없을 때도 이것만큼은 잡는다. 단어 경계를 보고 바꾼다.
RULES: list[tuple[str, str, str]] = [
    (r"되요", "돼요", "spelling"), (r"되서", "돼서", "spelling"), (r"됬", "됐", "spelling"),
    (r"안되요", "안 돼요", "spelling"), (r"몇일", "며칠", "spelling"), (r"어떻해", "어떡해", "spelling"),
    (r"할께요", "할게요", "spelling"), (r"할께", "할게", "spelling"), (r"웬지", "왠지", "spelling"),
    (r"금새", "금세", "spelling"), (r"오랫만", "오랜만", "spelling"), (r"역활", "역할", "spelling"),
    (r"희안", "희한", "spelling"), (r"설겆이", "설거지", "spelling"), (r"구지", "굳이", "spelling"),
    (r"할수", "할 수", "spacing"), (r"될수", "될 수", "spacing"), (r"볼수", "볼 수", "spacing"),
    (r"할때", "할 때", "spacing"), (r"그런데도불구하고", "그런데도 불구하고", "spacing"),
    (r"수있", "수 있", "spacing"), (r"수없", "수 없", "spacing"),
]


# 막연한 다짐 · 상투어 → 제안 (근거·사례로 바꾸라는 뜻). 모델이 제안을 안 줘도 이것만큼은 노란 줄로.
VAGUE: list[tuple[str, str]] = [
    (r"[^.!?\n]*(열심히 하겠습니다|최선을 다하겠습니다|노력하겠습니다)[.!?]?",
     "다짐만 있고 근거가 없어요. 직무 역량이나 기관 사업 하나를 골라 구체적인 계획으로 바꿔 보세요."),
    (r"[^.!?\n]*(어떤 일이든|무슨 일이든)[^.!?\n]*[.!?]?",
     "'어떤 일이든'은 직무가 드러나지 않아요. 지원 직무의 실제 업무로 바꿔 보세요."),
    (r"[^.!?\n]*(꼭 도움이 되|많은 도움이 되)[^.!?\n]*[.!?]?",
     "어떤 도움인지 드러나지 않아요. 경험에서 얻은 결과(숫자·변화)로 바꿔 보세요."),
]


class Context(BaseModel):
    question: str = ""                 # 문항 제목 (예: 지원동기)
    qualification: str = ""
    preference: str = ""
    businesses: list[str] = Field(default_factory=list)      # 기관 사업 이름 (Tool 결과)
    competencies: list[str] = Field(default_factory=list)    # 능력단위 · 지식·기술 문구 (원문)


class ReviewResumeInput(BaseModel):
    text: str = Field(description="검토할 자소서 문항 본문", min_length=1, max_length=5000)
    limit: int | None = Field(None, description="글자 수 제한 (넘으면 제안으로 알림)")
    context: Context = Field(default_factory=Context)

    @field_validator("text")
    @classmethod
    def _t(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("본문이 비어 있어요.")
        return v


# ── 모델이 채울 양식 ──
class Finding(BaseModel):
    kind: str = Field(description="spelling(맞춤법) · spacing(띄어쓰기) · suggest(제안) 중 하나")
    from_: str = Field(alias="from", description="본문에서 그대로 복사한 부분 (한 글자도 바꾸지 말 것). 제안이면 가리키는 문장 일부")
    to: str = Field("", description="맞춤법·띄어쓰기면 고친 말. 제안이면 비움")
    reason: str = Field("", description="왜 고치는지 / 제안 내용 (한 문장, 해요체)")

    model_config = {"populate_by_name": True}


class Findings(BaseModel):
    items: list[Finding] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list, description="이 글에서 드러나는 지원자의 경험·역량 키워드 3개 이내 (본문 표현 그대로)")


def rule_findings(text: str) -> list[dict]:
    out = []
    for pat, advice in VAGUE:
        for m in re.finditer(pat, text):
            out.append({"kind": "suggest", "from": m.group(0).strip(), "to": "", "reason": advice, "rule": True})
    for pat, to, kind in RULES:
        for m in re.finditer(pat, text):
            out.append({"kind": kind, "from": m.group(0), "to": to, "reason": f"'{m.group(0)}'은(는) '{to}'로 써요."})
    return out


KIND_ALIAS = {"맞춤법": "spelling", "띄어쓰기": "spacing", "제안": "suggest", "suggestion": "suggest", "typo": "spelling"}


def _locate_suggest(text: str, frm: str) -> tuple[int, str]:
    """제안이 가리키는 문장 찾기 — 그대로 → 끝 문장부호 뺀 것 → 앞 12자로 찾아 그 문장 끝까지.
    맞춤법·띄어쓰기는 이렇게 느슨하게 찾지 않는다 (글자 하나가 중요하므로)."""
    for cand in (frm, frm.rstrip(" .!?。")):
        if cand and (i := text.find(cand)) >= 0:
            return i, cand
    head = frm[:12]
    if len(head) >= 6 and (i := text.find(head)) >= 0:
        m = re.search(r"[.!?。]|\n", text[i:])
        end = i + (m.end() if m else len(text) - i)
        return i, text[i:end].strip()
    return -1, frm


def validate(text: str, raw: list[dict], why: list[dict] | None = None) -> list[dict]:
    """모델 · 규칙표가 낸 지적을 코드로 검증하고 위치를 붙인다. why 에 버린 이유를 모은다."""
    why = why if why is not None else []
    drop = lambda f, reason: why.append({"kind": f.get("kind"), "from": (f.get("from") or "")[:40], "why": reason})
    taken: dict[str, list[tuple[int, int]]] = {"fix": [], "suggest": []}   # 맞춤법끼리 · 제안끼리만 겹침 검사
    out, n_suggest = [], 0
    # 맞춤법·띄어쓰기를 먼저 자리 잡게 (제안보다 우선)
    for f in sorted(raw, key=lambda f: KIND_ALIAS.get(f.get("kind"), f.get("kind")) == "suggest"):
        kind = KIND_ALIAS.get(f.get("kind"), f.get("kind"))
        frm = (f.get("from") or "").strip() if kind == "suggest" else (f.get("from") or "")
        to = f.get("to") or ""
        if kind not in LABEL or not frm:
            drop(f, "종류 · 대상 없음")
            continue
        if kind == "suggest":
            start, frm = _locate_suggest(text, frm)
        else:
            start = text.find(frm)
        if start < 0:                                 # ① 본문에 없는 말 → 지어낸 지적
            drop(f, "본문에 없는 말")
            continue
        if kind != "suggest":
            if frm == to or not to:                   # ② 고칠 게 없음
                drop(f, "고칠 게 없음")
                continue
            if kind == "spacing" and frm.replace(" ", "") != to.replace(" ", ""):
                kind = "spelling"                     # 공백 말고도 바뀌었으면 맞춤법
        else:
            f = f | {"reason": (f.get("reason") or "").strip() or (f.get("to") or "").strip()}   # 모델이 제안을 to 칸에 쓴 경우
            if n_suggest >= MAX_SUGGEST or not f["reason"]:
                drop(f, "제안 개수 초과" if f["reason"] else "제안 내용 없음")
                continue
        # 같은 자리가 이미 잡혔으면 다음 위치를 찾는다 (제안 문장 안에 맞춤법 오류가 있는 건 괜찮다)
        group = taken["suggest" if kind == "suggest" else "fix"]
        while any(s < start + len(frm) and start < e for s, e in group):
            start = text.find(frm, start + 1)
            if start < 0:
                break
        if start < 0:
            drop(f, "이미 같은 자리를 지적함")
            continue
        end = start + len(frm)                        # ③ 위치는 코드가
        group.append((start, end))
        item = {"id": len(out) + 1, "kind": kind, "label": LABEL[kind], "start": start, "end": end, "applied": False}
        if kind == "suggest":
            item |= {"target": frm, "text": f["reason"].strip()}
            n_suggest += 1
        else:
            item |= {"from": frm, "to": to, "reason": (f.get("reason") or "").strip()}
        out.append(item)
    out.sort(key=lambda x: x["start"])
    for i, x in enumerate(out, 1):
        x["id"] = i
    return out


def prompt_of(p: "ReviewResumeInput") -> str:
    c = p.context
    # 본문을 맨 앞 · 태그로 감싼다 — 11/19 GMS 가 [문항] · [응시자격] 같은 근거 칸을 본문으로 착각해 지적함
    return f"""너는 공공기관 자기소개서 첨삭가다. <본문> 안의 글만 검토해 items 를 채워라.
<본문>
{p.text}
</본문>

규칙
1) spelling · spacing: 맞춤법·띄어쓰기 오류만. from 은 <본문>에서 **그대로 복사**(한 글자도 바꾸지 말 것), to 는 고친 말.
   확실하지 않으면 넣지 않는다. 문체·어순 취향은 오류가 아니다. 아래 <근거>의 글은 절대 지적하지 않는다.
2) suggest: 내용 제안 **2~4개는 꼭** (최대 {MAX_SUGGEST}개). kind 는 영어 그대로 "suggest".
   from 은 가리키는 <본문> 문장 일부(그대로 복사), reason 에 제안 한 문장(해요체).
   <근거>(공고·기관 사업·직무 역량)와 본문을 이어 보라는 제안을 우선한다. 근거에 없는 기관 사업·수치를 지어내지 않는다.
3) keywords: 본문에 드러난 지원자의 경험·역량 3개 이내 (본문 표현 그대로).

<근거>
문항: {c.question or '—'}
응시자격: {c.qualification[:600] or '—'}
우대사항: {c.preference[:400] or '—'}
기관 사업: {', '.join(c.businesses[:6]) or '—'}
직무 역량(고용24 원문): {', '.join(c.competencies[:10]) or '—'}
</근거>"""


@tool(
    name="review_resume",
    requirement="추가 기능 (자소서 검토)",
    input_model=ReviewResumeInput,
    description="""
자소서 문항 본문의 맞춤법·띄어쓰기 오류와 내용 제안이 필요할 때 사용한다.
공고 응시자격·우대사항, 기관 사업, 직무 역량을 context 로 넣으면 제안이 공고에 맞춰진다.
공고를 찾거나 기관 정보를 조회할 때는 쓰지 않는다.
""",
)
def review_resume(p: ReviewResumeInput, *, llm=None, client=None) -> dict:
    raw = rule_findings(p.text)
    keywords: list[str] = []
    notes: list[str] = []
    used_model = False
    if llm is not None and hasattr(llm, "review"):
        found = llm.review(Findings, prompt_of(p))
        if found is not None:
            used_model = True
            raw += [{"kind": f.kind, "from": f.from_, "to": f.to, "reason": f.reason} for f in found.items]
            keywords = [k.strip() for k in found.keywords if k.strip() and k.strip() in p.text][:3]   # 본문에 있는 말만
    if not used_model:
        notes.append("모델 없이 규칙표로만 검토했어요 (자주 틀리는 표현 · 막연한 다짐).")
    why: list[dict] = []
    items = validate(p.text, raw, why)
    chars = len(p.text)
    if p.limit and chars > p.limit:
        items.append({"id": len(items) + 1, "kind": "suggest", "label": "제안", "start": 0, "end": 0, "applied": False,
                      "target": "", "text": f"{chars}자로 제한({p.limit}자)을 {chars - p.limit}자 넘었어요."})
    return ok(
        {"items": items, "keywords": keywords, "droppedDetail": why[:8],
         "stats": {"chars": chars, "limit": p.limit, "fix": sum(i["kind"] != "suggest" for i in items),
                   "suggest": sum(i["kind"] == "suggest" for i in items)}},
        source=SOURCE, note=notes or None, model=used_model, dropped=len(why),   # 검증에서 버린 지적 수
    )