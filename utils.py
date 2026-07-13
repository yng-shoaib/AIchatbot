"""
utils.py
--------
Small helper functions used across the application:
    - allowed_file(): validates uploaded file extensions
    - extract_text_from_file(): reads uploaded text-based files
    - export_chat_to_pdf(): renders a chat's messages into a PDF file
"""

import re
from fpdf import FPDF
from config import Config


def allowed_file(filename):
    """Return True if the filename has an extension we accept."""
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_EXTENSIONS
    )


def extract_text_from_file(filepath):
    """
    Read a plain-text-like file and return its content as a string.
    Falls back to ignoring undecodable bytes rather than crashing.
    """
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()


def _sanitize_for_pdf(text):
    """
    FPDF's built-in fonts only support the 'latin-1' character set.
    Strip/replace characters that would otherwise raise an encoding error,
    so exports never fail just because a message contains an emoji, etc.
    """
    return text.encode("latin-1", "replace").decode("latin-1")


class _ChatPDF(FPDF):
    def header(self):
        self.set_font("helvetica", "B", 14)
        self.set_text_color(40, 40, 40)
        self.cell(0, 10, _sanitize_for_pdf(self.title_text), ln=True, align="C")
        self.set_draw_color(200, 200, 200)
        self.line(10, 20, 200, 20)
        self.ln(5)

    def footer(self):
        self.set_y(-15)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(150, 150, 150)
        self.cell(0, 10, f"Page {self.page_no()}", align="C")


def export_chat_to_pdf(chat, messages, output_path):
    """
    Render a chat and its messages into a PDF file at output_path.

    Args:
        chat: Chat model instance (used for the title)
        messages: iterable of Message model instances, oldest first
        output_path: full filesystem path to write the PDF to
    """
    pdf = _ChatPDF()
    pdf.title_text = chat.title or "Conversation"
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.add_page()

    for msg in messages:
        sender_label = "You" if msg.sender == "user" else "Assistant"
        timestamp = msg.timestamp.strftime("%Y-%m-%d %H:%M")

        pdf.set_font("helvetica", "B", 10)
        if msg.sender == "user":
            pdf.set_text_color(30, 90, 200)
        else:
            pdf.set_text_color(20, 140, 100)
        pdf.cell(0, 7, _sanitize_for_pdf(f"{sender_label}  -  {timestamp}"), ln=True)

        pdf.set_font("helvetica", "", 11)
        pdf.set_text_color(30, 30, 30)
        # Strip markdown symbols for a cleaner plain-text PDF rendering
        clean_text = re.sub(r"[`*_#>]", "", msg.message)
        pdf.multi_cell(0, 6, _sanitize_for_pdf(clean_text))
        pdf.ln(3)

    pdf.output(output_path)
    return output_path
