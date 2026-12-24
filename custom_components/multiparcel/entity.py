"""What the entities have in common."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.util import dt as dt_util

from .const import DOMAIN, STATUS_AT_PICKUP_POINT, STATUS_DELIVERED, STATUS_OUT_FOR_DELIVERY
from .manager import ParcelManager


def arrives_today(parcel: dict[str, Any]) -> bool:
    """Whether the courier should come with it today."""
    if parcel["status"] in (STATUS_AT_PICKUP_POINT, STATUS_DELIVERED):
        return False
    if parcel["status"] == STATUS_OUT_FOR_DELIVERY:
        return True
    start = parcel.get("planned_from")
    return bool(start) and dt_util.as_local(datetime.fromisoformat(start)).date() == dt_util.now().date()


class MultiparcelEntity(Entity):
    """Belongs to the one device, and follows the manager."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager: ParcelManager, platform: str, key: str) -> None:
        self.manager = manager
        self.entity_id = f"{platform}.{DOMAIN}_{key}"  # the same in every language: the card relies on it
        self._attr_translation_key = key
        self._attr_unique_id = f"{manager.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, manager.entry.entry_id)}, name="Multiparcel", entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.manager.async_add_listener(self.async_write_ha_state))
