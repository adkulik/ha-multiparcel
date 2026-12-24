"""Entities and events."""
from datetime import datetime, time, timedelta

from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.multiparcel.event import ParcelEvent
from custom_components.multiparcel.sensor import IncomingParcels

LIST = "sensor.multiparcel_incoming_parcels"


def update(**extra):
    return {"barcode": "1000000001", "carrier_key": "gls_hu", "carrier": "GLS", "status": "registered",
            "source": "rule", "sender": "Minta Bolt", **extra}


def today(hour):
    return datetime.combine(dt_util.now().date(), time(hour), dt_util.now().tzinfo).isoformat()


async def put(hass, manager, **extra):
    manager.async_apply(update(**extra), dt_util.now())
    await hass.async_block_till_done()


def listen(hass, *names):
    heard = []
    for name in names:
        hass.bus.async_listen(f"multiparcel_parcel_{name}", lambda e: heard.append((e.event_type[19:], e.data)))
    return heard


async def test_parcels_attribute_has_contract_keys(hass, manager):
    await put(hass, manager)
    state = hass.states.get(LIST)
    assert state.state == "1"
    assert {"carrier", "barcode", "sender", "status", "raw_status", "delivered", "delivered_at", "planned_from",
            "planned_to", "pickup", "pickup_point", "url", "pickup_deadline", "source", "last_event", "last_event_at",
            "mailboxes"} <= set(state.attributes["parcels"][0])


async def test_code_hidden_by_default(hass, manager):
    await put(hass, manager, status="at_pickup_point", pickup_code="123456")
    assert "pickup_code" not in hass.states.get(LIST).attributes["parcels"][0]


@pytest.mark.parametrize("options", [{"show_codes": True}])
async def test_code_shown_with_option_but_never_on_the_event_bus(hass, manager):
    """The recorder keeps bus events."""
    heard = listen(hass, "registered")
    await put(hass, manager, status="at_pickup_point", pickup_code="123456")
    assert hass.states.get(LIST).attributes["parcels"][0]["pickup_code"] == "123456"
    assert hass.states.get("event.multiparcel_parcel").attributes["pickup_code"] == "123456"
    assert "pickup_code" not in heard[0][1]


async def test_counts(hass, manager):
    await put(hass, manager, planned_from=today(0), planned_to=today(23))
    await put(hass, manager, barcode="1000000002", status="at_pickup_point")
    assert hass.states.get(LIST).state == "2"
    assert hass.states.get("sensor.multiparcel_arriving_today").state == "1"
    assert hass.states.get("sensor.multiparcel_awaiting_pickup").state == "1"
    assert hass.states.get("binary_sensor.multiparcel_delivery_today").state == "on"


async def test_delivered_fires_only_delivered_event(hass, manager):
    await put(hass, manager)
    heard = listen(hass, "status_changed", "delivered")
    await put(hass, manager, status="delivered")
    assert [name for name, _ in heard] == ["delivered"]
    assert hass.states.get("event.multiparcel_parcel").attributes["event_type"] == "delivered"
    assert hass.states.get(LIST).state == "0"  # still listed, no longer incoming


async def test_window_change_fires_delivery_time_changed(hass, manager):
    await put(hass, manager, status="out_for_delivery", planned_from=today(10), planned_to=today(12))
    heard = listen(hass, "delivery_time_changed")
    await put(hass, manager, status="out_for_delivery", planned_from=today(13), planned_to=today(15))
    (_, data), = heard
    assert data["old_planned_from"] == today(10) and data["new_planned_to"] == today(15)


async def test_deadline_soon_fires_once(hass, manager):
    deadline = (dt_util.now() + timedelta(hours=20)).strftime("%Y-%m-%dT%H:%M")
    await put(hass, manager, status="at_pickup_point", pickup_deadline=deadline)
    heard = listen(hass, "pickup_deadline_soon")
    for hours in (1, 2):
        moment = (dt_util.utcnow() + timedelta(hours=hours)).replace(minute=0, second=6)
        async_fire_time_changed(hass, moment)
        await hass.async_block_till_done()
    assert len(heard) == 1


async def test_calendar_has_window_and_deadline_events(hass, manager):
    await put(hass, manager, status="out_for_delivery", planned_from=today(10), planned_to=today(12))
    day = (dt_util.now() + timedelta(days=2)).strftime("%Y-%m-%d")
    await put(hass, manager, barcode="1000000002", status="at_pickup_point", pickup_deadline=day)
    answer = await hass.services.async_call("calendar", "get_events", {
        "entity_id": "calendar.multiparcel_deliveries", "start_date_time": today(0),
        "end_date_time": (dt_util.now() + timedelta(days=5)).isoformat()}, blocking=True, return_response=True)
    events = answer["calendar.multiparcel_deliveries"]["events"]
    assert [(e["start"], e["summary"]) for e in events] == [
        (today(10), "GLS · Minta Bolt"), (day, "GLS · Minta Bolt")]


def test_personal_attributes_are_not_recorded():
    assert "parcels" in IncomingParcels._unrecorded_attributes
    assert {"pickup_code", "barcode", "sender", "pickup_point"} <= ParcelEvent._unrecorded_attributes


@pytest.mark.parametrize(("key", "code"), [("gls_hu", 100280), ("dhl", 101266), ("alzabox", None), ("other", None)])
async def test_logo_of_the_carrier(hass, manager, key, code):
    await put(hass, manager, carrier_key=key)
    logo = hass.states.get(LIST).attributes["parcels"][0]["carrier_logo"]
    assert logo == (f"https://res.17track.net/asset/carrier/logo/120x120/{code}.png" if code else None)


@pytest.mark.parametrize("options", [{"show_codes": True}])
async def test_late_code_reaches_the_event_entity(hass, manager):
    heard = listen(hass, "pickup_code_received")
    await put(hass, manager, status="at_pickup_point")
    await put(hass, manager, status="at_pickup_point", pickup_code="123456")
    event = hass.states.get("event.multiparcel_parcel").attributes
    assert event["event_type"] == "pickup_code_received" and event["pickup_code"] == "123456"
    assert len(heard) == 1 and "pickup_code" not in heard[0][1]
