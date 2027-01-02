"""
reader_tab.py

Read one paper: highlighted abstract, simple notes, word meanings, and
questions about the abstract or the whole paper.

Author: Riya Saroj
Project: BioResearch AI
"""

import hashlib
import html
import re

import streamlit as st

from agents.reader_agent import LANGUAGES, ReaderAgent
from components.navigation import MODES, on_this_page
from services.citation_service import format_reference, pubmed_url
from services.fulltext_service import FullTextError, from_pdf, from_pmc
from services.highlight_service import LABELS, to_html
from services.pubmed_service import PubMedError, fetch_articles, parse_articles
from services.rag_service import ReviewError

MAX_QUESTIONS = 20
STARTERS = [
    "What did they find, in simple words?",
    "How strong is this evidence?",
    "What are the limits of this study?",
]


def notes_html(highlights):
    """A row for each highlight that has a note."""
    return "".join(
        f'<div class="note"><span class="hl hl-{LABELS.index(h["label"])}">{h["label"]}</span>'
        f'<p>{html.escape(h["note"])}</p></div>'
        for h in highlights if h["note"]
    )


def _set_paper(paper):
    if st.session_state.get("reader", {}).get("pmid") != paper["pmid"]:
        for key in ("reader_chat", "reader_meanings", "reader_full"):
            st.session_state.pop(key, None)
    st.session_state.reader = paper


def open_paper(paper):
    """Button callback: show this paper in the reader."""
    _set_paper(paper)
    st.session_state.mode = MODES[2]


def _read_pdf(upload):
    """Passages of an uploaded PDF, or None after showing what went wrong."""
    try:
        with st.spinner("Reading the PDF..."):
            return from_pdf(upload.getvalue())
    except FullTextError as error:
        st.error(str(error))
        return None


def _choose_paper():

    with st.form("open_paper"):
        typed = st.text_input("PMID or PubMed link", placeholder="Example: 22808990", max_chars=200)
        upload = st.file_uploader("Or upload a paper as a PDF", type="pdf", max_upload_size=25)
        st.caption("A PDF is read by the AI service. Upload only papers you may share, and nothing confidential.")
        submitted = st.form_submit_button("Open paper", type="primary")

    if not submitted:
        return

    if typed.strip():
        match = re.fullmatch(
            r"\s*(?:\S*pubmed\.ncbi\.nlm\.nih\.gov/|\S*/pubmed/|PMID:?\s*)?(\d{1,9})(?:/\S*)?\s*", typed, re.IGNORECASE)
        if not match:
            st.warning("Please enter a PMID, such as 22808990, or a PubMed link.")
            return
        try:
            with st.spinner("Getting the paper from PubMed..."):
                papers = parse_articles(fetch_articles([match.group(1)]))
        except PubMedError as error:
            st.error(f"{error} Try again in a minute.")
            return
        if not papers:
            st.warning(f"PubMed has no article with PMID {match.group(1)}.")
            return
        _set_paper(papers[0])
        if upload and (passages := _read_pdf(upload)):
            st.session_state.reader_full = passages
    elif upload:
        if passages := _read_pdf(upload):
            _set_paper({
                "pmid": "pdf-" + hashlib.sha256(upload.getvalue()).hexdigest()[:12],
                "title": re.sub(r"\.pdf$", "", upload.name, flags=re.IGNORECASE),
                "abstract": "", "study_type": "", "year": "", "journal": "", "authors": [],
                "doi": "", "pmcid": "", "retracted": False, "conclusion": "",
            })
            st.session_state.reader_full = passages
    else:
        st.warning("Please enter a PMID or upload a PDF.")


def _explanation(paper, language, cache):

    key = ("explain", paper["pmid"], language)
    if key not in cache:
        with st.spinner("Reading the abstract and writing notes..."):
            explained = ReaderAgent().explain(paper, language)
        if explained["problem"]:
            return explained
        cache[key] = explained
    return cache[key]


def _show_explanation(paper, explained):

    if explained["problem"]:
        st.warning(
            f"The AI reader is unavailable ({explained['problem']}). "
            + ("The colours show the abstract's own sections." if explained["highlights"]
               else "Here is the plain abstract.")
        )
    st.subheader("Abstract", anchor="abstract")
    if explained["summary"]:
        st.info(f"**In simple words:** {explained['summary']}")

    st.html(to_html(paper["abstract"], explained["highlights"]))

    notes = notes_html(explained["highlights"])
    if notes:
        st.subheader("What each part means", anchor="notes")
        st.html(notes)

    if not explained["problem"]:
        st.subheader("Check before you cite", anchor="check")
        for caution in explained["before_citing"]:
            st.markdown(f"- {caution}")
        st.markdown("- These notes come from the abstract only. Confirm the numbers and methods in the full paper.")


def _show_meanings(paper, language):

    st.subheader("Explain a word or line", anchor="words")

    with st.form("meaning", clear_on_submit=True):
        words = st.text_input("Paste a word or line you don't understand", placeholder="Example: odds ratio", max_chars=400)
        submitted = st.form_submit_button("Explain")

    meanings = st.session_state.setdefault("reader_meanings", [])
    if submitted and words.strip():
        if len(meanings) >= MAX_QUESTIONS:
            st.warning("You have reached the limit for this paper.")
        else:
            try:
                with st.spinner("Looking it up..."):
                    meanings.append(ReaderAgent().meaning(
                        paper, words.strip(), st.session_state.get("reader_full"), language))
            except ReviewError as error:
                st.warning(f"The AI could not answer ({error}). Please try again in a minute.")

    for item in reversed(meanings):
        with st.container(border=True):
            st.markdown(f"**{item['words']}**")
            st.write(item["meaning"])
            if item["here"]:
                st.write(f"In this paper: {item['here']}")
            if item["example"]:
                st.write(f"Example: {item['example']}")


def _show_chat(paper, language):

    full = st.session_state.get("reader_full")
    st.subheader("Ask about this paper", anchor="ask")

    if full:
        st.caption("📖 The AI can search the whole paper for your answer.")
    elif paper["pmcid"]:
        st.caption("The AI is reading the abstract only. This paper is free, so it can read all of it.")
        if st.button("Read the full paper"):
            try:
                with st.spinner("Getting the full paper..."):
                    st.session_state.reader_full = from_pmc(paper["pmcid"])
                st.rerun()
            except (FullTextError, PubMedError) as error:
                st.warning(str(error))
    else:
        st.caption(
            "The AI is reading the abstract only, because the full paper is not free in PubMed Central. "
            "If you have the PDF, upload it above together with the PMID."
        )

    chat = st.session_state.setdefault("reader_chat", [])
    asked = None
    if not chat:
        for column, starter in zip(st.columns(len(STARTERS)), STARTERS):
            if column.button(starter, width="stretch"):
                asked = starter

    with st.form("ask", clear_on_submit=True):
        typed = st.text_input("Your question", placeholder="Example: How many women took part?", max_chars=400)
        if st.form_submit_button("Ask", type="primary") and typed.strip():
            asked = typed.strip()

    if asked and len(chat) >= MAX_QUESTIONS:
        st.warning("You have reached the question limit for this paper. Open another paper to go on.")
    elif asked:
        try:
            with st.spinner("Checking the paper..."):
                chat.append(ReaderAgent().ask(paper, asked, chat, full, language))
        except ReviewError as error:
            st.warning(f"The AI could not answer ({error}). Please try again in a minute.")

    for turn in reversed(chat):
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            st.write(turn["answer"])
            if turn["in_text"]:
                for quote in turn["quotes"]:
                    st.markdown(f"> {quote['text']}\n>\n> *{quote['where']}*")
            else:
                st.caption("⚠️ Not backed by a quote from the text the AI read. Check the paper yourself.")


def _notes_file(paper, explained):
    """Everything from this reading session, so it is not forgotten."""
    lines = [f"# {paper['title']}", ""]
    if paper["journal"]:
        lines += [format_reference(paper), ""]
    if explained:
        if explained["summary"]:
            lines += ["## In simple words", "", explained["summary"], ""]
        lines += ["## Key parts", ""]
        for h in explained["highlights"]:
            lines.append(f"- **{h['label']}:** \"{h['quote']}\"" + (f" {h['note']}" if h["note"] else ""))
        if explained["before_citing"]:
            lines += ["", "## Check before citing", ""] + [f"- {c}" for c in explained["before_citing"]]
    if st.session_state.get("reader_meanings"):
        lines += ["", "## Words and lines", ""]
        lines += [f"- **{m['words']}:** {m['meaning']} {m['here']}".rstrip() for m in st.session_state.reader_meanings]
    if st.session_state.get("reader_chat"):
        lines += ["", "## Questions", ""]
        for turn in st.session_state.reader_chat:
            lines += [f"**{turn['question']}**", "", turn["answer"], ""]
            lines += [f"> {q['text']} ({q['where']})" for q in turn["quotes"]] + [""]
    return "\n".join(lines + ["", "Notes written with AI. Check them against the paper."])


def render_reader(cache):

    _choose_paper()

    paper = st.session_state.get("reader")
    if not paper:
        st.info("Open a paper above, or click **Read with AI** next to a paper in the other two tools.")
        return

    st.subheader(paper["title"])
    if paper["journal"]:
        st.caption(
            f"{paper['journal']} · {paper['year']} · {paper['study_type']} · "
            f"[PMID {paper['pmid']}]({pubmed_url(paper['pmid'])})"
        )
    if paper["retracted"]:
        st.error("This paper has been retracted. Do not cite it as evidence.")

    language = st.selectbox("Explain in", LANGUAGES, help="Quotes from the paper stay in its own language.")

    explained, sections = None, []
    if paper["abstract"]:
        explained = _explanation(paper, language, cache)
        sections.append(("Abstract", "abstract"))
        if any(h["note"] for h in explained["highlights"]):
            sections.append(("Notes", "notes"))
        if not explained["problem"]:
            sections.append(("Check before you cite", "check"))
    elif not st.session_state.get("reader_full"):
        st.warning("PubMed has no abstract for this paper. Upload its PDF above, and the AI can read that.")
        return

    sections += [("Explain a word", "words"), ("Ask a question", "ask"), ("Save notes", "save")]
    on_this_page(sections)

    if explained:
        _show_explanation(paper, explained)
        st.divider()
    _show_meanings(paper, language)
    st.divider()
    _show_chat(paper, language)
    st.divider()
    st.subheader("Save your notes", anchor="save")
    st.download_button(
        "Download my notes (.md)", _notes_file(paper, explained), "paper_notes.md", on_click="ignore",
    )
