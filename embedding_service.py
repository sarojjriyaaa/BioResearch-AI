"""
embedding_service.py

Creates vector embeddings and searches them with FAISS.

Author: Riya Saroj
Project: BioResearch AI
"""

from functools import lru_cache
from typing import Dict, List

import faiss
import numpy as np


@lru_cache(maxsize=1)
def load_embedding_model():
    """Loaded once per server, not once per click."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer("all-MiniLM-L6-v2")


def embed(texts: List[str], model) -> np.ndarray:
    vectors = np.array(
        model.encode(texts, convert_to_numpy=True, show_progress_bar=False),
        dtype=np.float32,
    )
    faiss.normalize_L2(vectors)
    return vectors


def rank_papers(query: str, papers: List[Dict], top_k: int, model) -> List[Dict]:
    """Papers closest in meaning to the query, with a cosine similarity score."""
    if not papers:
        return []

    vectors = embed([f"{p['title']}\n\n{p['abstract']}" for p in papers], model)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)

    # Asking FAISS for more results than exist makes it return index -1,
    # which would silently repeat the last paper.
    scores, positions = index.search(embed([query], model), min(top_k, len(papers)))

    return [
        {**papers[position], "similarity": round(float(score), 3)}
        for score, position in zip(scores[0], positions[0])
    ]
