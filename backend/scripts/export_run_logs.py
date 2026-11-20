"""실행 로그 샘플 내보내기 (제출물 '실행 로그 샘플' · 검증 결과 4.7) — 내 PC 에서 실행.

    python scripts/export_run_logs.py                    # 최근 실행 5건 → ../docs/실행로그_샘플/
    python scripts/export_run_logs.py run-1120-131502-a1b2 run-…   # 고른 실행만
    python scripts/export_run_logs.py --replan           # 재계획이 있었던 실행만 (최근 5건)
    python scripts/export_run_logs.py --out 폴더 --limit 10
    python scripts/export_run_logs.py --list             # 내보내지 않고 최근 30건의 id · 시각 · 제목만 (id 찾기용)

화면에서 실행 로그 id 를 복사해 넘기면 된다. 한 실행마다 두 파일:
  <id>.md   — 사람이 읽는 표 (화면 '실행 로그' 와 같은 줄) + 요약
  <id>.json — 원본 이벤트 (payload 포함, 키는 이미 가려진 값)

DB 를 그대로 읽기만 한다 (고치지 않음). 사용자 구분 없이 이 PC 의 DB 전체에서 찾는다.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.security import mask_text  # noqa: E402
from app.db.database import connect, loads  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]


def _runs(ids: list[str], replan: bool, limit: int) -> list[dict]:
    with connect() as db:
        if ids:
            rows = [db.execute("SELECT * FROM run_logs WHERE id=?", (i,)).fetchone() for i in ids]
            missing = [i for i, r in zip(ids, rows) if r is None]
            if missing:
                print("없는 실행:", ", ".join(missing))
            return [dict(r) for r in rows if r]
        where = "WHERE replans > 0" if replan else ""
        return [dict(r) for r in db.execute(f"SELECT * FROM run_logs {where} ORDER BY started_at DESC LIMIT ?", (limit,))]


def _events(run_id: str) -> list[dict]:
    with connect() as db:
        return [dict(r) for r in db.execute("SELECT * FROM run_events WHERE run_id=? ORDER BY id", (run_id,))]


def _cell(v) -> str:
    return str(v if v is not None else "").replace("|", "\\|").replace("\n", " ")


def to_md(run: dict, events: list[dict]) -> str:
    cond = loads(run.get("conditions"), {}) or {}
    lines = [
        f"# 실행 로그 — {run['id']}",
        "",
        f"- 종류: `{run['kind']}` · 제목: {run['title']}",
        f"- 시작: {run['started_at']} · 끝: {run.get('finished_at') or '-'} · 총 {run.get('total_ms') or 0} ms",
        f"- 상태: {run.get('status')} ({run.get('status_label')}) · Tool {run.get('tool_calls')}회 · LLM {run.get('llm_calls')}회"
        f" · 재계획 {run.get('replans')}회 · 오류 {run.get('errors')}건",
    ]
    if cond:
        lines.append(f"- 요청 조건: `{json.dumps(cond, ensure_ascii=False)}`")
    if run.get("summary"):
        lines += ["", "> 요약 (로깅 서브 Agent — 아래 원본 이벤트와 따로 저장): " + run["summary"]]
    lines += ["", "| # | 시각 | 노드 | 단계 | 입력 | 결과 | ms | 표시 |", "|---|---|---|---|---|---|---|---|"]
    for n, e in enumerate(events, 1):
        mark = {"warn": "⚠", "err": "✕"}.get(e["tone"], "")
        lines.append(f"| {n} | {e['at'][11:23]} | {e['node']} | {_cell(e['step'])} | {_cell(e['input'])} | {_cell(e['result'])} "
                     f"| {_cell(e['ms'])} | {mark} |")
    return "\n".join(lines) + "\n"


def to_json(run: dict, events: list[dict]) -> str:
    out = {k: v for k, v in run.items() if k != "user_id"} | {
        "conditions": loads(run.get("conditions"), {}),
        "events": [{k: v for k, v in e.items() if k not in ("run_id",)} | {"payload": loads(e.get("payload"), {})} for e in events],
    }
    return mask_text(json.dumps(out, ensure_ascii=False, indent=2, default=str))   # 한 번 더 가림 (NF3001)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--replan", action="store_true")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--out", default=str(ROOT / "docs" / "실행로그_샘플"))
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list:
        for r in _runs([], a.replan, max(a.limit, 30)):
            print(f"{r['id']}  {r['started_at'][11:16]}  {r['kind']:9} {r.get('status_label') or '':10} Tool {r.get('tool_calls') or 0:>2}  {r['title']}")
        return
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    runs = _runs(a.ids, a.replan, a.limit)
    if not runs:
        print("내보낼 실행이 없어요. 화면에서 공고를 한 번 찾아 본 뒤 다시 실행하세요.")
        return
    for r in runs:
        ev = _events(r["id"])
        (out / f"{r['id']}.md").write_text(to_md(r, ev), encoding="utf-8")
        (out / f"{r['id']}.json").write_text(to_json(r, ev), encoding="utf-8")
        print(f"{r['id']}  {r['kind']:9} {r.get('status_label') or '':8} 이벤트 {len(ev):3}줄  {r['title']}")
    print("→", out)


if __name__ == "__main__":
    main()
