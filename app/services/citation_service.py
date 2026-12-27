"""
citation_service.py

Checks the PMIDs in a generated review and builds references and exports
from PubMed metadata, so the language model never writes a reference itself.

Author: Riya Saroj
Project: BioResearch AI
"""

import re
from typing import Dict, List, Tuple

_GROUP = re.compile(
    r"PMIDs?\s*:?\s*\d{1,9}(?:\s*(?:,|;|&|and)+\s*(?:PMIDs?\s*:?\s*)?\d{1,9}\b)*",
    re.IGNORECASE,
)


def pubmed_url(pmid: str) -> str:
    return f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"


def check_citations(review: str, papers: List[Dict]) -> Tuple[str, List[str], List[str]]:
    """
    Link every cited PMID that was retrieved and mark every one that was not.

    Returns (review, cited PMIDs, unknown PMIDs).
    """
    known = {paper["pmid"] for paper in papers}
    cited, unknown = [], []

    def link(match):
        pmid = match.group()
        found = pmid in known
        target = cited if found else unknown
        if pmid not in target:
            target.append(pmid)
        return f"[{pmid}]({pubmed_url(pmid)})" if found else f"{pmid} ⚠️ not in the retrieved papers"

    checked = _GROUP.sub(lambda group: re.sub(r"\d+", link, group.group()), review)
    return checked, cited, unknown


def format_reference(paper: Dict) -> str:
    authors = ", ".join(paper["authors"][:3])
    if len(paper["authors"]) > 3:
        authors += ", et al"
    parts = [authors, paper["title"].rstrip("."), f"{paper['journal']} ({paper['year'] or 'n.d.'})"]
    text = ". ".join(part for part in parts if part).replace("?. ", "? ")
    if paper["doi"]:
        text += f". doi:{paper['doi']}"
    return f"{text}. PMID: [{paper['pmid']}]({pubmed_url(paper['pmid'])})"


def to_ris(papers: List[Dict]) -> str:
    """RIS file for Zotero, Mendeley or EndNote."""
    lines = []
    for paper in papers:
        lines.append("TY  - JOUR")
        lines += [f"AU  - {author}" for author in paper["authors"]]
        for tag, value in (
            ("TI", paper["title"]),
            ("JO", paper["journal"]),
            ("PY", paper["year"]),
            ("DO", paper["doi"]),
            ("AN", paper["pmid"]),
            ("UR", pubmed_url(paper["pmid"])),
            ("AB", paper["abstract"]),
        ):
            if value:
                lines.append(f"{tag}  - {value}")
        lines += ["ER  - ", ""]
    return "\n".join(lines)
