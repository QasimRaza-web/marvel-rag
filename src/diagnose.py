"""Find out why the Avengers founders question fails.

Run:  python src/diagnose.py
"""
import sqlite3

from answer import pick_passages
from build_index import KEYWORD_DB

QUESTION = "Who are the founding members of the Avengers?"
PAGE = "Avengers (Earth-616)"
REPORT = "eval/diagnose.txt"


def main():
    lines = [f"QUESTION: {QUESTION}", "", "=== PASSAGES SENT TO THE AI ==="]
    for n, p in enumerate(pick_passages(QUESTION), start=1):
        lines.append(f"\n[{n}] {p['chunk_id']}\n{p['text'][:500]}")

    with sqlite3.connect(KEYWORD_DB) as db:
        rows = db.execute("SELECT chunk_id, text FROM chunks").fetchall()
    page = [(i, t) for i, t in rows if t.startswith(PAGE + " · ")]
    lines.append(f"\n\n=== {PAGE}: {len(page)} passages ===")
    hits = [(i, t) for i, t in page
            if "Ant-Man" in t and "Thor" in t and "Hulk" in t]
    lines.append(f"Passages naming Thor, Hulk and Ant-Man: {len(hits)}")
    for chunk_id, text in page[:2] + hits[:4]:
        lines.append(f"\n--- {chunk_id} ---\n{text[:1800]}")

    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("Saved", REPORT)


if __name__ == "__main__":
    main()
