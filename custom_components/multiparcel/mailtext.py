"""Helpers that turn a raw mail into plain text and find who really sent it."""
from __future__ import annotations

import html
import re

MAX_RAW = 400_000  # no courier writes more, and the rest would only cost time
_OPEN_BLOCK = re.compile(r"(?i)<(style|script|head)\b")
_BREAKS = re.compile(r"(?i)<br\s*/?>|</(?:p|tr|div|li|h\d|table)>")
_TAGS = re.compile(r"<[^<>]+>")
_ADDRESS = re.compile(r"[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63}){1,8}")
_REPLY = r"(?:re|aw|vá|sv|antw|odp)"
_FORWARD = r"(?:fwd?|továbbítva|továbbítás|tov|wg|tr|vs|rv|i|enc|pd|vb|doorst|vl|vidarebefordrat)"
_FORWARD_PREFIX = re.compile(rf"\s*(?:{_REPLY}\s*:\s*)*{_FORWARD}\s*:\s*(?:(?:{_REPLY}|{_FORWARD})\s*:\s*)*", re.I)
_ORIGINAL_SENDER = re.compile(
    r"(?im)^[^\w\n]{0,20}(?:from|feladó|küldő|von|de|da)\s*:[^\n@]{0,120}?(" + _ADDRESS.pattern + ")"
)


def _without_blocks(raw: str) -> str:
    """Drop styles and scripts. Not one regex: that would take forever on blocks that never end."""
    lower = raw.lower()
    if len(lower) != len(raw):  # a few letters grow in lower case, and the positions would not match
        return raw
    kept: list[str] = []
    endless: set[str] = set()
    position = 0
    while found := _OPEN_BLOCK.search(raw, position):
        name = found[1].lower()
        end = -1 if name in endless else lower.find(f"</{name}>", found.end())
        if end < 0:
            endless.add(name)
            kept.append(raw[position:found.end()])
            position = found.end()
        else:
            kept.append(raw[position:found.start()] + " ")
            position = end + len(name) + 3
    return "".join(kept) + raw[position:]


def html_to_text(raw: str) -> str:
    """Plain text of an HTML (or already plain) mail body, one logical line per line."""
    text = _without_blocks((raw or "")[:MAX_RAW])
    text = _BREAKS.sub("\n", text)
    text = html.unescape(_TAGS.sub(" ", text)).replace("\xa0", " ")
    lines = (re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in text.split("\n"))
    return "\n".join(line for line in lines if line)


def address_of(sender: str) -> str:
    """Bare lower-case address from 'Name <a@b>' or 'a@b'."""
    found = _ADDRESS.search(sender or "")
    return found.group(0).lower() if found else (sender or "").strip().lower()


def is_forward(subject: str) -> bool:
    """Whether the subject says that someone has passed the mail on."""
    return _FORWARD_PREFIX.match(subject or "") is not None


def unwrap_forwarded(subject: str, text: str) -> tuple[str, str] | None:
    """Original sender and subject of a forwarded mail, or None if it is not one."""
    prefix = _FORWARD_PREFIX.match(subject or "")
    if not prefix:
        return None
    original = _ORIGINAL_SENDER.search(text or "")
    if not original:
        return None
    return original.group(1).lower(), subject[prefix.end():].strip()
