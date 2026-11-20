"""어떤 조회 조건이 0건을 만드는지 하나씩 확인한다 (내 PC에서 실행, 결과는 건수만 출력).

    python scripts/diag_params.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.tools.datagokr import ApiFailure, get_json  # noqa: E402

CASES = [
    ("A 정보통신만", {"ncsCdLst": "R600020"}),
    ("B + 서울", {"ncsCdLst": "R600020", "workRgnLst": "R3010"}),
    ("C + 서울,경기", {"ncsCdLst": "R600020", "workRgnLst": "R3010,R3017"}),
    ("D + 신입(R2010)", {"ncsCdLst": "R600020", "recrutSe": "R2010"}),
    ("E + 신입+경력(R2030)", {"ncsCdLst": "R600020", "recrutSe": "R2030"}),
    ("F + 신입,신입+경력", {"ncsCdLst": "R600020", "recrutSe": "R2010,R2030"}),
    ("G 서울,경기 + 신입", {"ncsCdLst": "R600020", "workRgnLst": "R3010,R3017", "recrutSe": "R2010"}),
    ("H 서울,경기 + 신입,신입+경력", {"ncsCdLst": "R600020", "workRgnLst": "R3010,R3017", "recrutSe": "R2010,R2030"}),
        # 고용형태 · NCS 쉼표 (11/19 추가)
    ("I + 정규직(R1010)", {"ncsCdLst": "R600020", "hireTypeLst": "R1010"}),
    ("J + 비정규직(R1040)", {"ncsCdLst": "R600020", "hireTypeLst": "R1040"}),
    ("K + 정규직,비정규직", {"ncsCdLst": "R600020", "hireTypeLst": "R1010,R1040"}),
    ("L 경영·회계·사무만", {"ncsCdLst": "R600002"}),
    ("M 정보통신,경영·회계·사무", {"ncsCdLst": "R600020,R600002"}),
]


def main() -> None:
    s = get_settings()
    for name, extra in CASES:
        params = {"serviceKey": s.recruitment_key, "resultType": "json", "ongoingYn": "Y",
                  "pageNo": 1, "numOfRows": 100, **extra}
        try:
            body = get_json(s.recruitment_url, params, timeout=s.http_timeout)
            items = body.get("result") or []
            items = [items] if isinstance(items, dict) else items
            seoul_new = [x for x in items if "서울" in (x.get("workRgnNmLst") or "")
                         and (x.get("recrutSe") or "") in ("R2010", "R2030")]
            print(f"{name:32} total={body.get('totalCount')}  받은={len(items)}  그중 서울·신입계열={len(seoul_new)}")
        except ApiFailure as e:
            print(f"{name:32} 실패 {e.code.value}")


if __name__ == "__main__":
    main()