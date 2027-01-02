"""
reader_tab.py

Read one paper: highlighted abstract, simple notes, word meanings, and
questions about the abstract or the whole paper.

Author: Riya Saroj
Project: AbstractMate
"""

import hashlib
import html
import re

import streamlit as st

from agents.reader_agent import LANGUAGES, ReaderAgent
from components.navigation import MODES, guide
from services.citation_service import format_reference, pubmed_url
from services.fulltext_service import FullTextError, from_pdf, from_pmc, from_text
from services.highlight_service import LABELS, to_html
from services.pubmed_service import PubMedError, fetch_articles, parse_articles
from services.rag_service import ReviewError

MAX_QUESTIONS = 20
EXAMPLE_PMID = "22808990"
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
        for key in ("reader_chat", "reader_meanings", "reader_full", "reader_text"):
            st.session_state.pop(key, None)
    st.session_state.reader = paper


def open_paper(paper):
    """Button callback: show this paper in the reader."""
    _set_paper(paper)
    st.session_state.mode = MODES[2]


def _own_paper(title, passages):
    """A paper that the user added, rather than one from PubMed."""
    content = "".join(p["text"] for p in passages)
    _set_paper({
        "pmid": "own-" + hashlib.sha256(content.encode()).hexdigest()[:12],
        "title": title, "abstract": "", "study_type": "", "year": "", "journal": "", "authors": [],
        "doi": "", "pmcid": "", "retracted": False, "conclusion": "",
    })
    st.session_state.reader_full = passages


def _from_pubmed(typed):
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
    if papers:
        _set_paper(papers[0])
    else:
        st.warning(f"PubMed has no article with PMID {match.group(1)}.")


WAYS = ["Upload a PDF", "Paste the text", "PMID or PubMed link"]


def _choose_paper():

    if guide(MODES[2], opened="reader" not in st.session_state):
        _from_pubmed(EXAMPLE_PMID)
        return

    way = st.radio("How do you want to add the paper?", WAYS, horizontal=True)

    # Cleared after use, so that an old file is never mixed up with the next paper.
    with st.form("open_paper", clear_on_submit=True):
        typed, pasted, upload = "", "", None
        if way == WAYS[0]:
            upload = st.file_uploader("The paper as a PDF", type="pdf", max_upload_size=25)
        elif way == WAYS[1]:
            pasted = st.text_area(
                "The paper's text", height=220, max_chars=300_000,
                placeholder="Paste the whole paper, or only the part you want to understand.")
        else:
            typed = st.text_input("PMID or PubMed link", placeholder=f"Example: {EXAMPLE_PMID}", max_chars=200)
        if way != WAYS[2]:
            st.caption("The text is sent to the AI service. Use only papers you may share, and nothing confidential.")
        submitted = st.form_submit_button("Read this paper", type="primary")

    if not submitted:
        return
    try:
        if upload:
            with st.spinner("Reading the PDF..."):
                _own_paper(re.sub(r"\.pdf$", "", upload.name, flags=re.IGNORECASE), from_pdf(upload.getvalue()))
        elif pasted.strip():
            _own_paper("Your pasted paper", from_text(pasted))
        elif typed.strip():
            _from_pubmed(typed)
        else:
            st.warning("Please add a paper first.")
    except FullTextError as error:
        st.error(str(error))


def _show_summary(passages, language, cache):
    """Easy summary of the whole paper. Returns it, or None when the AI is unavailable."""

    content = hashlib.sha256("".join(p["text"] for p in passages).encode()).hexdigest()
    key = ("summary", content, language)
    if key not in cache:
        try:
            with st.spinner("Reading the whole paper and writing an easy summary..."):
                cache[key] = ReaderAgent().summarise(passages, language)
        except ReviewError as error:
            st.subheader("Easy summary", anchor="summary")
            st.warning(f"The AI could not write the summary ({error}). Please try again in a minute.")
            return None
    found = cache[key]

    st.subheader("Easy summary", anchor="summary")
    st.info(found["summary"])

    if found["highlights"]:
        st.subheader("Key parts of the paper", anchor="parts")
        st.html("".join(
            f'<div class="note"><span class="hl hl-{LABELS.index(h["label"])}">{h["label"]}</span>'
            f'<div><p>{html.escape(h["note"])}</p>'
            f'<p class="source">“{html.escape(h["quote"])}” {html.escape(h["where"])}</p></div></div>'
            for h in found["highlights"]
        ))

    st.subheader("Check before you cite", anchor="check")
    for caution in found["before_citing"]:
        st.markdown(f"- {caution}")
    st.markdown("- The AI can make mistakes. Confirm anything you cite in the paper itself.")
    return found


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

    st.caption("Example: paste **odds ratio** or **p = 0.01** to see what it means, and what it means in this paper.")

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
                        paper, words.strip(),
                        st.session_state.get("reader_full") or st.session_state.get("reader_text"), language))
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


def _free_text(paper):
    """The full text of a free paper, fetched once when the first question is asked."""
    if paper["pmcid"] and "reader_text" not in st.session_state:
        try:
            st.session_state.reader_text = from_pmc(paper["pmcid"])
        except (FullTextError, PubMedError):
            st.session_state.reader_text = None
    return st.session_state.get("reader_text")


def _show_chat(paper, language):

    full = st.session_state.get("reader_full")
    st.subheader("Ask about this paper", anchor="ask")

    if full:
        st.caption("📖 The AI can search the whole paper for your answer.")
    elif paper["pmcid"]:
        st.caption("📖 This paper is free, so the AI reads all of it to answer your questions.")
        if st.button("Get an easy summary of the full paper"):
            try:
                with st.spinner("Getting the full paper..."):
                    st.session_state.reader_full = from_pmc(paper["pmcid"])
                st.rerun()
            except (FullTextError, PubMedError) as error:
                st.warning(str(error))
    else:
        st.caption(
            "The AI is reading the abstract only, because the full paper is not free in PubMed Central. "
            "If you have the PDF, add it here and the AI can use all of it."
        )
        upload = st.file_uploader("PDF of this paper", type="pdf", max_upload_size=25, key=f"pdf_{paper['pmid']}")
        if upload:
            try:
                st.session_state.reader_full = from_pdf(upload.getvalue())
                st.rerun()
            except FullTextError as error:
                st.error(str(error))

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
                text = full or _free_text(paper)
                answer = ReaderAgent().ask(paper, asked, chat, text, language)
                chat.append({**answer, "read": "the full paper" if text else "the abstract only"})
        except ReviewError as error:
            st.warning(f"The AI could not answer ({error}). Please try again in a minute.")

    for turn in reversed(chat):
        with st.chat_message("user"):
            st.write(turn["question"])
        with st.chat_message("assistant"):
            st.write(turn["answer"])
            for quote in turn["quotes"]:
                st.markdown(f"> {quote['text']}\n>\n> *{quote['where']}*")
            if not turn["quotes"]:
                st.caption("⚠️ No line from the paper backs this answer, so check it yourself.")
            if turn["read"] == "the abstract only":
                st.caption("This answer uses the abstract only. Add the PDF or the full text for a better answer.")


def _notes_file(paper, explained, title):
    """Everything from this reading session, so it is not forgotten."""
    lines = [f"# {title}", ""]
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


def render_reader(cache, menu):

    _choose_paper()
    with st.container(key="reader"):
        _show_paper(cache, menu)


def _show_paper(cache, menu):

    paper = st.session_state.get("reader")
    if not paper:
        st.info("Open a paper above, or click **Read with AI** next to a paper in the other two tools.")
        return

    full = st.session_state.get("reader_full")
    title = st.empty()
    title.subheader(paper["title"])
    if paper["journal"]:
        st.caption(
            f"{paper['journal']} · {paper['year']} · {paper['study_type']} · "
            f"[PMID {paper['pmid']}]({pubmed_url(paper['pmid'])})"
        )
    if paper["retracted"]:
        st.error("This paper has been retracted. Do not cite it as evidence.")
    if not paper["abstract"] and not full:
        st.warning("PubMed has no abstract for this paper. Choose **Upload a PDF** above, and the AI can read that.")
        return

    language = st.selectbox("Explain in", LANGUAGES, help="Quotes from the paper stay in its own language.")

    shown, name = None, paper["title"]
    if full:
        shown = _show_summary(full, language, cache)
        if shown and shown["title"] and not paper["journal"]:
            name = shown["title"]
            title.subheader(name)
        sections = [("Easy summary", "summary")]
        if shown:
            sections += [("Key parts", "parts")] if shown["highlights"] else []
            sections.append(("Check before you cite", "check"))
    else:
        shown = _explanation(paper, language, cache)
        _show_explanation(paper, shown)
        sections = [("Abstract", "abstract")]
        if any(h["note"] for h in shown["highlights"]):
            sections.append(("Notes", "notes"))
        if not shown["problem"]:
            sections.append(("Check before you cite", "check"))
    sections += [("Ask a question", "ask"), ("Explain a word", "words"), ("Save notes", "save")]
    menu.show(sections)

    st.divider()
    _show_chat(paper, language)
    st.divider()
    _show_meanings(paper, language)
    st.divider()
    st.subheader("Save your notes", anchor="save")
    st.download_button(
        "Download my notes (.md)", _notes_file(paper, shown, name), "paper_notes.md", on_click="ignore",
    )
