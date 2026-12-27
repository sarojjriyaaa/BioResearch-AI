"""
orchestrator.py

Multi-Agent Workflow

Author: Riya Saroj
Project: BioResearch AI
"""

from agents.evidence_agent import EvidenceAgent
from agents.filter_agent import FilterAgent
from agents.planner_agent import ResearchPlannerAgent
from agents.ranking_agent import RankingAgent
from agents.retrieval_agent import RetrievalAgent
from agents.review_agent import ReviewAgent
from agents.visualization_agent import VisualizationAgent


class AgentOrchestrator:

    def run(self, query, top_k):

        plan = ResearchPlannerAgent().plan(query)
        papers, log = RetrievalAgent().retrieve(plan["queries"])
        usable, retracted = FilterAgent().filter(papers)
        ranked = RankingAgent().rank(query, usable, top_k)

        return {
            "query": query,
            "searches": log,
            "papers": ranked,
            "retracted": retracted,
            "evidence": EvidenceAgent().extract(ranked),
            # No papers means no review: a model must never fill that gap.
            "review": ReviewAgent().review(query, ranked) if ranked else None,
            # Charts describe everything usable that was found, not just the top few.
            "visuals": VisualizationAgent().prepare(usable),
            "stats": {
                "retrieved": len(papers),
                "filtered": len(usable),
                "ranked": len(ranked),
            },
        }
