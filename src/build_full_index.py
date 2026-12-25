"""Build the full search index from the passages and the Kaggle embeddings.

Run:  python src/build_full_index.py
The small practice index is left untouched.
"""
import gzip
import json
import sqlite3

import lancedb
import numpy as np
import pyarrow as pa
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

CHUNKS = "data/processed/chunks_all.jsonl.gz"
VECTORS = "data/processed/vectors.npy"
VECTOR_DB = "data/lancedb_full"
KEYWORD_DB = "data/keyword_full.db"
MODEL = "BAAI/bge-small-en-v1.5"
BATCH = 5000
TEXT_FIELDS = ["chunk_id", "title", "url", "universe", "page_type",
               "section", "text"]


def read_batches():
    with gzip.open(CHUNKS, "rt", encoding="utf-8") as f:
        batch = []
        for line in f:
            batch.append(json.loads(line))
            if len(batch) == BATCH:
                yield batch
                batch = []
        if batch:
            yield batch


def check_vectors(vectors):
    """Make sure the Kaggle numbers belong to these passages."""
    with gzip.open(CHUNKS, "rt", encoding="utf-8") as f:
        total, samples = 0, {}
        for line in f:
            if total in (0, len(vectors) // 2, len(vectors) - 1):
                samples[total] = json.loads(line)["text"]
            total += 1
    if total != len(vectors):
        raise SystemExit(f"Mismatch: {total} passages, {len(vectors)} vectors")
    model = SentenceTransformer(MODEL)
    for position, text in samples.items():
        mine = model.encode(text, normalize_embeddings=True)
        similarity = float(np.dot(mine, vectors[position].astype(np.float32)))
        if similarity < 0.98:
            raise SystemExit(f"Vector {position} does not match its passage")
    print(f"Check passed: {total} passages match their vectors")
    return total


def main():
    vectors = np.load(VECTORS, mmap_mode="r")
    total = check_vectors(vectors)

    schema = pa.schema(
        [(name, pa.string()) for name in TEXT_FIELDS]
        + [("page_id", pa.int64()),
           ("vector", pa.list_(pa.float32(), vectors.shape[1]))])
    keywords = sqlite3.connect(KEYWORD_DB)
    keywords.execute("DROP TABLE IF EXISTS chunks")
    keywords.execute(
        "CREATE VIRTUAL TABLE chunks USING fts5("
        "chunk_id UNINDEXED, page_type UNINDEXED, universe UNINDEXED, text, "
        "tokenize='unicode61 remove_diacritics 2')")
    db = lancedb.connect(VECTOR_DB)
    table = db.create_table("chunks", schema=schema, mode="overwrite")

    position = 0
    with tqdm(total=total, unit=" passages") as bar:
        for batch in read_batches():
            part = np.array(vectors[position:position + len(batch)],
                            dtype=np.float32)
            columns = [pa.array([c[name] for c in batch], pa.string())
                       for name in TEXT_FIELDS]
            columns.append(pa.array([c["page_id"] for c in batch], pa.int64()))
            columns.append(pa.FixedSizeListArray.from_arrays(
                pa.array(part.ravel(), pa.float32()), part.shape[1]))
            table.add(pa.Table.from_arrays(columns, schema=schema))
            keywords.executemany(
                "INSERT INTO chunks VALUES (?, ?, ?, ?)",
                [(c["chunk_id"], c["page_type"], c["universe"], c["text"])
                 for c in batch])
            position += len(batch)
            bar.update(len(batch))
    keywords.commit()
    keywords.close()

    print("Tidying up and adding a lookup index...")
    table.optimize()
    table.create_scalar_index("chunk_id")
    print(f"Done: {table.count_rows()} passages stored")


if __name__ == "__main__":
    main()
