import streamlit as st

from services.rag_service import available_providers


def render_sidebar():

    with st.sidebar:

        st.title("🧬 BioResearch AI")
        st.caption("Biomedical literature reviews with checkable citations")

        st.divider()

        st.markdown(
            "**How it works**\n\n"
            "1. Searches PubMed\n"
            "2. Removes duplicates and retracted papers\n"
            "3. Ranks abstracts by meaning (FAISS)\n"
            "4. Drafts a review from those abstracts\n"
            "5. Checks every cited PMID"
        )

        st.divider()

        providers = available_providers()
        if providers:
            st.caption(f"AI writer: {', then '.join(providers)}")
        else:
            st.warning("No AI key is set. You will see the authors' own conclusions instead.")

        st.caption(
            "Reads abstracts, not full papers. For research and study, not medical advice."
        )
