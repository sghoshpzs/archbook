"""Adds page.meta['reading_time'] (minutes) for the post header."""
import re
import math


def on_page_markdown(markdown, page, **kwargs):
    text = re.sub(r"```.*?```", " ", markdown, flags=re.S)       # skip code blocks
    text = re.sub(r"\\\[.*?\\\]|\\\(.*?\\\)", " ", text, flags=re.S)  # skip maths
    words = len(re.findall(r"\w+", text))
    page.meta["reading_time"] = max(1, math.ceil(words / 220))
    return markdown
