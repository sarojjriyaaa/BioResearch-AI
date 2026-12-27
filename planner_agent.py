"""
planner_agent.py

Turns a research question into PubMed searches.

Author: Riya Saroj
Project: BioResearch AI
"""

import re
from typing import Dict

# Words that narrow a PubMed search without adding meaning.
FILLER = set("""
a an and are as at be been by can cause causes could did do does effect effects
for from has have how i improve improves in increase increases influence into is
it its of on or reduce reduces role should that the their there these this to
was were what when where which who why will with would you affect affects help
helps work works tell me about explain
""".split())

STRONG_EVIDENCE = (
    "(meta-analysis[pt] OR systematic review[pt] OR randomized controlled trial[pt])"
)


class ResearchPlannerAgent:

    def plan(self, query: str) -> Dict:

        query = query.strip()

        # Leave hand-written PubMed syntax alone.
        if re.search(r'["\[\]]|\b(AND|OR|NOT)\b', query):
            topic = query
        else:
            words = re.sub(r"[?!.,;:()]+(?=\s|$)|(?<!\S)\(", " ", query).split()
            kept = [w for w in words if w.lower() not in FILLER or (w.isupper() and len(w) > 1)]
            topic = " ".join(kept) or query

        return {
            "main_topic": query,
            "queries": [
                topic,
                f"({topic}) AND {STRONG_EVIDENCE}",
                f"({topic}) AND review[pt]",
            ],
        }
