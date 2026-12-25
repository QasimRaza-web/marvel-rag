"""Experiment 1: does a reranker improve the search?

A reranker is a second model that reads the question and each passage
together, then re-orders the results. This only measures; it does not
change the chatbot.

Run:  python src/experiment_rerank.py
"""
import json
import time

from sentence_transformers import CrossEncoder

from search import search

QUESTIONS = "eval/questions.jsonl"
REPORT = "eval/rerank_results.txt"
MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


def main():
    with open(QUESTIONS, encoding="utf-8") as f:
        questions = [q for q in map(json.loads, f) if q["pages"]]
    reranker = CrossEncoder(MODEL)

    score = {"before": [0, 0], "after": [0, 0]}   # [hit@1, hit@5]
    changes, seconds = [], 0.0
    for number, q in enumerate(questions, start=1):
        found = search(q["question"], top=20)
        start = time.time()
        marks = reranker.predict([(q["question"], c["text"]) for c in found])
        seconds += time.time() - start
        order = sorted(range(len(found)), key=lambda i: marks[i],
                       reverse=True)
        ranked = {"before": found, "after": [found[i] for i in order]}

        hit = {}
        for name, chunks in ranked.items():
            good = [c["title"] in q["pages"] for c in chunks[:5]]
            score[name][0] += bool(good and good[0])
            score[name][1] += any(good)
            hit[name] = any(good)
        if hit["before"] != hit["after"]:
            word = "FIXED" if hit["after"] else "BROKE"
            changes.append(f"{word}: {q['question']}")
        print(f"{number}/{len(questions)}", end="\r")

    n = len(questions)
    lines = [f"QUESTIONS: {n}", "", "           hit@1   hit@5"]
    lines += [f"{name:8}   {a / n:5.0%}   {b / n:5.0%}"
              for name, (a, b) in score.items()]
    lines += ["", f"Extra time per question: {seconds / n:.1f} seconds", ""]
    report = "\n".join(lines + changes)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
