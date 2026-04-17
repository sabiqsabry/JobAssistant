from __future__ import annotations

import re
from pathlib import Path

from app.models import Job, TailoredCV
from app.services.ai_client import AIClient
from app.services.exporter import ExporterService


class TailorService:
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client

    @staticmethod
    def _slug(value: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")[:60]

    def tailor_cv(
        self,
        cv_text: str,
        job: Job,
        output_dir: Path,
        idx: int,
        export_pdf: bool = True,
    ) -> TailoredCV:
        output_dir.mkdir(parents=True, exist_ok=True)
        md_filename = f"{idx:02d}-{self._slug(job.title)}.md"
        md_path = output_dir / md_filename

        if self.ai_client.enabled:
            content = self.ai_client.chat(
                system=(
                    "You are an expert resume writer. Rewrite and tailor the resume for the target role. "
                    "Keep facts truthful to original CV, do not invent employers/degrees. "
                    "Return Markdown with sections: Summary, Skills, Experience Highlights, Projects, Education."
                ),
                user=(
                    f"Original CV:\n{cv_text}\n\n"
                    f"Target Job Title: {job.title}\n"
                    f"Company: {job.company}\n"
                    f"Job Description:\n{job.description[:7000]}"
                ),
                temperature=0.25,
            )
        else:
            content = (
                f"# Tailored CV for {job.title}\n\n"
                "## Summary\n"
                "Adapt this summary to focus on role-relevant strengths from your main CV.\n\n"
                "## Skills\n"
                "Use role-specific keywords from the job description and your real experience.\n\n"
                "## Experience Highlights\n"
                "Prioritize achievements that match this job.\n\n"
                "## Projects\n"
                "Show 2-4 relevant projects aligned with this role.\n\n"
                "## Education\n"
                "Keep education credentials from original CV.\n\n"
                "---\n"
                "### Context\n"
                f"- Company: {job.company}\n"
                f"- Job Link: {job.apply_url}\n"
                f"- Fit Summary: {job.fit_summary}\n"
                f"- Keyword Gaps: {', '.join(job.keyword_gaps) if job.keyword_gaps else 'None detected'}\n"
            )

        md_path.write_text(content, encoding="utf-8")

        pdf_filename = None
        if export_pdf:
            pdf_filename = md_filename.replace(".md", ".pdf")
            ExporterService.write_pdf(content, output_dir / pdf_filename, f"Tailored CV - {job.title}")

        preview = content[:280].replace("\n", " ") + ("..." if len(content) > 280 else "")
        return TailoredCV(
            job_id=job.id,
            markdown_filename=md_filename,
            pdf_filename=pdf_filename,
            text_preview=preview,
        )
