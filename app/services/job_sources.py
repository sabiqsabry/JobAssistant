from __future__ import annotations

import hashlib
from datetime import datetime

import requests

from app.models import Job

TIMEOUT = 20


class JobSources:
    @staticmethod
    def _job_id(seed: str) -> str:
        return hashlib.md5(seed.encode("utf-8")).hexdigest()[:16]

    @classmethod
    def fetch_remotive(cls, role: str, limit: int = 50) -> list[Job]:
        url = "https://remotive.com/api/remote-jobs"
        response = requests.get(url, params={"search": role}, timeout=TIMEOUT)
        response.raise_for_status()
        data = response.json()
        jobs: list[Job] = []
        for item in data.get("jobs", [])[:limit]:
            seed = f"remotive-{item.get('id')}-{item.get('url')}"
            jobs.append(
                Job(
                    id=cls._job_id(seed),
                    title=item.get("title", ""),
                    company=item.get("company_name", ""),
                    location=item.get("candidate_required_location", "Remote"),
                    description=item.get("description", ""),
                    apply_url=item.get("url", ""),
                    source="Remotive",
                    posted_at=item.get("publication_date"),
                )
            )
        return jobs

    @classmethod
    def fetch_arbeitnow(cls, role: str | None = None, limit: int = 50) -> list[Job]:
        url = "https://www.arbeitnow.com/api/job-board-api"
        response = requests.get(url, timeout=TIMEOUT)
        response.raise_for_status()
        data = response.json()
        jobs: list[Job] = []

        role_tokens = []
        if role:
            role_tokens = [token.lower() for token in role.split() if len(token) >= 3]

        for item in data.get("data", []):
            title = item.get("title", "")
            description = item.get("description", "")
            blob = f"{title} {description}".lower()

            if role_tokens and not any(token in blob for token in role_tokens):
                continue

            seed = f"arbeitnow-{title}-{item.get('slug','')}-{item.get('url','')}"
            jobs.append(
                Job(
                    id=cls._job_id(seed),
                    title=title,
                    company=item.get("company_name", ""),
                    location=", ".join(item.get("location", []) or ["Remote"]),
                    description=description,
                    apply_url=item.get("url", ""),
                    source="Arbeitnow",
                    posted_at=(item.get("created_at") or datetime.utcnow().isoformat()),
                )
            )
            if len(jobs) >= limit:
                break
        return jobs

    @classmethod
    def fetch_all(cls, roles: list[str], per_role_limit: int = 30) -> list[Job]:
        all_jobs: dict[str, Job] = {}

        for role in roles:
            for fetcher in [cls.fetch_remotive, cls.fetch_arbeitnow]:
                try:
                    for job in fetcher(role, limit=per_role_limit):
                        all_jobs[job.id] = job
                except Exception:
                    continue

        # Backfill with broader searches to approach 10-20 matches per run.
        if len(all_jobs) < 20:
            for broad_role in ["machine learning", "data", "ai", "software engineer", "remote"]:
                try:
                    for job in cls.fetch_remotive(broad_role, limit=30):
                        all_jobs[job.id] = job
                except Exception:
                    continue

            try:
                for job in cls.fetch_arbeitnow(role=None, limit=80):
                    all_jobs[job.id] = job
            except Exception:
                pass

        return list(all_jobs.values())
