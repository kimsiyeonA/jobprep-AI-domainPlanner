"""실제 API로 get_institution_info 를 확인한다 (내 PC에서 실행).

    python scripts/live_check_institution.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.tools import registry  # noqa: E402


def show(title: str, r: dict) -> None:
    print(f"\n=== {title} ===")
    if not r["ok"]:
        print("fail", r["error"], "| meta:", r.get("meta", {}).get("keyword_only_zero"))
        return
    d = r["data"]
    print(f"ok  {d['inst_name']} ({d['inst_code']} / {d['std_inst_code']})  사업 {d['business_count']}건 중 {d['count']}건"
          f"  기준연도={d['base_year']}")
    for b in d["businesses"][:5]:
        print(f"  [{b['biz_id']}] {b['name']} | 분류={b['category']} | {b['period']} | 대상={b['target']}"
              f" | {(b['summary'] or '')[:40]}")


def main() -> None:
    if not get_settings().biz_key:
        print("BIZ_KEY 가 .env 에 없어요.")
        return
    # 1) search_job_postings 결과의 inst_code 를 그대로 넘기는 흐름 (Agent 가 할 일과 같음)
    posts = registry.call("search_job_postings", {"ncs_codes": ["정보통신"], "regions": ["서울", "경기"],
                                                  "career": "신입", "limit": 3})
    if posts["ok"]:
        for p in posts["data"]["postings"]:
            show(f"1) 공고 {p['posting_id']} {p['inst_name']} → inst_code={p['inst_code']}",
                 registry.call("get_institution_info", {"inst_code": p["inst_code"]}))
    else:
        print("공고 조회 실패:", posts["error"])
    show("2) 행정표준기관코드로 (B500001 한국수자원공사)", registry.call("get_institution_info", {"inst_code": "B500001", "limit": 3}))
    show("3) 키워드 '댐'", registry.call("get_institution_info", {"inst_code": "C0221", "keyword": "댐"}))
    show("4) 없는 기관코드 → NO_RESULT 기대", registry.call("get_institution_info", {"inst_code": "Z9999"}))
    show("5) 형식 틀림 → INVALID_INPUT 기대", registry.call("get_institution_info", {"inst_code": "수자원공사"}))


if __name__ == "__main__":
    main()
