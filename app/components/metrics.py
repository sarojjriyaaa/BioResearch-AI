import streamlit as st

def render_metrics(stats, elapsed):

    st.subheader("📈 Search summary")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Found", stats.get("retrieved", 0))
    c2.metric("Usable", stats.get("filtered", 0))
    c3.metric("Reviewed", stats.get("ranked", 0))
    c4.metric("Time", f"{elapsed:.2f} sec")