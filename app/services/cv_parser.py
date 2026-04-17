from __future__ import annotations

import re
from pathlib import Path

from pypdf import PdfReader


class CVParser:
    @staticmethod
    def extract_pdf_text(path: Path) -> str:
        reader = PdfReader(str(path))
        text_blocks = []
        for page in reader.pages:
            extracted = page.extract_text() or ""
            text_blocks.append(extracted)
        text = "\n".join(text_blocks)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    @staticmethod
    def guess_roles(cv_text: str, max_roles: int = 6) -> list[str]:
        role_keywords = [
            "AI Engineer",
            "Machine Learning Engineer",
            "Data Analyst",
            "Data Scientist",
            "Python Developer",
            "Backend Engineer",
            "MLOps Engineer",
            "NLP Engineer",
            "Analytics Engineer",
        ]
        lower = cv_text.lower()
        hits = [role for role in role_keywords if role.lower() in lower]
        if hits:
            return hits[:max_roles]
        return ["AI Engineer", "Machine Learning Engineer", "Data Analyst"]

    @staticmethod
    def guess_contact(cv_text: str) -> dict[str, str]:
        email_match = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", cv_text)
        phone_match = re.search(r"(?:\+?\d[\d\s\-\(\)]{7,}\d)", cv_text)
        return {
            "email": email_match.group(0) if email_match else "",
            "phone": phone_match.group(0) if phone_match else "",
        }
