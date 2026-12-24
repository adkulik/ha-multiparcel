"""The AI fallback."""
from datetime import timedelta
import logging

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
import pytest

from .common import DOMAIN, FOX, mail, now

DHL = "no-reply@dhl.com"
SUBJECT = "Ihr Paket kommt heute"
TEXT = ("Ihr Paket JD0100000000000001 von Muster Laden kommt heute zwischen 9:15 und 11:15.\n"
        "Abholcode 987654, Packstation 101 Musterstadt, abholbar bis 28.12.")
GOOD = {"is_parcel_mail": True, "carrier": "DHL", "tracking_number": "JD01 0000 0000 0000 01",
        "status": "out_for_delivery", "window_from": "09:15", "window_to": "11:15", "sender_shop": "Muster Laden"}


@pytest.fixture
def options():
    return {"country": "DE", "ai_task_entity": "ai_task.minta"}


async def send(manager, sender=DHL, subject=SUBJECT, text=TEXT, when=None, **kwargs):
    return await manager.async_process(sender, subject, text, when or now(), "", **kwargs)


async def test_valid_extraction_becomes_update(manager, ai):
    assert await send(manager)
    (parcel,) = manager.parcels()
    assert parcel["barcode"] == "JD0100000000000001" and parcel["source"] == "ai"
    assert parcel["carrier_key"] == "dhl" and parcel["sender"] == "Muster Laden"
    assert parcel["planned_from"][11:16] == "09:15" and parcel["planned_to"][11:16] == "11:15"
    assert ai.calls[0]["entity_id"] == "ai_task.minta" and ai.calls[0]["structure"] is not None


@pytest.mark.parametrize("options", [{"country": "DE", "ai_task_entity": "ai_task.minta", "show_codes": True}])
async def test_code_only_if_it_is_in_the_mail(manager, ai):
    ai.answer = {**GOOD, "pickup_code": "111222"}
    await send(manager)
    assert "pickup_code" not in manager.parcels()[0]
    ai.answer = {**GOOD, "status": "at_pickup_point", "pickup_code": "987654", "pickup_point": "Packstation 101 Musterstadt",
                 "pickup_deadline": f"{now().year}-12-28"}
    await send(manager, when=now() + timedelta(seconds=1))
    parcel = manager.parcels()[0]
    assert parcel["pickup_code"] == "987654" and parcel["pickup_point"] == "Packstation 101 Musterstadt"
    assert parcel["pickup_deadline"].endswith("-12-28")


@pytest.mark.parametrize("number", ["JD0100000000000099", "", None, "0000", "Musterstadt"])
async def test_wrong_tracking_number_yields_no_parcel(manager, ai, number):
    ai.answer = {**GOOD, "tracking_number": number}
    assert not await send(manager)
    assert manager.parcels() == []


async def test_window_place_and_deadline_not_in_text_are_dropped(manager, ai):
    ai.answer = {**GOOD, "window_to": "12:00", "pickup_point": "Bahnhof Berlin", "pickup_deadline": "2026-12-31"}
    await send(manager)
    parcel = manager.parcels()[0]
    assert parcel["planned_from"] is None and parcel["pickup_point"] is None and parcel["pickup_deadline"] is None


async def test_not_parcel_mail(manager, ai):
    ai.answer = {"is_parcel_mail": False}
    assert not await send(manager)


async def test_rubbish_answer_and_error_are_survived(hass, manager, ai):
    ai.answer = "nope"
    assert not await send(manager)
    ai.answer = {**GOOD, "status": "exploded", "window_from": "25:99", "window_to": "x"}
    assert await send(manager, when=now() + timedelta(seconds=1))
    ai.error = HomeAssistantError("no entity")
    assert not await send(manager, when=now() + timedelta(seconds=2))


async def test_rule_result_wins_and_ai_not_called(hass, manager, ai):
    hass.config_entries.async_update_entry(manager.entry, options={**manager.entry.options, "country": "HU"})
    await hass.async_block_till_done()
    manager = manager.entry.runtime_data
    await send(manager, FOX, *mail("hu/foxpost_locker.txt"))
    await send(manager, FOX, *mail("hu/foxpost_survey.txt"))
    assert ai.calls == []


async def test_newsletter_of_a_carrier_never_reaches_ai(manager, ai):
    await send(manager, subject="Our new prices", text="Shipping gets cheaper. Read more!")
    assert ai.calls == []


async def test_unlisted_forwarder_never_reaches_ai(hass, manager, ai):
    assert not await send(manager, "idegen@pelda.hu", f"Fw: {SUBJECT}", f"Von: DHL <{DHL}>\n{TEXT}", ask_ai_always=True)
    assert ai.calls == []


async def test_unknown_sender_only_with_the_option(hass, manager, ai):
    ai.answer = {**GOOD, "carrier": "Muster Express"}
    assert not await send(manager, "info@muster-express.de", ask_ai_always=True)
    assert ai.calls == []


@pytest.mark.parametrize("options", [{"country": "DE", "ai_task_entity": "ai_task.minta", "ai_all_mail": True}])
async def test_unknown_carrier_uses_other_key(manager, ai):
    ai.answer = {**GOOD, "carrier": "Muster Express"}
    assert not await send(manager, "info@muster-express.de")  # not from a source that passes on every mail
    assert await send(manager, "info@muster-express.de", ask_ai_always=True, when=now() + timedelta(seconds=1))
    parcel = manager.parcels()[0]
    assert (parcel["carrier"], parcel["carrier_key"], parcel["url"]) == ("Muster Express", "other", None)


async def test_budget_stops_calls_at_forty(hass, manager, ai):
    for i in range(45):
        await send(manager, when=now() + timedelta(seconds=i))
    assert len(ai.calls) == 40
    assert ir.async_get(hass).async_get_issue(DOMAIN, "ai_budget_exhausted")


async def test_same_mail_sent_once(manager, ai):
    when = now()
    for _ in range(3):
        await send(manager, when=when)
    assert len(ai.calls) == 1


async def test_unreadable_carrier_mail_raises_repair_without_mail_text(hass, manager, ai):
    ai.answer = {"is_parcel_mail": True, "tracking_number": "MADEUP123456"}
    await send(manager)
    issue = ir.async_get(hass).async_get_issue(DOMAIN, "unreadable_parcel_mail_dhl")
    assert set(issue.translation_placeholders) == {"carrier", "time"} and issue.translation_placeholders["carrier"] == "DHL"


async def test_mail_text_not_in_logs(manager, ai, caplog):
    caplog.set_level(logging.DEBUG)
    await send(manager)
    ours = "\n".join(r.getMessage() for r in caplog.records if "multiparcel" in r.name)
    assert "JD01" not in ours and "Muster" not in ours and "987654" not in ours
