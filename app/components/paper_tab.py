"""
paper_tab.py

Displays the evidence table and retrieved research papers.

Author: Riya Saroj
Project: BioResearch AI
"""

import streamlit as st

from components.reader_tab import notes_html, open_paper
from services.citation_service import pubmed_url
from services.highlight_service import LABELS, legend, to_html


def render_evidence(evidence):

    st.dataframe(
        evidence,
        hide_index=True,
        column_config={"Link": st.column_config.LinkColumn(display_text="Open")},
    )


def render_papers(papers, highlights):

    used = {h["label"] for marks in highlights.values() for h in marks}
    st.caption("Open a paper to see its abstract with the key parts marked.")
    if used:
        st.html(legend([label for label in LABELS if label in used]))

    for i, paper in enumerate(papers, start=1):

        with st.expander(f"{i}. {paper['title']}"):

            st.caption(
                f"{paper['journal']} · {paper['year']} · {paper['study_type']} · "
                f"[PMID {paper['pmid']}]({pubmed_url(paper['pmid'])})"
            )
            st.button("Read with AI", key=f"read_{paper['pmid']}", on_click=open_paper, args=(paper,))
            st.write(", ".join(paper["authors"]))

            marks = highlights.get(paper["pmid"], [])
            st.html(to_html(paper["abstract"], marks))
            if notes := notes_html(marks):
                st.html(notes)
