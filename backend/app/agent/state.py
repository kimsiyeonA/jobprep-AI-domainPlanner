"""노드끼리 주고받는 쪽지 (가이드 step3 의 State 와 같은 생각). 노드는 바꾼 칸만 돌려준다."""
from typing import TypedDict


class AgentState(TypedDict, total=False):
    request: dict            # 사용자가 준 원래 조건 (Conditions dump) — 판정 기준
    cond: dict               # 지금 조회 조건 — 재계획으로 넓어진다
    plan: dict               # 모델이 고른 것 {"tools": [...], "competency_keywords": [...]}
    search: dict             # 마지막 search_job_postings 결과 (공통 응답 형식 그대로)
    pool: list[dict]         # 받은 공고 (조회 조건 통과)
    candidates: list[dict]   # 코드로 거른 뒤 남은 공고 (마감 여유 · 키워드)
    keyword_released: bool   # ④ 키워드 해제 했는지
    replans: list[dict]      # 재계획 기록 (화면 ReplanNotice · 실행 로그)
    replan_done: list[str]   # 이미 넓힌 조건 kind
    tool_calls: int
    errors: list[dict]       # 사유를 남기고 계속 간 실패 (보강 단계 등)
    enriched: dict           # posting_id → {"institution": 결과, "competencies": 결과}
    results: list[dict]      # 판정까지 끝난 공고
    stop: dict | None        # 멈춘 이유 {"code", "message"} (키 오류 · 더 못 넓힘 등)
    answer: str              # 마지막 안내 문장
