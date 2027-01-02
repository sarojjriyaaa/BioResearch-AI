"""
pubmed_service.py

Handles communication with the PubMed API (NCBI E-utilities).

Optional environment variables:
    NCBI_API_KEY  raises the limit from 3 to 10 requests per second
    NCBI_EMAIL    lets NCBI contact you instead of blocking the app

Author: Riya Saroj
Project: BioResearch AI
"""

import json
import os
import re
import threading
import time
import xml.etree.ElementTree as ET
from typing import Dict, List

import requests

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
MAX_ATTEMPTS = 4

_lock = threading.Lock()
_last_request = 0.0


class PubMedError(RuntimeError):
    """PubMed could not be reached or refused the request."""


def _wait_for_slot():
    """Keep the whole app under NCBI's requests-per-second limit."""
    global _last_request
    gap = 0.11 if os.getenv("NCBI_API_KEY") else 0.36
    with _lock:
        delay = _last_request + gap - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        _last_request = time.monotonic()


def _request(endpoint: str, params: Dict) -> requests.Response:
    params = {**params, "tool": "BioResearchAI"}
    if os.getenv("NCBI_EMAIL"):
        params["email"] = os.environ["NCBI_EMAIL"]
    if os.getenv("NCBI_API_KEY"):
        params["api_key"] = os.environ["NCBI_API_KEY"]

    reason = "no response"
    for attempt in range(MAX_ATTEMPTS):
        if attempt:
            time.sleep(2 ** (attempt - 1))
        _wait_for_slot()
        try:
            # POST keeps the API key out of URLs and error messages.
            response = requests.post(BASE_URL + endpoint, data=params, timeout=15)
        except requests.exceptions.RequestException as error:
            reason = type(error).__name__
            continue
        if response.status_code == 200:
            return response
        reason = f"HTTP {response.status_code}"
        if response.status_code != 429 and response.status_code < 500:
            break
    raise PubMedError(f"PubMed request failed ({reason}).")


def search_pubmed(query: str, max_results: int = 100) -> List[str]:
    """Return PMIDs for a query, most relevant first."""
    response = _request("esearch.fcgi", {
        "db": "pubmed",
        "term": query,
        "retmode": "json",
        "retmax": max_results,
        "sort": "relevance",
    })
    try:
        # strict=False: NCBI sometimes sends raw control characters
        result = json.loads(response.text, strict=False)["esearchresult"]
    except (ValueError, KeyError) as error:
        raise PubMedError("PubMed sent an unreadable search reply.") from error
    if "idlist" not in result:
        raise PubMedError(f"PubMed rejected the search: {result.get('ERROR', 'unknown error')}")
    return result["idlist"]


def fetch_articles(pmids: List[str]) -> ET.Element:
    """Download full records for the given PMIDs."""
    merged = ET.Element("PubmedArticleSet")
    for start in range(0, len(pmids), 100):
        response = _request("efetch.fcgi", {
            "db": "pubmed",
            "id": ",".join(pmids[start:start + 100]),
            "retmode": "xml",
        })
        try:
            merged.extend(ET.fromstring(response.content))
        except ET.ParseError as error:
            raise PubMedError("PubMed sent an unreadable article record.") from error
    return merged


def _text(element) -> str:
    """All text inside an element, including inside <i>, <sup> and <sub>."""
    if element is None:
        return ""
    return re.sub(r"\s+", " ", "".join(element.itertext())).strip()


def _study_type(types: List[str]) -> str:
    """Strongest study design among NLM's publication types."""
    for name in (
        "Meta-Analysis",
        "Systematic Review",
        "Practice Guideline",
        "Randomized Controlled Trial",
        "Clinical Trial",
        "Observational Study",
        "Case Reports",
        "Review",
    ):
        if any(t == name or (name == "Clinical Trial" and t.startswith(name)) for t in types):
            return name
    return "Not specified"


def extract_paper(pubmed_article: ET.Element) -> Dict:
    """Extract metadata from a single PubMed article."""
    medline = pubmed_article.find("MedlineCitation")
    article = medline.find("Article")

    sections, conclusion = [], ""
    for item in article.findall("Abstract/AbstractText"):
        text = _text(item)
        if not text:
            continue
        label = item.get("Label", "")
        if "CONCLU" in label.upper() or item.get("NlmCategory") == "CONCLUSIONS":
            conclusion = f"{conclusion} {text}".strip()
        sections.append(f"{label}: {text}" if label else text)

    date = article.find("Journal/JournalIssue/PubDate")
    year = re.search(r"\d{4}", _text(date))

    authors = []
    for author in article.findall("AuthorList/Author"):
        name = " ".join(filter(None, (
            _text(author.find("ForeName")),
            _text(author.find("LastName")),
        ))) or _text(author.find("CollectiveName"))
        if name and name not in authors:
            authors.append(name)

    doi = pmcid = ""
    for item in pubmed_article.findall("PubmedData/ArticleIdList/ArticleId"):
        if item.get("IdType") == "doi":
            doi = _text(item)
        elif item.get("IdType") == "pmc":
            pmcid = _text(item)

    types = [_text(t) for t in article.findall("PublicationTypeList/PublicationType")]
    retracted = "Retracted Publication" in types or any(
        c.get("RefType") == "RetractionIn"
        for c in medline.findall("CommentsCorrectionsList/CommentsCorrections")
    )

    return {
        "pmid": _text(medline.find("PMID")),
        "title": _text(article.find("ArticleTitle")),
        "abstract": " ".join(sections),
        "conclusion": conclusion,
        "journal": _text(article.find("Journal/Title")),
        "year": year.group() if year else "",
        "authors": authors,
        "doi": doi,
        "pmcid": pmcid,
        "study_type": _study_type(types),
        "retracted": retracted,
    }


def parse_articles(root: ET.Element) -> List[Dict]:
    """Parse all PubMed articles from XML (book chapters are skipped)."""
    return [extract_paper(article) for article in root.findall("PubmedArticle")]
