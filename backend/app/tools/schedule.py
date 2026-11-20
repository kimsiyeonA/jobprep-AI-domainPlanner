"""일정 Tool (F3023 심화) — `list_schedule` · `register_schedule`.

입출력 형식을 먼저 정하고(아래 두 입력 모델 · `_event`), 구현체를 둘 둔다. **어느 구현체든 형식은 같다.**
  - LocalCalendar  : 이 서버의 저장소 (사용자별 `calendar` 기록 + 할 일). Google 없이 먼저 동작 확인.
  - GoogleCalendar : services/google_calendar.py (Google Calendar API v3).
구현체 고르기: deps["provider"] ('local' | 'google') > 설정 CALENDAR_PROVIDER ('auto' 기본) — auto 는 연결돼 있으면 Google.

register_schedule 은 **계획 id 하나만** 받는다. 제목 · 날짜는 서버가 저장소의 계획에서 읽는다 (모델이 지어내지 않게).
list_schedule 이 준 일정은 일정 제안(plans/suggest)의 겹침 판단에 쓰인다 (제약 적합성 반영).
"""
from __future__ import annotations

from datetime import date, timedelta

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.config import get_settings
from app.core.responses import ErrorCode, fail, ok
from app.db import store
from app.tools.registry import tool

KIND = "calendar"                 # 로컬 구현체가 쓰는 저장소 종류 (사용자별)


# ── 입력 형식 ──────────────────────────────────────────

class ListScheduleInput(BaseModel):
    start: str = Field(description="조회 시작일 YYYY-MM-DD (포함)")
    end: str = Field(description="조회 끝일 YYYY-MM-DD (포함 안 함). 시작일보다 뒤, 최대 100일")
    exclude_plan_id: int | None = Field(None, description="이 계획이 등록한 일정은 뺀다 (그 계획의 일정을 다시 짤 때)")

    @field_validator("start", "end")
    @classmethod
    def _ymd(cls, v: str) -> str:
        try:
            return date.fromisoformat(v).isoformat()
        except ValueError:
            raise ValueError("YYYY-MM-DD 형식이어야 해요") from None

    @model_validator(mode="after")
    def _range(self):
        a, b = date.fromisoformat(self.start), date.fromisoformat(self.end)
        if not a < b <= a + timedelta(days=100):
            raise ValueError("end 는 start 보다 뒤, 100일 이내여야 해요")
        return self


class RegisterScheduleInput(BaseModel):
    plan_id: int = Field(description="저장된 지원 계획의 id. 제목 · 날짜는 서버가 계획에서 읽는다")


# ── 출력 형식 (구현체 공통) ─────────────────────────────

def _event(d: str, title: str, source: str, kind: str, plan_id: int | None = None, end: str | None = None) -> dict:
    """일정 한 건: {date, end, title, source: local|google, kind: plan|todo|google, planId}"""
    return {"date": d, "end": end or d, "title": title, "source": source, "kind": kind, "planId": plan_id}


def _plan_events(plan: dict) -> list[dict]:
    """계획 → 일정 목록 (두 구현체가 같은 규칙으로 만든다: 단계마다 하나 + 마감)."""
    org = plan.get("org", "")
    out = [_event(s["start"], f"[취준] {org} · {s['name']}", "local", "plan", plan["id"], s.get("end"))
           for s in plan.get("steps", []) if s.get("start")]
    if plan.get("deadline"):
        out.append(_event(plan["deadline"], f"[취준] ◆ {org} 마감", "local", "plan", plan["id"]))
    return out


# ── 구현체 ──────────────────────────────────────────────

class LocalCalendar:
    name = "local"

    def register(self, plan: dict) -> list[dict]:
        events = _plan_events(plan)
        store.put(KIND, f"plan-{plan['id']}", {"planId": plan["id"], "events": events, "at": store.now_text()})
        return events

    def list(self, start: str, end: str, exclude_plan_id: int | None) -> list[dict]:
        out = []
        for rec in store.list_(KIND):
            if rec.get("planId") == exclude_plan_id or not store.get("plan", rec.get("planId")):
                continue                                  # 지운 계획의 일정은 보이지 않게
            out += [e for e in rec.get("events", []) if e["date"] < end and e["end"] >= start]
        out += [_event(t["date"], t.get("text", "할 일"), "local", "todo")
                for t in store.list_("todo") if t.get("date") and start <= t["date"] < end and not t.get("done")]
        return sorted(out, key=lambda e: e["date"])


class GoogleCalendar:
    name = "google"

    def register(self, plan: dict) -> list[dict]:
        from app.services import google_calendar as gc
        settings = (store.get("settings", "me") or {}).get("google") or {}
        saved = store.put("plan", plan["id"], gc.sync_plan(plan, settings))      # 등록 표시(synced · 일정 id)도 계획에
        return [e | {"source": "google"} for e in _plan_events(saved)]

    def list(self, start: str, end: str, exclude_plan_id: int | None) -> list[dict]:
        from app.services import google_calendar as gc
        return [_event(e["date"], e["title"], "google", "google") for e in gc.list_events(start, end)]   # 우리가 보낸 일정은 이미 뺌


def provider(deps: dict) -> LocalCalendar | GoogleCalendar:
    want = deps.get("provider") or get_settings().calendar_provider
    if want == "auto":
        from app.services import google_calendar as gc
        want = "google" if gc.connected() else "local"
    return GoogleCalendar() if want == "google" else LocalCalendar()


def _api_fail(e) -> dict:
    """ApiError(구현체 오류) → 공통 실패 형식. 모르는 코드는 UPSTREAM_ERROR."""
    try:
        return fail(ErrorCode(e.code), e.message)
    except ValueError:
        return fail(ErrorCode.UPSTREAM_ERROR, e.message)


# ── Tool ─────────────────────────────────────────────────

@tool("list_schedule", """
기간 안의 내 일정을 본다. 지원 계획의 날짜를 짜거나 고칠 때, 그날 다른 일정이 있는지 확인하려고 쓴다.
Google 캘린더가 연결돼 있으면 Google 일정, 아니면 이 서비스에 등록한 일정과 할 일.
""", ListScheduleInput, requirement="F3023")
def list_schedule(p: ListScheduleInput, **deps) -> dict:
    from app.api.errors import ApiError
    impl = provider(deps)
    try:
        events = impl.list(p.start, p.end, p.exclude_plan_id)
    except ApiError as e:
        return _api_fail(e)
    # 일정이 없는 것은 실패가 아니다 — ok + count 0 (겹침 없음으로 판단)
    return ok({"events": events, "count": len(events), "provider": impl.name}, source=impl.name, requested=p.model_dump())


@tool("register_schedule", """
저장된 지원 계획의 단계 · 마감을 캘린더 일정으로 등록한다. 계획 id 하나만 넣는다 (제목 · 날짜는 서버가 계획에서 읽음).
다시 부르면 고친다 (중복 없음).
""", RegisterScheduleInput, requirement="F3023")
def register_schedule(p: RegisterScheduleInput, **deps) -> dict:
    from app.api.errors import ApiError
    plan = store.get("plan", p.plan_id)
    if not plan:
        return fail(ErrorCode.NOT_FOUND, "지원 계획을 찾을 수 없어요.")
    impl = provider(deps)
    try:
        events = impl.register(plan)
    except ApiError as e:
        return _api_fail(e)
    return ok({"planId": p.plan_id, "events": events, "count": len(events), "provider": impl.name}, source=impl.name)
