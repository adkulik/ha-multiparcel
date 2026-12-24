"""Carrier registry: who sent the mail, and how 17TRACK knows that carrier."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from functools import cache
import re
from typing import Any

from ..mailtext import address_of

# What a rule returns for a mail it knows that is not about a parcel to follow.
# None means that it did not recognise the mail at all.
NOT_A_PARCEL: dict[str, Any] = {}

MAX_TEXT = 20_000  # the longest real courier mail has about 5000 characters

Rule = Callable[[str, str, datetime], dict[str, Any] | None]


@dataclass(frozen=True, slots=True)
class Carrier:
    """One carrier as the registry knows it."""

    key: str
    name: str
    domains: tuple[str, ...]
    seventeentrack: int | None  # first_carrier code; None lets 17TRACK detect it
    track_url: str = ""  # may contain {id}
    parse: Rule | None = None  # (subject, text, when) -> update
    senders: tuple[str, ...] = ()  # exact addresses, where the domain also sends a shop's own mails
    trackable: bool = True  # False: own-fleet shops with no 17TRACK number
    aliases: tuple[str, ...] = ()  # what else it calls itself, in lower case
    logo: int | None = None  # 17TRACK code to take the logo of, where there is no first_carrier code


@cache
def carriers_for(country: str) -> dict[str, Carrier]:
    """International carriers, with the country's own pack merged over them."""
    from . import hu, intl

    packs = {"HU": hu.PACK}
    return {**intl.PACK, **packs.get((country or "").upper(), {})}


def carrier_of(sender: str, country: str) -> Carrier | None:
    """Carrier whose domain (or a subdomain of it) sent the mail."""
    address = address_of(sender)
    domain = address.rpartition("@")[2]
    if not domain:
        return None
    carriers = carriers_for(country)
    # the country pack is merged last, so look at it first
    for carrier in reversed(list(carriers.values())):
        if address in carrier.senders or any(domain == d or domain.endswith("." + d) for d in carrier.domains):
            return carrier
    return None


def carrier_by_name(name: str, country: str) -> Carrier | None:
    """Carrier by its display name or key, ignoring case."""
    wanted = (name or "").strip().casefold()
    if not wanted:
        return None
    for carrier in reversed(list(carriers_for(country).values())):
        if wanted in (carrier.name.casefold(), carrier.key.casefold()):
            return carrier
    return None


def carrier_claimed(name: str, sender: str, country: str) -> Carrier | None:
    """Carrier that a sender calls itself, in its name or in its address. Whether it is true is another question."""
    words = " ".join(re.findall(r"[^\W_]+", f"{name} {address_of(sender)}")).casefold()
    for carrier in reversed(list(carriers_for(country).values())):
        # a shop that brings its own parcels writes about much else from its other addresses
        if not carrier.trackable or not carrier.domains:
            continue
        called = carrier.name.casefold()
        if any(f" {c} " in f" {words} " for c in (called, called.replace(" ", ""), *carrier.aliases)):
            return carrier
    return None


def carrier_by_code(code: int, country: str) -> Carrier | None:
    """Carrier that 17TRACK knows by this code."""
    return next((c for c in reversed(list(carriers_for(country).values())) if code in (c.seventeentrack, c.logo)), None)


def parse_mail(
    sender: str, subject: str, text: str, when: datetime, country: str
) -> tuple[Carrier, dict[str, Any] | None] | None:
    """Who sent the mail and what it says about a parcel.

    None: the sender is no known carrier. (carrier, None): a carrier, but no rule read the mail.
    (carrier, {}): the rule knows the mail, and it is not about a parcel to follow.
    """
    carrier = carrier_of(sender, country)
    if carrier is None:
        return None
    subject = " ".join((subject or "").split())  # mail clients put non-breaking spaces into subjects
    update = carrier.parse(subject[:500], (text or "")[:MAX_TEXT], when) if carrier.parse else None
    if update == NOT_A_PARCEL:
        return carrier, {}
    if update is None or not update.get("barcode"):
        return carrier, None
    return carrier, {**update, "carrier_key": carrier.key, "carrier": carrier.name, "source": "rule"}
