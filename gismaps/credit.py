"""The creator line of a map: "Map created by <name>".

Every poster, GIF and film of this collection carries it, small, next to the data credits. The functions that make a
picture take ``author=``: a name (default ``AUTHOR``), or ``None`` to leave the line out.
"""
from __future__ import annotations

AUTHOR = "Shammunul Islam"


def author_line(author=AUTHOR) -> str | None:
    """The line to print for ``author``: a name -> "Map created by <name>"; None, False or "" -> None (no line)."""
    if author is True:
        author = AUTHOR
    if author is None or author is False or not str(author).strip() or str(author).strip().lower() == "none":
        return None
    return f"Map created by {str(author).strip()}"


def add_arguments(parser) -> None:
    """The two command-line options every explorer shares."""
    parser.add_argument("--author", default=AUTHOR, help=f'the name in the line "Map created by ..." (default: {AUTHOR})')
    parser.add_argument("--no-author", action="store_true", help="leave the creator line out")


def from_args(a) -> str | None:
    return None if a.no_author else a.author
