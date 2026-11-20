"""백엔드 공고(Tool 결과 모양, snake_case) → 화면 모양(frontend services/mock 과 같은 camelCase).

화면은 목업과 똑같은 모양을 받으므로, 3일차에 VITE_USE_MOCK=false 로만 바꾸면 붙는다.
"""
from app.db import store


def _flat(units: list[dict], key: str) -> list[str]:
    out: list[str] = []
    for u in units:
        for x in u.get(key, []):
            if x not in out:
                out.append(x)
    return out


def posting_view(p: dict) -> dict:
    """p = search_job_postings 의 공고 + (있으면) verdict · institution · competencies · explanation."""
    inst = p.get("institution") or {}
    comp = p.get("competencies") or {}
    units = comp["data"]["units"] if comp.get("ok") else []
    verdict = p.get("verdict", [])
    pid = p["posting_id"]
    plan = next((x for x in store.list_("plan") if x.get("postingId") == pid), None)
    return {
        "id": pid,
        "source": p.get("source", "api"),
        "org": p["inst_name"],
        "instCode": p.get("inst_code"),
        "title": p["title"],
        "ncs": [n["code"] for n in p.get("ncs", [])],
        "ncsNames": [n["name"] for n in p.get("ncs", [])],
        "region": ", ".join(p.get("regions", [])) or "—",
        "career": p.get("career") or "—",
        "hireType": ", ".join(p.get("hire_types", [])) or "—",
        "deadline": p.get("end_date"),
        "dDay": p.get("d_day"),
        "deadlineUnknown": p.get("deadline_unknown", False),
        "replacement": p.get("replacement", False),
        "recruitCount": p.get("recruit_count"),
        "status": p.get("status", "pass"),
        "statusLabel": p.get("statusLabel", ""),
        "qualification": p.get("qualification") or "—",
        "screening": p.get("screening") or "",
        "pref": p.get("preference") or "",
        "prefCondition": p.get("pref_condition") or "",
        "srcUrl": p.get("url") or "없음",
        "keywordHits": p.get("keyword_hits", []),
        "verdict": verdict,
        "score": {"met": sum(v["result"] in ("ok", "relaxed") for v in verdict),
                  "total": sum(v["result"] != "unknown" for v in verdict)},
        "institution": {
            "businesses": [b["name"] for b in inst["data"]["businesses"]] if inst.get("ok") else [],
            "details": inst["data"]["businesses"] if inst.get("ok") else [],
            "baseYear": inst["data"].get("base_year") if inst.get("ok") else None,
            "note": _inst_note(inst),
            "failed": _failed(inst),
            "source": "재정경제부 공공기관 사업정보",
        },
        "competencies": {
            "knowledge": _flat(units, "knowledge"), "skills": _flat(units, "skills"), "attitudes": _flat(units, "attitudes"),
            "units": [{"name": u["name"], "definition": u["definition"],
                       "field": f"{u['ncs_major']} > {u['ncs_mid']} > {u['ncs_minor']}"} for u in units],
            "source": "고용24 표준직무기술서(한국고용정보원)", "license": "공공누리 제4유형 — 원문 그대로",
            "note": _comp_note(comp),
            "failed": _failed(comp),
        },
        "explanation": p.get("explanation", ""),          # AI 참고 설명 (원문 아님)
        "enriched": bool(inst or comp),
        "saved": store.get("saved", pid) is not None,
        "hasPlan": plan is not None,
        "planId": plan["id"] if plan else None,
    }


NOT_FOUND_CODES = {"NO_RESULT", "NO_MATCH_IN_FIELD"}


def _failed(out: dict) -> bool:
    """조회가 실패했는지 (결과 없음은 실패가 아님) — 화면이 '불러오지 못했어요' 를 보이는 기준 (F3019)."""
    return bool(out) and not out.get("ok") and out["error"]["code"] not in NOT_FOUND_CODES


def _inst_note(inst: dict) -> str:
    if not inst:
        return ""
    if inst.get("ok"):
        return "기관이 제공한 사업정보 기준이에요. 최신 사업은 기관 홈페이지에서 확인하세요."
    if _failed(inst):
        return f"기관 사업 정보를 불러오지 못했어요 ({inst['error']['message'].rstrip('.')}). 판정은 공고 내용으로 했어요. 상세를 다시 열면 한 번 더 찾아봐요."
    return "이 기관은 사업정보가 등록되어 있지 않아요."


def _comp_note(comp: dict) -> str:
    if not comp or comp.get("ok"):
        return ""
    if _failed(comp):
        return f"직무 역량을 불러오지 못했어요 ({comp['error']['message'].rstrip('.')}). 판정은 공고 내용으로 했어요."
    return "이 공고의 직무로 찾은 표준직무기술서가 없어요."


def summary_view(p: dict) -> dict:
    """목록용 — 무거운 칸(기관 사업 상세 · 역량 문구)을 뺀다."""
    v = posting_view(p)
    for k in ("institution", "competencies", "screening"):
        v.pop(k, None)
    return v
