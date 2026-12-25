"""Make the passages searchable, by meaning and by exact words.

Run:  python src/build_index.py
"""
import json
import sqlite3
import time

import lancedb
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

CHUNKS = "data/processed/chunks.jsonl"
VECTOR_DB = "data/lancedb_full"
KEYWORD_DB = "data/keyword_full.db"
MODEL = "BAAI/bge-small-en-v1.5"
GROUP = 640          # passages handled between progress updates
BATCH = 64           # passages the model reads at once
# This model expects questions (not passages) to start with this sentence
QUESTION_PREFIX = "Represent this sentence for searching relevant passages: "


def main():
    with open(CHUNKS, encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    print(f"Loaded {len(chunks)} passages")

    # 1. Keyword index (quick)
    keywords = sqlite3.connect(KEYWORD_DB)
    keywords.execute("DROP TABLE IF EXISTS chunks")
    keywords.execute(
        "CREATE VIRTUAL TABLE chunks USING fts5("
        "chunk_id UNINDEXED, page_type UNINDEXED, universe UNINDEXED, text, "
        "tokenize='unicode61 remove_diacritics 2')")
    keywords.executemany(
        "INSERT INTO chunks VALUES (?, ?, ?, ?)",
        [(c["chunk_id"], c["page_type"], c["universe"], c["text"])
         for c in chunks])
    keywords.commit()
    keywords.close()
    print("Keyword index built")

    # 2. Meaning index (slow)
    print("Loading the model (downloads it the first time)...")
    model = SentenceTransformer(MODEL)
    db = lancedb.connect(VECTOR_DB)
    table = None
    start = time.time()
    for i in tqdm(range(0, len(chunks), GROUP), desc="Embedding",
                  unit=" groups"):
        group = chunks[i:i + GROUP]
        vectors = model.encode([c["text"] for c in group], batch_size=BATCH,
                               normalize_embeddings=True,
                               show_progress_bar=False)
        rows = [dict(c, vector=v.tolist()) for c, v in zip(group, vectors)]
        if table is None:
            table = db.create_table("chunks", data=rows, mode="overwrite")
        else:
            table.add(rows)
    seconds = max(time.time() - start, 1)
    print(f"Done in {seconds / 60:.1f} minutes "
          f"({len(chunks) / seconds:.0f} passages per second)")
    print(f"Stored {table.count_rows()} passages")

    # 3. A first try
    question = "Who trained Spider-Man?"
    vector = model.encode(QUESTION_PREFIX + question,
                          normalize_embeddings=True)
    print(f"\nTest question: {question}")
    for row in table.search(vector.tolist()).limit(3).to_list():
        print(f"  {row['title']}  |  {row['section'][:60]}")


if __name__ == "__main__":
    main()
