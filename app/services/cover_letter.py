from __future__ import annotations

import re
from pathlib import Path

from app.models import CoverLetter, Job
from app.services.ai_client import AIClient
from app.services.exporter import ExporterService


class CoverLetterService:
    def __init__(self, ai_client: AIClient):
        self.ai_client = ai_client

    @staticmethod
    def _slug(value: str) -> str:
        return re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")[:60]

    def create_letter(
        self,
        cv_text: str,
        job: Job,
        output_dir: Path,
        idx: int,
        export_pdf: bool = True,
    ) -> CoverLetter:
        output_dir.mkdir(parents=True, exist_ok=True)
        md_filename = f"{idx:02d}-cover-letter-{self._slug(job.title)}.md"
        md_path = output_dir / md_filename

        if self.ai_client.enabled:
            content = self.ai_client.chat(
                system=(
                    "You write concise, tailored cover letters. Keep claims truthful to provided CV only. "
                    "Return markdown with sections: Greeting, Why Fit, Relevant Wins, Closing."
                ),
                user=(
                    f"Candidate CV:\n{cv_text}\n\n"
                    f"Target role: {job.title}\n"
                    f"Company: {job.company}\n"
                    f"Description:\n{job.description[:7000]}"
                ),
                temperature=0.3,
            )
        else:
            content = (
                f"# Cover Letter for {job.title} at {job.company}\n\n"
                "## Greeting\n"
                "Dear Hiring Team,\n\n"
                "## Why Fit\n"
                "I am excited to apply because my background closely matches this role's core responsibilities.\n\n"
                "## Relevant Wins\n"
                "- Highlight 2-3 quantified wins from your actual experience.\n"
                "- Emphasize tools and domain relevance from the job description.\n\n"
                "## Closing\n"
                "Thank you for your time and consideration.\n"
            )

        md_path.write_text(content, encoding="utf-8")

        pdf_filename = None
        if export_pdf:
            pdf_filename = md_filename.replace(".md", ".pdf")
            ExporterService.write_pdf(content, output_dir / pdf_filename, f"Cover Letter - {job.title}")

        preview = content[:280].replace("\n", " ") + ("..." if len(content) > 280 else "")
        return CoverLetter(
            job_id=job.id,
            markdown_filename=md_filename,
            pdf_filename=pdf_filename,
            text_preview=preview,
        )
