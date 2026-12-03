import re

from django import template
from django.utils.text import normalize_newlines

register = template.Library()


@register.filter
def article_copy(content, excerpt):
    """Separate the body and its closing source note for the article template."""
    body = normalize_newlines(content or "").strip()
    lead = normalize_newlines(excerpt or "").strip()
    if lead and body.startswith(lead):
        remainder = body[len(lead):]
        if not remainder or remainder[0].isspace():
            body = remainder.lstrip()

    blocks = []
    paragraph = []
    for line in body.splitlines():
        heading = re.fullmatch(r"(#{2,3})[ \t]+(.+)", line)
        if line.strip() and not heading:
            paragraph.append(line)
            continue
        if paragraph:
            blocks.append(("p", "\n".join(paragraph)))
            paragraph.clear()
        if heading:
            blocks.append(("h2" if heading[1] == "##" else "h3", heading[2]))
    if paragraph:
        blocks.append(("p", "\n".join(paragraph)))

    source = ""
    if blocks and blocks[-1][0] == "p":
        last_paragraph = blocks[-1][1].lstrip()
        if re.match(r"Источники?\s*:", last_paragraph, re.IGNORECASE):
            source = last_paragraph
            blocks.pop()
    return {"blocks": blocks, "source": source}
