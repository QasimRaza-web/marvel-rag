"""Score the search: how often is a correct page in the results?

Run:  python src/evaluate_search.py
"""
import json
import sqlite3

from build_index import KEYWORD_DB
from search import search

QUESTIONS = "eval/retrieval_questions.jsonl"
REPORT = "eval/retrieval_results.txt"
MODES = ["vector", "keyword", "hybrid"]


def main():
    with open(QUESTIONS, encoding="utf-8") as f:
        questions = [json.loads(line) for line in f if line.strip()]

    # Warn about expected pages that are not in the practice slice
    with sqlite3.connect(KEYWORD_DB) as db:
        firsts = [row[0].split("\n")[0] for row in db.execute(
            "SELECT text FROM chunks WHERE chunk_id LIKE '%-0'")]
    titles = {line.split(" · ")[0] for line in firsts}
    missing = sorted({p for q in questions for p in q["pages"]} - titles)

    hit5 = dict.fromkeys(MODES, 0)
    hit1 = dict.fromkeys(MODES, 0)
    failures = []
    for q in questions:
        for mode in MODES:
            found = [c["title"] for c in search(q["question"], mode=mode)]
            good = [title in q["pages"] for title in found]
            hit5[mode] += any(good)
            hit1[mode] += bool(good and good[0])
            if mode == "hybrid" and not any(good):
                failures.append(f"[{q['type']}] {q['question']}\n"
                                f"   wanted: {q['pages']}\n   got: {found}")

    total = len(questions)
    lines = [f"QUESTIONS: {total}", "", "mode      hit@5   hit@1"]
    lines += [f"{m:8}  {hit5[m] / total:5.0%}   {hit1[m] / total:5.0%}"
              for m in MODES]
    lines += ["", f"NOT IN SLICE: {missing}", "", "HYBRID FAILURES:"] + failures
    report = "\n".join(lines)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


if __name__ == "__main__":
    main()
