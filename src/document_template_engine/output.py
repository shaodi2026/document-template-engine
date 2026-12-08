"""Output helpers: Markdown passthrough and a small Markdown-to-HTML converter."""
from __future__ import annotations

import html
import re

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_CODE_RE = re.compile(r"`([^`]+)`")
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")


def _inline(text: str) -> str:
    escaped = html.escape(text, quote=True)
    escaped = _BOLD_RE.sub(r"<strong>\1</strong>", escaped)
    escaped = _CODE_RE.sub(r"<code>\1</code>", escaped)
    return escaped


def markdown_to_html(markdown: str) -> str:
    """Convert a small Markdown subset to HTML.

    Supports ATX headings, bold, inline code, unordered lists (- or *),
    and paragraphs. Everything else is escaped as plain text.
    """
    blocks: list[str] = []
    paragraph: list[str] = []
    list_items: list[str] = []

    def flush_paragraph() -> None:
        if paragraph:
            blocks.append("<p>" + "<br>".join(_inline(line) for line in paragraph) + "</p>")
            paragraph.clear()

    def flush_list() -> None:
        if list_items:
            items = "".join(f"<li>{_inline(item)}</li>" for item in list_items)
            blocks.append(f"<ul>{items}</ul>")
            list_items.clear()

    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        heading = _HEADING_RE.match(line)
        if heading:
            flush_paragraph()
            flush_list()
            level = len(heading.group(1))
            blocks.append(f"<h{level}>{_inline(heading.group(2).strip())}</h{level}>")
        elif line.startswith(("- ", "* ")):
            flush_paragraph()
            list_items.append(line[2:].strip())
        elif line.strip() == "":
            flush_paragraph()
            flush_list()
        else:
            flush_list()
            paragraph.append(line.strip())
    flush_paragraph()
    flush_list()
    return "\n".join(blocks)


def wrap_html_document(body_html: str, title: str = "Document") -> str:
    safe_title = html.escape(title, quote=True)
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{safe_title}</title>\n</head>\n<body>\n"
        f"{body_html}\n</body>\n</html>\n"
    )


def render_output(rendered_text: str, fmt: str = "markdown", title: str = "Document") -> str:
    """Convert rendered template text to the requested output format."""
    fmt = fmt.lower()
    if fmt in ("markdown", "md", "text", "txt"):
        return rendered_text
    if fmt == "html":
        return wrap_html_document(markdown_to_html(rendered_text), title=title)
    if fmt == "html-fragment":
        return markdown_to_html(rendered_text)
    raise ValueError(f"unsupported output format: {fmt}")
