# Marvel RAG Chatbot

A chatbot that answers questions about Marvel characters, teams, places and
stories using text from the [Marvel Database](https://marvel.fandom.com) wiki,
and shows which wiki pages each answer came from.

**Demo video:** https://youtu.be/XS5IuqJmGwY

## How it works

```mermaid
flowchart LR
    A[Wiki dump] --> B[Clean articles] --> C[Short passages]
    C --> D[(Meaning index)]
    C --> E[(Keyword index)]
    Q[Question] --> S[Search]
    D --> S
    E --> S
    S --> L[Language model] --> R[Answer with sources]
```

- 195,269 cleaned articles, cut into 349,371 passages
- Embeddings: `BAAI/bge-small-en-v1.5`, created on a free Kaggle GPU
- Search: LanceDB (meaning) and SQLite FTS5 (keywords), merged by rank
- Main universe (Earth-616) first, with names and nicknames matched to pages
- Answers: `openai/gpt-oss-120b` through Groq
- Web page: Gradio

## Results

Hybrid search on the 5,000-article practice slice, 30 questions
(correct page in the top 5):

| Meaning only | Keywords only | Combined |
|---|---|---|
| 90% | 73% | 87% |

Full wiki, 60 questions (46 answerable, 14 trick), answers graded by hand:

| Measure | Result |
|---|---|
| Right page reached the model, before search fixes | 61% |
| Right page reached the model, after search fixes | 93% |
| Answer score on answerable questions | 90% |
| Trick questions declined | 13 of 14 |

The search fixes were designed by studying these same questions, so
performance on new questions is likely to be lower.

A reranker was tested on the slice: hit@5 rose from 87% to 89% but added
about 4 seconds per question, so it was not kept.

## Known limits

- Vague descriptions without a name ("the green guy") often fail.
- Nicknames need to be typed almost exactly.
- The wiki describes many time periods, so "current" facts can be outdated.
- Each question is answered on its own, with no follow-ups.

## Run it yourself

Written for Windows with Python 3.12.

1. `py -3.12 -m venv .venv`, then `.venv\Scripts\activate`
2. `pip install -r requirements.txt`
3. Download the "Current pages" dump from the wiki's Special:Statistics page
   and unpack it into `data/raw/`.
4. `python src/build_articles.py`
5. `python src/chunk_all.py`
6. Run `notebooks/embed_on_kaggle.ipynb` on Kaggle with
   `data/processed/chunks_all.jsonl.gz`, and save `vectors.npy` into
   `data/processed/`.
7. `python src/build_full_index.py`
8. Create a `.env` file containing `GROQ_API_KEY=` followed by your key.
9. `python app/app.py`

## Credit and licence

Wiki text is from the Marvel Database (marvel.fandom.com), dump of
27 November 2026, licensed
[CC BY-SA](https://www.fandom.com/licensing). Wiki passages quoted in this
repository's test files are under the same licence.

This is an unofficial fan project, not affiliated with Marvel.

## What I learned

This was my first project implementing RAG, so it was a good learning curve for me. I have learned that the things that seem gigantic from afar, when approached from close become so manageable that you can hold them in your fist and out them in your pocket.