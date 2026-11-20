"""실제 API로 search_job_postings 를 확인한다 (내 PC에서 실행).

    cd backend
    python scripts/live_check_postings.py            # 3가지 경우 확인
    python scripts/live_check_postings.py --raw      # 원본 첫 건의 필드 이름도 출력 (매핑 점검용)

- 키는 프로젝트 루트 .env 의 RECRUITMENT_KEY 를 읽는다. 화면에는 절대 출력하지 않는다.
- 결과를 캡처해 공유할 때도 키가 안 보이는지 한 번 더 확인할 것.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import mask_text  # noqa: E402
from app.tools import registry  # noqa: E402


def show(title: str, r: dict) -> None:
    print(f"\n=== {title} ===")
    if r["ok"]:
        d, m = r["data"], r["meta"]
        print(f"ok  count={d['count']}  total={m.get('total_count')}  "
              f"마감제외={m.get('deadline_filtered')}  키워드제외={m.get('keyword_filtered')}")
        print("applied:", m.get("applied"))
        for p in d["postings"][:5]:
            print(f"  [{p['posting_id']}] D-{p['d_day']} {p['inst_name']} | {p['title'][:40]} "
                  f"| {','.join(p['regions'])} | {','.join(p['hire_types'])} | {p['career']} "
                  f"| url={'있음' if p['url'] else '없음'} {p.get('keyword_hits', '')}")
    else:
        print("fail", r["error"], "| meta:", r.get("meta", {}).get("keyword_only_zero"))


def main() -> None:
    s = get_settings()
    if not s.recruitment_key:
        print("RECRUITMENT_KEY 가 .env 에 없어요. .env.example 을 복사해 키를 넣어 주세요.")
        return

    show("1) 정보통신 · 서울/경기 · 신입", registry.call("search_job_postings", {
        "ncs_codes": ["R600020"], "regions": ["R3010", "R3017"], "career": "신입", "limit": 10,
    }))
    show("2) 키워드 부분일치 (클라우드, 전산, 정보보안)", registry.call("search_job_postings", {
        "ncs_codes": ["R600020"], "keywords": ["클라우드", "전산", "정보보안"],
    }))
    show("3) 키워드만 0건 → keyword_only_zero=True 기대", registry.call("search_job_postings", {
        "ncs_codes": ["R600020"], "keywords": ["존재하지않는키워드zz"],
    }))

    # 4) 틀린 키 → API_KEY_INVALID 기대 (설정을 잠깐 바꿔서 확인)
    real = s.recruitment_key
    s.recruitment_key = "WRONG-KEY-FOR-TEST"
    try:
        show("4) 틀린 키 → API_KEY_INVALID 기대", registry.call("search_job_postings", {"limit": 1}))
    finally:
        s.recruitment_key = real

    if "--raw" in sys.argv:
        params = {"serviceKey": real, "resultType": "json", "ongoingYn": "Y", "numOfRows": 1, "pageNo": 1}
        body = httpx.get(s.recruitment_url, params=params, timeout=s.http_timeout).json()
        first = (body.get("result") or [{}])[0]
        print("\n=== 원본 첫 건 필드 ===")
        print(mask_text(json.dumps(first, ensure_ascii=False, indent=1)[:3000]))


if __name__ == "__main__":
    main()
