"""Why do some names lead to the wrong page?

Run:  python src/diagnose_names.py
"""
import sqlite3

from answer import known_names
from build_index import KEYWORD_DB

REPORT = "eval/diagnose_names.txt"
NAMES = ["thor", "winter soldier", "merc with a mouth", "devourer of worlds",
         "hulk", "wolverine", "thanos"]
PAGES = ["Thor Odinson (Earth-616)", "James Buchanan Barnes (Earth-616)",
         "Wade Wilson (Earth-616)", "Galan (Earth-616)",
         "Bruce Banner (Earth-616)"]


def main():
    with sqlite3.connect(KEYWORD_DB) as db:
        rows = db.execute("SELECT chunk_id, page_type, universe, text "
                          "FROM chunks").fetchall()
    pages = {}
    for chunk_id, page_type, universe, text in rows:
        page, number = chunk_id.split("-")
        entry = pages.setdefault(page, {"count": 0})
        entry["count"] += 1
        if number == "0":
            entry.update(type=page_type, universe=universe, text=text,
                         title=text.split("\n")[0].split(" · ")[0])

    lines = ["=== NAME -> PAGE ==="]
    names = known_names()
    for name in NAMES:
        page = pages.get(names.get(name), {})
        lines.append(f"{name} -> {page.get('title')} "
                     f"({page.get('count')} passages)")

    by_title = {p.get("title"): p for p in pages.values()}
    for title in PAGES:
        page = by_title.get(title)
        if not page:
            lines.append(f"\n=== {title}: NOT IN INDEX ===")
            continue
        lines.append(f"\n=== {title}: {page['count']} passages, type="
                     f"{page['type']}, universe={page['universe']!r} ===")
        lines.append(page["text"][:900])

    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("Saved", REPORT)


if __name__ == "__main__":
    main()
