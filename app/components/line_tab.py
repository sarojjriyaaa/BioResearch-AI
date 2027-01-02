"""
line_tab.py

Find a line: papers that say the same thing, word for word or in other words.

Author: Riya Saroj
Project: AbstractMate
"""

import streamlit as st

from agents.line_agent import LineAgent
from components.navigation import GUIDES, MODES, anchor, guide
from components.reader_tab import open_paper
from services.citation_service import pubmed_url
from services.europepmc_service import words_of
from services.highlight_service import to_html
from services.pubmed_service import PubMedError

ICONS = {"Says the same": "🟢", "Partly agrees": "🟡", "Disagrees": "🔴", "Related topic": "⚪"}


def _search(line, cache):

    key = ("line", " ".join(words_of(line)))
    if key in cache:
        return cache[key]
    with st.status("Searching for your line...", expanded=True) as status:
        try:
            result = LineAgent().find(line, progress=status.write)
        except Exception:
            status.update(label="Search failed", state="error", expanded=False)
            raise
        status.update(label="Done", state="complete", expanded=False)
    if not result["exact_problem"] and not result["note_problem"]:
        cache[key] = result
    return result


def _show_published(papers, line):

    for paper in papers:
        with st.container(border=True):
            st.markdown(f"**[{paper['title']}]({paper['url']})**")
            st.caption(" · ".join(filter(None, (
                paper["authors"][:120], paper["journal"], paper["year"],
                f"PMID {paper['pmid']}" if paper["pmid"] else "",
            ))))
            if paper.get("phrase"):
                st.write(f"Shares these words: “{paper['phrase']}”")
            if paper.get("context"):
                st.html(to_html(paper["context"], [{"label": "Match", "quote": paper.get("phrase", line)}]))


def _show_similar(matches):

    for match in matches:
        paper = match["paper"]
        with st.container(border=True):
            label = f"{ICONS[match['relation']]} **{match['relation']}** · " if match["relation"] else ""
            st.markdown(f"{label}{match['similarity']:.0%} similar in meaning")
            st.markdown(f"> {match['sentence']}")
            if match["note"]:
                st.write(match["note"])
            st.caption(
                f"{paper['title']} {paper['journal']} ({paper['year']}) · {paper['study_type']} · "
                f"[PMID {paper['pmid']}]({pubmed_url(paper['pmid'])})"
            )
            if paper["retracted"]:
                st.error("This paper has been retracted.")
            st.button("Read with AI", key=f"line_{paper['pmid']}", on_click=open_paper, args=(paper,))


def render_line_finder(cache, menu):

    example = guide(MODES[1], opened="line_result" not in st.session_state)
    if example:
        st.session_state.line_text = GUIDES[MODES[1]]["example"]

    with st.form("find_line"):
        line = st.text_area(
            "Paste one line",
            placeholder="Example: Metformin alone compared with placebo increases the ovulation rate in women with PCOS.",
            max_chars=400,
            key="line_text",
        )
        st.caption("Your line is sent to Europe PMC, PubMed and the AI. Do not paste confidential or unpublished results.")
        submitted = st.form_submit_button("Find this line", type="primary")

    if submitted or example:
        st.session_state.pop("line_result", None)
        line = " ".join(line.split())
        if len(words_of(line)) < 5:
            st.warning("Please paste a full line of at least 5 words.")
        else:
            try:
                st.session_state.line_result = _search(line, cache)
            except PubMedError as error:
                st.error(f"{error} This is a connection problem, not an empty result. Try again in a minute.")

    result = st.session_state.get("line_result")
    if not result:
        return

    menu.show([
        (f"Word for word ({result['exact_count']})", "word-for-word"),
        (f"Similar meaning ({len(result['similar'])})", "similar-meaning"),
        ("What this cannot see", "limits"),
    ])

    st.subheader("Word for word", anchor="word-for-word")
    if result["exact_problem"]:
        st.warning(result["exact_problem"])
    elif result["exact"]:
        shown = len(result["exact"])
        st.error(
            f"These exact words are already in {result['exact_count']} paper(s)"
            + (f". Here are the first {shown}." if result["exact_count"] > shown else ".")
            + " If you did not write them, quote and cite the source, or say it in your own words."
        )
        _show_published(result["exact"], result["line"])
    else:
        st.success("No paper in Europe PMC has this exact line.")
        if result["partial"]:
            st.write("These papers share part of it:")
            _show_published(result["partial"], result["line"])

    st.subheader("Similar meaning", anchor="similar-meaning")
    if result["note_problem"]:
        st.warning(
            f"The AI notes are unavailable ({result['note_problem']}). "
            "A high score can still mean the opposite, so read each sentence."
        )
    if result["similar"]:
        _show_similar(result["similar"])
    else:
        st.info("No similar sentence was found in the PubMed abstracts that were searched.")

    anchor("limits")
    st.caption(
        "This is not a plagiarism checker. It covers abstracts and free full-text papers only, "
        "so a line that is not found here may still have been published."
    )
