"""Score the chatbot on eval/questions.jsonl.

python src/evaluate_answers.py search    free: did the right page get found?
python src/evaluate_answers.py answers   uses Groq; safe to stop and re-run
"""
import csv
import json
import os
import sys
import time

from answer import answer, pick_passages
from llm import AIError
from search import search

QUESTIONS = "eval/questions.jsonl"
ANSWERS = "eval/answers.jsonl"
GRADING = "eval/grading.csv"
SEARCH_REPORT = "eval/search_baseline.txt"
PAUSE = 30   # seconds between questions, to stay inside the free limit


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def score_search():
    questions = [q for q in load(QUESTIONS) if q["pages"]]
    hit1 = hit5 = sent = 0
    failures = []
    for q in questions:
        found = [c["title"] for c in search(q["question"])]
        passed = [c["title"] for c in pick_passages(q["question"])]
        hit1 += bool(found) and found[0] in q["pages"]
        hit5 += any(t in q["pages"] for t in found)
        if any(t in q["pages"] for t in passed):
            sent += 1
        else:
            failures.append(f"- {q['question']}  (got: {passed})")
    n = len(questions)
    report = "\n".join([
        f"ANSWERABLE QUESTIONS: {n}",
        f"search hit@1: {hit1 / n:.0%}",
        f"search hit@5: {hit5 / n:.0%}",
        f"right page among passages sent to the AI: {sent / n:.0%}",
        "", "RIGHT PAGE NEVER REACHED THE AI:"] + failures)
    with open(SEARCH_REPORT, "w", encoding="utf-8") as f:
        f.write(report)
    print(report)


def write_grading(rows):
    """A spreadsheet for marking by hand. Keeps marks already typed."""
    marks = {}
    if os.path.exists(GRADING):
        with open(GRADING, encoding="utf-8-sig", newline="") as f:
            marks = {r["question"]: r for r in csv.DictReader(f)}
    fields = ["type", "question", "reference", "answer", "sources",
              "score_0_1_2", "supported_y_n"]
    with open(GRADING, "w", encoding="utf-8-sig", newline="") as f:
        out = csv.DictWriter(f, fieldnames=fields)
        out.writeheader()
        for row in rows:
            old = marks.get(row["question"], {})
            line = {k: row.get(k, "") for k in fields}
            line["score_0_1_2"] = old.get("score_0_1_2", "")
            line["supported_y_n"] = old.get("supported_y_n", "")
            out.writerow(line)


def run_answers():
    done = load(ANSWERS)
    seen = {r["question"] for r in done}
    todo = [q for q in load(QUESTIONS) if q["question"] not in seen]
    print(f"{len(seen)} already answered, {len(todo)} to go")
    with open(ANSWERS, "a", encoding="utf-8") as out:
        for number, q in enumerate(todo, start=1):
            try:
                reply, passages = answer(q["question"])
            except AIError as error:
                print(f"Stopped: {error}\nRun the same command again later.")
                break
            row = dict(q, answer=reply, sources="; ".join(
                f"[{n}] {p['title']}" for n, p in enumerate(passages, 1)))
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            done.append(row)
            print(f"{number}/{len(todo)} {q['question']}")
            if number < len(todo):
                time.sleep(PAUSE)
    write_grading(done)
    trick = [r for r in done if r["type"] == "unanswerable"]
    refused = sum("couldn't find" in r["answer"].replace("’", "'")
                  for r in trick)
    print(f"Saved {GRADING}. Trick questions refused: {refused}/{len(trick)}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "search":
        score_search()
    elif mode == "answers":
        try:
            run_answers()
        except PermissionError:
            print("Close grading.csv in Excel, then run this again.")
    else:
        print(__doc__)
