"""실제 채용정보 응답에서 (코드, 이름) 쌍을 모아 app/tools/data/codes.json 을 채운다 (내 PC에서 실행).

    cd backend
    python scripts/collect_codes.py              # 진행 중 + 마감 공고를 훑어 표에 합치기 (기본 30쪽 × 100건)
    python scripts/collect_codes.py --pages 80   # 더 많이 훑기 (호출 수 = 쪽 수 × 2)
    python scripts/collect_codes.py --dry        # 파일은 그대로 두고 새로 찾은 코드만 출력

- 키는 .env 의 RECRUITMENT_KEY. 출력에 키는 나오지 않는다.
- 이미 있는 코드의 이름은 덮어쓰지 않는다. 이름이 다르게 나온 코드는 '충돌'로 출력만 한다.
- 응답에 한 번도 안 나온 코드는 채워지지 않는다 → 코드 정의서로 확인해 손으로 추가.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.tools.codes import CODES_FILE, KIND_LABEL, RESPONSE_FIELDS  # noqa: E402
from app.tools.datagokr import ApiFailure, get_json  # noqa: E402


def split(v) -> list[str]:
    if not v:
        return []
    if isinstance(v, list):
        return [str(x).strip() for x in v]
    return [x.strip() for x in str(v).split(",")]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", type=int, default=30)
    ap.add_argument("--dry", action="store_true")
    a = ap.parse_args()

    s = get_settings()
    if not s.recruitment_key:
        print("RECRUITMENT_KEY 가 .env 에 없어요.")
        return

    seen: dict[str, dict[str, Counter]] = {k: defaultdict(Counter) for k in RESPONSE_FIELDS}
    mismatch = 0
    rows = 0
    with httpx.Client(timeout=s.http_timeout) as c:
        for ongoing in ("Y", "N"):
            for page in range(1, a.pages + 1):
                params = {"serviceKey": s.recruitment_key, "resultType": "json",
                          "ongoingYn": ongoing, "pageNo": page, "numOfRows": 100}
                try:
                    body = get_json(s.recruitment_url, params, client=c)
                except ApiFailure as e:
                    print(f"중단 ({ongoing} {page}쪽): {e.code.value}")
                    break
                items = body.get("result") or []
                items = [items] if isinstance(items, dict) else items
                if not items:
                    break
                for it in items:
                    rows += 1
                    for kind, (cf, nf) in RESPONSE_FIELDS.items():
                        codes, names = split(it.get(cf)), split(it.get(nf))
                        if len(codes) != len(names):
                            mismatch += 1
                            continue
                        for code, name in zip(codes, names):
                            if code and name:
                                seen[kind][code][name] += 1
                print(f"\r공고 {rows}건 확인 (ongoingYn={ongoing}, {page}쪽)", end="")
    print()

    data = json.loads(CODES_FILE.read_text(encoding="utf-8"))
    added, conflicts = [], []
    for kind, codes in seen.items():
        cur = data.setdefault(kind, {})
        for code, names in sorted(codes.items()):
            name = names.most_common(1)[0][0]
            if code not in cur:
                cur[code] = name
                added.append((kind, code, name))
            elif cur[code] != name:
                conflicts.append((kind, code, cur[code], dict(names)))
        data[kind] = dict(sorted(cur.items()))

    print(f"\n새 코드 {len(added)}개")
    for kind, code, name in added:
        print(f"  + {KIND_LABEL[kind]:6} {code} {name}")
    if conflicts:
        print(f"\n이름 충돌 {len(conflicts)}개 (표는 그대로 둠 — 확인 필요)")
        for kind, code, old, new in conflicts:
            print(f"  ! {KIND_LABEL[kind]:6} {code} 표='{old}' 응답={new}")
    if mismatch:
        print(f"\n코드·이름 개수가 안 맞아 건너뛴 필드 {mismatch}개")
    for kind in RESPONSE_FIELDS:
        print(f"{KIND_LABEL[kind]}: {len(data[kind])}개")

    if a.dry:
        print("\n--dry: 파일은 바꾸지 않았어요.")
    else:
        CODES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\n저장: {CODES_FILE}")


if __name__ == "__main__":
    main()
