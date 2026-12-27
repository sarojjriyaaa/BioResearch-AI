# 🧬 BioResearch AI

Ask a biomedical question and get a short literature review in which every cited PMID is checked against the papers that were actually retrieved.

**Live demo:** https://bioresearch-ai.streamlit.app/

![Python](https://img.shields.io/badge/Python-3.11-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## What it does

1. **Plans** three PubMed searches: general, strong evidence (trials and meta-analyses), and reviews
2. **Retrieves** papers by relevance, within NCBI's rate limits
3. **Filters** out duplicates, papers without abstracts, and retracted papers
4. **Ranks** abstracts by meaning with sentence embeddings and FAISS
5. **Reviews** them with Gemini or OpenRouter, using only the retrieved abstracts
6. **Checks** every cited PMID and flags any that was not retrieved

You also get an evidence table with study types, and exports to Markdown, CSV and RIS (Zotero, Mendeley, EndNote).

If no AI model is available, the app shows the authors' own conclusions instead of failing.

## Limits

- It reads abstracts, not full papers.
- The citation check proves that a paper was retrieved, not that it supports the sentence. Open the paper to confirm.
- It is a fast starting point, not a systematic review, and not medical advice.

## Run it

```bash
git clone https://github.com/sarojjriyaaa/BioResearch-AI.git
cd BioResearch-AI
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

Command line: `python app/main.py "DNMT1 inhibitors in colorectal cancer"`

Tests: `pip install pytest && pytest`

## Settings

Put these in a `.env` file locally, or in **Settings > Secrets** on Streamlit Cloud. All are optional.

| Name | Purpose |
|---|---|
| `GEMINI_API_KEY` | Writes the review. Used first when set. |
| `GEMINI_MODEL` | Default: `gemini-3.5-flash-lite`, then `gemini-3.6-flash` |
| `OPENROUTER_API_KEY` | Backup writer |
| `OPENROUTER_MODEL` | Default `openrouter/free` |
| `NCBI_API_KEY` | Raises the PubMed limit from 3 to 10 requests per second |
| `NCBI_EMAIL` | Lets NCBI contact you about usage |

## Author

**Riya Saroj**, B.Tech Biotechnology. Interested in computational biology, bioinformatics and AI for healthcare.

MIT License
