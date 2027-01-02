"""
fulltext_service.py

Gets the whole paper, from PubMed Central when it is free there, or from a
PDF that the user uploads, and picks the passages that fit a question.

Author: Riya Saroj
Project: AbstractMate
"""

import io
import re
import unicodedata
import xml.etree.ElementTree as ET
from typing import Dict, List, Optional

from pypdf import PdfReader
from pypdf.errors import PyPdfError

from services.embedding_service import embed
from services.pubmed_service import PubMedError, _request, _text

MAX_PAGES = 80
PASSAGE_LENGTH = 1200


class FullTextError(RuntimeError):
    """The full text could not be read. The message is safe to show."""


def _split(text: str, where: str) -> List[Dict]:
    """Passages of a readable size that end at the end of a sentence."""
    passages, current = [], ""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if current and len(current) + len(sentence) > PASSAGE_LENGTH:
            passages.append({"where": where, "text": current})
            current = ""
        current = f"{current} {sentence}".strip()
    if len(current) > 30:
        passages.append({"where": where, "text": current})
    return passages


def from_pmc(pmcid: str) -> List[Dict]:
    """Passages of a free full-text paper, each with its section name."""
    response = _request("efetch.fcgi", {"db": "pmc", "id": pmcid.removeprefix("PMC"), "retmode": "xml"})
    try:
        root = ET.fromstring(response.content)
    except ET.ParseError as error:
        raise PubMedError("PubMed Central sent an unreadable article.") from error

    body = root.find(".//body")
    if body is None:
        raise FullTextError(
            "The publisher does not let apps download this paper's full text. You can upload the PDF instead."
        )

    passages = []

    def walk(node, section):
        title = _text(node.find("title")) if node.tag == "sec" else ""
        # Keep the main heading, such as Methods, in front of a sub-heading.
        section = f"{section}: {title}" if section and title else title or section
        text = " ".join(_text(child) for child in node if child.tag in ("p", "list", "disp-quote"))
        if text:
            passages.extend(_split(text, section or "Text"))
        for child in node:
            if child.tag == "sec":
                walk(child, section.split(": ")[0] if section else "")
            elif child.tag in ("table-wrap", "fig"):
                caption = " ".join(filter(None, (_text(child.find("label")), _text(child.find("caption")))))
                cells = " | ".join(_text(c) for c in child.iter() if c.tag in ("td", "th"))
                passages.extend(_split(f"{caption} {cells}".strip(), _text(child.find("label")) or "Table or figure"))

    walk(body, "")
    if not passages:
        raise FullTextError("This paper's full text is empty in PubMed Central. You can upload the PDF instead.")
    return passages


def from_pdf(data: bytes) -> List[Dict]:
    """Passages of a PDF, each with its page number."""
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted and not reader.decrypt(""):
            raise FullTextError("This PDF is locked with a password.")
        pages = [page.extract_text() or "" for page in reader.pages[:MAX_PAGES]]
    except FullTextError:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        raise FullTextError("This PDF could not be read. Try downloading it again.") from error

    passages = []
    for number, text in enumerate(pages, start=1):
        text = re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])", "", text)  # words broken across lines
        passages.extend(_split(re.sub(r"\s+", " ", text).strip(), f"Page {number}"))
    if sum(len(p["text"]) for p in passages) < 500:
        raise FullTextError("This PDF has almost no text in it. It may be a scan, which the app cannot read.")
    return passages


HEADINGS = re.compile(
    r"(?:\d+\.?\s*)?(abstract|summary|introduction|background|(?:materials?|patients) and methods?|methods?|methodology|"
    r"results?(?: and discussion)?|discussion|limitations|conclusions?)\s*[:.]?", re.IGNORECASE)


def from_text(text: str) -> List[Dict]:
    """Passages of pasted text, named after the paper's headings where there are any."""
    if len(text.strip()) < 200:
        raise FullTextError("That is too short to be a paper. Please paste at least the whole abstract.")
    passages, where, number = [], "", 0
    for block in re.split(r"\n+", text):
        block = re.sub(r"\s+", " ", block).strip()
        if heading := HEADINGS.fullmatch(block):
            where = heading.group(1).capitalize()
        elif block:
            number += 1
            passages.extend(_split(block, where or f"Paragraph {number}"))
    return passages or [{"where": "Text", "text": text.strip()}]


def _letters(text: str) -> str:
    """Letters and digits only. PDFs break words and lines in odd places, and add reference numbers."""
    text = re.sub(r"\[\d+(?:\s*[-–,]\s*\d+)*\]", "", unicodedata.normalize("NFKC", text))
    return re.sub(r"[\W_]+", "", text).lower()


def find_quote(quote: str, passages: List[Dict]) -> Optional[str]:
    """Where the quote is in the paper, even when it runs over two passages. None when it is not there."""
    wanted = _letters(quote)
    if len(wanted) < 8:
        return None
    parts = [_letters(p["text"]) for p in passages]
    place = "".join(parts).find(wanted)
    if place < 0:
        return None
    for passage, part in zip(passages, parts):
        if place < len(part):
            return passage["where"]
        place -= len(part)
    return None


def whole_text(passages: List[Dict], limit: int = 100_000) -> str:
    """The paper as one text for a summary, without its reference list."""
    text = "\n\n".join(f"[{p['where']}]\n{p['text']}" for p in passages)
    ends = [m.start() for m in re.finditer(r"\b(?:References|REFERENCES|Bibliography|Works Cited)\b", text)]
    if ends and ends[-1] > len(text) * 0.4:
        text = text[:ends[-1]]
    return text[:limit]


def choose_passages(question: str, passages: List[Dict], model, limit: int = 14) -> List[Dict]:
    """The passages closest in meaning to the question, in reading order."""
    if len(passages) <= limit:
        return passages
    scores = embed([f"{p['where']}. {p['text']}" for p in passages], model) @ embed([question], model)[0]
    return [passages[i] for i in sorted(scores.argsort()[::-1][:limit])]
