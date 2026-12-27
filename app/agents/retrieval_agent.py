"""
retrieval_agent.py

Literature Retrieval Agent

Author: Riya Saroj
Project: BioResearch AI
"""

from typing import Dict, List, Tuple

from services.pubmed_service import (
    PubMedError,
    fetch_articles,
    parse_articles,
    search_pubmed,
)


class RetrievalAgent:

    def retrieve(self, queries: List[str], max_results: int = 30) -> Tuple[List[Dict], List[Dict]]:
        """
        Return (papers, search log).

        Raises PubMedError when every search failed, so that "PubMed is down"
        never looks like "no papers exist".
        """
        pmids, log, last_error = {}, [], None

        for query in queries:
            try:
                found = search_pubmed(query, max_results)
                pmids.update(dict.fromkeys(found))
                log.append({"query": query, "result": f"{len(found)} papers"})
            except PubMedError as error:
                last_error = error
                log.append({"query": query, "result": str(error)})

        if last_error and not pmids:
            raise last_error

        return (parse_articles(fetch_articles(list(pmids))) if pmids else []), log
