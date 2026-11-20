"""3단계 확인 — 자소서 · 맞춤법·제안 · 인재상 키워드 · 면접 키워드 · 서비스 상태 (실제 API · GMS 사용).

    python scripts/check_step3.py

순서: ① 공고 찾기 → ② 자소서 만들기 · 문항 저장 → ③ 맞춤법·제안 검토 → ④ 인재상 키워드
      → ⑤ 제출 전 면접 키워드(잠김) → ⑥ 제출 완료 → 면접 키워드 · 계획 '제출' 완료 · 수정 잠금 → ⑦ 서비스 상태
끝나면 이 스크립트가 만든 자소서 · 계획은 지운다 (실행 로그는 남김).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.db import store  # noqa: E402
from app.main import app  # noqa: E402

c = TestClient(app)
# 11/20 로그인: 스크립트 전용 사용자로 로그인한 쿠키를 붙인다 (내 데이터와 섞이지 않음)
from app.core import auth  # noqa: E402
auth.upsert_user("script-check", name="확인 스크립트")
c.cookies.set("sid", auth.create_session("script-check"))
COND = {"ncs": "R600020", "careers": ["R2010", "R2030"], "regions": ["서울", "경기"], "minDays": 7,
        "keywords": ["전산", "정보보안"], "skills": ["SQL"]}
# 일부러 틀린 곳을 넣은 본문: 할수(띄어쓰기) · 되요(맞춤법) · 근거 없는 다짐(제안 대상)
TEXT = ("저는 학과 전산실 근로장학생으로 1년간 일하며 PC 점검과 계정 관리를 맡았습니다. "
        "장애 문의가 몰릴 때는 자주 묻는 질문을 정리해 안내 문서를 만들었고, 문의가 절반으로 줄었습니다. "
        "이 경험을 살려 기관의 전산 업무를 안정적으로 지원할수 있습니다. "
        "어떤 일이든 열심히 하겠습니다. 입사하면 꼭 도움이 되요.")


def show(title: str, ok: bool, detail: str = "") -> None:
    print(f"{'✅' if ok else '❌'} {title}" + (f"\n     {detail}" if detail else ""))


def body(r):
    j = r.json()
    if not j.get("ok"):
        raise SystemExit(f"❌ 실패: {r.request.method} {r.request.url.path} → {j.get('error')}")
    return j["data"]


def main() -> None:
    print("① POST /api/agent/search (10초쯤)")
    d = body(c.post("/api/agent/search", json=COND))
    if not d["postings"]:
        raise SystemExit(f"공고가 없어요: {d['answer']}")
    pid = d["postings"][0]["id"]
    show(f"공고 {pid} ({d['postings'][0]['org']})", True)
    body(c.get(f"/api/postings/{pid}"))                 # 상세 보강 (검토 근거: 기관 사업 · 역량)

    print("\n② POST /api/resumes → PUT 문항")
    r = body(c.post("/api/resumes", json={"postingId": pid}))
    item = r["items"][0]
    r = body(c.put(f"/api/resumes/{r['id']}/items/{item['id']}", json=item | {"body": TEXT}))
    show(f"자소서 {r['id']} · 문항 '{item['title']}' 저장 ({len(TEXT)}자)", r["status"] == "writing")

    print("\n③ POST /api/resumes/{id}/items/{itemId}/review (GMS 검토 · 몇 초)")
    rv = body(c.post(f"/api/resumes/{r['id']}/items/{item['id']}/review"))
    for it in rv["items"]:
        if it["kind"] == "suggest":
            print(f"     🟡 제안  [{it['target'][:25]}…] {it['text']}")
        else:
            print(f"     🔴 {it['label']}  '{it['from']}' → '{it['to']}'  (위치 {it['start']}~{it['end']})")
    fixes = {(i.get("from"), i.get("to")) for i in rv["items"] if i["kind"] != "suggest"}
    show("규칙표로 반드시 잡는 2개 (할수 → 할 수, 되요 → 돼요)", {("할수", "할 수"), ("되요", "돼요")} <= fixes)
    show("모든 지적이 본문에 실제로 있는 말", all(TEXT[i["start"]:i["end"]] == (i.get("from") or i.get("target"))
                                          for i in rv["items"] if i["end"]))
    show(f"GMS 사용: {rv['model']} · 검증에서 버린 지적 {rv.get('dropped', '-')}개", True,
         f"키워드(본문 그대로): {rv['keywords']}")
    for x in rv.get("droppedDetail", []):
        print(f"     버림: [{x['kind']}] '{x['from']}' ← {x['why']}")
    show("🟡 제안이 1개 이상", any(i["kind"] == "suggest" for i in rv["items"]))

    print("\n④ GET /api/resumes/{id}/talent")
    t = body(c.get(f"/api/resumes/{r['id']}/talent"))
    for w in t["wanted"]:
        print(f"     · {w['text']}  ← {w['src']}")
    show("공고가 원하는 키워드 (출처 글에 있는 말만)", bool(t["wanted"]))
    m = body(c.put(f"/api/resumes/{r['id']}/talent/mine", json={"mine": ["계정 관리", "안내 문서"]}))
    show("내 키워드 저장", m["mine"] == ["계정 관리", "안내 문서"])

    print("\n⑤ GET /api/resumes/{id}/interview (제출 전)")
    lk = body(c.get(f"/api/resumes/{r['id']}/interview"))
    show("제출 전에는 잠김", lk["locked"] is True, lk.get("message", ""))

    print("\n⑥ 계획 저장 → POST /api/resumes/{id}/submit → 면접 키워드")
    draft = body(c.post("/api/plans/draft", json={"postingId": pid}))
    old = next((x for x in body(c.get("/api/plans")) if x["postingId"] == pid), None)
    if old:
        c.delete(f"/api/plans/{old['id']}")
    plan = body(c.post("/api/plans", json=draft))
    body(c.post(f"/api/resumes/{r['id']}/submit", json={"submitted": True}))
    plan = body(c.get(f"/api/plans/{plan['id']}"))
    show("제출 완료 → 계획의 '서류 제출' 단계도 완료", plan["steps"][-1]["state"] == "완료")
    locked = c.put(f"/api/resumes/{r['id']}/items/{item['id']}", json={"body": "고침"}).json()
    show("제출 완료면 수정 잠금", locked.get("error", {}).get("code") == "LOCKED", str(locked.get("error")))
    iv = body(c.get(f"/api/resumes/{r['id']}/interview"))
    for k in iv["keywords"]:
        print(f"     · {k['text']}  ← {k['src']}")
    for q in iv["questions"]:
        print(f"     Q{q['id']}. {q['q']}  (힌트: {q['hint']})")
    show("면접 키워드 · 예상 질문", bool(iv["keywords"]) and bool(iv["questions"]))

    print("\n⑦ GET /api/status")
    st = body(c.get("/api/status"))
    for x in st["connections"]:
        print(f"     {x['state']:4} {x['name']:10} 호출 {x['count']}회 · 평균 {x['avgMs']}ms {x.get('note', '')}")
    show("연결 상태", all(x["state"] in ("ok", "warn") for x in st["connections"] if x["key"] != "google"))

    # 정리
    c.post(f"/api/resumes/{r['id']}/submit", json={"submitted": False})
    c.delete(f"/api/plans/{plan['id']}")
    c.delete(f"/api/saved/{pid}")
    store.delete("resume", r["id"])
    store.delete("talent", pid)
    store.delete("interview", r["id"])
    print("\n정리: 이 스크립트가 만든 자소서 · 계획 · 관심 공고를 지웠어요. 실행 로그(검토 · 인재상 · 면접)는 남아 있어요.")


if __name__ == "__main__":
    main()
