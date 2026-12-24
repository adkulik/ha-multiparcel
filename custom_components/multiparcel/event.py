"""An event entity, so a notification needs no template trigger."""
from __future__ import annotations

from typing import Any

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import MultiParcelEntity
from .manager import ParcelManager

EVENT_TYPES = ["registered", "status_changed", "delivered", "delivery_time_changed", "delayed", "pickup_code_received",
               "pickup_deadline_soon"]
FIELDS = ("carrier", "barcode", "sender", "status", "planned_from", "planned_to", "pickup_point", "pickup_code",
          "pickup_deadline", "url", "last_event", "mailboxes", "old_status", "new_status")


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add: AddConfigEntryEntitiesCallback) -> None:
    """Add the event entity."""
    async_add([ParcelEvent(entry.runtime_data)])


class ParcelEvent(MultiParcelEntity, EventEntity):
    """The latest thing that has happened to a parcel."""

    _attr_event_types = EVENT_TYPES
    _unrecorded_attributes = frozenset(FIELDS)

    def __init__(self, manager: ParcelManager) -> None:
        super().__init__(manager, "event", "parcel")

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.async_add_event_listener(self._heard))

    @callback
    def _heard(self, change: str, data: dict[str, Any]) -> None:
        self._trigger_event(change, {key: data[key] for key in FIELDS if data.get(key) is not None})
        self.async_write_ha_state()
