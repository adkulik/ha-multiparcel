"""What the independent review has found, one test (or more) for each finding."""
import asyncio
from datetime import datetime, timedelta, timezone
import time
from unittest.mock import AsyncMock, MagicMock, patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from pyseventeentrack.errors import RequestError
import pytest

from custom_components.multiparcel.book import ParcelBook
from custom_components.multiparcel.carriers import parse_mail
from custom_components.multiparcel.mailtext import html_to_text, is_forward, unwrap_forwarded
from custom_components.multiparcel.tracker import SeventeenTrack, TrackerError, TrackerRefused, TrackState

from .common import DOMAIN, FOX, GLS, ago, mail, make_entry, now
from .test_ai_extract import DHL, GOOD, SUBJECT, TEXT
from .test_book import NOW, update

AI = {"country": "DE", "ai_task_entity": "ai_task.minta"}
CODE = "1000000001"
MPL = "kozponti.ertesites@posta.hu"


# C1: the mail must not go over the event bus, because the recorder keeps it

@pytest.mark.parametrize("options", [AI])
async def test_mail_text_never_on_the_event_bus(hass, manager, ai):
    seen = []
    hass.bus.async_listen("*", lambda e: seen.append(repr(e.data)))
    assert await manager.async_process(DHL, SUBJECT, TEXT, now(), "")
    await hass.async_block_till_done()
    assert not [e for e in seen if "Muster Laden kommt" in e or "987654" in e]


# C2: odd dates

@pytest.mark.parametrize(("theirs", "ours"), [
    ("2026.12.27. 8:00", "2026-12-27T08:00"), ("2026.12.27. 25:99", "2026-12-27"), ("2026.02.30. 08:00", None)])
def test_odd_deadline_is_repaired_or_dropped(theirs, ours):
    subject, text = mail("hu/mpl_locker.txt")
    _, found = parse_mail(MPL, subject, text.replace("2026.12.27. 08:53", theirs), NOW, "HU")
    book = ParcelBook()
    book.apply_mail(found, NOW)
    book.prune(NOW)
    assert book.items(NOW)[0]["pickup_deadline"] == ours


def test_odd_window_is_dropped():
    subject, text = mail("hu/mpl_out.txt")
    _, found = parse_mail(MPL, subject, text.replace("11:00-14:00", "11:00-24:00"), NOW, "HU")
    assert found["status"] == "out_for_delivery" and "planned_to" not in found


async def test_stored_rubbish_does_not_stop_the_start(hass, hass_storage):
    book = ParcelBook()
    book.apply_mail(update(status="at_pickup_point"), NOW)
    parcels = book.as_storage()
    parcels[CODE] |= {"pickup_deadline": "2026-12-27T8:00x", "planned_to": "nonsense", "updated_at": now().isoformat()}
    hass_storage[DOMAIN] = {"version": 1, "minor_version": 1, "key": DOMAIN, "data": {"parcels": parcels}}
    entry = make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED and len(entry.runtime_data.parcels()) == 1


async def test_a_rule_that_crashes_is_a_rule_that_did_not_read_the_mail(hass, manager):
    with patch("custom_components.multiparcel.manager.parse_mail", side_effect=ValueError("titok")):
        assert not await manager.async_process(FOX, *mail("hu/foxpost_locker.txt"), now(), "")


# C3: Home Assistant starts the reauth of Microsoft itself, and does not say what it is for

async def test_unmarked_reauth_with_a_microsoft_mailbox_is_about_microsoft(hass):
    entry = make_entry(data={"token": {"access_token": "a"}, "tenant": "consumers"})
    entry.add_to_hass(hass)
    entry.async_start_reauth(hass)
    await hass.async_block_till_done()
    assert [f["step_id"] for f in hass.config_entries.flow.async_progress()] == ["reauth_microsoft"]


async def test_17track_reauth_is_about_17track_even_with_a_microsoft_mailbox(hass, entry, manager, tracker):
    from custom_components.multiparcel.tracker import TrackerAuthError
    hass.config_entries.async_update_entry(entry, data={**entry.data, "token": {"access_token": "a"}})
    tracker.async_states.side_effect = TrackerAuthError()
    await manager.coordinator.async_refresh()
    await hass.async_block_till_done()
    assert [f["step_id"] for f in hass.config_entries.flow.async_progress()] == ["reauth_tracking"]


# 4: a reload while the AI thinks

@pytest.mark.parametrize("options", [AI])
async def test_reload_during_ai_keeps_the_parcel_and_the_new_book(hass, entry, manager, ai):
    ai.gate = asyncio.Event()
    task = hass.async_create_task(manager.async_process(DHL, SUBJECT, TEXT, now(), ""))
    await asyncio.sleep(0)
    await hass.config_entries.async_reload(entry.entry_id)
    new = entry.runtime_data
    new.async_apply(update(barcode="NEWONE123456"), now())
    ai.gate.set()
    await task
    assert {p["barcode"] for p in new.parcels()} == {"NEWONE123456", "JD0100000000000001"}
    await new.async_save_now()
    assert set((await new._store.async_load())["parcels"]) == {"NEWONE123456", "JD0100000000000001"}


@pytest.mark.parametrize("options", [AI])
async def test_removal_during_ai_leaves_nothing_behind(hass, entry, manager, ai, hass_storage):
    ai.gate = asyncio.Event()
    task = hass.async_create_task(manager.async_process(DHL, SUBJECT, TEXT, now(), ""))
    await asyncio.sleep(0)
    await hass.config_entries.async_remove(entry.entry_id)
    ai.gate.set()
    assert not await task
    await hass.async_block_till_done()
    assert DOMAIN not in hass_storage


# 5: fragments are not what the mail says

@pytest.mark.parametrize("options", [{**AI, "show_codes": True}])
@pytest.mark.parametrize("wrong", [
    {"pickup_code": "9876"}, {"pickup_code": "0000"}, {"pickup_point": "Packstation 999, Falsche Strasse 5"}])
async def test_fragments_are_dropped(manager, ai, wrong):
    ai.answer = {**GOOD, "status": "at_pickup_point", **wrong}
    await manager.async_process(DHL, SUBJECT, TEXT, now(), "")
    parcel = manager.parcels()[0]
    assert not parcel.get("pickup_code") and not parcel["pickup_point"]


@pytest.mark.parametrize("options", [AI])
async def test_cut_off_tracking_number_yields_no_parcel(manager, ai):
    ai.answer = {**GOOD, "tracking_number": "JD010000000000"}
    assert not await manager.async_process(DHL, SUBJECT, TEXT, now(), "")


# 6: forwards that do not say who has written them

@pytest.mark.parametrize("options", [{**AI, "ai_all_mail": True}])
@pytest.mark.parametrize(("subject", "text"), [
    (f"Fw: {SUBJECT}", TEXT), (f"Fw: {SUBJECT}", f"From: DHL Paket\n{TEXT}"), (f"Re: Fw: {SUBJECT}", TEXT),
    (f"I: {SUBJECT}", TEXT)])
async def test_forward_without_an_author_never_reaches_ai(manager, ai, subject, text):
    assert not await manager.async_process("idegen@pelda.hu", subject, text, now(), "", ask_ai_always=True)
    assert ai.calls == []


def test_ordinary_subjects_are_no_forwards():
    assert not is_forward("Info: csomagod úton") and not is_forward("Ihr Paket: heute") and not is_forward("Re: Csomag")


# 7, 8: registering

async def test_network_errors_do_not_use_up_the_tries(hass, manager, tracker):
    tracker.async_register.side_effect = TrackerError("timeout")
    await manager.async_process(GLS, *mail("hu/gls_point_info.txt"), now(), "")
    for _ in range(6):
        await manager.coordinator.async_refresh()
    tracker.async_register.reset_mock(side_effect=True)
    await manager.coordinator.async_refresh()
    tracker.async_register.assert_awaited_once()


async def test_giving_up_is_told(hass, manager, tracker):
    tracker.async_register.side_effect = TrackerRefused("full")
    await manager.async_process(GLS, *mail("hu/gls_point_info.txt"), now(), "")
    for _ in range(4):
        await manager.coordinator.async_refresh()
    assert ir.async_get(hass).async_get_issue(DOMAIN, f"not_tracked_{CODE}")


async def test_half_finished_registration_is_still_ours(hass, manager, tracker):
    tracker.async_register.side_effect = TrackerError("timeout")
    await manager.async_process(GLS, *mail("hu/gls_point_info.txt"), now(), "")
    await manager.coordinator.async_refresh()
    tracker.async_states.return_value = {CODE: TrackState(CODE, "registered", "Not Found", "", "", "", 0)}
    await manager.coordinator.async_refresh()
    tracker.async_set_carrier.assert_awaited_with(CODE, 100280)
    manager.async_mark_received(CODE)
    await manager.coordinator.async_refresh()
    tracker.async_archive.assert_awaited_once_with(CODE)


async def test_refusal_and_outage_are_told_apart():
    with patch("custom_components.multiparcel.tracker.Client") as client:
        profile = client.return_value.profile
        profile.login = AsyncMock(return_value=True)
        profile.add_package = AsyncMock(side_effect=RequestError("Non-zero status code in response: -5"))
        seventeen = SeventeenTrack(None, "a", "b")
        with pytest.raises(TrackerRefused):
            await seventeen.async_register(CODE, "GLS", 1)
        outage = RequestError("x")
        outage.__cause__ = OSError()
        profile.add_package.side_effect = outage
        with pytest.raises(TrackerError) as raised:
            await seventeen.async_register(CODE, "GLS", 1)
        assert not isinstance(raised.value, TrackerRefused)


# 9: the first read is old news

async def test_first_read_is_tidied_and_quiet(hass, entry, manager, tracker):
    from .test_source_graph import Graph, GraphMailbox, message
    graph = Graph()
    subject, text = mail("hu/dpd_out.txt")
    graph.messages.append(message("m", "noreply@dpd.hu", subject, ago(days=9)))
    graph.bodies["m"] = text.replace("\n", "<br>")
    heard = []
    for name in ("registered", "status_changed", "delivered"):
        hass.bus.async_listen(f"multiparcel_parcel_{name}", heard.append)
    await GraphMailbox(hass, entry, manager, MagicMock(async_request=graph.request))._async_update_data()
    assert manager.parcels()[0]["status"] == "in_transit"
    number = manager.parcels()[0]["barcode"]
    for status in ("registered", "delivered"):
        raw = {"registered": "Not Found", "delivered": "Delivered"}[status]
        tracker.async_states.return_value = {number: TrackState(number, status, raw, "", "", "", 1)}
        await manager.coordinator.async_refresh()
        await hass.async_block_till_done()
    assert manager.parcels()[0]["delivered"] and heard == []


# 10: 17TRACK tells local times

async def test_times_are_read_in_the_time_zone_of_the_home():
    with patch("custom_components.multiparcel.tracker.Client") as client:
        profile = client.return_value.profile
        profile.login, profile.packages = AsyncMock(return_value=True), AsyncMock(return_value=[])
        await SeventeenTrack(None, "a", "b", "Europe/Budapest").async_states()
        profile.packages.assert_awaited_once_with(show_archived=False, tz="Europe/Budapest")


# 11: nothing but the number and the carrier

async def test_only_number_and_carrier_go_to_17track(hass, manager, tracker):
    await manager.async_process(GLS, *mail("hu/gls_point_info.txt"), now(), "")
    await manager.coordinator.async_refresh()
    tracker.async_register.assert_awaited_once_with(CODE, "GLS", 100280)


# 12: mails made to hang the house

@pytest.mark.parametrize("raw", ["<style " * 60000, "<" * 400000, ".\n" * 200000, "<style>" * 60000, "a:b@" * 90000,
                                 "hogy " * 80000, "Z 1" * 100000])
def test_hostile_mail_is_read_quickly(raw):
    start = time.perf_counter()
    text = html_to_text(raw)
    unwrap_forwarded("Fw: x", text)
    unwrap_forwarded("Fw: x", raw)
    for sender in (FOX, GLS, MPL, "noreply@packeta.hu", "noreply@dpd.hu", "ertesites@expressone.hu", "easybox@sameday.hu"):
        for subject in ("Csomagod megérkezett", "x"):
            parse_mail(sender, subject, raw, NOW, "HU")
    assert time.perf_counter() - start < 1.5


# 13: taking back a tap

async def test_adding_a_received_parcel_brings_it_back(hass, manager):
    await manager.async_process(FOX, *mail("hu/foxpost_locker.txt"), now(), "")
    manager.async_mark_received("CLFOX100000000000001")
    await hass.services.async_call(DOMAIN, "add_parcel", {"tracking_number": "CLFOX100000000000001"}, blocking=True)
    (parcel,) = manager.parcels()
    assert parcel["status"] == "at_pickup_point" and parcel["carrier"] == "Foxpost"


# 14: yesterday's failed delivery

def test_old_problem_does_not_come_back():
    book = ParcelBook()
    book.apply_mail(update(status="in_transit"), NOW)
    problem = TrackState(CODE, "problem", "Undelivered", "Nobody at home", "2026-12-23T12:00:00+00:00", "", 1)
    assert book.apply_tracking(problem, NOW)[1] == ["status_changed"]
    book.apply_mail(update(status="out_for_delivery"), NOW + timedelta(hours=1))
    assert book.apply_tracking(problem, NOW + timedelta(hours=2)) is None
    assert book.items(NOW)[0]["status"] == "out_for_delivery"


# minor ones

async def test_same_mail_in_two_mailboxes_lists_both(manager):
    when = now()
    for box in ("a@x.hu", "b@x.hu"):
        await manager.async_process(FOX, *mail("hu/foxpost_pre.txt"), when, box)
    assert manager.parcels()[0]["mailboxes"] == ["a@x.hu", "b@x.hu"]


@pytest.mark.parametrize("options", [AI])
async def test_delivery_day_without_hours_is_the_whole_day(manager, ai):
    ai.answer = {**GOOD, "window_from": "", "window_to": "", "delivery_date": f"{now().year}-12-28"}
    when = datetime(now().year, 12, 27, 8, tzinfo=timezone.utc)
    with patch("custom_components.multiparcel.manager.dt_util.now", return_value=when):
        await manager.async_process(DHL, SUBJECT, TEXT, when, "")
    assert next(iter(manager.book.parcels.values()))["planned_to"][5:19] == "12-28T23:59:59"
