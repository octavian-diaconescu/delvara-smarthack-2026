"""Plain-language checks shared by the template tests and the LLM output filter.

Plan 02 §1: summaries are at most 2 sentences (split on ``.``, ``!``, ``?``), steps are
short, and the jargon words below are banned unless a plain gloss in parentheses follows
them, e.g. ``firmware (built-in software)``.

The gloss rule is applied per text unit (one explanation, one answer): the *first* time a
term appears it must be glossed; later repeats of the same term are fine, the reader has
already been told what it means.
"""

from __future__ import annotations

import re

BANNED_TERMS: tuple[str, ...] = (
    "port",
    "protocol",
    "ssl",
    "tls",
    "cleartext",
    "broker",
    "snmp",
    "upnp",
    "rdp",
    "vnc",
    "smb",
    "mqtt",
    "rtsp",
    "cve",
    "firmware",
    "daemon",
    "banner",
)

# A dot between two digits is a version number ("8.0.36"), not the end of a sentence.
_SENTENCE_END = re.compile(r"[.!?]+(?!\d)|(?<!\d)[.!?]+")
# A word: letters (any alphabet, incl. Romanian diacritics), optionally joined by ' or -.
_WORD = re.compile(r"[^\W\d_]+(?:['’-][^\W\d_]+)*|\d+(?:[.,]\d+)*")
# A banned term at a word start, plus any suffix ("ports", "portul", "firmware-ul").
_TERM = re.compile(r"\b(" + "|".join(BANNED_TERMS) + r")[^\W_]*(?:-[^\W\d_]+)?", re.IGNORECASE)
# The gloss: optional spaces, then "(" ... ")" containing at least one letter.
_GLOSS = re.compile(r"\s*\([^()]*[^\W\d_][^()]*\)")


def sentences(text: str) -> list[str]:
    """Split on ``.``, ``!`` and ``?`` (plan 02 §1); empty pieces are dropped."""
    return [s for s in (part.strip() for part in _SENTENCE_END.split(text)) if s]


def words(text: str) -> list[str]:
    return _WORD.findall(text)


def jargon_violations(text: str) -> list[str]:
    """Banned terms whose first appearance in ``text`` is not followed by a gloss."""
    seen: set[str] = set()
    bad: list[str] = []
    for match in _TERM.finditer(text):
        term = match.group(1).lower()
        if term in seen:
            continue
        seen.add(term)
        if not _GLOSS.match(text, match.end()):
            bad.append(match.group(0))
    return bad


LONG_WORD_LETTERS = 6


def lix(text: str) -> float:
    """LIX readability score: words per sentence + percentage of words longer than 6 letters.

    Unlike Flesch-Kincaid it needs no syllable counting, so it works the same for Romanian
    and English (rough bands: < 30 very easy, 30-40 easy, 40-50 average, > 50 hard).
    """
    text_words = [w for w in words(text) if not w[0].isdigit()]
    if not text_words:
        return 0.0
    long_words = sum(1 for w in text_words if len(w.replace("-", "")) > LONG_WORD_LETTERS)
    return len(text_words) / max(1, len(sentences(text))) + 100 * long_words / len(text_words)
