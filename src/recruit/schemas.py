from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Skill(BaseModel):
    name: str = Field(description="Canonical skill name, e.g. 'Docker', 'FastAPI', 'Project management'")
    category: Literal["technical", "tool", "soft", "language", "domain"] = "technical"
    evidence: str = Field(description="Exact sentence or phrase copied from the document that proves this skill")


class Experience(BaseModel):
    title: str
    organization: str = ""
    duration_months: Optional[float] = Field(default=None, description="Approximate duration in months, if stated")
    summary: str = ""


class Education(BaseModel):
    degree: str
    institution: str = ""
    year: Optional[str] = None


class CandidateProfile(BaseModel):
    full_name: str = ""
    email: str = ""
    summary: str = ""
    skills: List[Skill] = Field(default_factory=list)
    experiences: List[Experience] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    total_years_experience: float = Field(default=0.0, description="Total professional experience in years")


class JobRequirement(BaseModel):
    text: str = Field(description="The requirement in one short sentence")
    kind: Literal["must_have", "nice_to_have"] = "must_have"
    skills: List[str] = Field(default_factory=list, description="Canonical skill names this requirement refers to")
    source_quote: str = Field(description="Exact phrase copied from the job offer this requirement comes from")


class JobProfile(BaseModel):
    title: str
    company: str = ""
    seniority: str = ""
    responsibilities: List[str] = Field(default_factory=list)
    requirements: List[JobRequirement] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    min_years_experience: Optional[float] = None
