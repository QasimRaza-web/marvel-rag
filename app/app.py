"""The web page for the chatbot.

Run from the project folder:  python app/app.py
"""
import os
import sys
import threading
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))   # so Python can find your code
os.chdir(ROOT)                          # so "data/..." paths work

import gradio as gr

from answer import MAX_QUESTION, answer, cited_passages, known_names
from llm import AIError

DAILY_CAP = int(os.getenv("DAILY_CAP", "80"))  # new AI answers per day
COOLDOWN = 10        # seconds each visitor waits between new questions
CACHE_SIZE = 500     # remembered answers (in memory only, never saved)

cache = {}
last_asked = {}
usage = {"day": date.today(), "count": 0}
lock = threading.Lock()

EXAMPLES = [
    "Who are the founding members of the Avengers?",
    "Who is the Merc with a Mouth?",
    "How did Gwen Stacy die?",
    "What is Iron Man's shoe size?",
]

FOOTER = """Text from the [Marvel Database](https://marvel.fandom.com),
licensed [CC BY-SA](https://www.fandom.com/licensing), dump of 27 November 2026.
An unofficial fan project, not affiliated with Marvel. AI answers can be wrong,
so check the sources. Questions are not saved by this app; they are sent to
Groq to write the answer. Please don't enter personal information."""


def format_sources(reply, passages):
    lines, seen = [], set()
    for number, p in cited_passages(reply, passages):
        universe = p["universe"] or "universe not stated"
        label = p["title"]
        if universe not in label:
            label = f"{label} ({universe})"
        label = label.replace("[", "(").replace("]", ")")
        if (number, label) not in seen:
            seen.add((number, label))
            lines.append(f"- \\[{number}\\] [{label}](<{p['url']}>)")
    return reply + ("\n\n**Sources**\n" + "\n".join(lines) if lines else "")


def over_limit(visitor):
    """Return a message if this visitor may not ask yet, else None."""
    with lock:
        if usage["day"] != date.today():
            usage.update(day=date.today(), count=0)
        if usage["count"] >= DAILY_CAP:
            return "Today's free questions are used up. Come back tomorrow!"
        wait = COOLDOWN - (time.time() - last_asked.get(visitor, 0))
        if wait > 0:
            return f"Please wait {wait:.0f} more seconds, then ask again."
        last_asked[visitor] = time.time()
        usage["count"] += 1
    return None


def respond(message, history, request: gr.Request):
    question = message.strip()
    if not question:
        yield "Type a question about Marvel."
        return
    if len(question) > MAX_QUESTION:
        yield f"Please keep your question under {MAX_QUESTION} characters."
        return
    key = " ".join(question.lower().split())
    if key in cache:                       # repeated questions cost nothing
        yield cache[key]
        return
    problem = over_limit(request.session_hash)
    if problem:
        yield problem
        return

    yield "Searching the wiki..."
    try:
        reply, passages = answer(question)
    except AIError as error:
        yield str(error)
        return
    except Exception as error:             # keep the page working
        print(f"Error: {type(error).__name__}: {error}")
        yield "Something went wrong on our side. Please try again."
        return
    result = format_sources(reply, passages)
    if len(cache) >= CACHE_SIZE:
        cache.pop(next(iter(cache)))
    cache[key] = result
    yield result


with gr.Blocks(title="Marvel RAG Chatbot", analytics_enabled=False) as demo:
    gr.ChatInterface(
        respond,
        title="Marvel RAG Chatbot",
        description="Ask about Marvel characters, teams, places and stories. "
                    "Each question is answered on its own.",
        examples=EXAMPLES,
        cache_examples=False,
        flagging_mode="never",
        concurrency_limit=1,
    )
    gr.Markdown(FOOTER)

if __name__ == "__main__":
    print("Getting ready (this takes a little while)...")
    known_names()      # load now, so the first visitor doesn't wait
    demo.queue(max_size=20).launch()
