"""
navigation.py

Choosing a tool, and the "On this page" menu.

Author: Riya Saroj
Project: AbstractMate
"""

import html
import re

import streamlit as st

MODES = ["🔍 Review a question", "🔎 Find a line", "📄 Read a paper"]

CAPTIONS = [
    "Get papers and a short cited review",
    "See if a line is already published",
    "Easy summary, key parts and answers",
]


def anchor(name):
    """A place on the page that a link in the menu can go to."""
    st.html(f'<span class="anchor" id="{name}"></span>')


def choose_tool():
    anchor("top")
    with st.container(key="tools"):
        return st.radio(
            "Choose a tool", MODES, key="mode", horizontal=True, captions=CAPTIONS, label_visibility="collapsed",
        )


def _links(sections):
    return "".join(f'<a href="#{html.escape(target)}">{html.escape(name)}</a>' for name, target in sections)


def _open_page(key, label):
    st.session_state[key] = label
    st.session_state.jump = st.session_state.get("jump", 0) + 1


class Menu:
    """
    The "On this page" menu.

    It is in the sidebar, and also in a bar at the top, because the sidebar is
    closed on phones. Neither moves when the page scrolls (see styles.css).
    """

    def __init__(self, side):
        self.side = side
        with st.container(key="on_this_page"):
            self.bar = st.empty()
        self.show([])

    def show(self, sections, pages=(), key=""):
        """sections: [(name, anchor)]. pages: labels of the result tabs, whose state is in session_state[key]."""
        start = [("↑ Choose a tool", "top"), ("How it works", "guide"), ("Start here", "start")]
        with self.side.container():
            st.markdown("**On this page**")
            st.html(f"<nav>{_links(start)}</nav>")
            if pages:
                current = st.session_state.get(key) or pages[0]
                for number, label in enumerate(pages):
                    st.button(label, key=f"page_{number}", on_click=_open_page, args=(key, label), width="stretch",
                              type="primary" if label == current else "secondary")
                    if label == current and sections:
                        st.html(f'<nav class="inner">{_links(sections)}</nav>')
            elif sections:
                st.html(f"<nav>{_links(sections)}</nav>")
        self.bar.html(f"<nav>{_links([('↑ Top', 'top')] + list(sections or start[1:]))}</nav>")


def jump_to_results():
    """After a page is picked in the menu, show it from its beginning."""
    if "jump" in st.session_state:
        st.html(
            f"<script>/* {st.session_state.pop('jump')} */"
            "[150, 900].forEach(wait => setTimeout("
            "() => document.getElementById('results')?.scrollIntoView(), wait))</script>",
            unsafe_allow_javascript=True,
        )


def headings_of(text):
    """(name, anchor) for each '## ' heading, using the anchors that Streamlit makes."""
    return [
        (name, re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"))
        for name in re.findall(r"^##\s+(.+?)\s*$", text, re.MULTILINE)
    ]


GUIDES = {
    MODES[0]: {
        "steps": ["Type a research question. Name the treatment, the outcome and the condition.",
                  "Choose how many papers to review. Eight is a good start.",
                  "Click **Analyze literature** and wait about half a minute."],
        "get": "A short review with linked papers, a table that compares them, each abstract with its key parts "
               "coloured, and files for Word or Zotero.",
        "example": "Does metformin improve ovulation in PCOS?",
    },
    MODES[1]: {
        "steps": ["Copy one line from your draft, or from anywhere else.",
                  "Paste it below and click **Find this line**."],
        "get": "Papers that already have the same words, and papers that say something similar, "
               "with a note on whether they agree or disagree.",
        "example": "Metformin alone compared with placebo increases the ovulation rate in women with PCOS",
    },
    MODES[2]: {
        "steps": ["Upload the paper as a PDF, paste its text, or enter its PMID.",
                  "Read the easy summary and the key parts.",
                  "Ask anything you don't understand, or paste a word to get its meaning."],
        "get": "A summary in easy language, notes on each key part, what to check before you cite it, "
               "and answers that quote the paper.",
        "example": "PMID 22808990, a paper that compares two medicines for PCOS",
    },
}


def _start_example(mode):
    st.session_state.run_example = mode


def guide(mode, opened):
    """How to use this tool, with an example. Returns True when the example should run now."""
    info = GUIDES[mode]
    anchor("guide")
    with st.expander("New here? See how it works", expanded=opened):
        st.markdown("\n".join(f"{n}. {step}" for n, step in enumerate(info["steps"], start=1)))
        st.markdown(f"**You get:** {info['get']}")
        st.markdown(f"**Example:** {info['example']}")
        st.button("Try this example", on_click=_start_example, args=(mode,))
    anchor("start")
    return st.session_state.pop("run_example", None) == mode
