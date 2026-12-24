"""Serves the card, and adds it to the dashboard resources."""
from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Any

from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from .const import CARD_URL

_LOGGER = logging.getLogger(__name__)

FILE = Path(__file__).parent / "frontend" / "multiparcel-card.js"


async def async_serve_card(hass: HomeAssistant) -> None:
    """Make the file available."""
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(FILE), True)])


async def _async_resources(hass: HomeAssistant) -> Any | None:
    """The dashboard resources, if they are kept in the UI and not in YAML."""
    resources = getattr(hass.data.get("lovelace"), "resources", None)
    if resources is None or not hasattr(resources, "async_create_item"):
        return None
    await resources.async_get_info()  # loads them
    return resources


async def async_add_card(hass: HomeAssistant) -> None:
    """Add this version of the card, and take out any other."""
    if (resources := await _async_resources(hass)) is None:
        _LOGGER.debug("Dashboard resources are not kept in the UI: add %s by hand", CARD_URL)
        return
    # browsers keep the file for a month, so a changed card needs a new address
    digest = hashlib.sha256(await hass.async_add_executor_job(FILE.read_bytes)).hexdigest()
    url = f"{CARD_URL}?v={digest[:12]}"
    known = [r for r in resources.async_items() if r["url"].split("?")[0] == CARD_URL]
    if not known:
        await resources.async_create_item({"res_type": "module", "url": url})
    elif known[0]["url"] != url:
        await resources.async_update_item(known[0]["id"], {"res_type": "module", "url": url})


async def async_remove_card(hass: HomeAssistant) -> None:
    """Take the card out again."""
    if (resources := await _async_resources(hass)) is None:
        return
    for item in list(resources.async_items()):
        if item["url"].split("?")[0] == CARD_URL:
            await resources.async_delete_item(item["id"])
