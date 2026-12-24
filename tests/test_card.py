"""The card: served, registered, and safe."""
import hashlib
from pathlib import Path
import re

from homeassistant.setup import async_setup_component
import pytest

from custom_components.multiparcel.const import CARD_URL

from .common import make_entry

JS = Path("custom_components/multiparcel/frontend/multiparcel-card.js").read_text(encoding="utf-8")
URL = f"{CARD_URL}?v={hashlib.sha256(JS.encode()).hexdigest()[:12]}"  # a changed card is a new address: browsers keep the old one


@pytest.fixture
async def lovelace(hass):
    assert await async_setup_component(hass, "lovelace", {})
    resources = hass.data["lovelace"].resources
    await resources.async_get_info()
    return resources


def ours(resources):
    return [r["url"] for r in resources.async_items() if r["url"].startswith(CARD_URL)]


async def test_resource_is_added_once_and_removed_with_the_entry(hass, lovelace, entry):
    assert ours(lovelace) == [URL]
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert len(ours(lovelace)) == 1
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert ours(lovelace) == []


async def test_old_version_is_replaced(hass, lovelace):
    await lovelace.async_create_item({"res_type": "module", "url": f"{CARD_URL}?v=0.0.1"})
    entry = make_entry()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert ours(lovelace) == [URL]


async def test_card_file_is_served(hass, entry, hass_client):
    client = await hass_client()
    answer = await client.get(CARD_URL)
    assert answer.status == 200 and "multiparcel-card" in await answer.text()


def test_both_languages_have_the_same_words():
    tables = re.findall(r"^  (en|hu): \{(.*?)^  \},", JS, re.S | re.M)
    keys = {lang: set(re.findall(r"^    (\w+):", body, re.M)) for lang, body in tables}
    assert keys["en"] == keys["hu"] and len(keys["en"]) > 10


def test_card_never_uses_the_network():
    assert not re.search(r"fetch\(|XMLHttpRequest|WebSocket|import\(|https?://", JS)


def test_every_layout_has_a_name_and_a_picture_in_the_readme():
    layouts = re.findall(r'"(\w+)"', re.search(r"const LAYOUTS = \[(.*?)\]", JS).group(1))
    readme = Path("README.md").read_text(encoding="utf-8")
    assert len(layouts) == 5
    for layout in layouts:
        assert JS.count(f"cfg_l_{layout}:") == 2 and f"layout: {layout}`" in readme and f"card-{layout}.png" in readme
        assert layout == "list" or f"_{layout}_layout(" in JS
    for name in re.findall(r"docs/images/([\w-]+\.png)", readme):
        assert (Path("docs/images") / name).is_file()
