"""Mails from the core IMAP integration."""
import base64

from homeassistant.core import SupportsResponse
import pytest

from .common import FOX, mail, now

EVENT = "imap_content"


@pytest.fixture
def options():
    return {"imap_entries": ["imap1"]}


def event(text="", **extra):
    subject, _ = mail("hu/foxpost_locker.txt")
    return {"entry_id": "imap1", "uid": "7", "sender": "no-reply@foxpost.hu", "subject": subject,
            "date": now(), "username": "en@pelda.hu", "text": text, **extra}


def imap_action(hass, name, answer):
    async def handler(call):
        if isinstance(answer, Exception):
            raise answer
        return answer
    hass.services.async_register("imap", name, handler, supports_response=SupportsResponse.ONLY)


async def test_event_of_other_entry_ignored(hass, manager):
    hass.bus.async_fire(EVENT, event(mail("hu/foxpost_locker.txt")[1], entry_id="other"))
    await hass.async_block_till_done()
    assert manager.parcels() == []


async def test_event_fetches_full_text(hass, manager):
    imap_action(hass, "fetch", {"text": mail("hu/foxpost_locker.txt")[1], "parts": {}})
    hass.bus.async_fire(EVENT, event("Kedves"))
    await hass.async_block_till_done()
    assert manager.parcels()[0]["mailboxes"] == ["en@pelda.hu"]


async def test_html_part_is_preferred(hass, manager):
    """The rules follow the HTML layout; the plain text part can be wrapped at any place."""
    html = "<p>" + mail("hu/foxpost_locker.txt")[1].replace("\n", "</p><p>") + "</p>"
    imap_action(hass, "fetch", {"text": "Nézd meg HTML-ben", "parts": {
        "0": {"content_type": "text/plain"}, "1": {"content_type": "text/html"}}})
    imap_action(hass, "fetch_part", {"part_data": base64.b64encode(html.encode()).decode(),
                                     "content_transfer_encoding": "base64"})
    hass.bus.async_fire(EVENT, event())
    await hass.async_block_till_done()
    assert manager.parcels()[0]["pickup_deadline"] == "2026-12-27T10:28"


async def test_fetch_failure_falls_back_to_event_text(hass, manager):
    imap_action(hass, "fetch", ValueError("no connection"))
    hass.bus.async_fire(EVENT, event(mail("hu/foxpost_locker.txt")[1]))
    await hass.async_block_till_done()
    assert len(manager.parcels()) == 1


async def test_mail_of_no_carrier_is_not_fetched(hass, manager):
    calls = []

    async def fetch(call):
        calls.append(call)
        return {"text": ""}
    hass.services.async_register("imap", "fetch", fetch, supports_response=SupportsResponse.ONLY)
    hass.bus.async_fire(EVENT, event("x", sender="friend@example.com", subject="Szia"))
    await hass.async_block_till_done()
    assert calls == []
