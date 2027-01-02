import streamlit as st

from services.rag_service import available_providers


def render_sidebar():
    """Returns the place for the "On this page" menu."""

    with st.sidebar:

        st.title("AbstractMate")
        with st.container(key="side_menu"):
            menu = st.empty()

        st.divider()

        providers = available_providers()
        if providers:
            st.caption(f"AI writer: {', then '.join(providers)}")
        else:
            st.warning("No AI key is set. You will see the authors' own conclusions instead.")

        st.caption(
            "Reviews are written from abstracts. For research and study, not medical advice."
        )

    return menu
