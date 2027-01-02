import re

import pandas as pd
import streamlit as st


def _anchor(title):
    return "chart-" + re.sub(r"\W+", "-", title.lower())


def analytics_sections(visuals):
    """(name, anchor) for each chart that has data."""
    charts = [("Papers by year", "years"), ("Study types", "study_types"),
              ("Top journals", "journals"), ("Most frequent authors", "authors")]
    return [(title, _anchor(title)) for title, key in charts if visuals[key]]


def _bars(title, counts, sort_by_count=True):

    if not counts:
        return

    st.subheader(title, anchor=_anchor(title))
    data = pd.Series(counts, name="Papers")
    data = data.sort_values() if sort_by_count else data.sort_index()
    st.bar_chart(data, horizontal=sort_by_count)


def render_analytics(visuals, total):

    st.caption(
        f"Based on the {total} usable papers this search retrieved, "
        "not on everything in PubMed."
    )

    _bars("Papers by year", visuals["years"], sort_by_count=False)
    _bars("Study types", visuals["study_types"])
    _bars("Top journals", visuals["journals"])

    if visuals["authors"]:
        st.subheader("Most frequent authors", anchor=_anchor("Most frequent authors"))
        st.dataframe(
            pd.DataFrame(visuals["authors"], columns=["Author", "Papers"]),
            hide_index=True,
        )
