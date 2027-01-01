import re
from email import message_from_bytes, policy
from html import unescape
from pathlib import Path

from docx import Document
from pypdf import PdfReader


def parse_pdf(path):
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def parse_docx(path):
    document = Document(str(path))
    rows = [" | ".join(cell.text for cell in row.cells) for table in document.tables for row in table.rows]
    return "\n".join([paragraph.text for paragraph in document.paragraphs] + rows)


def parse_email(path):
    message = message_from_bytes(Path(path).read_bytes(), policy=policy.default)
    body = message.get_body(("plain", "html"))
    text = body.get_content() if body else ""
    if body and body.get_content_subtype() == "html":
        text = unescape(re.sub(r"<(style|script).*?</\1>|<[^>]+>", " ", text, flags=re.S | re.I))
    return f"Subject: {message['subject'] or ''}\n{text}"


def parse_text(path):
    return Path(path).read_text(encoding="utf-8")


PARSERS = {".pdf": parse_pdf, ".docx": parse_docx, ".eml": parse_email, ".txt": parse_text}


def load_documents(folder):
    """The text of every supported file in the folder, by file name."""
    texts = {path.name: PARSERS[path.suffix.lower()](path)
             for path in sorted(Path(folder).glob("*")) if path.suffix.lower() in PARSERS}
    return {name: text for name, text in texts.items() if text.strip()}
