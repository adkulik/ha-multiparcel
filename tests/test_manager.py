"""From a mail to a parcel."""
import logging

from homeassistant.helpers import issue_registry as ir
import pytest

from .common import DOMAIN, FOX, GLS, ago, mail, now

BOX = "en@pelda.hu"


async def test_carrier_mail_creates_parcel(manager):
    assert await manager.async_process(FOX, *mail("hu/foxpost_locker.txt"), now(), BOX)
    (parcel,) = manager.parcels()
    assert parcel["barcode"] == "CLFOX100000000000001" and parcel["mailboxes"] == [BOX]
    assert parcel["url"] == "https://foxpost.hu/csomagkovetes?code=CLFOX100000000000001"


async def test_non_carrier_mail_ignored(manager):
    assert not await manager.async_process("valaki@example.com", *mail("hu/gls_locker.txt"), now(), BOX)
    assert manager.parcels() == []


@pytest.mark.parametrize("options", [{"forwarders": ["En@Pelda.hu"]}])
async def test_listed_forwarder_is_unwrapped(manager):
    subject, text = mail("hu/foxpost_locker.txt")
    assert await manager.async_process("Én <en@pelda.hu>", f"Fw: {subject}", f"Feladó: {FOX}\n{text}", now(), BOX)
    assert manager.parcels()[0]["carrier"] == "Foxpost"


async def test_unlisted_forwarder_ignored_and_repair_issue_created(hass, manager):
    subject, text = mail("hu/foxpost_locker.txt")
    assert not await manager.async_process("idegen@pelda.hu", f"Fw: {subject}", f"Feladó: {FOX}\n{text}", now(), BOX)
    assert manager.parcels() == []
    (issue,) = [i for i in ir.async_get(hass).issues.values() if i.translation_key == "unknown_forwarder"]
    assert issue.translation_placeholders == {"address": "idegen@pelda.hu", "carrier": "Foxpost"}


async def test_mail_older_than_thirty_days_ignored(manager):
    assert not await manager.async_process(FOX, *mail("hu/foxpost_pre.txt"), ago(days=31), BOX)


async def test_book_survives_reload(hass, entry, manager):
    await manager.async_process(FOX, *mail("hu/foxpost_pre.txt"), now(), BOX)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [p["barcode"] for p in entry.runtime_data.parcels()] == ["CLFOX100000000000001"]


async def test_mail_seen_before_does_not_bring_a_pruned_parcel_back(hass, manager):
    """The IMAP integration repeats the latest mail at every start."""
    when = now()
    await manager.async_process(FOX, *mail("hu/foxpost_pre.txt"), when, BOX)
    manager.book.parcels.clear()
    assert not await manager.async_process(FOX, *mail("hu/foxpost_pre.txt"), when, BOX)
    assert manager.parcels() == []


async def test_mail_text_not_in_logs(manager, caplog):
    caplog.set_level(logging.DEBUG)
    await manager.async_process(FOX, *mail("hu/foxpost_locker.txt"), now(), BOX)
    await manager.async_process(FOX, "Valami új", "Titkos szöveg 123456789", now(), BOX)
    ours = "\n".join(r.getMessage() for r in caplog.records if "multiparcel" in r.name)
    assert "123456789" not in ours and "Minta" not in ours and "Titkos" not in ours
