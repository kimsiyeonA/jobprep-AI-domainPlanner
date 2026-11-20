"""공고 보관 · 상세 보강 · 직접 추가 · 관심 공고.

- 검색 결과 공고는 records(kind='posting')에 보관한다 → 상세(05) · 관심 공고(04-2) · 계획에서 다시 쓴다 (다시 조회하지 않음).
- 상세를 열 때 보강(기관 사업 · 직무 역량 · 설명)이 없으면 그때 Tool 을 부른다 (검색 때는 앞 3건만 보강).
- 직접 추가 공고는 API 에 없는 공고. 판정은 '입력했는지'가 아니라 **지금 고른 케이스 조건과 비교**한다.
"""
import re
from datetime import date, datetime

from app.agent.conditions import Conditions
from app.agent.matching import judge
from app.api.errors import ApiError, not_found
from app.db import store
from app.tools import registry
from app.tools.codes import expand_regions, name_of, to_code

KIND = "posting"
# 사용자마다 다른 칸 (11/20 로그인): 판정은 '그 사용자의 조건'으로 한 것이라 공고 원본(공용)과 따로 둔다.
#   공용 posting  = API 원본 + 기관 사업 · 직무 역량 (누가 조회해도 같음)
#   내 pview      = 내 검색 조건(_cond) · 판정표 · 점수 · 상태 · AI 설명
#   내 manual     = 직접 추가한 공고 (통째로 내 것)
USER_FIELDS = ("_cond", "verdict", "score", "status", "statusLabel", "explanation")


def _save(p: dict) -> dict:
    pid = p["posting_id"]
    if p.get("source") == "manual":
        return store.put("manual", pid, p)
    store.put(KIND, pid, {k: v for k, v in p.items() if k not in USER_FIELDS})
    store.put("pview", pid, {k: p[k] for k in USER_FIELDS if k in p})
    return p


def peek(pid: str) -> dict | None:
    """공고 원본 + 내 판정 (없으면 None). 직접 추가 공고는 내 것만 보인다."""
    mine = store.get("manual", pid)
    if mine:
        return mine
    base = store.get(KIND, pid)
    return base | (store.get("pview", pid) or {}) if base else None


def remember(postings: list[dict], cond: dict) -> None:
    """검색 결과를 보관한다. 이미 보강된 공고는 보강을 덮어쓰지 않는다."""
    for p in postings:
        old = peek(p["posting_id"]) or {}
        keep = {k: old[k] for k in ("institution", "competencies", "explanation") if old.get(k) and not p.get(k)}
        _save(p | keep | {"_cond": cond})


def get_raw(pid: str) -> dict:
    p = peek(pid)
    if not p:
        raise not_found("공고")
    return p


RETRY = {"TIMEOUT", "UPSTREAM_ERROR", "RATE_LIMIT"}      # 잠시 뒤 다시 하면 될 수 있는 실패


def _inst_retry(p: dict) -> bool:
    """검색 때 기관 사업 조회가 일시 오류로 실패했으면, 상세를 열 때 한 번 더 (NF3003)."""
    inst = p.get("institution") or {}
    return bool(inst) and not inst.get("ok") and inst["error"]["code"] in RETRY and not p.get("_inst_retried")


def needs_enrich(p: dict) -> bool:
    """기관 사업이 없거나(또는 일시 오류), 역량이 없거나 0건(키워드 탓일 수 있음)이고 아직 다시 해 보지 않았으면."""
    if p.get("source") == "manual":
        return False
    comp = p.get("competencies") or {}
    return (not p.get("institution") or _inst_retry(p) or not comp
            or (not comp.get("ok") and not p.get("_comp_retried")))


def enrich(pid: str, llm, deps: dict | None = None, emit=lambda *a, **k: None) -> dict:
    """상세를 열 때 — 기관 사업 · 직무 역량 · 설명이 없으면 채운다 (F3007 앞 결과 → 뒤 입력)."""
    deps = deps or {}
    p = get_raw(pid)
    if not needs_enrich(p):
        return p
    cond = p.get("_cond") or {}
    if p.get("inst_code") and (not p.get("institution") or _inst_retry(p)):
        p["_inst_retried"] = bool(p.get("institution"))
        args = {"inst_code": p["inst_code"], "limit": 5}
        emit("tool.call", tool="get_institution_info", args=args)
        out = registry.call("get_institution_info", args, **deps)
        emit("tool.result", tool="get_institution_info", ok=out["ok"], code=None if out["ok"] else out["error"]["code"],
             count=(out.get("data") or {}).get("count"))
        p["institution"] = out
    comp_old = p.get("competencies") or {}
    if not comp_old or not comp_old.get("ok"):
        tried = (comp_old.get("meta") or {}).get("requested", {}).get("keywords")
        kws = llm.competency_keywords(p, cond)
        user_kws = [k for k in cond.get("keywords", []) if len(k) <= 15][:3]
        if comp_old and (not kws or kws == tried):     # 검색 때 0건이었던 키워드면 사용자 키워드로
            kws = user_kws
        p["_comp_retried"] = bool(comp_old)
        if kws:
            want = (cond.get("ncs") or "")[-2:]
            major = want if want in p.get("ncs_majors", []) else (p.get("ncs_majors") or [None])[0]
            args = {"keywords": kws, "limit": 5} | ({"ncs_major": major} if major else {})
            emit("tool.call", tool="get_job_competencies", args=args)
            out = registry.call("get_job_competencies", args, **deps)
            emit("tool.result", tool="get_job_competencies", ok=out["ok"], code=None if out["ok"] else out["error"]["code"],
                 count=(out.get("data") or {}).get("count"))
            p["competencies"] = out
    # 역량 행이 생길 수 있으므로 판정을 다시 (원래 조건 · 지금 조건은 검색 때 것)
    if cond:
        c = Conditions.model_validate(cond)
        comp = p.get("competencies")
        p |= judge(p, c, c, comp["data"] if comp and comp.get("ok") else None)
    p["explanation"] = llm.explain(p, p.get("verdict", []))
    _save(p)
    return p


# ── 직접 추가 (04-3) ─────────────────────────

def _d_day(ymd: str | None) -> int | None:
    try:
        return (date.fromisoformat(ymd) - datetime.now(store.KST).date()).days if ymd else None
    except ValueError:
        return None


def _row(label, value, result):
    return {"label": label, "value": value, "result": result}


def manual_judge(form: dict, case: dict | None) -> list[dict]:
    """입력 안 한 항목 · 케이스에 없는 조건 → unknown. 입력했다고 충족이 아니다."""
    c = case or {}
    j = lambda has, ok: "unknown" if not has else ("ok" if ok else "fail")
    rows = []
    rows.append(_row("직무", name_of("ncs", form.get("ncs") or "") or "입력 안 함",
                     j(form.get("ncs") and c.get("ncs"), form.get("ncs") == c.get("ncs"))))
    case_careers = c.get("careers") or []
    career_code = {"신입": "R2010", "신입+경력": "R2030", "경력": "R2020"}.get(form.get("career") or "")
    rows.append(_row("채용 구분", form.get("career") or "입력 안 함", j(career_code and case_careers, career_code in case_careers)))
    region = form.get("region") or ""
    case_regions = [r for r in c.get("regions", []) if r not in ("전국",)]
    try:
        rc = set(expand_regions([to_code("region", region)])) if region and region != "전국" else set()
        want = set(expand_regions([to_code("region", r) for r in case_regions]))
    except ValueError:
        rc, want = set(), set()
    rows.append(_row("지역", region or "입력 안 함", j(region and case_regions, region == "전국" or bool(rc & want))))
    hire = form.get("hireType") or ""
    case_hires = {name_of("hire_type", h) or h for h in c.get("hireTypes", [])}
    rows.append(_row("고용형태", hire or "입력 안 함", j(hire and case_hires, hire in case_hires)))
    left = _d_day(form.get("deadline"))
    min_days = c.get("minDays") or 0
    rows.append(_row("마감 여유", f"{left}일 (기준 {min_days}일)" if left is not None else "마감일 없음",
                     "unknown" if left is None else ("ok" if left >= min_days else "fail")))
    kws = c.get("keywords") or []
    text = f"{form.get('title', '')} {form.get('qualification', '')}".lower()
    hits = [k for k in kws if k.lower() in text]
    rows.append(_row("키워드", f"{len(hits)} / {len(kws)}" + (f" — {' · '.join(hits)}" if hits else ""), j(kws, bool(hits))))
    rows.append(_row("급여", "공고 데이터에 없음", "unknown"))
    return rows


def save_manual(form: dict) -> dict:
    url = (form.get("srcUrl") or "").strip()
    if url and not re.match(r"^https?://", url):
        raise ApiError("INVALID_INPUT", "원문 링크는 http:// 또는 https:// 로 시작해야 해요.")
    if not url and form.get("importSource") != "pdf":         # PDF 로 가져온 공고는 링크가 없을 수 있다 (11/19)
        raise ApiError("INVALID_INPUT", "원문 공고 링크를 넣어 주세요.")
    if not (form.get("org") and form.get("title")):
        raise ApiError("INVALID_INPUT", "기관명과 공고명은 꼭 넣어 주세요.")
    pid = form.get("id") or f"M-{store.next_id('manual')}"         # manual 은 사용자마다 따로 저장 (번호가 겹쳐도 됨)
    case = store.get("case", form.get("caseId")) if form.get("caseId") else (store.list_("case") or [None])[0]
    verdict = manual_judge(form, case)
    p = {
        "posting_id": pid, "source": "manual", "inst_name": form["org"], "inst_code": None, "title": form["title"],
        "ncs": [{"code": form["ncs"], "name": name_of("ncs", form["ncs"]) or ""}] if form.get("ncs") else [],
        "ncs_majors": [form["ncs"][-2:]] if form.get("ncs") else [],
        "regions": [form["region"]] if form.get("region") else [], "hire_types": [form["hireType"]] if form.get("hireType") else [],
        "career": form.get("career") or "", "end_date": form.get("deadline"), "d_day": _d_day(form.get("deadline")),
        "deadline_unknown": not form.get("deadline"), "qualification": form.get("qualification") or "",
        "preference": form.get("pref") or "", "url": url,
        "verdict": verdict, "status": "pass", "statusLabel": "직접 추가", "_form": form,
    }
    _save(p)
    if not store.get("saved", pid):
        store.put("saved", pid, {"postingId": pid, "memo": "", "savedAt": store.today()})   # 저장하면 관심 공고에 바로
    return p


def delete_manual(pid: str) -> None:
    p = get_raw(pid)
    if p.get("source") != "manual":
        raise ApiError("INVALID_INPUT", "직접 추가한 공고만 지울 수 있어요.")
    store.delete("manual", pid)
    store.delete("saved", pid)
