import streamlit as st

from components.navigation import headings_of, on_this_page
from services.highlight_service import legend


def show_review(review):

    on_this_page(headings_of(review["text"]))

    if review["problem"]:
        st.warning(
            f"The AI writer is unavailable ({review['problem']}). "
            "These are the authors' own conclusions, taken from the abstracts."
        )
    elif review["unknown"]:
        st.error(
            "The AI cited PMIDs that were not in the retrieved papers. "
            f"Do not trust those claims: {', '.join(review['unknown'])}"
        )
    elif review["cited"]:
        st.success(
            f"All {len(review['cited'])} cited PMIDs are in the retrieved papers. "
            "Open them to confirm that they support the wording."
        )
    else:
        st.warning("The AI cited no papers in this draft, so check every claim yourself.")

    if review["labels"]:
        st.html(legend(review["labels"]))

    st.markdown(review["coloured"], unsafe_allow_html=True)

