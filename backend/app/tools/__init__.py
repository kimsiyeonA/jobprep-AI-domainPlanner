"""Tool 모듈을 import 하면 레지스트리에 등록된다."""
from app.tools import registry  # noqa: F401
from app.tools import job_postings  # noqa: F401  (F3002)
from app.tools import institution  # noqa: F401  (F3003)
from app.tools import competencies  # noqa: F401  (F3004)
from app.tools import resume_review  # noqa: F401  (추가 기능 · 로컬 Tool)
from app.tools import keywords  # noqa: F401  (인재상 · 면접 키워드)
from app.tools import schedule  # noqa: F401  (F3023 일정 조회 · 등록)

