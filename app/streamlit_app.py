"""
streamlit_app.py

AbstractMate
AI-powered Biomedical Research Platform

Author: Riya Saroj
"""

from pathlib import Path
import time

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

st.set_page_config(
    page_title="AbstractMate",
    page_icon=str(Path(__file__).parent / "assets" / "logo.svg"),
    layout="wide",
    initial_sidebar_state="auto",  # open on computers, closed on phones
)

load_dotenv()
st.logo(str(Path(__file__).parent / "assets" / "logo.svg"), size="large")

css = (Path(__file__).parent / "assets" / "styles.css").read_text()
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)

from agents.orchestrator import AgentOrchestrator
from components.analytics import analytics_sections, render_analytics
from components.footer import render_footer
from components.header import render_header
from components.line_tab import render_line_finder
from components.metrics import render_metrics
from components.navigation import GUIDES, MODES, Menu, anchor, choose_tool, guide, headings_of, jump_to_results
from components.paper_tab import paper_sections, render_evidence, render_papers
from components.reader_tab import render_reader
from components.review_tab import show_review
from components.sidebar import render_sidebar
from services.citation_service import to_ris
from services.pubmed_service import PubMedError


@st.cache_resource(ttl=24 * 3600)
def result_cache():
    """Shared for a day, so repeated questions cost no API calls."""
    return {}


def analyze(query, top_k):
    cache = result_cache()
    if (query, top_k) in cache:
        return cache[query, top_k]

    start = time.time()
    with st.status("Searching PubMed, then reading and reviewing abstracts...", expanded=True) as status:
        try:
            result = AgentOrchestrator().run(query, top_k, progress=status.write)
        except Exception:
            status.update(label="Search failed", state="error", expanded=False)
            raise
        status.update(label="Done", state="complete", expanded=False)
    result["elapsed"] = time.time() - start

    # Do not keep a result whose review failed.
    if result["review"] and not result["review"]["problem"]:
        if len(cache) >= 200:
            cache.clear()
        cache[query, top_k] = result
    return result


menu_place = render_sidebar()
render_header()


def render_review():

    # ----------------------------
    # User Input
    # ----------------------------

    example = guide(MODES[0], opened="result" not in st.session_state)
    if example:
        st.session_state.question = GUIDES[MODES[0]]["example"]

    with st.form("search"):

        query = st.text_input(
            "🔍 Research question",
            placeholder="Example: Does metformin improve ovulation in PCOS?",
            max_chars=300,
            key="question",
        )
        top_k = st.slider("Papers to review", min_value=5, max_value=20, value=8)
        submitted = st.form_submit_button("🚀 Analyze literature", type="primary")

    # ----------------------------
    # Run Pipeline
    # ----------------------------

    if submitted or example:

        query = query.strip()
        for key in ("result", "result_page"):
            st.session_state.pop(key, None)

        if not query:
            st.warning("Please enter a research question.")
        else:
            try:
                st.session_state.result = analyze(query, top_k)
            except PubMedError as error:
                st.error(f"{error} This is a connection problem, not an empty result. Try again in a minute.")

    # ----------------------------
    # Results (kept in the session, so downloads do not clear them)
    # ----------------------------

    result = st.session_state.get("result")

    if result:

        st.subheader(result["query"], anchor="search-summary")

        if not result["papers"]:
            st.info("PubMed returned no usable papers for this question. Try fewer or broader terms.")
        else:
            render_metrics(result["stats"], result["elapsed"])

            if result["retracted"]:
                st.warning(
                    f"Left out {len(result['retracted'])} retracted paper(s): "
                    + ", ".join(p["pmid"] for p in result["retracted"])
                )

            pages = {
                "📖 Review": headings_of(result["review"]["text"]) + [("Download review", "get-review")],
                f"🧾 Evidence table ({len(result['evidence'])})": [
                    ("Compare the papers", "table"), ("Download table", "get-table")],
                f"📚 Papers ({len(result['papers'])})":
                    paper_sections(result["papers"]) + [("Download citations", "get-citations")],
                "📊 Analytics": analytics_sections(result["visuals"]),
            }
            anchor("results")
            jump_to_results()
            tabs = st.tabs(list(pages), key="result_page", on_change="rerun")
            review_tab, evidence_tab, papers_tab, analytics_tab = tabs
            current = next((name for name, tab in zip(pages, tabs) if tab.open), "📖 Review")
            menu.show(pages[current], list(pages), "result_page")

            with review_tab:
                show_review(result["review"])
                anchor("get-review")
                st.download_button(
                    "Download review (.md)",
                    f"# {result['query']}\n\n{result['review']['text']}\n",
                    "literature_review.md",
                    on_click="ignore",
                )

            with evidence_tab:
                anchor("table")
                st.caption("The reviewed papers side by side. Scroll right for the authors' conclusions.")
                render_evidence(result["evidence"])
                anchor("get-table")
                st.download_button(
                    "Download table (.csv)",
                    pd.DataFrame(result["evidence"]).to_csv(index=False).encode("utf-8-sig"),
                    "evidence_table.csv",
                    on_click="ignore",
                )

            with papers_tab:
                render_papers(result["papers"], result["highlights"])
                anchor("get-citations")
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


# ----------------------------
# Choose a tool
# ----------------------------

mode = choose_tool()
menu = Menu(menu_place)

if mode == MODES[0]:
    render_review()
elif mode == MODES[1]:
    render_line_finder(result_cache(), menu)
else:
    render_reader(result_cache(), menu)

render_footer()
