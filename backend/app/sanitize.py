"""Rich-text cleaning with an allow-list (nh3). Runs on every save, before storage.

Only the formatting the editor offers survives; scripts, event handlers, styles and
non-http(s)/mailto links are removed, so stored content cannot run in another user's
browser (ADR-06).
"""

import html

import nh3

ALLOWED_TAGS = {
    "p", "br", "h1", "h2", "h3", "strong", "b", "em", "i", "u", "s",
    "ul", "ol", "li", "blockquote", "code", "pre", "a",
}  # fmt: skip
ALLOWED_ATTRIBUTES = {"a": {"href", "title"}}
ALLOWED_URL_SCHEMES = {"http", "https", "mailto"}


def clean_html(raw: str) -> str:
    """Return HTML that contains only allowed tags, attributes and link schemes."""
    return nh3.clean(
        raw,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        url_schemes=ALLOWED_URL_SCHEMES,
        link_rel="noopener noreferrer nofollow",
    )


def plain_text(clean: str) -> str:
    """Visible text of already-cleaned HTML, used for length limits."""
    return html.unescape(nh3.clean(clean, tags=set())).strip()
