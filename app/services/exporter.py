from __future__ import annotations

import re
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen.canvas import Canvas


class ExporterService:
    @staticmethod
    def markdown_to_text(markdown: str) -> str:
        text = re.sub(r"`{1,3}.*?`{1,3}", "", markdown, flags=re.S)
        text = re.sub(r"^#{1,6}\s*", "", text, flags=re.M)
        text = re.sub(r"\*\*(.*?)\*\*", r"\1", text)
        text = re.sub(r"\*(.*?)\*", r"\1", text)
        text = re.sub(r"\[(.*?)\]\((.*?)\)", r"\1 (\2)", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    @classmethod
    def write_pdf(cls, markdown: str, output_path: Path, title: str) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        canvas = Canvas(str(output_path), pagesize=A4)
        width, height = A4
        margin_x = 48
        y = height - 56

        canvas.setTitle(title)
        canvas.setFont("Helvetica-Bold", 13)
        canvas.drawString(margin_x, y, title)
        y -= 24

        canvas.setFont("Helvetica", 10)
        for para in cls.markdown_to_text(markdown).split("\n"):
            line = para.strip() or " "
            for chunk in cls._wrap(line, 95):
                if y < 52:
                    canvas.showPage()
                    canvas.setFont("Helvetica", 10)
                    y = height - 56
                canvas.drawString(margin_x, y, chunk)
                y -= 14

        canvas.save()

    @staticmethod
    def _wrap(text: str, width: int) -> list[str]:
        if len(text) <= width:
            return [text]
        words = text.split()
        lines: list[str] = []
        current: list[str] = []
        for word in words:
            trial = " ".join(current + [word])
            if len(trial) <= width:
                current.append(word)
            else:
                lines.append(" ".join(current))
                current = [word]
        if current:
            lines.append(" ".join(current))
        return lines
