"""
paper_tab.py

Displays the evidence table and retrieved research papers.

Author: Riya Saroj
Project: BioResearch AI
"""

import streamlit as st

from components.reader_tab import open_paper
from services.citation_service import pubmed_url


def render_evidence(evidence):

    st.dataframe(
        evidence,
        hide_index=True,
        column_config={"Link": st.column_config.LinkColumn(display_text="Open")},
    )


def render_papers(papers):

    for i, paper in enumerate(papers, start=1):

        with st.expander(f"{i}. {paper['title']}"):

            st.caption(
                f"{paper['journal']} · {paper['year']} · {paper['study_type']} · "
                f"[PMID {paper['pmid']}]({pubmed_url(paper['pmid'])})"
            )
            st.button("Read with AI", key=f"read_{paper['pmid']}", on_click=open_paper, args=(paper,))
            st.write(", ".join(paper["authors"]))
            st.write(paper["abstract"])
