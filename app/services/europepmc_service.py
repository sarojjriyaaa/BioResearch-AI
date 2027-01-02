"""
europepmc_service.py

Finds an exact line in Europe PMC, which searches abstracts and the full text
of free papers. No API key is needed.

Author: Riya Saroj
Project: BioResearch AI
"""

import re
import xml.etree.ElementTree as ET
from typing import Dict, List, Tuple

import requests

BASE_URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/"


class EuropePMCError(RuntimeError):
    """Europe PMC could not be reached."""


def words_of(text: str) -> List[str]:
    return re.findall(r"\w+", text.lower())


def find_phrase(phrase: str, limit: int = 5) -> Tuple[int, List[Dict]]:
    """Return (number of papers with these words in this order, the first few)."""
    try:
        response = requests.get(
            BASE_URL + "search",
            params={
                "query": '"' + " ".join(re.sub(r'["\\]+', " ", phrase).split()) + '"',
                "format": "json",
                "resultType": "lite",
                "pageSize": limit,
            },
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()
        found = (data.get("resultList") or {}).get("result") or []
        count = int(data["hitCount"])
    except (requests.exceptions.RequestException, KeyError, TypeError, ValueError) as error:
        raise EuropePMCError("Europe PMC did not answer, so the exact-line search did not run.") from error

    return count, [
        {
            "pmid": paper.get("pmid", ""),
            "pmcid": paper.get("pmcid", ""),
            "title": re.sub(r"<[^>]+>", "", paper.get("title", "Untitled")),
            "authors": paper.get("authorString", ""),
            "journal": paper.get("journalTitle", ""),
            "year": paper.get("pubYear", ""),
            "url": f"https://europepmc.org/article/{paper.get('source', 'MED')}/{paper.get('id', '')}",
        }
        for paper in found
    ]


def sentence_in_full_text(pmcid: str, phrase: str) -> str:
    """The passage around the phrase in a free full-text paper, or ''."""
    if not re.fullmatch(r"PMC\d+", pmcid):
        return ""
    try:
        response = requests.get(f"{BASE_URL}{pmcid}/fullTextXML", timeout=15)
        response.raise_for_status()
        root = ET.fromstring(response.content)
    except (requests.exceptions.RequestException, ET.ParseError):
        return ""
    pattern = re.compile(r"\W+".join(map(re.escape, words_of(phrase))), re.IGNORECASE)
    for paragraph in root.iter("p"):
        text = re.sub(r"\s+", " ", "".join(paragraph.itertext())).strip()
        match = pattern.search(text)
        if match:
            start, end = max(match.start() - 120, 0), match.end() + 120
            return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")
    return ""
