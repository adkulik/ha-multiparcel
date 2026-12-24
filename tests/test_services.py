"""Actions."""
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.multiparcel.tracker import TrackState

from .common import DOMAIN, FOX, mail, now


async def call(hass, action, /, **data):
    await hass.services.async_call(DOMAIN, action, data, blocking=True)
    await hass.async_block_till_done()


async def test_add_parcel_registers_with_carrier(hass, manager, tracker):
    await call(hass, "add_parcel", tracking_number=" z 100 0000 001 ", carrier="packeta", name="Könyv")
    await manager.coordinator.async_refresh()
    tracker.async_register.assert_awaited_once_with("Z1000000001", "Packeta", 100132)
    (parcel,) = manager.parcels()
    assert parcel["source"] == "manual" and parcel["carrier"] == "Packeta"


async def test_add_parcel_without_carrier_lets_17track_find_it(hass, manager, tracker):
    await call(hass, "add_parcel", tracking_number="RR123456789CN")
    await manager.coordinator.async_refresh()
    tracker.async_register.assert_awaited_once_with("RR123456789CN", "17TRACK", None)


async def test_add_parcel_refuses_wrong_input(hass, manager):
    for data in ({"tracking_number": "RR123456789CN", "carrier": "nincs ilyen"}, {"tracking_number": "x y"}):
        with pytest.raises(ServiceValidationError):
            await call(hass, "add_parcel", **data)
    assert manager.parcels() == []


async def test_add_existing_parcel_is_noop(hass, manager):
    await manager.async_process(FOX, *mail("hu/foxpost_locker.txt"), now(), "")
    before = manager.parcels()
    await call(hass, "add_parcel", tracking_number="CLFOX100000000000001", carrier="foxpost")
    assert manager.parcels() == before


async def test_mark_received_hides_parcel(hass, manager):
    await manager.async_process(FOX, *mail("hu/foxpost_locker.txt"), now(), "")
    await call(hass, "mark_received", barcode="CLFOX100000000000001")
    assert manager.parcels() == []
    with pytest.raises(ServiceValidationError):
        await call(hass, "mark_received", barcode="CLFOX100000000000001")


async def test_test_parcel_is_not_sent_to_17track(hass, manager, tracker):
    await call(hass, "test_parcel")
    await manager.coordinator.async_refresh()
    assert manager.parcels()[0]["status"] == "out_for_delivery"
    tracker.async_register.assert_not_awaited()


async def test_read_old_mails_without_microsoft_raises(hass, manager):
    with pytest.raises(ServiceValidationError):
        await call(hass, "read_old_mails", days=7)


async def test_actions_without_an_entry_raise(hass, entry):
    await hass.config_entries.async_unload(entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await call(hass, "test_parcel")


def seen(barcode, code):
    return {barcode: TrackState(barcode, "in_transit", "In Transit", "", "", "", code)}


async def test_carrier_found_by_17track_is_shown(hass, manager, tracker):
    await call(hass, "add_parcel", tracking_number="1000000001", name="Könyv")
    assert manager.parcels()[0]["url"] == "https://t.17track.net/en#nums=1000000001"
    tracker.async_states.return_value = seen("1000000001", 100132)
    await manager.coordinator.async_refresh()
    (parcel,) = manager.parcels()
    assert parcel["carrier"] == "Packeta" and parcel["carrier_logo"].endswith("/100132.png")
    assert parcel["sender"] == "Könyv" and "carrier_code" not in parcel


async def test_carrier_without_a_rule_has_at_least_its_logo(hass, manager, tracker):
    await call(hass, "add_parcel", tracking_number="RR123456789CN")
    tracker.async_states.return_value = seen("RR123456789CN", 3011)
    await manager.coordinator.async_refresh()
    (parcel,) = manager.parcels()
    assert parcel["carrier"] == "17TRACK" and parcel["carrier_logo"].endswith("/3011.png")


async def test_carrier_given_by_the_user_stays(hass, manager, tracker):
    await call(hass, "add_parcel", tracking_number="1000000001", carrier="gls")
    tracker.async_states.return_value = seen("1000000001", 100132)
    await manager.coordinator.async_refresh()
    assert manager.parcels()[0]["carrier"] == "GLS"
