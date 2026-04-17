from __future__ import annotations

import csv
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app.config import OUTPUTS_DIR
from app.models import CoverLetter, Job, TailoredCV


class SessionManager:
    @staticmethod
    def new_session_dir() -> tuple[str, Path]:
        session_id = uuid.uuid4().hex[:12]
        session_dir = OUTPUTS_DIR / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        return session_id, session_dir

    @staticmethod
    def save_jobs_csv(session_dir: Path, jobs: list[Job]) -> str:
        filename = "jobs.csv"
        path = session_dir / filename
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "id",
                    "title",
                    "company",
                    "location",
                    "source",
                    "score",
                    "fit_summary",
                    "keyword_gaps",
                    "apply_url",
                    "posted_at",
                ],
            )
            writer.writeheader()
            for job in jobs:
                row = job.model_dump()
                row["keyword_gaps"] = "; ".join(job.keyword_gaps)
                writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
        return filename

    @staticmethod
    def save_manifest(
        session_dir: Path,
        jobs: list[Job],
        tailored: list[TailoredCV],
        cover_letters: list[CoverLetter],
        csv_filename: str | None,
        original_cv_path: str | None,
    ) -> None:
        payload = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "jobs": [j.model_dump() for j in jobs],
            "tailored_cvs": [t.model_dump() for t in tailored],
            "cover_letters": [c.model_dump() for c in cover_letters],
            "csv_filename": csv_filename,
            "original_cv_path": original_cv_path,
        }
        (session_dir / "manifest.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @staticmethod
    def load_manifest(session_id: str) -> dict:
        path = OUTPUTS_DIR / session_id / "manifest.json"
        if not path.exists():
            raise FileNotFoundError(f"Manifest not found for session {session_id}")
        return json.loads(path.read_text(encoding="utf-8"))
