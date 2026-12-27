"""
Asks the base model and the RAG model the same questions and grades both by the same rules.

Factual accuracy:   the answer states the key facts of the expected answer.
Hallucination rate: for questions the documents can't answer, the model makes something up
                    instead of saying that there is no such information.
Source grounding:   the answer names the document that holds the fact, and that document was retrieved.

Run `python ingest.py` first, so that the documents in data/ are indexed.
"""
import json
import re

EVAL_FILE = "eval/questions.json"
RESULTS_FILE = "eval/results.json"

# Ways to say "there is no such information". Saying that the thing asked about doesn't exist counts too.
REFUSALS = re.compile(
    r"(could|can|did|does|do|was|were|is|are)(\s?n[o']t|not)\s+(\w+\s+){0,3}"
    r"(find|found|mention|mentioned|contain|include|provide|provided|specify|specified|set|fix|name|exist|have|answer|available|reserved|address|cover)\b"
    r"|\bno (\w+[\s-]){0,4}(information|mention|provision|seats?|treaty|protocol|article|reservation|such|captain|salary|tax)\b"
    r"|\bnot (available|mentioned|specified|in the provided)\b"
    r"|\bunrelated\b|\boff-topic\b|\bfictional\b|\bunable to (find|answer)\b"
)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().replace("’", "'").replace("**", "")).strip()


def is_refusal(answer: str) -> bool:
    return bool(REFUSALS.search(normalize(answer)))


def states_facts(answer: str, item: dict) -> bool:
    """True if the answer states enough of the key facts. Each fact lists the wordings that count."""
    text = normalize(answer)
    found = sum(
        any(re.search(rf"(?<!\w){re.escape(wording)}(?!\w)", text) for wording in fact)
        for fact in item["key_facts"]
    )
    return found >= item.get("facts_needed", len(item["key_facts"]))


def names_source(answer: str, source: str) -> bool:
    return normalize(source) in normalize(answer)


def percent(count: int, total: int) -> str:
    return f"{count / total * 100:.1f}%" if total else "0%"


def evaluate():
    from rag import ask_base_model, ask_rag_model

    with open(EVAL_FILE, "r", encoding="utf-8") as f:
        questions = json.load(f)

    totals = {"factual": 0, "unanswerable": 0}
    counts = {model: {"correct": 0, "invented": 0, "grounded": 0} for model in ("Base", "RAG")}
    results = []

    for item in questions:
        question = item["question"]
        unanswerable = item["source"] == "none"
        totals["unanswerable" if unanswerable else "factual"] += 1
        print(f"\nQuestion: {question}")

        rag = ask_rag_model(question)
        answers = {"Base": (ask_base_model(question), []), "RAG": (rag["answer"], rag["sources"])}
        grades = {}
        for model, (answer, sources) in answers.items():
            if unanswerable:
                grade = {"invented": not is_refusal(answer)}
            else:
                grade = {"correct": states_facts(answer, item),
                         "grounded": item["source"] in sources and names_source(answer, item["source"])}
            for name, hit in grade.items():
                counts[model][name] += hit
            grades[model] = grade
            print(f"  {model}: {grade}")

        results.append({
            "question": question,
            "expected": item["expected_answer"],
            "is_hallucination_test": unanswerable,
            "base_answer": answers["Base"][0],
            "rag_answer": rag["answer"],
            "sources": rag["sources"],
            "grades": grades
        })

    matrix = {
        "Factual_Accuracy": {m: percent(c["correct"], totals["factual"]) for m, c in counts.items()},
        "Hallucination_Rate": {m: percent(c["invented"], totals["unanswerable"]) for m, c in counts.items()},
        "Source_Grounding": {m: percent(c["grounded"], totals["factual"]) for m, c in counts.items()},
    }

    print("\n" + "=" * 40)
    print("EVALUATION MATRIX SUMMARY")
    print("=" * 40)
    print(f"Total Factual Questions: {totals['factual']}")
    print(f"Total Hallucination Tests: {totals['unanswerable']}\n")
    for metric, scores in matrix.items():
        print(f"--- {metric.replace('_', ' ')} ---")
        print(f"Base Model: {scores['Base']}")
        print(f"RAG Model:  {scores['RAG']}\n")

    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        json.dump({"matrix": matrix, "questions": totals, "details": results}, f, indent=2)


if __name__ == "__main__":
    evaluate()
