"""사업정보 API(F3003)에 어떤 기관코드를 넣어야 하는지 확인한다 (내 PC에서 실행).

    python scripts/diag_biz.py

채용정보 첫 공고의 두 기관코드(pblntInstCd · pbadmsStdInstCd)로 사업정보를 각각 불러
건수와 첫 건의 필드를 출력한다. 키는 출력하지 않는다.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.core.security import mask_text  # noqa: E402
from app.tools.datagokr import ApiFailure, get_json  # noqa: E402


def items_of(body: dict) -> list:
    r = body.get("result") or []
    return [r] if isinstance(r, dict) else r


def main() -> None:
    s = get_settings()
    if not s.biz_key:
        print("BIZ_KEY 가 .env 에 없어요.")
        return

    # 1) 채용정보에서 기관 하나 고르기
    body = get_json(s.recruitment_url, {"serviceKey": s.recruitment_key, "resultType": "json",
                                        "ongoingYn": "Y", "pageNo": 1, "numOfRows": 1,
                                        "ncsCdLst": "R600020"})
    post = items_of(body)[0]
    codes = {"pblntInstCd": post.get("pblntInstCd"), "pbadmsStdInstCd": post.get("pbadmsStdInstCd")}
    print("기관:", post.get("instNm"), codes)

    # 2) 두 코드로 각각 사업정보 조회
    first = None
    for name, code in codes.items():
        try:
            b = get_json(s.biz_url, {"serviceKey": s.biz_key, "resultType": "json",
                                     "pageNo": 1, "numOfRows": 5, "instCd": code})
            its = items_of(b)
            print(f"  instCd={code} ({name}) → totalCount={b.get('totalCount')}  받은={len(its)}")
            first = first or (its[0] if its else None)
        except ApiFailure as e:
            print(f"  instCd={code} ({name}) → 실패 {e.code.value}")

    # 3) 코드 없이 (전체에서 몇 건인지, 응답 모양)
    try:
        b = get_json(s.biz_url, {"serviceKey": s.biz_key, "resultType": "json", "pageNo": 1, "numOfRows": 1})
        print(f"  instCd 없이 → totalCount={b.get('totalCount')}")
        first = first or (items_of(b)[0] if items_of(b) else None)
    except ApiFailure as e:
        print(f"  instCd 없이 → 실패 {e.code.value}")

    print("\n=== 사업정보 첫 건 필드 ===")
    print(mask_text(json.dumps(first, ensure_ascii=False, indent=1)[:3000]) if first else "(없음)")


if __name__ == "__main__":
    main()