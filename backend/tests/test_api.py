from fastapi.testclient import TestClient

from app.main import app

c = TestClient(app)


def test_health_shows_only_booleans():
    r = c.get("/api/health").json()
    assert r["data"]["keys"]["recruitment"] is True
    assert r["data"]["keys"]["biz"] is True
    assert "TEST-KEY" not in str(r)


def test_tools_list():
    r = c.get("/api/tools").json()
    assert [t["function"]["name"] for t in r["data"]] == ["search_job_postings", "get_institution_info", "get_job_competencies", "review_resume",
                                                              "extract_talent_keywords", "extract_interview_keywords",
                                                              "list_schedule", "register_schedule"]
