"""Mails from the IMAP integration of Home Assistant."""
from __future__ import annotations

import binascii
from datetime import datetime
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.util import dt as dt_util

from ..const import CONF_IMAP_ENTRIES
from ..mailtext import html_to_text
from ..manager import ParcelManager

_LOGGER = logging.getLogger(__name__)

EVENT_IMAP = "imap_content"


@callback
def async_setup_imap(hass: HomeAssistant, entry: ConfigEntry, manager: ParcelManager) -> CALLBACK_TYPE:
    """Listen to the mailboxes that the user has picked."""
    mailboxes = set(entry.options.get(CONF_IMAP_ENTRIES, []))

    async def handle(event: Event) -> None:
        data = event.data
        if data.get("entry_id") not in mailboxes:
            return
        sender, subject = data.get("sender") or "", data.get("subject") or ""
        if manager.wants(sender, subject) or manager.reads_all_mail:
            text = await _async_full_text(hass, data)
        else:
            text = data.get("text") or ""  # enough to notice a courier mail from an unknown forwarder
        when = data.get("date")
        if isinstance(when, str):
            when = dt_util.parse_datetime(when)
        if not isinstance(when, datetime):
            when = dt_util.now()
        if when.tzinfo is None:
            when = when.replace(tzinfo=dt_util.UTC)
        await manager.async_process(sender, subject, html_to_text(text), when,
                                    data.get("username") or "", ask_ai_always=True)

    return hass.bus.async_listen(EVENT_IMAP, handle)


async def _async_full_text(hass: HomeAssistant, data: dict[str, Any]) -> str:
    """The event only holds the first 2048 characters, so ask for the mail."""
    where = {"entry": data["entry_id"], "uid": data.get("uid")}
    fallback = data.get("text") or ""
    try:
        mail = await hass.services.async_call("imap", "fetch", where, blocking=True, return_response=True)
    except Exception as err:  # noqa: BLE001 - whatever went wrong, the event has the beginning
        _LOGGER.debug("Could not fetch the whole mail: %s", type(err).__name__)
        return fallback
    # the rules follow the layout of the HTML part; a plain text part is wrapped at any place
    parts = (mail or {}).get("parts") or {}
    html = next((key for key, part in parts.items() if part.get("content_type") == "text/html"), None)
    if html is not None and hass.services.has_service("imap", "fetch_part"):
        try:
            part = await hass.services.async_call(
                "imap", "fetch_part", {**where, "part": html}, blocking=True, return_response=True
            )
            return _decode(part)
        except Exception as err:  # noqa: BLE001 - the plain text is still there
            _LOGGER.debug("Could not fetch the HTML part: %s", type(err).__name__)
    return (mail or {}).get("text") or fallback


def _decode(part: dict[str, Any]) -> str:
    data = part["part_data"]
    encoding = (part.get("content_transfer_encoding") or "").strip().lower()
    if encoding == "base64":
        raw = binascii.a2b_base64(data)
    elif encoding == "quoted-printable":
        raw = binascii.a2b_qp(data)
    else:
        return data
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("iso-8859-2", errors="replace")
