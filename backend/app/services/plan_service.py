"""지원 계획 — 날짜 계산 · 겹침 검사는 코드 (Agent 는 근거를 모으고 설명만).

규칙 (11/19 확정)
  제출         = 마감 − 1일   (마감 당일 접수 몰림 · 오류를 피한다)
  맞춤법·제안   = 마감 − 3 ~ 마감 − 2
  초안         = 문항 수 + 1일 (문항당 하루 + 여유 하루), 검토 전날까지
  오늘보다 앞이면 오늘부터. 다른 계획의 자소서 기간 · Google 일정과 겹치면 이유에 적는다.
"""
from datetime import date, timedelta

from app.db import store


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _s(d: date) -> str:
    return d.isoformat()


def _md(s: str) -> str:
    return f"{int(s[5:7])}/{int(s[8:10])}"


def _step(name: str, start: date, end: date) -> dict:
    return {"id": store.next_id("step"), "name": name, "start": _s(start), "end": _s(max(start, end)),
            "state": "예정", "synced": False}


def draft(posting: dict, today: date | None = None) -> dict:
    """계획 초안 (저장 전) — 공고·기관 확인 · 자소서 초안 · 서류 제출."""
    today = today or date.fromisoformat(store.today())
    dl = _d(posting["deadline"]) if posting.get("deadline") else today + timedelta(days=14)
    left = (dl - today).days
    return {
        "postingId": posting["id"], "org": posting["org"], "title": posting["title"], "deadline": _s(dl),
        "status": "준비 중", "memo": "",
        "steps": [
            _step("공고·기관 확인", today, today),
            _step("자소서 초안", today + timedelta(days=1), today + timedelta(days=max(1, left // 2))),
            _step("서류 제출", dl - timedelta(days=1), dl - timedelta(days=1)),
        ],
    }


def overlaps(a_start: str, a_end: str, b_start: str, b_end: str) -> bool:
    return a_start <= b_end and b_start <= a_end


def find_overlaps(plan: dict, others: list[dict]) -> list[dict]:
    """F3015 — 같은 날짜에 겹치는 다른 계획의 단계 (저장은 막지 않고 저장 결과와 함께 알린다).

    완료한 단계는 보지 않는다. 반환 [{planId, org, mine, other, start, end}] — 겹치는 기간은 둘의 교집합.
    """
    out = []
    mine = [st for st in plan.get("steps", []) if st.get("start") and st.get("state") != "완료"]
    for o in others:
        if o.get("id") == plan.get("id"):
            continue
        for a in mine:
            for b in o.get("steps", []):
                if b.get("start") and b.get("state") != "완료" and overlaps(a["start"], a.get("end") or a["start"], b["start"], b.get("end") or b["start"]):
                    out.append({"planId": o["id"], "org": o.get("org", ""), "mine": a["name"], "other": b["name"],
                                "start": max(a["start"], b["start"]), "end": min(a.get("end") or a["start"], b.get("end") or b["start"])})
    return out


def suggest(posting: dict, items: int, other_plans: list[dict], google_events: list[dict] | None = None,
            today: date | None = None) -> dict:
    """Agent 일정 제안 (07). 반환 {steps, reasons, evidence} — 저장은 사용자가 [이대로 적용] 해야."""
    today = today or date.fromisoformat(store.today())
    if not posting.get("deadline"):
        return {"steps": [], "reasons": ["마감일이 없는 공고라 거꾸로 계산할 수 없어요. 마감일을 넣어 주세요."], "evidence": {}}
    dl = _d(posting["deadline"])
    reasons: list[str] = []
    submit = dl - timedelta(days=1)
    if submit < today:
        submit = today
        reasons.append("마감이 내일이거나 오늘이라 오늘 바로 제출하는 일정이에요.")
    else:
        reasons.append(f"마감 {_md(_s(dl))} 하루 전({_md(_s(submit))})에 제출 — 마감 당일 접수 몰림·오류를 피해요.")
    review_start, review_end = dl - timedelta(days=3), dl - timedelta(days=2)
    draft_end = dl - timedelta(days=4)
    n = max(1, items)
    draft_start = draft_end - timedelta(days=n + 1)
    if review_start < today:
        review_start = review_end = max(today, submit - timedelta(days=1))
        reasons.append("검토 기간이 짧아 제출 전날 하루에 몰았어요.")
    else:
        reasons.append("제출 전 2일은 맞춤법·제안 반영과 최종 확인에 써요.")
    if draft_end < today:
        draft_start = draft_end = today
        reasons.append("남은 기간이 짧아 초안을 오늘 하루에 써야 해요.")
    elif draft_start < today:
        draft_start = today
        reasons.append(f"문항 {n}개인데 남은 기간이 짧아 오늘부터 초안을 시작해요.")
    else:
        reasons.append(f"문항 {n}개 → 초안에 {n + 1}일 (문항당 하루 + 여유 하루).")

    # 다른 계획의 자소서 기간과 겹치는지 (코드 계산)
    clash = []
    for plan in other_plans:
        for st in plan.get("steps", []):
            if any(w in st["name"] for w in ("자소서", "초안")) and overlaps(_s(draft_start), _s(draft_end), st["start"], st["end"]):
                clash.append(f"{plan.get('org', '다른 계획')} 자소서({_md(st['start'])}~{_md(st['end'])})")
    if clash:
        reasons.append(f"{', '.join(clash)}와 겹쳐요. 마감이 먼저인 쪽을 오전, 다른 쪽을 오후로 나누는 걸 권해요.")
    g = [e for e in (google_events or []) if _s(draft_start) <= e["date"] <= _s(submit)]
    if g:
        label = lambda e: "할 일" if e.get("kind") == "todo" else "Google 일정"       # list_schedule 결과 (구현체마다 출처)
        reasons.append(f"{', '.join(label(e) + ' ' + _md(e['date']) + ' ' + e['title'] for e in g)} — 그날은 분량을 줄이세요.")

    check_day = today if today < draft_start else draft_start     # 공고·기관 확인은 오늘 바로 (초안 전에)
    if check_day < draft_start:
        reasons.append("공고·기관 확인은 오늘 바로 하고, 초안 전 남는 날은 여유로 둬요.")
    steps = [
        _step("공고·기관 확인", check_day, check_day),
        _step("자소서 초안", draft_start, draft_end),
        _step("맞춤법·제안 반영", review_start, review_end),
        _step("서류 제출", submit, submit),
    ]
    return {"steps": steps, "reasons": reasons,
            "evidence": {"deadline": _s(dl), "items": n, "otherPlans": len(other_plans), "clashes": clash,
                         "googleEvents": len(g)}}


def ics(plan: dict) -> str:
    """일정 내보내기 (.ics) — Google 연결 없이도 캘린더 앱에 넣을 수 있게."""
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//job-planner//KR", "CALSCALE:GREGORIAN"]
    for st in plan.get("steps", []):
        end = _d(st["end"]) + timedelta(days=1)                  # 종일 일정은 끝 다음 날로
        lines += ["BEGIN:VEVENT", f"UID:plan{plan['id']}-step{st['id']}@job-planner",
                  f"DTSTART;VALUE=DATE:{st['start'].replace('-', '')}", f"DTEND;VALUE=DATE:{end.strftime('%Y%m%d')}",
                  f"SUMMARY:[{plan.get('org', '')}] {st['name']}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
