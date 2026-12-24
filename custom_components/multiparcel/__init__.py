"""MultiParcel: parcels from your inbox, tracked by 17TRACK."""
from __future__ import annotations

from datetime import timedelta
import logging
import re

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, issue_registry as ir
from homeassistant.helpers.config_entry_oauth2_flow import OAuth2Session, async_get_config_entry_implementation
from homeassistant.helpers.storage import Store
from homeassistant.helpers.typing import ConfigType
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .card import async_add_card, async_remove_card, async_serve_card
from .carriers import carrier_by_name
from .const import (
    CONF_TENANT,
    DATA_TENANT,
    DATA_WAITING,
    DOMAIN,
    PERSONAL_TENANT,
    SOURCE_MANUAL,
    SOURCE_TEST,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_REGISTERED,
)
from .coordinator import TrackingCoordinator
from .manager import ParcelManager
from .microsoft import SIGN_IN, renewal
from .sources.graph import GraphMailbox
from .sources.imap import async_setup_imap

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.CALENDAR, Platform.EVENT, Platform.SENSOR]

type MultiParcelEntry = ConfigEntry[ParcelManager]


def _error(key: str) -> ServiceValidationError:
    return ServiceValidationError(translation_domain=DOMAIN, translation_key=key)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Serve the card and register the actions."""
    await async_serve_card(hass)

    def manager() -> ParcelManager:
        for entry in hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                return entry.runtime_data
        raise _error("not_loaded")

    async def add_parcel(call: ServiceCall) -> None:
        book = manager()
        barcode = re.sub(r"[\s-]", "", call.data["tracking_number"]).upper()
        if not re.fullmatch(r"[A-Z0-9]{6,40}", barcode):
            raise _error("invalid_number")
        if book.async_bring_back(barcode):
            return
        carrier = None
        if name := call.data.get("carrier"):
            carrier = carrier_by_name(name, book.country)
            if carrier is None:
                raise _error("unknown_carrier")
        book.async_apply({
            "barcode": barcode, "status": STATUS_REGISTERED, "source": SOURCE_MANUAL, "sender": call.data.get("name"),
            "carrier_key": carrier.key if carrier else "other", "carrier": carrier.name if carrier else "17TRACK",
        }, dt_util.now(), only_new=True)

    async def mark_received(call: ServiceCall) -> None:
        if not manager().async_mark_received(call.data["barcode"]):
            raise _error("no_such_parcel")

    async def test_parcel(call: ServiceCall) -> None:
        now = dt_util.now()
        end = min(now + timedelta(hours=3), now.replace(hour=23, minute=59))
        manager().async_apply({
            "barcode": f"TEST{now:%H%M%S}", "status": STATUS_OUT_FOR_DELIVERY, "source": SOURCE_TEST,
            "carrier_key": "other", "carrier": "Test", "sender": "MultiParcel",
            "planned_from": now.replace(second=0, microsecond=0).isoformat(),
            "planned_to": end.replace(second=0, microsecond=0).isoformat(),
        }, now)

    async def read_old_mails(call: ServiceCall) -> ServiceResponse:
        mailbox = manager().mailbox
        if mailbox is None:
            raise _error("needs_microsoft")
        return {"mails": await mailbox.async_read_old(call.data["days"])}

    hass.services.async_register(DOMAIN, "add_parcel", add_parcel, vol.Schema({
        vol.Required("tracking_number"): cv.string, vol.Optional("carrier"): cv.string, vol.Optional("name"): cv.string}))
    hass.services.async_register(DOMAIN, "mark_received", mark_received, vol.Schema({vol.Required("barcode"): cv.string}))
    hass.services.async_register(DOMAIN, "test_parcel", test_parcel, vol.Schema({}))
    hass.services.async_register(
        DOMAIN, "read_old_mails", read_old_mails,
        vol.Schema({vol.Optional("days", default=14): vol.All(vol.Coerce(int), vol.Range(min=1, max=30))}),
        supports_response=SupportsResponse.OPTIONAL,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MultiParcelEntry) -> bool:
    """Set up MultiParcel from a config entry."""
    await async_add_card(hass)
    manager = ParcelManager(hass, entry)
    await manager.async_start()
    entry.runtime_data = manager
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    coordinator = manager.coordinator = TrackingCoordinator(hass, entry, manager)
    entry.async_on_unload(coordinator.async_add_listener(lambda: None))  # it only polls for a listener
    entry.async_on_unload(async_setup_imap(hass, entry, manager))
    # what the mails say is worth showing without 17TRACK, so the start does not wait for it
    entry.async_create_background_task(hass, coordinator.async_refresh(), f"{DOMAIN} first refresh")
    if "token" in entry.data:
        await _async_setup_microsoft(hass, entry, manager)

    options = dict(entry.options)

    async def changed(hass: HomeAssistant, entry: ConfigEntry) -> None:
        if dict(entry.options) != options:  # a renewed Microsoft token changes the data, not the options
            hass.config_entries.async_schedule_reload(entry.entry_id)

    entry.async_on_unload(entry.add_update_listener(changed))
    return True


async def _async_setup_microsoft(hass: HomeAssistant, entry: MultiParcelEntry, manager: ParcelManager) -> None:
    """Watch the Microsoft mailbox. A problem with it does not stop the rest."""
    hass.data[DATA_TENANT] = entry.data.get(CONF_TENANT, PERSONAL_TENANT)
    try:
        if entry.data.get("auth_implementation") == SIGN_IN:
            implementation = renewal(hass)
        else:
            implementation = await async_get_config_entry_implementation(hass, entry)
    except ValueError:
        _LOGGER.warning("The application credentials for Microsoft are missing")
        entry.async_start_reauth(hass, data={"reauth": "microsoft"})
        return
    mailbox = manager.mailbox = GraphMailbox(hass, entry, manager, OAuth2Session(hass, entry, implementation))
    entry.async_on_unload(mailbox.async_add_listener(lambda: None))
    entry.async_create_background_task(hass, mailbox.async_refresh(), f"{DOMAIN} first read")


async def async_unload_entry(hass: HomeAssistant, entry: MultiParcelEntry) -> bool:
    """Unload a config entry."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_close()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """The user has deleted the integration: the card and the stored parcels go with it."""
    await async_remove_card(hass)
    hass.data.pop(DATA_WAITING, None)
    await Store(hass, 1, DOMAIN).async_remove()
    for domain, issue_id in list(ir.async_get(hass).issues):
        if domain == DOMAIN:
            ir.async_delete_issue(hass, DOMAIN, issue_id)
