"""
evidence_agent.py

Builds the evidence table from PubMed's own metadata.

Author: Riya Saroj
Project: BioResearch AI
"""

from typing import Dict, List

from services.citation_service import pubmed_url


class EvidenceAgent:

    def extract(self, papers: List[Dict]) -> List[Dict]:

        return [
            {
                "PMID": paper["pmid"],
                "Year": paper["year"],
                "Study type": paper["study_type"],
                "Title": paper["title"],
                "Authors' conclusion": paper["conclusion"] or "See abstract",
                "Journal": paper["journal"],
                "Similarity": paper["similarity"],
                "Link": pubmed_url(paper["pmid"]),
            }
            for paper in papers
        ]
