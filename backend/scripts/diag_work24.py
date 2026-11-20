"""고용24 표준직무기술서 API(F3004) 응답 모양을 확인한다 (내 PC에서 실행).

    python scripts/diag_work24.py

키는 출력하지 않는다 (authKey 는 값·이름 둘 다 가림).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.security import mask_text  # noqa: E402

# 11/19 1차 결과: 문장(A)은 0건, 한 단어(B)는 결과 있음 → 짧은 키워드 위주로 다시 확인
TERMS = ["웹", "웹 개발", "백엔드", "데이터베이스", "응용SW", "서버", "정보보호", "네트워크"]
FULL = "데이터베이스"   # 이 키워드의 첫 결과는 필드 확인용으로 통째로 출력


def call(c, s, job: str) -> dict:
    r = c.get(s.work24_job_url, params={"authKey": s.work24_key, "jobCont": job, "limit": 10, "returnType": "JSON"})
    return r.json()


def main() -> None:
    s = get_settings()
    if not s.work24_key:
        print("WORK24_KEY 가 .env 에 없어요.")
        return
    full = None
    with httpx.Client(timeout=s.http_timeout) as c:
        for job in TERMS:
            try:
                body = call(c, s, job)
            except (httpx.HTTPError, ValueError) as e:
                print(f"{job:10} → 실패 {type(e).__name__}")
                continue
            units = body.get("result") or {}
            print(f"\n{job:10} → {len(units)}건")
            for name, u in list(units.items())[:10]:
                lrcl = str(u.get("job_lrcl_cd", "")).rsplit("_", 1)[-1]
                print(f"   - {name} | 대분류코드={lrcl} | {u.get('job_lcfn', '')} > {u.get('job_mcn', '')} > {u.get('job_scfn', '')}")
            if job == FULL and units:
                full = next(iter(units.items()))
    if full:
        print(f"\n=== '{FULL}' 첫 결과 '{full[0]}' 전체 ===")
        print(mask_text(json.dumps(full[1], ensure_ascii=False, indent=1)[:8000]))


if __name__ == "__main__":
    main()