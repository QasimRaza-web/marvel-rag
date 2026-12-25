"""Cut a practice slice of articles into short passages ("chunks").

Run:  python src/chunk_articles.py
"""
import json
import random
import re

from tqdm import tqdm

from settings import (FAMOUS, MIN_WORDS, OVERLAP_WORDS, SLICE_SIZE,
                      TARGET_WORDS)

ARTICLES = "data/processed/articles.jsonl"
CHUNKS = "data/processed/chunks.jsonl"
SLICE_IDS = "data/processed/slice_ids.txt"
REPORT = "data/processed/chunk_preview.txt"


def read_articles():
    with open(ARTICLES, encoding="utf-8") as f:
        for line in f:
            yield json.loads(line)


def word_count(text):
    return len(text.split())


def mostly_english(text):
    """False for text in other alphabets, such as Ukrainian or Japanese."""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return True
    return sum(c.isascii() for c in letters) / len(letters) > 0.7


def tidy(text):
    text = re.sub(r"={2,}", "", text)        # leftover heading marks
    return re.sub(r"\n\s*\n+", "\n", text).strip()


def pieces(text):
    """Break text into paragraphs, and long paragraphs into sentences."""
    for paragraph in text.split("\n"):
        if word_count(paragraph) <= TARGET_WORDS:
            yield paragraph
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
            words = sentence.split()
            for i in range(0, len(words), TARGET_WORDS):
                yield " ".join(words[i:i + TARGET_WORDS])


def split_text(text):
    """Pack pieces into passages, repeating a few words between them."""
    passages, current, size = [], [], 0
    for piece in pieces(text):
        n = word_count(piece)
        if current and size + n > TARGET_WORDS:
            passages.append("\n".join(current))
            tail = passages[-1].split()[-OVERLAP_WORDS:] if OVERLAP_WORDS else []
            current, size = ([" ".join(tail)] if tail else []), len(tail)
        current.append(piece)
        size += n
    if current:
        passages.append("\n".join(current))
    return passages


def sections_of(article):
    """The facts first, then the written sections, with small ones joined."""
    raw = []
    if article["facts"]:
        facts = "\n".join(
            f"{key}: " + ", ".join(v.strip(" *") for v in value.split("\n")
                                   if v.strip(" *"))
            for key, value in article["facts"].items())
        raw.append(("Facts", facts))
    for section in article["sections"]:
        text = tidy(section["text"])
        if text and mostly_english(text):
            raw.append((section["heading"], text))

    joined = []
    for heading, text in raw:
        if joined:
            last_heading, last_text = joined[-1]
            small = min(word_count(text), word_count(last_text)) < MIN_WORDS
            if small and word_count(text) + word_count(last_text) <= TARGET_WORDS:
                joined[-1] = (f"{last_heading}; {heading}",
                              f"{last_text}\n{heading}: {text}")
                continue
        joined.append((heading, text))
    return joined


def chunks_of(article):
    title, universe = article["title"], article["universe"]
    name = title
    if universe and universe not in title:
        name = f"{title} · {universe}"
    number = 0
    for heading, text in sections_of(article):
        for passage in split_text(text):
            yield {
                "chunk_id": f"{article['page_id']}-{number}",
                "page_id": article["page_id"],
                "title": title,
                "url": article["url"],
                "universe": universe,
                "page_type": article["page_type"],
                "section": heading,
                "text": f"{name} · {heading[:100]}\n{passage}",
            }
            number += 1


def choose_slice():
    """Famous articles (the longest ones) plus random ones for clutter."""
    candidates = {kind: [] for kind in FAMOUS}
    all_ids = []
    for a in tqdm(read_articles(), desc="Choosing", unit=" articles"):
        all_ids.append(a["page_id"])
        kind = a["page_type"]
        main_universe = a["universe"] in ("", "Earth-616")
        if kind in FAMOUS and main_universe:
            length = sum(len(s["text"]) for s in a["sections"])
            candidates[kind].append((length, a["page_id"]))
    famous = set()
    for kind, found in candidates.items():
        famous.update(i for _, i in sorted(found, reverse=True)[:FAMOUS[kind]])
    others = [i for i in all_ids if i not in famous]
    random.seed(1)
    extra = random.sample(others, min(SLICE_SIZE - len(famous), len(others)))
    return famous, set(extra), len(all_ids)


def main():
    famous, extra, total = choose_slice()
    wanted = famous | extra
    with open(SLICE_IDS, "w", encoding="utf-8") as f:
        f.write("\n".join(str(i) for i in sorted(wanted)))

    lengths, samples, famous_titles = [], [], []
    extra_chunks = 0
    random.seed(2)
    with open(CHUNKS, "w", encoding="utf-8") as out:
        for a in tqdm(read_articles(), desc="Chunking", unit=" articles"):
            if a["page_id"] not in wanted:
                continue
            if a["page_id"] in famous:
                famous_titles.append(a["title"])
            for chunk in chunks_of(a):
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                extra_chunks += a["page_id"] in extra
                lengths.append(word_count(chunk["text"]))
                if len(samples) < 20:
                    samples.append(chunk["text"])
                elif random.randrange(len(lengths)) < 20:
                    samples[random.randrange(20)] = chunk["text"]

    count = max(len(lengths), 1)
    summary = (
        f"ARTICLES IN SLICE: {len(wanted)} ({len(famous)} famous)\n"
        f"CHUNKS: {len(lengths)}\n"
        f"WORDS PER CHUNK: average {sum(lengths) // count}, "
        f"shortest {min(lengths, default=0)}, longest {max(lengths, default=0)}\n"
        f"CHUNKS PER ARTICLE: {len(lengths) / max(len(wanted), 1):.1f}\n"
        f"ESTIMATED CHUNKS FOR ALL {total} ARTICLES: "
        f"{int(extra_chunks / max(len(extra), 1) * total)}\n")
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(summary + "\n" + "\n\n-----\n\n".join(samples))
        f.write("\n\nFAMOUS ARTICLES:\n" + "\n".join(sorted(famous_titles)))
    print(summary)


if __name__ == "__main__":
    main()
