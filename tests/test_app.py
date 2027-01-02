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
from agents.line_agent import LineAgent, fragments, keyword_queries
from agents.reader_agent import ReaderAgent
from services import europepmc_service, fulltext_service
from services.citation_service import check_citations, to_ris
from services.highlight_service import locate, read_marks, split_sections, to_html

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
      <PubmedData><ArticleIdList><ArticleId IdType="doi">10.1/{pmid}</ArticleId>
      <ArticleId IdType="pmc">PMC{pmid}</ArticleId></ArticleIdList></PubmedData>
      </PubmedArticle>"""


XML = "<PubmedArticleSet>" + "".join([
    article("30000001", types=("Journal Article", "Randomized Controlled Trial")),
    article("30000002", types=("Review", "Meta-Analysis")),
    article("30000003", types=("Retracted Publication",)),
]) + "</PubmedArticleSet>"


PMC = """<pmc-articleset><article><body>
  <sec><title>Methods</title><p>Patients were treated at <italic>two</italic> hospitals.</p>
    <sec><title>Statistics</title><p>We planned for 212 women to give a power of eighty percent.</p></sec></sec>
  <sec><title>Results</title><p>Ovulation was seen in 64 of 104 women who took metformin.</p>
    <table-wrap><label>Table 1</label><caption><p>Baseline values of both groups</p></caption>
    <table><tr><td>Age</td><td>27.4</td></tr></table></table-wrap></sec>
</body></article></pmc-articleset>"""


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
    for module in ("ranking_agent", "line_agent", "reader_agent"):
        monkeypatch.setattr(f"agents.{module}.load_embedding_model", lambda: model)
    state = {"pubmed": 200, "openrouter": 200, "calls": 0,
             "answer": "Ovulation rose (PMID: 30000001, 99999999)."}

    def post(url, **kwargs):
        state["calls"] += 1
        if "esearch" in url:
            return reply(state["pubmed"], data={"esearchresult": {"idlist": state.get(
                "ids", ["30000001", "30000002", "30000003"])}})
        if "efetch" in url and kwargs["data"]["db"] == "pmc":
            return reply(text=state.get("pmc", PMC))
        if "efetch" in url:
            return reply(text=XML)
        return reply(state["openrouter"], data={"choices": [{"message": {"content": state["answer"]}}]})

    def get(url, params=None, **kwargs):
        state["phrases"] = state.get("phrases", []) + [params["query"] if params else url]
        if "fullTextXML" in url:
            return reply(text=PMC)
        hits = state.get("epmc", [])
        return reply(state.get("epmc_status", 200), data={"hitCount": len(hits), "resultList": {"result": hits}})

    monkeypatch.setattr(requests, "post", post)
    monkeypatch.setattr(requests, "get", get)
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


def as_json(offline, monkeypatch, data):
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    offline["answer"] = "```json\n" + json.dumps(data) + "\n```"


def test_quotes_must_really_be_in_the_text():
    text = "Ovulation rate (OR = 0.48, p = 0.01) was lower; pregnancy rate was not."
    assert text[slice(*locate("ovulation  rate (OR=0.48, p=0.01) WAS lower", text))].endswith("lower")
    assert locate("ovulation rate was higher", text) is None
    assert locate("rate was no", text) is None  # no half words
    assert locate("...", text) is None


def test_highlights_are_escaped_and_do_not_overlap():
    marked = to_html("Risk <b>p<0.05</b> fell & rose", [
        {"label": "Result", "quote": "p<0.05"}, {"label": "Method", "quote": "0.05</b> fell"}])
    assert "<b>p" not in marked and "&lt;b&gt;" in marked and "&amp;" in marked
    assert marked.count("<mark") == 1


def test_review_marks_become_colours_and_never_leak():
    plain, coloured, labels = read_marks("A [[Result: rate <b>fell]] with [[treatment: metformin]] and [[Method: broken (PMID: 1).")
    assert plain == "A rate <b>fell with metformin and broken (PMID: 1)."
    assert 'title="Result">rate &lt;b&gt;fell</mark>' in coloured and coloured.count("<mark") == 2
    assert labels == ["Treatment", "Result"]


def test_all_abstracts_are_highlighted(offline, monkeypatch):
    first, second, _ = papers()
    as_json(offline, monkeypatch, {"papers": [{"pmid": first["pmid"], "highlights": [
        {"label": "Result", "quote": "Ovulation rose", "note": "Good"}, {"label": "Result", "quote": "invented", "note": "x"}]}]})
    marks = ReaderAgent().highlight_many([first, second])
    assert [h["quote"] for h in marks[first["pmid"]]] == ["Ovulation rose"]
    assert [h["label"] for h in marks[second["pmid"]]] == ["Method", "Conclusion"]  # its own headings


def test_sections_are_used_without_ai():
    labels = [h["label"] for h in split_sections("BACKGROUND: A b. METHODS: C d. RESULTS: E f. CONCLUSIONS: G h.")]
    assert labels == ["Problem", "Method", "Result", "Conclusion"]
    assert ReaderAgent().explain(papers()[0])["highlights"][-1]["label"] == "Conclusion"


def test_explanation_drops_invented_quotes(offline, monkeypatch):
    as_json(offline, monkeypatch, {"summary": "S", "before_citing": ["Small group", 5], "highlights": [
        {"label": "Result", "quote": "Ovulation rose", "note": "More eggs"},
        {"label": "Result", "quote": "Everyone was cured", "note": "x"},
        {"label": "Nonsense", "quote": "Ovulation rose", "note": "x"}, "junk"]})
    explained = ReaderAgent().explain(papers()[0])
    assert [h["quote"] for h in explained["highlights"]] == ["Ovulation rose"]
    assert explained["before_citing"] == ["Small group"] and not explained["problem"]


def test_answers_need_a_real_quote_and_say_where(offline, monkeypatch):
    passages = fulltext_service.from_pmc("PMC123")
    assert {"Methods", "Methods: Statistics", "Results", "Table 1"} <= {p["where"] for p in passages}
    as_json(offline, monkeypatch, {"in_text": True, "answer": "212", "quotes": ["212 women to give a power"]})
    answer = ReaderAgent().ask(papers()[0], "How many?", [], passages)
    assert answer["in_text"] and answer["quotes"][0]["where"] == "Methods: Statistics"
    assert not ReaderAgent().ask(papers()[0], "How many?", [])["in_text"]  # not in the abstract


def test_closed_full_text_and_bad_pdf_are_explained(offline):
    offline["pmc"] = "<pmc-articleset><article><front/></article></pmc-articleset>"
    with pytest.raises(fulltext_service.FullTextError, match="upload the PDF"):
        fulltext_service.from_pmc("PMC123")
    with pytest.raises(fulltext_service.FullTextError, match="could not be read"):
        fulltext_service.from_pdf(b"not a pdf")


def test_bad_json_moves_to_the_next_model(offline, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "x")
    offline["answer"] = "Sorry, here is some text"
    assert "expected form" in ReaderAgent().explain(papers()[0])["problem"]


LINE = "Metformin was compared with placebo in women with PCOS over six months of follow-up."


def test_line_search_loosens_the_query():
    queries = keyword_queries("Metformin alone compared with placebo increases the ovulation rate in women with PCOS")
    assert len(queries) > 2 and all("PCOS" in q for q in queries)
    assert len(queries[0].split()) > len(queries[-1].split()) == 2
    assert fragments("too short to split") == [] and len(fragments(LINE)) == 3


def test_line_found_word_for_word(offline):
    offline["epmc"] = [{"id": "1", "source": "MED", "pmid": "1", "pmcid": "PMC9", "title": "T <i>x</i>", "pubYear": "2020"}]
    found = LineAgent().find('Patients were treated at "two" hospitals')
    assert offline["phrases"][0] == '"Patients were treated at two hospitals"'
    assert found["exact_count"] == 1 and found["exact"][0]["title"] == "T x"
    assert "two hospitals" in found["exact"][0]["context"]


def test_similar_lines_get_a_relation(offline, monkeypatch):
    as_json(offline, monkeypatch, {"notes": [{"n": 1, "relation": "Disagrees", "note": "Opposite"},
                                             {"n": 2, "relation": "Made up", "note": "x"}]})
    found = LineAgent().find(LINE)
    assert found["exact"] == [] and len(offline["phrases"]) == 4  # the line and three parts
    assert found["similar"][0]["relation"] == "Disagrees" and found["similar"][0]["note"] == "Opposite"
    assert found["similar"][1]["relation"] == ""


def test_europe_pmc_outage_does_not_look_like_no_match(offline):
    offline["epmc_status"] = 503
    found = LineAgent().find(LINE)
    assert "did not run" in found["exact_problem"] and found["similar"]


def open_mode(number):
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    from components.navigation import MODES
    st.cache_resource.clear()
    app = AppTest.from_file(str(APP / "streamlit_app.py"), default_timeout=60).run()
    return app.radio(key="mode").set_value(MODES[number]).run()


def press(app, label):
    next(b for b in app.button if b.label == label).click().run()
    assert not app.exception, app.exception
    return app


def test_from_line_to_reader_to_full_paper(offline, monkeypatch):
    app = open_mode(1)
    app.text_area[0].set_value(LINE)
    press(app, "Find this line")
    assert "No paper in Europe PMC" in app.success[0].value
    press(app, "Read with AI")
    assert app.radio(key="mode").value.endswith("Read a paper")
    press(app, "Get an easy summary of the full paper")
    as_json(offline, monkeypatch, {"in_text": True, "answer": "64 of 104", "quotes": ["64 of 104 women"],
                                   "meaning": "A plain meaning"})
    next(t for t in app.text_input if t.label == "Your question").set_value("How many ovulated?")
    press(app, "Ask")
    assert any("64 of 104 women" in m.value and "Results" in m.value for m in app.markdown)
    next(t for t in app.text_input if "word or line" in t.label).set_value("odds ratio")
    press(app, "Explain")
    assert any("A plain meaning" in m.value for m in app.markdown)


TEXT = "Results\nOvulation was seen in 64 of 104 women who took metformin in this trial. " + "More words here. " * 20


def test_pasted_text_gets_an_easy_summary(offline, monkeypatch):
    app = open_mode(2)
    app.radio[1].set_value("Paste the text").run()
    app.text_area[0].set_value("too short")
    press(app, "Read this paper")
    assert "too short" in app.error[0].value
    as_json(offline, monkeypatch, {"title": "Invented title", "summary": "An easy summary", "highlights": [
        {"label": "Result", "quote": "64 of 104 women", "note": "More than half"}, {"label": "Result", "quote": "made up", "note": "x"}]})
    app.text_area[0].set_value(TEXT)
    press(app, "Read this paper")
    assert app.info[0].value == "An easy summary" and app.subheader[0].value == "Your pasted paper"
    assert [p["where"] for p in app.session_state.reader_full][0] == "Results"


def test_examples_run_in_every_tool(offline, monkeypatch):
    for mode, key in ((0, "result"), (1, "line_result"), (2, "reader")):
        app = press(open_mode(mode), "Try this example")
        assert key in app.session_state, mode


def test_summary_leaves_out_the_reference_list():
    parts = [{"where": "Results", "text": "Finding. " * 50}, {"where": "Page 9", "text": "References 1. Smith"}]
    assert "Smith" not in fulltext_service.whole_text(parts)


def test_quotes_are_found_in_messy_pdf_text():
    passages = [{"where": "Page 1", "text": "The drug showed ef\ufb01 cacy in treat- ment [3, 4] of"},
                {"where": "Page 2", "text": "older adults."}]
    assert fulltext_service.find_quote("efficacy in treatment of older adults", passages) == "Page 1"
    assert fulltext_service.find_quote("efficacy in young adults", passages) is None


def test_menu_follows_the_open_result_page(offline, monkeypatch):
    app = run_app("metformin PCOS")
    menu = [b.label for b in app.sidebar.button]
    assert len(menu) == 4 and menu[3] == "📊 Analytics"
    app.sidebar.button[3].click().run()
    assert not app.exception and app.session_state.result_page == "📊 Analytics"


def test_reader_rejects_nonsense(offline):
    app = open_mode(2)
    app.radio[1].set_value("PMID or PubMed link").run()
    app.text_input[0].set_value("hello")
    press(app, "Read this paper")
    assert "PMID" in app.warning[0].value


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
