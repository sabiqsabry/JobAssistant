from __future__ import annotations

import math
import re
from collections import Counter

from app.models import Job

TOKEN_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9\+\#\.\-]{1,}")
STOPWORDS = {
    "and",
    "the",
    "for",
    "with",
    "this",
    "that",
    "from",
    "have",
    "you",
    "your",
    "will",
    "are",
    "our",
    "job",
    "role",
    "team",
    "work",
    "years",
    "experience",
}


class Matcher:
    @staticmethod
    def _tokenize(text: str) -> list[str]:
        return [t.lower() for t in TOKEN_RE.findall(text)]

    @classmethod
    def cosine_score(cls, left: str, right: str) -> float:
        lt = cls._tokenize(left)
        rt = cls._tokenize(right)
        if not lt or not rt:
            return 0.0
        lc, rc = Counter(lt), Counter(rt)
        dot = sum(lc[k] * rc.get(k, 0) for k in lc)
        ln = math.sqrt(sum(v * v for v in lc.values()))
        rn = math.sqrt(sum(v * v for v in rc.values()))
        if not ln or not rn:
            return 0.0
        return dot / (ln * rn)

    @classmethod
    def _keyword_gap_analysis(cls, cv_text: str, jd: str, limit: int = 8) -> list[str]:
        cv_set = set(cls._tokenize(cv_text))
        jd_freq = Counter(cls._tokenize(jd))
        gaps = [
            token
            for token, _ in jd_freq.most_common(40)
            if token not in cv_set and token not in STOPWORDS and len(token) > 2
        ]
        return gaps[:limit]

    @staticmethod
    def _fit_summary(job: Job) -> str:
        top = "strong" if job.score >= 0.35 else "moderate" if job.score >= 0.22 else "exploratory"
        if job.keyword_gaps:
            return f"{top.capitalize()} fit; consider adding evidence for: {', '.join(job.keyword_gaps[:3])}."
        return f"{top.capitalize()} fit based on title and description overlap."

    @classmethod
    def rank_jobs(
        cls,
        jobs: list[Job],
        cv_text: str,
        target_roles: list[str],
        top_k: int,
        location_hint: str = "",
    ) -> list[Job]:
        role_blob = " ".join(target_roles)
        needle = f"{cv_text}\n{role_blob}"
        ranked: list[Job] = []
        for job in jobs:
            loc_bonus = 0.07 if location_hint and location_hint.lower() in (job.location or "").lower() else 0.0
            role_bonus = 0.08 if any(r.lower() in job.title.lower() for r in target_roles) else 0.0
            score = cls.cosine_score(needle, f"{job.title} {job.description}") + loc_bonus + role_bonus
            job.score = round(score, 4)
            job.keyword_gaps = cls._keyword_gap_analysis(cv_text=cv_text, jd=job.description)
            job.fit_summary = cls._fit_summary(job)
            ranked.append(job)
        ranked.sort(key=lambda x: x.score, reverse=True)
        return ranked[:top_k]
