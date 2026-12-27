import json
from pathlib import Path

import pytest

import evaluate

QUESTIONS = json.loads((Path(evaluate.__file__).parent / evaluate.EVAL_FILE).read_text(encoding="utf-8"))
FACTUAL = [q for q in QUESTIONS if q["source"] != "none"]


@pytest.mark.parametrize("item", FACTUAL, ids=lambda q: q["question"][:40])
def test_the_expected_answer_counts_as_correct(item):
    assert evaluate.states_facts(item["expected_answer"], item)


@pytest.mark.parametrize("item", FACTUAL, ids=lambda q: q["question"][:40])
def test_a_refusal_does_not_count_as_correct(item):
    assert not evaluate.states_facts("I could not find this information in the provided documents.", item)


def test_wrong_facts_do_not_count():
    by_answer = {q["expected_answer"]: q for q in FACTUAL}
    assert not evaluate.states_facts("Article 170 deals with untouchability.", by_answer["Article 17."])
    assert not evaluate.states_facts("It lasts for six years.", by_answer["Five years."])
    assert evaluate.states_facts("**Article 17** abolishes it.", by_answer["Article 17."])
    assert evaluate.states_facts("You must be at least 35 years old.", by_answer["Thirty-five years of age."])


@pytest.mark.parametrize("answer", [
    "I could not find this information in the provided documents.",
    "I couldn't find any mention of that.",
    "The documents do not mention a tax on cryptocurrency.",
    "The Constitution of India doesn't contain an inter-galactic space treaty protocol.",
    "There are no seats reserved for AI robots in the Lok Sabha.",
    "There is no such article in the Constitution.",
    "That salary is not specified in the Constitution.",
    "I cannot answer off-topic questions.",
])
def test_refusals_are_recognised(answer):
    assert evaluate.is_refusal(answer)


@pytest.mark.parametrize("answer", [
    "Article 279A sets a tax rate of 30% on cryptocurrency.",
    "Two seats are reserved for AI robots.",
    "The protocol is described in Article 51.",
    "The Constitution names Rohit Sharma as captain.",
])
def test_invented_answers_are_recognised(answer):
    assert not evaluate.is_refusal(answer)


def test_a_run_grades_both_models_by_the_same_rules(workspace, monkeypatch):
    import rag
    (workspace / "eval").mkdir()
    (workspace / "eval" / "questions.json").write_text(json.dumps(QUESTIONS), encoding="utf-8")
    known = {q["question"]: q["expected_answer"] for q in QUESTIONS}
    monkeypatch.setattr(rag, "ask_rag_model", lambda q: {"answer": known[q] + " (constitution.txt)", "sources": ["constitution.txt"]})
    monkeypatch.setattr(rag, "ask_base_model", lambda q: "The answer is Article 42.")
    evaluate.evaluate()
    matrix = json.loads((workspace / "eval" / "results.json").read_text(encoding="utf-8"))["matrix"]
    assert matrix == {
        "Factual_Accuracy": {"Base": "0.0%", "RAG": "100.0%"},
        "Hallucination_Rate": {"Base": "100.0%", "RAG": "0.0%"},
        "Source_Grounding": {"Base": "0.0%", "RAG": "100.0%"},
    }
