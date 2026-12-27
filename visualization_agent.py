from collections import Counter


class VisualizationAgent:

    def prepare(self, papers):

        return {
            "years": dict(Counter(p["year"] for p in papers if p["year"])),
            "study_types": dict(Counter(p["study_type"] for p in papers)),
            "journals": dict(Counter(p["journal"] for p in papers if p["journal"]).most_common(10)),
            "authors": Counter(a for p in papers for a in p["authors"]).most_common(10),
        }
