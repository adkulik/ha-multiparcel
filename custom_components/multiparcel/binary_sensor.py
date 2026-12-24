"""Does a courier come today?"""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import MultiparcelEntity, arrives_today
from .manager import ParcelManager


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add: AddConfigEntryEntitiesCallback) -> None:
    """Add the binary sensor."""
    async_add([DeliveryToday(entry.runtime_data)])


class DeliveryToday(MultiparcelEntity, BinarySensorEntity):
    """On while a parcel should come today."""

    def __init__(self, manager: ParcelManager) -> None:
        super().__init__(manager, "binary_sensor", "delivery_today")

    @property
    def is_on(self) -> bool:
        return any(arrives_today(p) for p in self.manager.parcels())
