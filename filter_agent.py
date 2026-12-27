"""
filter_agent.py

Paper Filtering Agent

Author: Riya Saroj
Project: BioResearch AI
"""


class FilterAgent:

    def filter(self, papers):
        """Return (usable papers, retracted papers)."""

        usable, retracted, seen = [], [], set()

        for paper in papers:

            if paper["pmid"] in seen:
                continue
            seen.add(paper["pmid"])

            if paper["retracted"]:
                retracted.append(paper)
            elif paper["title"] and len(paper["abstract"]) >= 100:
                usable.append(paper)

        return usable, retracted
