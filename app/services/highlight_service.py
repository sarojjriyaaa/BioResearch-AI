"""
highlight_service.py

Marks quotes inside an abstract. A quote counts only if its words really are
in the abstract, in that order, so the AI cannot highlight something invented.

Author: Riya Saroj
Project: BioResearch AI
"""

import html
import re
from typing import Dict, List, Optional, Tuple

LABELS = ["Problem", "Who was studied", "Treatment", "Method", "Outcome", "Result", "Conclusion"]

_MARK = re.compile(r"\[\[\s*(%s)\s*:\s*([^\[\]]+?)\s*\]\]" % "|".join(LABELS), re.IGNORECASE)

# Section names used in structured abstracts, for when no AI is available.
SECTIONS = {
    "Problem": "BACKGROUND|OBJECTIVES?|AIMS?|PURPOSE|INTRODUCTION|CONTEXT",
    "Who was studied": "PATIENTS?|PARTICIPANTS?|SUBJECTS|POPULATION|SETTING",
    "Treatment": "INTERVENTIONS?",
    "Method": "METHODS?|MATERIALS? AND METHODS?|PATIENTS AND METHODS|STUDY DESIGN|DESIGN|DATA SOURCES|"
              "SEARCH METHODS|SELECTION CRITERIA|DATA COLLECTION AND ANALYSIS",
    "Outcome": "MAIN OUTCOME MEASURES?|MAIN OUTCOMES?(?: AND MEASURES?)?|OUTCOMES?",
    "Result": "RESULTS?|MAIN RESULTS|FINDINGS",
    "Conclusion": "CONCLUSIONS?|AUTHORS' CONCLUSIONS|INTERPRETATION|CONCLUSIONS? AND RELEVANCE",
}


def locate(quote: str, text: str) -> Optional[Tuple[int, int]]:
    """Where the quote is in the text, ignoring case, spacing and punctuation."""
    words = re.findall(r"\w+", quote)
    if not words:
        return None
    match = re.search(r"(?<!\w)" + r"\W+".join(map(re.escape, words)) + r"(?!\w)", text, re.IGNORECASE)
    return match.span() if match else None


def split_sections(abstract: str) -> List[Dict]:
    """Highlights from the abstract's own headings, such as 'RESULTS:'."""
    marks = []
    for label, names in SECTIONS.items():
        for match in re.finditer(rf"(?:^|(?<=\s))(?:{names}):\s+", abstract):
            marks.append((match.start(), match.end(), label))
    marks.sort()
    return [
        {"label": label, "quote": abstract[start:end].strip(), "note": ""}
        for (_, start, label), end in zip(marks, [m[0] for m in marks[1:]] + [len(abstract)])
    ]


def read_marks(text: str) -> Tuple[str, str, List[str]]:
    """
    The AI marks phrases in a review as [[Result: some words]].

    Returns (plain text, markdown with coloured phrases, labels used). In the
    second one everything the AI wrote is escaped, so it is safe to show with
    HTML turned on.
    """
    used = []

    def colour(match):
        label = match.group(1).capitalize()
        if label not in used:
            used.append(label)
        return f'<mark class="hl hl-{LABELS.index(label)}" title="{label}">{match.group(2)}</mark>'

    def tidy(value):
        # Remove marks that the AI left unfinished or nested.
        value = re.sub(r"\[\[\s*(?:%s)\s*:\s*" % "|".join(LABELS), "", value, flags=re.IGNORECASE)
        return value.replace("[[", "").replace("]]", "")

    return tidy(_MARK.sub(r"\2", text)), tidy(_MARK.sub(colour, html.escape(text, quote=False))), [l for l in LABELS if l in used]


def legend(labels: List[str]) -> str:
    """What each colour means."""
    return '<div class="legend">' + "".join(
        f'<span class="hl hl-{LABELS.index(label)}">{label}</span>' for label in labels
    ) + "</div>"


def to_html(text: str, highlights: List[Dict]) -> str:
    """The text as safe HTML, with each quote marked. Overlaps keep the first."""
    spans = sorted(
        (*span, item["label"])
        for item in highlights
        if (span := locate(item["quote"], text))
    )
    parts, position = [], 0
    for start, end, label in spans:
        if start < position:
            continue
        kind = LABELS.index(label) if label in LABELS else "quote"
        parts.append(html.escape(text[position:start]))
        parts.append(
            f'<mark class="hl hl-{kind}"><b>{html.escape(label)}</b>{html.escape(text[start:end])}</mark>'
        )
        position = end
    parts.append(html.escape(text[position:]))
    return f'<div class="abstract">{"".join(parts)}</div>'
