from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

Level = Literal["fresher", "entry", "mid", "senior"]
JobType = Literal["full-time", "part-time", "internship", "contract"]
RemotePref = Literal["remote", "hybrid", "onsite", "any"]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Job(BaseModel):
    id: str
    title: str
    company: str = ""
    location: str = ""
    work_mode: str = "unknown"  # remote | hybrid | onsite | unknown
    experience_level: Optional[str] = None
    min_years: Optional[float] = None
    job_type: Optional[str] = None
    salary: Optional[str] = None
    salary_min: Optional[float] = None
    salary_max: Optional[float] = None
    description: str = ""
    required_skills: list[str] = Field(default_factory=list)
    source: str
    publisher: Optional[str] = None
    listing_url: str
    apply_url: Optional[str] = None
    posted_at: Optional[str] = None
    employer_board: Optional[str] = None  # "greenhouse:<token>" etc. for first-party feeds
    also_found_on: list[dict] = Field(default_factory=list)
    verification_status: Literal["verified", "unverified", "expired"] = "unverified"
    verification_reason: str = "Not checked yet."
    last_checked: str = Field(default_factory=now_iso)


class SearchFilters(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    job_title: Optional[str] = Field(None, max_length=120)
    skills: list[str] = Field(default_factory=list, max_length=20)
    location: Optional[str] = Field(None, max_length=120, description="City/state, e.g. 'Kolkata'")
    country: Optional[str] = Field(None, max_length=60, description="Name or 2-letter code")
    remote_preference: RemotePref = "any"
    experience_level: Optional[Level] = None
    job_type: Optional[JobType] = None
    salary_min: Optional[float] = Field(None, ge=0, description="Annual, in the listing's currency")
    salary_max: Optional[float] = Field(None, ge=0)
    posted_within_days: Optional[int] = Field(None, ge=1, le=365)
    sources: list[str] = Field(default_factory=list, description="Limit to these platforms")
    limit: int = Field(20, ge=1, le=50)

    @model_validator(mode="after")
    def _salary_range(self):
        if self.salary_min and self.salary_max and self.salary_min > self.salary_max:
            raise ValueError("salary_min cannot be greater than salary_max")
        return self


class Preferences(BaseModel):
    roles: list[str] = Field(default_factory=list)
    locations: list[str] = Field(default_factory=list)
    experience_level: Optional[Level] = None
    job_types: list[JobType] = Field(default_factory=list)
    remote_preference: RemotePref = "any"
