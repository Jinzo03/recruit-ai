from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class Skill(BaseModel):
    name: str = Field(description="Canonical skill name explicitly supported by its evidence")
    category: Literal["technical", "tool", "soft", "language", "domain"] = "technical"
    source: Literal["skills_list", "project", "experience", "education", "other"] = "other"
    evidence: str = Field(description="Exact sentence or phrase copied from the document that proves this skill")


class Project(BaseModel):
    name: str
    period: str = ""
    technologies: List[str] = Field(default_factory=list)
    summary: str = ""
    evidence: str = Field(description="Exact sentence or phrase copied from the CV describing this project")


class Experience(BaseModel):
    title: str
    organization: str = ""
    duration_months: Optional[float] = Field(default=None, description="Approximate duration in months, if stated")
    summary: str = ""
    evidence: str = Field(default="", description="Exact CV quote supporting this experience, if available")


class Education(BaseModel):
    degree: str
    institution: str = ""
    year: Optional[str] = None
    evidence: str = Field(default="", description="Exact CV quote supporting this education entry, if available")


class CandidateProfile(BaseModel):
    full_name: str = ""
    email: str = ""
    summary: str = ""
    skills: List[Skill] = Field(default_factory=list)
    projects: List[Project] = Field(default_factory=list)
    experiences: List[Experience] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    total_years_experience: float = Field(
        default=0.0,
        description="Total years in paid employment or internships only; exclude projects and education",
    )


class JobRequirement(BaseModel):
    text: str = Field(description="The requirement in one short sentence supported by source_quote")
    kind: Literal["must_have", "nice_to_have"] = "must_have"
    skills: List[str] = Field(default_factory=list, description="Canonical skill names explicitly grounded in source_quote")
    source_quote: str = Field(description="Exact phrase copied from the job offer this requirement comes from")


class JobProfile(BaseModel):
    title: str
    company: str = ""
    seniority: str = ""
    responsibilities: List[str] = Field(default_factory=list)
    requirements: List[JobRequirement] = Field(default_factory=list)
    languages: List[str] = Field(default_factory=list)
    min_years_experience: Optional[float] = None
