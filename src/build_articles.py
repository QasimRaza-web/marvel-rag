"""Turn the wiki dump into one clean article per line (JSONL).

Test run:  python src/build_articles.py 2000   (stops after 2,000 articles)
Full run:  python src/build_articles.py
"""
import json
import random
import re
import sys
from collections import Counter
from urllib.parse import quote

import mwparserfromhell
from tqdm import tqdm

from parse_dump import iter_pages, skip_reason

PREFIX = "marvel database:"
SKIP_TYPES = {"gallery", "creator"}

# Boxes in the template that hold written text
TEXT_BOXES = re.compile(
    r"^(Overview|History|Personality|Powers|Abilities|Weaknesses|Equipment|"
    r"Transportation|Weapons|Notes|Trivia|PointsOfInterest|Residents|"
    r"CulturalTraits|Synopsis\d*|Solicit)$")

# Boxes that hold short facts
FACT_BOXES = [
    "Name", "CurrentAlias", "Aliases", "Nicknames", "EditorialNames", "Codenames", "Affiliation", "Relatives",
    "Reality", "Identity", "Occupation", "Citizenship", "PlaceOfBirth",
    "Origin", "BaseOfOperations", "Leaders", "CurrentMembers", "FormerMembers",
    "Allies", "Enemies", "Country", "Capital", "Ruler", "First",
    "ReleaseDate", "Year", "StoryTitle1",
]

# Small templates whose first value is real text, such as {{m|Daily Globe}}
KEEP_FIRST_VALUE = {"a", "m", "ml", "sm", "cl", "cmc", "1st", "1st unnamed",
                    "apn", "mentioned"}

HEADING = re.compile(r"^(={2,6})\s*(.*?)\s*\1\s*$", re.MULTILINE)
HIDDEN_LINKS = ("file:", "image:", "category:")


def parse(text):
    # skip_style_tags stops stray '' marks from breaking the templates
    return mwparserfromhell.parse(text, skip_style_tags=True)


def clean(wikitext, title):
    """Turn a piece of wikitext into plain text."""
    wikitext = re.sub(r"<!--.*?-->", "", wikitext, flags=re.DOTALL)
    wikitext = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", wikitext,
                      flags=re.DOTALL | re.IGNORECASE)
    wikitext = re.sub(r"<gallery.*?</gallery>", "", wikitext,
                      flags=re.DOTALL | re.IGNORECASE)
    wikitext = re.sub(r"<br\s*/?>", "\n", wikitext, flags=re.IGNORECASE)
    wikitext = wikitext.replace("{{PAGENAME}}", title)
    code = parse(wikitext)

    for link in code.filter_wikilinks():
        if str(link.title).strip().lower().startswith(HIDDEN_LINKS):
            try:
                code.remove(link)
            except ValueError:
                pass  # it was inside something already removed

    # Work from the inside out, so nested templates are handled first
    for template in reversed(code.filter_templates()):
        name = str(template.name).strip().lower()
        value = ""
        if name in KEEP_FIRST_VALUE and template.has("1"):
            value = str(template.get("1").value)
        elif name == "power":   # {{Power|name|description}} holds real text
            parts = [str(p.value).strip() for p in template.params
                     if not p.showkey or str(p.name).strip().lower() != "object"]
            value = ": ".join(part for part in parts if part)
        try:
            code.replace(template, value)
        except ValueError:
            pass

    text = code.strip_code()
    text = re.sub(r"'{2,}", "", text)               # bold and italic marks
    text = re.sub(r"__[A-Z]+__", "", text)          # layout commands
    text = re.sub(r"^[*#:;]+\s*", "- ", text, flags=re.MULTILINE)
    text = re.sub(r"^-\s*$", "", text, flags=re.MULTILINE)
    # links to other-language wikis, such as es:Destructor
    text = re.sub(r"^(es|de|fr|it|pl|pt|pt-br|ru|ja|zh|nl):\S.*$", "", text,
                  flags=re.MULTILINE)
    text = re.sub(r"(:|- )Category:", "", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def split_sections(name, value, title):
    """Split one box (or the loose text) at its ==headings==."""
    parts = HEADING.split(value)
    sections = []
    pieces = [(None, parts[0])]
    pieces += [(parts[i + 1], parts[i + 2]) for i in range(1, len(parts) - 1, 3)]
    for heading, body in pieces:
        text = clean(body, title)
        if len(text) < 20:
            continue
        labels = [x for x in (name, clean(heading or "", title)) if x]
        sections.append({"heading": " > ".join(labels) or "Text", "text": text})
    return sections


def find_infobox(code):
    for template in code.filter_templates(recursive=False):
        name = str(template.name).strip()
        if name.lower().startswith(PREFIX):
            kind = name[len(PREFIX):].strip()
            kind = re.sub(r"\s*template$", "", kind, flags=re.IGNORECASE)
            return template, kind.lower()
    return None, "other"


def box_name(name):
    name = re.sub(r"\d+$", " \\g<0>", name)         # Synopsis1 -> Synopsis 1
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def build_article(page):
    """Return (article, None), or (None, reason it was skipped)."""
    title = page["title"]
    code = parse(page["text"])
    box, page_type = find_infobox(code)
    if page_type in SKIP_TYPES or title.endswith("/Gallery"):
        return None, "gallery or creator"

    facts, sections = {}, []
    if box is not None:
        for field in FACT_BOXES:
            if box.has(field):
                value = clean(str(box.get(field).value), title)
                if value:
                    facts[field] = value[:600]
        for param in box.params:
            name = str(param.name).strip()
            if TEXT_BOXES.match(name):
                sections += split_sections(box_name(name), str(param.value), title)
        code.remove(box)
    sections += split_sections("", str(code), title)  # text outside the box

    if page_type == "comic":
        if not any(s["heading"].startswith(("Synopsis", "Solicit"))
                   for s in sections):
            return None, "comic with no summary"
    elif not sections and len(facts) < 3:
        return None, "nothing left after cleaning"

    in_title = re.search(r"\((Earth-[^)]+)\)$", title)
    universe = in_title.group(1) if in_title else facts.get("Reality", "")
    if universe.isdigit():
        universe = "Earth-" + universe
    categories = []
    for link in parse(page["text"]).filter_wikilinks():
        target = str(link.title).strip()
        if target.lower().startswith("category:"):
            categories.append(target[9:])

    return {
        "page_id": int(page["page_id"]),
        "title": title,
        "url": "https://marvel.fandom.com/wiki/" + quote(title.replace(" ", "_"), safe="_():,'-/"),
        "page_type": page_type,
        "universe": universe[:60],
        "categories": categories,
        "facts": facts,
        "sections": sections,
    }, None


def readable(article):
    lines = [f"===== {article['title']} =====",
             f"type: {article['page_type']} | universe: {article['universe']}",
             article["url"]]
    lines += [f"{k}: {v}" for k, v in article["facts"].items()]
    for s in article["sections"][:5]:
        lines.append(f"[{s['heading']}]\n{s['text'][:600]}")
    return "\n".join(lines)


def main():
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    suffix = "_test" if limit else ""
    out_path = f"data/processed/articles{suffix}.jsonl"
    stats, types, samples = Counter(), Counter(), []
    kept, words = 0, 0
    random.seed(1)

    with open(out_path, "w", encoding="utf-8") as out:
        for page in tqdm(iter_pages(), unit=" pages"):
            reason = skip_reason(page)
            article = None
            if not reason:
                try:
                    article, reason = build_article(page)
                except Exception as error:  # one bad page must not stop the run
                    reason = f"error: {type(error).__name__}"
            if reason:
                stats[reason] += 1
                continue
            out.write(json.dumps(article, ensure_ascii=False) + "\n")
            kept += 1
            types[article["page_type"]] += 1
            words += sum(len(s["text"].split()) for s in article["sections"])
            if len(samples) < 20:
                samples.append(article)
            elif random.randrange(kept) < 20:
                samples[random.randrange(20)] = article
            if limit and kept >= limit:
                break

    summary = (f"KEPT: {kept}\nAVERAGE WORDS: {words // max(kept, 1)}\n"
               f"SKIPPED: {dict(stats)}\nTYPES: {types.most_common(20)}\n")
    with open(f"data/processed/preview{suffix}.txt", "w", encoding="utf-8") as f:
        f.write(summary + "\n\n" + "\n\n".join(readable(a) for a in samples))
    print(summary)
    print(f"Saved {out_path} and data/processed/preview{suffix}.txt")


if __name__ == "__main__":
    main()
