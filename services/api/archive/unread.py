"""Marking what couldn't be read in a transcription (WP16 stage 6).

Two marks, so nobody mistakes a gap for a reading:
- "[unread]" stands for one word that couldn't be read at all;
- "word [?]" is a best reading that might be wrong.
Models and people use other marks too ("[illegible]", "[...]", "[?]" on its own). These are
turned into "[unread]" so the gaps can be counted and shown. Nothing else is changed.
"""

from __future__ import annotations

import re

UNREAD = "[unread]"
# Marks for a gap, not for a doubtful reading.
_GAP = re.compile(
    r"\[(?:illegible|illeg\.?|unreadable|unread|indecipherable|\.\.\.|…|\?\?+|\?\s*word|"
    r"word\s*\?)\]",
    re.I,
)
# "[?]" with no word before it (start of a line, or after another mark or a space-only gap).
_LONE = re.compile(r"(?:(?<=^)|(?<=\n)|(?<=\[unread\] )|(?<=[\[(]))\[\?\]", re.M)


def tidy(text: str) -> str:
    """Write every gap as [unread]; keep "word [?]" as it is."""
    text = _GAP.sub(UNREAD, text)
    previous = None
    while previous != text:  # "[?] [?]" at a line start becomes two gaps
        previous = text
        text = _LONE.sub(UNREAD, text)
    return text


def counts(text: str) -> dict[str, int]:
    return {"unread": text.count(UNREAD), "unsure": len(re.findall(r"\S\s*\[\?\]", text))}


def note(text: str) -> str:
    c = counts(text)
    parts = []
    if c["unread"]:
        parts.append(
            f"{c['unread']} {'word' if c['unread'] == 1 else 'words'} couldn't be read "
            "(marked [unread])"
        )
    if c["unsure"]:
        guess = "reading is a best guess" if c["unsure"] == 1 else "readings are best guesses"
        parts.append(f"{c['unsure']} {guess} (marked [?])")
    found = "; ".join(parts) + ". " if parts else ""
    return f"AI transcription. {found}Check it against the original."
