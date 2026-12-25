"""Cut EVERY article into passages, compressed and ready to upload.

Run:  python src/chunk_all.py
"""
import gzip
import json
import os

from tqdm import tqdm

from chunk_articles import chunks_of, read_articles

OUTPUT = "data/processed/chunks_all.jsonl.gz"   # .gz means compressed


def main():
    articles = chunks = 0
    with gzip.open(OUTPUT, "wt", encoding="utf-8") as out:
        for article in tqdm(read_articles(), unit=" articles"):
            articles += 1
            for chunk in chunks_of(article):
                out.write(json.dumps(chunk, ensure_ascii=False) + "\n")
                chunks += 1
    size = os.path.getsize(OUTPUT) / 1024 ** 2
    print(f"Articles: {articles}")
    print(f"Passages: {chunks}")
    print(f"File size: {size:.0f} MB")
    print(f"Saved {OUTPUT}")


if __name__ == "__main__":
    main()
