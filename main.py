"""
Command-line version.

    python app/main.py "DNMT1 inhibitors in colorectal cancer"
"""

import sys

from dotenv import load_dotenv

from agents.orchestrator import AgentOrchestrator


def main():

    if len(sys.argv) < 2:
        sys.exit('Usage: python app/main.py "your research question"')

    load_dotenv()
    result = AgentOrchestrator().run(" ".join(sys.argv[1:]), top_k=8)

    if not result["papers"]:
        sys.exit("PubMed returned no usable papers.")

    print(result["review"]["text"])


if __name__ == "__main__":
    main()
