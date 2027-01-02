"""
orchestrator.py

Multi-Agent Workflow

Author: Riya Saroj
Project: BioResearch AI
"""

import time
from concurrent.futures import ThreadPoolExecutor

from agents.evidence_agent import EvidenceAgent
from agents.filter_agent import FilterAgent
from agents.planner_agent import ResearchPlannerAgent
from agents.ranking_agent import RankingAgent
from agents.reader_agent import ReaderAgent
from agents.retrieval_agent import RetrievalAgent
from agents.review_agent import ReviewAgent
from agents.visualization_agent import VisualizationAgent


class AgentOrchestrator:

    def run(self, query, top_k, progress=print):
        """progress is called with one line of text as each step finishes."""

        start = time.monotonic()

        def report(message):
            progress(f"{message} ({time.monotonic() - start:.0f} s)")

        plan = ResearchPlannerAgent().plan(query)
        papers, log = RetrievalAgent().retrieve(plan["queries"])
        report(f"Found {len(papers)} papers in PubMed")
        usable, retracted = FilterAgent().filter(papers)
        ranked = RankingAgent().rank(query, usable, top_k)
        report(f"Ranked {len(usable)} usable abstracts by meaning")

        # No papers means no review: a model must never fill that gap.
        review, highlights = None, {}
        if ranked:
            # Both wait on the AI, so run them together. Only this thread may write to the page.
            with ThreadPoolExecutor(1) as pool:
                marking = pool.submit(ReaderAgent().highlight_many, ranked, lambda message: None)
                review = ReviewAgent().review(query, ranked, report)
                report(f"Review written by {review['source']}" if review["source"] else "AI writer unavailable")
                highlights = marking.result()
            report("Marked the key parts of each abstract")

        return {
            "query": query,
            "searches": log,
            "papers": ranked,
            "retracted": retracted,
            "evidence": EvidenceAgent().extract(ranked),
            "review": review,
            "highlights": highlights,
            # Charts describe everything usable that was found, not just the top few.
            "visuals": VisualizationAgent().prepare(usable),
            "stats": {
                "retrieved": len(papers),
                "filtered": len(usable),
                "ranked": len(ranked),
            },
        }
