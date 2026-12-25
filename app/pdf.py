"""Рендер конспекта в PDF с поддержкой кириллицы."""

from io import BytesIO

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

FONT_NAME = "DejaVuSans"


def render_pdf(title: str, body: str, font_path: str) -> bytes:
    """Собирает PDF: название лекции и текст конспекта."""
    pdfmetrics.registerFont(TTFont(FONT_NAME, font_path))

    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
    )
    title_style = ParagraphStyle(
        "title", fontName=FONT_NAME, fontSize=18, leading=24, spaceAfter=12
    )
    body_style = ParagraphStyle("body", fontName=FONT_NAME, fontSize=11, leading=16)

    story = [Paragraph(_escape(title), title_style), Spacer(1, 6)]
    for paragraph in body.split("\n\n"):
        text = paragraph.strip()
        if text:
            story.append(Paragraph(_escape(text), body_style))
            story.append(Spacer(1, 6))

    document.build(story)
    return buffer.getvalue()


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
