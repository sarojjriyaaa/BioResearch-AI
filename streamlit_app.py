"""
streamlit_app.py

BioResearch AI
AI-powered Biomedical Research Platform

Author: Riya Saroj
"""

from pathlib import Path
import time

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

st.set_page_config(
    page_title="BioResearch AI",
    page_icon="🧬",
    layout="wide",
    initial_sidebar_state="expanded",
)

load_dotenv()

css = (Path(__file__).parent / "assets" / "styles.css").read_text()
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

from agents.orchestrator import AgentOrchestrator
from components.analytics import render_analytics
from components.footer import render_footer
from components.header import render_header
from components.metrics import render_metrics
from components.paper_tab import render_evidence, render_papers
from components.review_tab import show_review
from components.sidebar import render_sidebar
from services.citation_service import to_ris
from services.pubmed_service import PubMedError


@st.cache_data(ttl=24 * 3600, max_entries=200, show_spinner=False)
def analyze(query, top_k):
    """Cached for a day, so repeated questions cost no API calls."""
    start = time.time()
    result = AgentOrchestrator().run(query=query, top_k=top_k)
    result["elapsed"] = time.time() - start
    return result


render_sidebar()
render_header()

# ----------------------------
# User Input
# ----------------------------

with st.form("search"):

    query = st.text_input(
        "🔍 Research question",
        placeholder="Example: Does metformin improve ovulation in PCOS?",
        max_chars=300,
    )
    top_k = st.slider("Papers to review", min_value=5, max_value=20, value=8)
    submitted = st.form_submit_button("🚀 Analyze literature", type="primary")

# ----------------------------
# Run Pipeline
# ----------------------------

if submitted:

    query = query.strip()
    st.session_state.pop("result", None)

    if not query:
        st.warning("Please enter a research question.")
    else:
        try:
            with st.spinner("Searching PubMed and reading abstracts..."):
                result = analyze(query, top_k)
            st.session_state.result = result
            # Do not keep a result whose review failed.
            if result["review"] and result["review"]["problem"]:
                analyze.clear(query, top_k)
        except PubMedError as error:
            st.error(f"{error} This is a connection problem, not an empty result. Try again in a minute.")

# ----------------------------
# Results (kept in the session, so downloads do not clear them)
# ----------------------------

result = st.session_state.get("result")

if result:

    st.subheader(result["query"])

    if not result["papers"]:
        st.info("PubMed returned no usable papers for this question. Try fewer or broader terms.")
    else:
        render_metrics(result["stats"], result["elapsed"])

        if result["retracted"]:
            st.warning(
                f"Left out {len(result['retracted'])} retracted paper(s): "
                + ", ".join(p["pmid"] for p in result["retracted"])
            )

        review_tab, evidence_tab, papers_tab, analytics_tab = st.tabs(
            ["📖 Review", "🧾 Evidence table", "📚 Papers", "📊 Analytics"]
        )

        with review_tab:
            show_review(result["review"])
            st.download_button(
                "Download review (.md)",
                f"# {result['query']}\n\n{result['review']['text']}\n",
                "literature_review.md",
                on_click="ignore",
            )

        with evidence_tab:
            render_evidence(result["evidence"])
            st.download_button(
                "Download table (.csv)",
                pd.DataFrame(result["evidence"]).to_csv(index=False).encode("utf-8-sig"),
                "evidence_table.csv",
                on_click="ignore",
            )

        with papers_tab:
            render_papers(result["papers"])
            st.download_button(
                "Download citations for Zotero or Mendeley (.ris)",
                to_ris(result["papers"]),
                "papers.ris",
                on_click="ignore",
            )

        with analytics_tab:
            render_analytics(result["visuals"], result["stats"]["filtered"])

    with st.expander("Searches sent to PubMed"):
        st.table(result["searches"])

render_footer()
