import re
import xml.etree.ElementTree as ET

DUMP = "data/raw/enmarveldatabase_pages_current.xml"
NS = "{http://www.mediawiki.org/xml/export-0.11/}"  # label in front of every XML tag
MIN_CHARS = 500  # shorter pages count as "tiny"
DISAMBIG = re.compile(r"\{\{\s*disambig|__DISAMBIG__", re.IGNORECASE)


def iter_pages(path=DUMP):
    """Hand back one page at a time, so the whole file is never in memory."""
    context = ET.iterparse(path, events=("start", "end"))
    _, root = next(context)
    for event, element in context:
        if event == "end" and element.tag == NS + "page":
            yield {
                "page_id": element.findtext(NS + "id"),
                "title": element.findtext(NS + "title"),
                "ns": element.findtext(NS + "ns"),
                "redirect": element.find(NS + "redirect") is not None,
                "text": element.findtext(f"{NS}revision/{NS}text") or "",
            }
            root.clear()  # throw away finished pages to free memory


def skip_reason(page):
    """Say why a page should be skipped, or None to keep it."""
    if page["ns"] != "0":
        return "not an article"
    if page["redirect"]:
        return "redirect"
    if page["title"].endswith("(disambiguation)") or DISAMBIG.search(page["text"]):
        return "disambiguation"
    if len(page["text"]) < MIN_CHARS:
        return "tiny"
    return None