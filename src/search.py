"""Hybrid search: combine meaning search and keyword search.

Run:  python src/search.py
"""
import re
import sqlite3

import lancedb
from sentence_transformers import SentenceTransformer

from build_index import KEYWORD_DB, MODEL, QUESTION_PREFIX, VECTOR_DB

CANDIDATES = 20   # results taken from each kind of search
TOP = 5           # results given back
RRF_K = 60        # standard setting for merging two ranked lists

# Very common words that would only confuse keyword search
STOPWORDS = set(
    "a an and are as at be been by did do does for from had has have he her "
    "him his how i in is it its me of on or she tell that the their them they "
    "this to was were what when where which who whom why with about".split())

_model = SentenceTransformer(MODEL)
_table = lancedb.connect(VECTOR_DB).open_table("chunks")


# Unless asked otherwise: main universe only, and no individual comic issues
MAIN_ONLY = "universe IN ('', 'Earth-616') AND page_type != 'comic'"
OTHER_WANTED = re.compile(
    r"earth-|ultimate|mcu|cinematic|movie|film|animated|game|issue|vol\b|comic",
    re.IGNORECASE)


def _filters(page_type, universe):
    wanted = {"page_type": page_type, "universe": universe}
    return {k: v for k, v in wanted.items() if v}


def main_only(question, page_type, universe):
    return not (page_type or universe or OTHER_WANTED.search(question))


def vector_search(question, page_type=None, universe=None):
    """Passage IDs, closest in meaning first."""
    vector = _model.encode(QUESTION_PREFIX + question,
                           normalize_embeddings=True)
    query = _table.search(vector.tolist()).limit(CANDIDATES)
    conditions = [f"{k} = '{v.replace(chr(39), chr(39) * 2)}'"
                  for k, v in _filters(page_type, universe).items()]
    if main_only(question, page_type, universe):
        conditions.append(MAIN_ONLY)
    if conditions:
        query = query.where(" AND ".join(conditions), prefilter=True)
    return [row["chunk_id"] for row in query.to_list()]


def keyword_search(question, page_type=None, universe=None):
    """Passage IDs, best word match first."""
    words = [w for w in re.findall(r"\w+", question.lower())
             if w not in STOPWORDS]
    if not words:
        return []
    sql = "SELECT chunk_id FROM chunks WHERE chunks MATCH ?"
    values = ["text : (" + " OR ".join(f'"{w}"' for w in words) + ")"]
    for key, value in _filters(page_type, universe).items():
        sql += f" AND {key} = ?"
        values.append(value)
    if main_only(question, page_type, universe):
        sql += " AND " + MAIN_ONLY
    sql += " ORDER BY rank LIMIT ?"
    with sqlite3.connect(KEYWORD_DB) as db:
        return [row[0] for row in db.execute(sql, values + [CANDIDATES])]


def search_page(question, page_id, top):
    """The passages of one page that best match the question."""
    vector = _model.encode(QUESTION_PREFIX + question,
                           normalize_embeddings=True)
    return (_table.search(vector.tolist())
            .where(f"page_id = {int(page_id)}", prefilter=True)
            .limit(top).to_list())


def merge(*rankings):
    """Reciprocal rank fusion: high places in either list earn more points."""
    scores = {}
    for ranking in rankings:
        for place, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0) + 1 / (RRF_K + place)
    return sorted(scores, key=scores.get, reverse=True)


def get_chunks(chunk_ids):
    if not chunk_ids:
        return []
    listed = ", ".join(f"'{i}'" for i in chunk_ids)
    rows = (_table.search().where(f"chunk_id IN ({listed})")
            .limit(len(chunk_ids)).to_list())
    by_id = {row["chunk_id"]: row for row in rows}
    return [by_id[i] for i in chunk_ids]


def search(question, top=TOP, mode="hybrid", page_type=None, universe=None):
    """mode is "hybrid", "vector" or "keyword"."""
    rankings = []
    if mode in ("hybrid", "vector"):
        rankings.append(vector_search(question, page_type, universe))
    if mode in ("hybrid", "keyword"):
        rankings.append(keyword_search(question, page_type, universe))
    return get_chunks(merge(*rankings)[:top])


def main():
    while True:
        question = input("\nQuestion (or press Enter to quit): ").strip()
        if not question:
            break
        for number, chunk in enumerate(search(question), start=1):
            preview = " ".join(chunk["text"].split("\n")[1:])[:200]
            print(f"\n{number}. {chunk['title']}  |  {chunk['section'][:60]}")
            print(f"   {preview}...")


if __name__ == "__main__":
    main()
