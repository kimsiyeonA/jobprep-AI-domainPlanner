"""실제 API로 get_job_competencies 를 확인한다 (내 PC에서 실행).

    python scripts/live_check_competencies.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.tools import registry  # noqa: E402


def show(title: str, r: dict) -> None:
    print(f"\n=== {title} ===")
    m = r.get("meta", {})
    if not r["ok"]:
        print("fail", r["error"], "| per_keyword:", m.get("per_keyword"), "| 분야:", m.get("found_fields"))
        return
    print(f"ok  count={r['data']['count']}  per_keyword={m['per_keyword']}  분야로 뺀 것={m['filtered_out']}")
    for u in r["data"]["units"]:
        print(f"  [{u['unit_code']}] {u['name']} | {u['ncs_major']}>{u['ncs_mid']}>{u['ncs_minor']} | 키워드={u['matched_keywords']}")
        print(f"      지식 {len(u['knowledge'])} · 기술 {len(u['skills'])} · 태도 {len(u['attitudes'])}  예) {(u['skills'] or [''])[0]}")


def main() -> None:
    if not get_settings().work24_key:
        print("WORK24_KEY 가 .env 에 없어요.")
        return
    call = lambda **a: registry.call("get_job_competencies", a)
    show("1) 데이터베이스·서버 · 정보통신(20)", call(keywords=["데이터베이스", "서버"], ncs_major="R600020"))
    show("2) '웹' · 정보통신만 (섬유 등 빠져야 함)", call(keywords=["웹"], ncs_major="20"))
    show("3) '웹' · 분야 필터 없음", call(keywords=["웹"], limit=10))
    show("4) 0건 → NO_RESULT 기대", call(keywords=["응용SW"]))
    show("5) 분야 안 맞음 → NO_MATCH_IN_FIELD 기대 ('습식' · 정보통신)", call(keywords=["습식"], ncs_major="20"))
    show("6) 문장 → INVALID_INPUT 기대", call(keywords=["웹 서비스 백엔드 API 서버 개발 및 데이터베이스 설계"]))


if __name__ == "__main__":
    main()
