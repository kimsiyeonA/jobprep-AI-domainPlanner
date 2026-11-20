"""2단계 확인 — 서버를 띄우지 않고 API 를 순서대로 불러 결과를 한 줄씩 보여 준다 (실제 API · GMS 사용).

    python scripts/check_step2.py

순서: ① 공고 찾기 → ② 공고 상세 → ③ 일정 제안 → ④ 계획 저장 → ⑤ 관심 공고 자동 저장 → ⑥ .ics → ⑦ 케이스 4개 제한
끝나면 이 스크립트가 만든 계획 · 케이스 · 관심 공고는 지운다 (실행 로그는 남김).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

c = TestClient(app)
# 11/20 로그인: 스크립트 전용 사용자로 로그인한 쿠키를 붙인다 (내 데이터와 섞이지 않음)
from app.core import auth  # noqa: E402
auth.upsert_user("script-check", name="확인 스크립트")
c.cookies.set("sid", auth.create_session("script-check"))
COND = {"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["서울", "경기"], "minDays": 7,
        "keywords": ["전산", "정보보안"], "skills": ["SQL"]}


def show(title: str, ok: bool, detail: str = "") -> None:
    print(f"{'✅' if ok else '❌'} {title}" + (f"\n     {detail}" if detail else ""))


def body(r):
    j = r.json()
    if not j.get("ok"):
        raise SystemExit(f"❌ 실패: {r.request.method} {r.request.url.path} → {j.get('error')}")
    return j["data"]


def main() -> None:
    print("① POST /api/agent/search (10초쯤 걸려요)")
    d = body(c.post("/api/agent/search", json=COND))
    if not d["postings"]:
        raise SystemExit(f"공고가 없어요: {d['answer']}")
    p0 = d["postings"][0]
    pid = p0["id"]
    show(f"공고 {len(d['postings'])}건 · 실행 id {d['runId']}", True,
         f"첫 공고 id = {pid} ({p0['org']} · 마감 {p0['deadline']} · D-{p0['dDay']})")
    show("목록에는 기관 사업 · 역량이 빠져 있다 (가볍게)", "institution" not in p0)

    print(f"\n② GET /api/postings/{pid}")
    v = body(c.get(f"/api/postings/{pid}"))
    show("기관 사업", bool(v["institution"]["businesses"]), ", ".join(v["institution"]["businesses"][:3]))
    show("직무 역량 (고용24 원문)", bool(v["competencies"]["skills"]),
         f"{', '.join(v['competencies']['skills'][:3])}  [{v['competencies']['license']}]")
    show("AI 설명", bool(v["explanation"]), v["explanation"])

    print("\n③ POST /api/plans/suggest")
    s = body(c.post("/api/plans/suggest", json={"postingId": pid}))
    for st in s["steps"]:
        print(f"     {st['start']} ~ {st['end']}  {st['name']}")
    for r in s["reasons"]:
        print(f"     · {r}")
    show("제출 = 마감 하루 전", s["steps"][-1]["start"] < v["deadline"])

    print("\n④ POST /api/plans/draft → POST /api/plans")
    draft = body(c.post("/api/plans/draft", json={"postingId": pid}))
    old = next((x for x in body(c.get("/api/plans")) if x["postingId"] == pid), None)
    if old:                                            # 전에 돌린 계획이 남아 있으면 지우고 다시
        c.delete(f"/api/plans/{old['id']}")
    plan = body(c.post("/api/plans", json=draft | {"steps": s["steps"]}))
    show(f"계획 저장 (id {plan['id']}, 단계 {len(plan['steps'])}개)", len(plan["steps"]) == 4)
    dup = c.post("/api/plans", json=draft).json()
    show("같은 공고 계획 두 번은 막힘", dup.get("ok") is False, str(dup.get("error")))

    print("\n⑤ GET /api/saved")
    saved = body(c.get("/api/saved"))
    show("계획을 만들면 관심 공고에 자동 저장", any(x["id"] == pid for x in saved))

    print(f"\n⑥ GET /api/plans/{plan['id']}/ics")
    ics = c.get(f"/api/plans/{plan['id']}/ics")
    show("캘린더 파일", ics.text.count("BEGIN:VEVENT") == 4, ics.headers.get("content-type", ""))

    print("\n⑦ POST /api/cases × 5")
    made, last = [], None
    for i in range(5):
        r = c.post("/api/cases", json=COND | {"name": f"확인용 케이스 {i + 1}"}).json()
        if r.get("ok"):
            made.append(r["data"]["id"])
        last = r
    show("케이스는 4개까지", last.get("ok") is False, str(last.get("error")))

    # 정리 (실행 로그는 남긴다)
    for cid in made:
        c.delete(f"/api/cases/{cid}")
    c.delete(f"/api/plans/{plan['id']}")
    c.delete(f"/api/saved/{pid}")
    print("\n정리: 이 스크립트가 만든 케이스 · 계획 · 관심 공고를 지웠어요. 실행 로그는 GET /api/runs 에 남아 있어요.")


if __name__ == "__main__":
    main()
