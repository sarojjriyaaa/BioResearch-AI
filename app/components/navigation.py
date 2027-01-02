"""
navigation.py

Choosing a tool, and the "On this page" bar.

Author: Riya Saroj
Project: BioResearch AI
"""

import re

import streamlit as st

MODES = ["🔍 Review a question", "🔎 Find a line", "📄 Read a paper"]

CAPTIONS = [
    "Get papers and a short cited review",
    "See if a line is already published",
    "Highlights, simple notes and answers",
]


def choose_tool():
    with st.container(key="tools"):
        return st.radio(
            "Choose a tool", MODES, key="mode", horizontal=True, captions=CAPTIONS, label_visibility="collapsed",
        )


def on_this_page(sections):
    """A bar of links that stays at the top while the page scrolls. sections: [(name, anchor)]"""
    with st.container(key="on_this_page"):
        st.markdown("**On this page** " + " ".join(f"[{name}](#{anchor})" for name, anchor in sections))


def headings_of(text):
    """(name, anchor) for each '## ' heading, using the anchors that Streamlit makes."""
    return [
        (name, re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-"))
        for name in re.findall(r"^##\s+(.+?)\s*$", text, re.MULTILINE)
    ]
