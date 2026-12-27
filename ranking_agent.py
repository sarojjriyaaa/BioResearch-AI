"""
ranking_agent.py

Semantic Ranking Agent

Author: Riya Saroj
Project: BioResearch AI
"""

from services.embedding_service import load_embedding_model, rank_papers


class RankingAgent:

    def rank(self, query, papers, top_k):

        if not papers:
            return []

        return rank_papers(query, papers, top_k, load_embedding_model())
