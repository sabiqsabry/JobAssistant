from __future__ import annotations

from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl


class Job(BaseModel):
    id: str
    title: str
    company: str
    location: str
    description: str
    apply_url: HttpUrl | str
    source: str
    posted_at: str | None = None
    score: float = 0.0
    fit_summary: str = ""
    keyword_gaps: list[str] = Field(default_factory=list)


class TailoredCV(BaseModel):
    job_id: str
    markdown_filename: str
    pdf_filename: str | None = None
    text_preview: str


class CoverLetter(BaseModel):
    job_id: str
    markdown_filename: str
    pdf_filename: str | None = None
    text_preview: str


class RunRequest(BaseModel):
    cv_id: str
    target_roles: list[str] = Field(default_factory=list)
    location: str = "Remote"
    jobs_count: int = 12
    openai_api_key: str | None = None
    openai_model: str | None = None
    include_cover_letters: bool = True
    export_pdf: bool = True


class UploadedCV(BaseModel):
    cv_id: str
    filename: str
    extracted_text_preview: str


class SessionResult(BaseModel):
    session_id: str
    created_at: datetime
    jobs: list[Job]
    tailored_cvs: list[TailoredCV]
    cover_letters: list[CoverLetter]
    csv_filename: str | None = None


class ApplyProfile(BaseModel):
    full_name: str = ""
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    portfolio: str = ""


class GuidedApplyRequest(BaseModel):
    session_id: str
    max_jobs: int = 5
    mode: str = "autofill"  # open_only | autofill
    cv_file_type: str = "tailored"  # tailored | original
    profile: ApplyProfile = Field(default_factory=ApplyProfile)


class GuidedApplyResult(BaseModel):
    started_at: datetime
    session_id: str
    mode: str
    processed_jobs: int
    logs: list[str]
