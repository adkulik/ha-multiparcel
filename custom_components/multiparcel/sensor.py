"""Numbers of parcels, and the list of them."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import STATUS_AT_PICKUP_POINT
from .entity import MultiparcelEntity, arrives_today
from .manager import ParcelManager


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add: AddConfigEntryEntitiesCallback) -> None:
    """Add the sensors."""
    manager = entry.runtime_data
    async_add([IncomingParcels(manager), ArrivingToday(manager), AwaitingPickup(manager)])


class _Count(MultiparcelEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT
    key = ""

    def __init__(self, manager: ParcelManager) -> None:
        super().__init__(manager, "sensor", self.key)


class IncomingParcels(_Count):
    """Every parcel that has not arrived, with the list that the card shows."""

    _unrecorded_attributes = frozenset({"parcels"})
    key = "incoming_parcels"

    @property
    def native_value(self) -> int:
        return sum(not p["delivered"] for p in self.manager.parcels())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"parcels": self.manager.parcels()}


class ArrivingToday(_Count):
    """Parcels that the courier should bring today."""

    key = "arriving_today"

    @property
    def native_value(self) -> int:
        return sum(arrives_today(p) for p in self.manager.parcels())


class AwaitingPickup(_Count):
    """Parcels in lockers and shops."""

    key = "awaiting_pickup"

    @property
    def native_value(self) -> int:
        return sum(p["status"] == STATUS_AT_PICKUP_POINT for p in self.manager.parcels())
