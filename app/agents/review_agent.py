"""
review_agent.py

AI Literature Review Agent

Author: Riya Saroj
Project: BioResearch AI
"""

from services.citation_service import check_citations, format_reference
from services.rag_service import (
    ReviewError,
    generate_literature_review,
    summarize_without_ai,
)


class ReviewAgent:

    def review(self, query, papers, progress=print):

        try:
            text, source = generate_literature_review(query, papers, progress)
            problem = ""
        except ReviewError as error:
            text, source, problem = summarize_without_ai(papers), "", str(error)

        text, cited, unknown = check_citations(text, papers)
        references = "\n".join(
            f"{i}. {format_reference(paper)}" for i, paper in enumerate(papers, start=1)
        )

        return {
            "text": f"{text}\n\n## References\n\n{references}",
            "source": source,
            "problem": problem,
            "cited": cited,
            "unknown": unknown,
        }
