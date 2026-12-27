"""SEO helpers.

Gives every page its own <meta name="description"> (used by search results and link previews):
if the front matter has no `description`, it is taken from the page's first paragraph of prose,
with markdown removed and cut to about 160 characters at a word boundary.
"""
import html
import re

MAX_LEN = 160


def _first_paragraph(markdown):
    for block in re.split(r"\n\s*\n", markdown):
        b = block.strip()
        # skip headings, admonitions, lists, tables, code, html containers and figures
        if not b or b[0] in "#!?|-*>`<" and not b.startswith("<p"):
            continue
        if re.match(r"^\d+\.\s", b):
            continue
        return b
    return ""


def _plain(text):
    text = re.sub(r"<[^>]+>", "", text)                       # html tags
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)          # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)      # links -> text
    text = re.sub(r"[*_`]+", "", text)                        # emphasis, code
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _shorten(text):
    if len(text) <= MAX_LEN:
        return text
    # prefer ending on a full sentence if one fits
    cut = text[:MAX_LEN]
    dot = cut.rfind(". ")
    if dot >= 90:
        return cut[:dot + 1]
    return cut[:cut.rfind(" ")].rstrip(",;:") + "…"


def on_page_markdown(markdown, page, **kwargs):
    if not page.meta.get("description"):
        text = _plain(_first_paragraph(markdown))
        if text:
            page.meta["description"] = _shorten(text)
    return markdown
