"""Delivery windows and pickup deadlines in a calendar."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .const import STATUS_AT_PICKUP_POINT
from .entity import MultiparcelEntity
from .manager import ParcelManager


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add: AddConfigEntryEntitiesCallback) -> None:
    """Add the calendar."""
    async_add([Deliveries(entry.runtime_data)])


def _event(parcel: dict[str, Any]) -> CalendarEvent | None:
    summary = " · ".join(p for p in (parcel["carrier"], parcel.get("sender")) if p)
    if parcel.get("planned_from") and parcel.get("planned_to"):
        start, end = (dt_util.as_local(datetime.fromisoformat(parcel[k])) for k in ("planned_from", "planned_to"))
        if end - start >= timedelta(hours=23):  # the mail has only named the day
            return CalendarEvent(start=start.date(), end=start.date() + timedelta(days=1), summary=summary)
        return CalendarEvent(start=start, end=end, summary=summary) if end > start else None
    if parcel["status"] == STATUS_AT_PICKUP_POINT and parcel.get("pickup_deadline"):
        day = datetime.fromisoformat(parcel["pickup_deadline"]).date()
        return CalendarEvent(start=day, end=day + timedelta(days=1), summary=summary, location=parcel.get("pickup_point"))
    return None


def _moment(value: date | datetime) -> datetime:
    return value if isinstance(value, datetime) else dt_util.start_of_local_day(value)


class Deliveries(MultiparcelEntity, CalendarEntity):
    """What to be at home for, and until when to fetch the rest."""

    def __init__(self, manager: ParcelManager) -> None:
        super().__init__(manager, "calendar", "deliveries")

    def _events(self) -> list[CalendarEvent]:
        events = [e for p in self.manager.parcels() if not p["delivered"] and (e := _event(p))]
        return sorted(events, key=lambda e: _moment(e.start))

    @property
    def event(self) -> CalendarEvent | None:
        now = dt_util.now()
        return next((e for e in self._events() if _moment(e.end) > now), None)

    async def async_get_events(self, hass: HomeAssistant, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return [e for e in self._events() if _moment(e.start) < end_date and _moment(e.end) > start_date]
