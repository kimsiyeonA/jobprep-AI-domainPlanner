"""사용자 조건(케이스) — 화면(frontend caseStore)과 같은 모양을 받는다.

화면: { ncs, careers:['R2010','R2030'], regions:['서울','경기'], hireTypes:['R1010'], minDays:7,
        keywords:[], skills:[], education, salary }
비어 있는 값 = 사용자가 말하지 않은 조건 → 재계획에서 건너뛴다 (A안).
"""
from pydantic import BaseModel, ConfigDict, Field

from app.tools.codes import ANYWHERE


class Conditions(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    ncs: str = ""                                            # 'R600020' (비면 전체 직무)
    careers: list[str] = Field(default_factory=list)         # 고른 채용구분 코드 그대로: R2010 신입 · R2030 신입+경력 · R2020 경력
    auto_replan: bool = Field(False, alias="autoReplan")     # True 면 0건일 때 묻지 않고 넓힌다 (예전 동작)
    relax: list[str] = Field(default_factory=list)           # 사용자가 팝업에서 넓히기로 고른 조건: region · hire_type · deadline · keyword
    relax_regions: list[str] = Field(default_factory=list, alias="relaxRegions")  # 지역을 넓힐 때 더할 지역 (비우면 전국)
    relax_min_days: int | None = Field(None, ge=0, alias="relaxMinDays")  # 마감 여유를 넓힐 때 목표 (비우면 3일)
    regions: list[str] = Field(default_factory=list)         # 이름 또는 코드. '전국'이면 조건 없음
    hire_types: list[str] = Field(default_factory=list, alias="hireTypes")
    min_days: int | None = Field(None, alias="minDays")      # 마감까지 최소 남은 일수
    keywords: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)          # 보유 기술 → 역량 비교
    education: str | None = None
    salary: int | None = None                                # API에 없음 → 판정 '확인 불가'

    def model_post_init(self, _ctx) -> None:
        self.regions = [r for r in self.regions if r and r.strip() not in ANYWHERE]

    @property
    def career_word(self) -> str:
        """화면의 careers 코드 → Tool 의 career ('신입' / '경력' / '무관')"""
        c = set(self.careers)
        if "R2010" in c:
            return "신입"
        if "R2020" in c:
            return "경력"
        return "무관"

    def search_args(self) -> dict:
        """search_job_postings 입력. 마감 여유·키워드는 Agent 가 받은 뒤 코드로 거른다
        (그래서 마감 완화 ③ 과 키워드 해제 ④ 는 다시 부르지 않아도 된다)."""
        return {
            "ncs_codes": [self.ncs] if self.ncs else [],
            "regions": self.regions,
            "hire_types": self.hire_types,
            "career": "무관",
            "career_codes": self.careers,                        # 고른 채용구분 그대로 (코드로 거름)
            "min_days_left": 0,
            "salary_wanted": self.salary,
            "limit": 100,
        }
