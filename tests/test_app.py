"""Offline tests. Run with:  pip install pytest && pytest"""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import requests

APP = Path(__file__).resolve().parent.parent / "app"
sys.path.insert(0, str(APP))

from agents.planner_agent import ResearchPlannerAgent
from agents.retrieval_agent import RetrievalAgent
from services import embedding_service, pubmed_service, rag_service
from services.citation_service import check_citations, to_ris

ABSTRACT = "Metformin was compared with placebo in women with PCOS over six months of follow-up. " * 2


def article(pmid, title="Metformin and <i>DNMT1</i> in PCOS", types=("Journal Article",), extra=""):
    types = "".join(f"<PublicationType>{t}</PublicationType>" for t in types)
    return f"""<PubmedArticle><MedlineCitation><PMID>{pmid}</PMID><Article>
      <Journal><JournalIssue><PubDate><MedlineDate>2019 Jan-Feb</MedlineDate></PubDate></JournalIssue>
      <Title>J Test</Title></Journal><ArticleTitle>{title}</ArticleTitle>
      <Abstract><AbstractText Label="METHODS">{ABSTRACT}</AbstractText>
      <AbstractText Label="CONCLUSIONS">Ovulation rose with CO<sub>2</sub> control.</AbstractText></Abstract>
      <AuthorList><Author><LastName>Rao</LastName><ForeName>Asha</ForeName></Author></AuthorList>
      <PublicationTypeList>{types}</PublicationTypeList></Article>{extra}</MedlineCitation>
      <PubmedData><ArticleIdList><ArticleId IdType="doi">10.1/{pmid}</ArticleId></ArticleIdList></PubmedData>
      </PubmedArticle>"""


XML = "<PubmedArticleSet>" + "".join([
    article("30000001", types=("Journal Article", "Randomized Controlled Trial")),
    article("30000002", types=("Review", "Meta-Analysis")),
    article("30000003", types=("Retracted Publication",)),
]) + "</PubmedArticleSet>"


def reply(status=200, text="", data=None):
    response = requests.Response()
    response.status_code = status
    response._content = (json.dumps(data) if data is not None else text).encode()
    response._content_consumed = True
    return response


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    for name in ("GEMINI_API_KEY", "OPENROUTER_API_KEY", "NCBI_API_KEY", "NCBI_EMAIL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(pubmed_service, "time", SimpleNamespace(sleep=lambda s: None, monotonic=lambda: 0.0))
    model = SimpleNamespace(encode=lambda texts, **k: np.random.default_rng(0).random((len(texts), 8)))
    monkeypatch.setattr("agents.ranking_agent.load_embedding_model", lambda: model)
    state = {"pubmed": 200, "openrouter": 200, "calls": 0,
             "answer": "Ovulation rose (PMID: 30000001, 99999999)."}

    def post(url, **kwargs):
        state["calls"] += 1
        if "esearch" in url:
            return reply(state["pubmed"], data={"esearchresult": {"idlist": state.get(
                "ids", ["30000001", "30000002", "30000003"])}})
        if "efetch" in url:
            return reply(text=XML)
        return reply(state["openrouter"], data={"choices": [{"message": {"content": state["answer"]}}]})

    monkeypatch.setattr(requests, "post", post)
    return state


def papers():
    return pubmed_service.parse_articles(pubmed_service.ET.fromstring(XML))


def test_parser_keeps_italic_text_year_and_study_type():
    first, second, third = papers()
    assert first["title"] == "Metformin and DNMT1 in PCOS"
    assert first["conclusion"] == "Ovulation rose with CO2 control."
    assert first["year"] == "2019" and first["doi"] == "10.1/30000001"
    assert first["study_type"] == "Randomized Controlled Trial"
    assert second["study_type"] == "Meta-Analysis"
    assert third["retracted"] and not first["retracted"]


def test_planner_shortens_questions_and_respects_pubmed_syntax():
    plan = ResearchPlannerAgent().plan("Does metformin improve ovulation in PCOS?")
    assert plan["queries"][0] == "metformin ovulation PCOS"
    assert ResearchPlannerAgent().plan("BRCA1[tiab] AND olaparib")["queries"][0] == "BRCA1[tiab] AND olaparib"
    assert ResearchPlannerAgent().plan("IL-2 (interleukin) signalling")["queries"][0] == "IL-2 interleukin signalling"


def test_rate_limit_is_retried_then_reported(offline):
    offline["pubmed"] = 429
    with pytest.raises(pubmed_service.PubMedError, match="429"):
        RetrievalAgent().retrieve(["PCOS"])
    assert offline["calls"] == pubmed_service.MAX_ATTEMPTS


def test_ranking_never_repeats_papers():
    model = SimpleNamespace(encode=lambda texts, **k: np.random.default_rng(1).random((len(texts), 8)))
    ranked = embedding_service.rank_papers("q", papers(), 20, model)
    assert len({p["pmid"] for p in ranked}) == len(ranked) == 3


def test_unknown_citations_are_flagged():
    text, cited, unknown = check_citations(
        "A (PMID: 30000001). B (PMIDs: 30000002, 12345678 and PMID 30000003). In 2019, 45 women.", papers())
    assert cited == ["30000001", "30000002", "30000003"] and unknown == ["12345678"]
    assert "In 2019, 45 women." in text


def test_providers_fall_back(offline, monkeypatch):
    with pytest.raises(rag_service.ReviewError, match="no API key"):
        rag_service.generate_literature_review("q", papers())
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    monkeypatch.setenv("GEMINI_API_KEY", "x")  # the stub has no Gemini reply, so it fails
    assert rag_service.generate_literature_review("q", papers())[1].startswith("OpenRouter")
    offline["openrouter"] = 402
    with pytest.raises(rag_service.ReviewError, match="no credits left"):
        rag_service.generate_literature_review("q", papers())


def test_keep_alive_bytes_cannot_hang_the_app(monkeypatch):
    clock = iter(range(0, 10_000, 10))
    monkeypatch.setattr(rag_service, "time", SimpleNamespace(monotonic=lambda: next(clock)))
    endless = reply()
    endless.iter_content = lambda chunk_size: iter(lambda: b" ", None)
    endless.close = lambda: None
    monkeypatch.setattr(requests, "post", lambda *a, **k: endless)
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    with pytest.raises(rag_service.ReviewError, match="no answer within"):
        rag_service.generate_literature_review("q", papers())


def test_ris_export():
    ris = to_ris(papers()[:1])
    assert ris.startswith("TY  - JOUR") and "DO  - 10.1/30000001" in ris


def run_app(question):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    st.cache_resource.clear()
    app = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=60).run()
    app.text_input[0].set_value(question)
    app.button[0].click().run()
    assert not app.exception
    return app


def test_app_flags_invented_pmid(offline, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    app = run_app("metformin PCOS")
    assert [m.value for m in app.metric][:3] == ["3", "2", "2"]
    assert "99999999" in app.error[0].value
    assert "30000003" in app.warning[0].value


def test_app_still_useful_without_credits(offline, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    offline["openrouter"] = 402
    app = run_app("metformin PCOS")
    assert any("no credits left" in w.value for w in app.warning)
    assert any("Ovulation rose with CO2 control" in m.value for m in app.markdown)


def test_app_tells_outage_from_empty(offline):
    offline["pubmed"] = 429
    assert "connection problem" in run_app("PCOS").error[0].value
    offline["pubmed"], offline["ids"] = 200, []
    app = run_app("zzzz")
    assert "no usable papers" in app.info[0].value and not app.error
