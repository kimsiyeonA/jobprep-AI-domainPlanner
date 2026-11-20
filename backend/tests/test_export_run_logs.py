"""실행 로그 샘플 내보내기 스크립트 — 표 · 원본 JSON 이 만들어지고 키가 남지 않는다."""
import importlib.util
import json
from pathlib import Path

from tests.test_api_records import c, searched  # noqa: F401  (fixture 재사용)

spec = importlib.util.spec_from_file_location("export_run_logs", Path(__file__).resolve().parents[1] / "scripts" / "export_run_logs.py")
ex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ex)


def test_export_md_json(searched, tmp_path, monkeypatch):  # noqa: F811
    d, _ = searched
    monkeypatch.setattr("sys.argv", ["x", d["runId"], "--out", str(tmp_path)])
    ex.main()
    md = (tmp_path / f"{d['runId']}.md").read_text(encoding="utf-8")
    js = json.loads((tmp_path / f"{d['runId']}.json").read_text(encoding="utf-8"))
    assert "| # | 시각 | 노드 |" in md and "search_job_postings" in md
    assert js["id"] == d["runId"] and js["events"] and "user_id" not in js
    assert "TEST-KEY-1234" not in md + json.dumps(js, ensure_ascii=False)
