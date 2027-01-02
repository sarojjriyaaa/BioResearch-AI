import base64
from pathlib import Path

import streamlit as st

LOGO = Path(__file__).parent.parent / "assets" / "logo.svg"


def render_header():

    logo = base64.b64encode(LOGO.read_bytes()).decode()

    st.html(f"""
<div class="hero">
<img src="data:image/svg+xml;base64,{logo}" alt="">
<div>
<h1>BioResearch AI</h1>
<p>Find papers, check any line, and understand what you read</p>
</div>
</div>
""")
