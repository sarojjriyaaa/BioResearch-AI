"""
review_agent.py

AI Literature Review Agent

Author: Riya Saroj
Project: BioResearch AI
"""

import html

from services.citation_service import check_citations, format_reference
from services.highlight_service import read_marks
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

        plain, coloured, labels = read_marks(text)
        plain, cited, unknown = check_citations(plain, papers)
        coloured = check_citations(coloured, papers)[0]
        references = "\n".join(
            f"{i}. {format_reference(paper)}" for i, paper in enumerate(papers, start=1)
        )

        return {
            "text": f"{plain}\n\n## References\n\n{references}",
            "coloured": f"{coloured}\n\n## References\n\n{html.escape(references, quote=False)}",
            "labels": labels,
            "source": source,
            "problem": problem,
            "cited": cited,
            "unknown": unknown,
        }
