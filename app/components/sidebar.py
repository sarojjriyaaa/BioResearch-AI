import streamlit as st

from services.rag_service import available_providers


def render_sidebar():

    with st.sidebar:

        st.title("AbstractMate")
        st.caption("Biomedical literature reviews with checkable citations")

        st.divider()

        st.markdown(
            "**Review a question**  \nFinds papers on PubMed, leaves out retracted ones, "
            "drafts a short review and checks every cited PMID.\n\n"
            "**Find a line**  \nShows whether a line is already published, "
            "and which papers say something similar.\n\n"
            "**Read a paper**  \nUpload a PDF, paste the text or enter a PMID. Gives an easy "
            "summary, highlights the key parts and answers your questions, in simple English "
            "or an Indian language."
        )

        st.divider()

        providers = available_providers()
        if providers:
            st.caption(f"AI writer: {', then '.join(providers)}")
        else:
            st.warning("No AI key is set. You will see the authors' own conclusions instead.")

        st.caption(
            "Reviews are written from abstracts. For research and study, not medical advice."
        )
