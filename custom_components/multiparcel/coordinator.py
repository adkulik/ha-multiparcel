"""Keeps 17TRACK and the parcel book in step."""
from __future__ import annotations

from datetime import timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .carriers import carriers_for
from .const import CONF_TRACK_EMAIL, CONF_TRACK_PASSWORD, DOMAIN, ISSUE_NOT_TRACKED, SOURCE_TEST, STATUS_REGISTERED
from .manager import ParcelManager
from .tracker import SeventeenTrack, TrackerAuthError, TrackerError, TrackerRefused, TrackState

_LOGGER = logging.getLogger(__name__)

INTERVAL = timedelta(minutes=30)
MAX_REGISTRATIONS = 10  # per refresh
MAX_TRIES = 3  # for a number that 17TRACK refuses
QUIET_FAILURES = 2  # a short outage is not worth an error in the log


class TrackingCoordinator(DataUpdateCoordinator[dict[str, TrackState]]):
    """Registers parcels at 17TRACK, reads their states, archives the ones that are over."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, manager: ParcelManager) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, config_entry=entry, update_interval=INTERVAL)
        self.manager = manager
        # a session of its own: the core 17TRACK integration keeps its cookies in the shared one
        self.tracker = SeventeenTrack(
            async_create_clientsession(hass), entry.data[CONF_TRACK_EMAIL], entry.data[CONF_TRACK_PASSWORD],
            hass.config.time_zone,
        )
        self._failures = 0

    async def _async_update_data(self) -> dict[str, TrackState]:
        try:
            states = await self._async_read()
            if await self._async_register_new(states):
                states = await self._async_read()
            self._apply(states)
            await self._async_archive()
        except TrackerAuthError as err:
            # said explicitly, because the entry can also need a new sign-in at Microsoft
            self.manager.entry.async_start_reauth(self.hass, data={"reauth": "tracking"})
            raise UpdateFailed("17TRACK refused the account") from err
        except TrackerError as err:
            self._failures += 1
            if self._failures <= QUIET_FAILURES:
                _LOGGER.debug("17TRACK did not answer: %s", err)
                return self.data or {}
            raise UpdateFailed(f"17TRACK did not answer: {err}") from err
        self._failures = 0
        return states

    def _follows(self, parcel: dict[str, Any]) -> bool:
        """Whether 17TRACK can still tell us something about a parcel."""
        carrier = carriers_for(self.manager.country).get(parcel["carrier_key"])
        return not (parcel["hidden"] or parcel["delivered"] or parcel.get("source") == SOURCE_TEST
                    or (carrier and not carrier.trackable))

    async def _async_read(self) -> dict[str, TrackState]:
        """The active parcels of the account, and ours from its archive: 17TRACK does not take a number twice."""
        states = await self.tracker.async_states()
        missing = {b for b, p in self.manager.book.parcels.items() if b not in states and self._follows(p)}
        if missing:
            archived = await self.tracker.async_states(True)
            states |= {b: archived[b] for b in missing if b in archived}
        return states

    async def _async_register_new(self, states: dict[str, TrackState]) -> bool:
        """Make sure 17TRACK knows our parcels. Returns whether it has a new one."""
        carriers = carriers_for(self.manager.country)
        added = 0
        for barcode, parcel in list(self.manager.book.parcels.items()):
            carrier = carriers.get(parcel["carrier_key"])
            if parcel.get("tracked") or not self._follows(parcel):
                continue
            if parcel.get("tries", 0) >= MAX_TRIES and barcode not in states:
                continue
            code = carrier.seventeentrack if carrier else None
            try:
                if known := states.get(barcode):  # the user, or another integration, has added it
                    if code and not known.first_carrier:
                        await self.tracker.async_set_carrier(barcode, code)
                        added += 1
                    parcel["tracked"] = True  # "ours" is already set if we have added it, but were cut off
                    continue
                if added >= MAX_REGISTRATIONS:
                    break
                parcel["ours"] = True
                self.manager.async_save()
                # only the carrier as its name: who has sent the parcel is nobody's business
                await self.tracker.async_register(barcode, parcel["carrier"], code)
            except TrackerRefused:
                parcel["tries"] = parcel.get("tries", 0) + 1
                if parcel["tries"] >= MAX_TRIES:
                    self._tell_not_tracked(barcode, parcel["carrier"])
                continue
            except TrackerError as err:
                _LOGGER.debug("17TRACK did not answer to a new parcel: %s", err)
                break  # the next refresh goes on from here
            parcel["tracked"] = True
            added += 1
        self.manager.async_save()
        return bool(added)

    def _tell_not_tracked(self, barcode: str, carrier: str) -> None:
        ir.async_create_issue(
            self.hass, DOMAIN, f"{ISSUE_NOT_TRACKED}_{barcode}", is_fixable=False, severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_NOT_TRACKED, translation_placeholders={"barcode": barcode, "carrier": carrier},
        )

    def _apply(self, states: dict[str, TrackState]) -> None:
        changed = False
        for barcode, state in states.items():
            changed |= self.manager.async_learn_carrier(barcode, state.first_carrier)
            old = dict(self.manager.book.parcels.get(barcode) or {})
            if result := self.manager.book.apply_tracking(state, dt_util.now()):
                changed = True
                if not old.get("quiet"):
                    self.manager.async_fire(old, *result)
                elif state.status != STATUS_REGISTERED:  # now we know where it is: from here on it is news
                    self.manager.book.parcels[barcode].pop("quiet", None)
        if changed:
            self.manager.async_updated()

    async def _async_archive(self) -> None:
        for barcode in list(self.manager.to_archive):
            try:
                await self.tracker.async_archive(barcode)
            except TrackerError as err:
                _LOGGER.debug("17TRACK did not archive a parcel: %s", err)
            self.manager.to_archive.remove(barcode)
        self.manager.async_save()
