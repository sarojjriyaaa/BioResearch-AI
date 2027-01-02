<img src="app/assets/logo.svg" width="72" alt="">

# AbstractMate

Find papers, check any line, and understand what you read. Made for students and researchers in biology and medicine.

**Live demo:** https://bioresearch-ai.streamlit.app/

![Python](https://img.shields.io/badge/Python-3.11-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## What it does

**Review a question.** Searches PubMed, leaves out retracted papers, ranks abstracts by meaning with FAISS, drafts a short review and checks every cited PMID. The key parts are colour-coded in the review and in every abstract. Exports to Markdown, CSV and RIS (Zotero, Mendeley, EndNote).

**Find a line.** Paste one line. The app looks for the same words in Europe PMC (abstracts and free full-text papers), then finds abstracts on PubMed that say something similar, and notes whether each one agrees or disagrees.

**Read a paper.** Upload a PDF, paste the text, or enter a PMID.
- Gives a short summary in easy language as soon as the full text is loaded
- Highlights the problem, people studied, treatment, method, outcome, result and conclusion, with a simple note on each
- Lists what to check before you cite the paper
- Explains any word or line
- Answers questions from the whole paper when it is free in PubMed Central or you add it, and otherwise from the abstract
- Explains in simple English, Hindi, Hinglish and seven other Indian languages
- Saves your notes as a file

Every tool has a short guide and an example you can run with one click.

Highlights and quotes are shown only if the words really are in the paper.

## Limits

- Reviews are written from abstracts. Summaries and answers use the whole paper only when it is free or you add it.
- The checks prove that a paper or quote exists, not that the AI understood it correctly. Open the paper to confirm.
- "Find a line" is not a plagiarism checker. It cannot see papers behind a paywall.
- It is a starting point, not a systematic review, and not medical advice.
- Text and PDFs you add are sent to the AI service. Do not use confidential material.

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
