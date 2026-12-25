import random
import re
from collections import Counter

from tqdm import tqdm

from parse_dump import iter_pages, skip_reason

WANTED = {"Peter Parker (Earth-616)", "Avengers (Earth-616)",
          "Wakanda", "Amazing Fantasy Vol 1 15"}

random.seed(1)  # gives the same "random" pages on every run
results, templates = Counter(), Counter()
named, others, kept = [], [], 0

for page in tqdm(iter_pages(), unit=" pages"):
    reason = skip_reason(page)
    results[reason or "kept"] += 1
    if reason:
        continue
    kept += 1
    first = re.search(r"\{\{\s*([^|{}\n]+)", page["text"])
    templates[first.group(1).strip() if first else "(none)"] += 1
    if page["title"] in WANTED:
        named.append(page)
    elif len(others) < 16:
        others.append(page)
    else:
        spot = random.randrange(kept)
        if spot < 16:
            others[spot] = page

with open("data/processed/samples.txt", "w", encoding="utf-8") as out:
    out.write(f"RESULTS: {dict(results)}\n\n")
    out.write(f"TOP TEMPLATES: {templates.most_common(25)}\n")
    for page in named + others:
        out.write(f"\n\n===== {page['title']} =====\n{page['text'][:4000]}")

print(results)
print("Saved data/processed/samples.txt")