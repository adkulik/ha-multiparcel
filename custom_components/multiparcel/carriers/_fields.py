"""Small readers shared by the rule packs. They work on text with one logical line per line."""
from __future__ import annotations

from datetime import datetime, time
import re
from typing import Any


def after(label: str, text: str) -> str:
    """What follows 'label:' on its line, or the next line if nothing does."""
    found = re.search(rf"(?im)^.*?{re.escape(label)}\s*:[ \t]*(.*)$", text)
    if not found:
        return ""
    value = found.group(1).strip()
    if value:
        return value
    rest = text[found.end():].lstrip("\n")
    return rest.split("\n", 1)[0].strip()


def two_lines_after(label: str, text: str) -> str:
    """The value of a label and the line under it, joined: a place and its address."""
    found = re.search(rf"(?im)^.*?{re.escape(label)}\s*:[ \t]*(.*)$", text)
    if not found:
        return ""
    lines = [found.group(1).strip(), *text[found.end():].lstrip("\n").split("\n", 2)[:2]]
    lines = [line.strip() for line in lines if line.strip()][:2]
    return ", ".join(lines)


def amount(value: str) -> int | None:
    """'12 990', '4.500 Ft' or '35000 HUF' as a number; None for nothing or zero."""
    found = re.match(r"\s*(\d{1,3}(?:[ .]\d{3})+|\d+)", value or "")
    number = int(re.sub(r"\D", "", found.group(1))) if found else 0
    return number or None


def iso_day(value: str) -> str:
    """'2026.12.28', '2026. 12. 28.' or '2026-12-28' as 2026-12-28; '' if it is not a date."""
    found = re.search(r"(\d{4})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})", value or "")
    if not found:
        return ""
    try:
        return datetime(*map(int, found.groups())).date().isoformat()
    except ValueError:
        return ""


def _clock(value: str) -> time | None:
    found = re.fullmatch(r"(\d{1,2}):(\d{2})", value.strip())
    return time(int(found[1]), int(found[2])) if found and int(found[1]) < 24 and int(found[2]) < 60 else None


def moment(day: str, clock: str) -> str:
    """A day with its time, or only the day if the time makes no sense."""
    at = _clock(clock)
    return f"{day}T{at:%H:%M}" if day and at else day


def whole_day(day: str, when: datetime) -> dict[str, str]:
    """A window that covers the day, for carriers that only name a date."""
    if not day:
        return {}
    date = datetime.fromisoformat(day).date()
    return {
        "planned_from": datetime.combine(date, time(0, 0, 0), when.tzinfo).isoformat(),
        "planned_to": datetime.combine(date, time(23, 59, 59), when.tzinfo).isoformat(),
    }


def compact(update: dict[str, Any]) -> dict[str, Any]:
    """Drop what the mail did not say."""
    return {key: value for key, value in update.items() if value not in (None, "")}


def day_window(text: str, pattern: str, when: datetime) -> dict[str, str]:
    """A window on the mail's own day. The pattern must have two groups, each H:MM."""
    found = re.search(pattern, text)
    if not found:
        return {}
    start, end = map(_clock, found.groups())
    if start is None or end is None or end <= start:
        return {}
    return {
        "planned_from": datetime.combine(when.date(), start, when.tzinfo).isoformat(),
        "planned_to": datetime.combine(when.date(), end, when.tzinfo).isoformat(),
    }


def deadline_without_year(month: int, day: int, clock: str, when: datetime) -> str:
    """The next such day: a mail from December can name a day in January."""
    if (at := _clock(clock)) is None:
        return ""
    for year in (when.year, when.year + 1):
        try:
            until = datetime(year, month, day, at.hour, at.minute)
        except ValueError:
            continue
        if (until.date() - when.date()).days >= -1:
            return until.strftime("%Y-%m-%dT%H:%M")
    return ""
