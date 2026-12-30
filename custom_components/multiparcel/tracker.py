"""17TRACK, through the account of the user."""
from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
import re
from typing import Any

from aiohttp import ClientSession
from pyseventeentrack import Client
from pyseventeentrack.errors import InvalidTrackingNumberError, NotLoggedInError, RequestError, SeventeenTrackError

from .const import (
    STATUS_AT_PICKUP_POINT,
    STATUS_DELIVERED,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_PROBLEM,
    STATUS_REGISTERED,
    STATUS_UNKNOWN,
)

TIMEOUT = 30

STATUS_MAP = {
    "Not Found": STATUS_REGISTERED,
    "In Transit": STATUS_IN_TRANSIT,
    "Ready to be Picked Up": STATUS_AT_PICKUP_POINT,
    "Undelivered": STATUS_PROBLEM,
    "Alert": STATUS_PROBLEM,
    "Delivered": STATUS_DELIVERED,
    "Expired": STATUS_UNKNOWN,
}

# 17TRACK files a parcel that is with the courier under "available for pickup" as well: only the event tells them apart.
_WITH_COURIER = re.compile(
    r"out for delivery|with (?:the )?(?:delivery )?courier"
    r"|futárnak|futárnál|kézbesítőnél|(?:kiszállítás|kézbesítés) alatt"
    r"|zustellfahrzeug", re.I)
_WAITS = re.compile(r"(?:available|ready) for|átvehető|átvételre|abholbereit", re.I)


class TrackerAuthError(Exception):
    """17TRACK does not accept the e-mail address and password."""


class TrackerError(Exception):
    """17TRACK did not answer, or not in a way we understand."""


class TrackerRefused(TrackerError):
    """17TRACK did answer, and does not want this parcel."""


@dataclass(frozen=True, slots=True)
class TrackState:
    """What 17TRACK knows about one parcel."""

    barcode: str
    status: str
    raw_status: str
    last_event: str
    last_event_at: str
    location: str
    first_carrier: int


class SeventeenTrack:
    """A small, typed face on pyseventeentrack."""

    def __init__(
        self, session: ClientSession | None, email: str, password: str, time_zone: str = "UTC"
    ) -> None:
        self._time_zone = time_zone  # 17TRACK tells the local time of the event, without a zone
        self._profile = Client(session=session).profile
        self._email = email
        self._password = password
        self._logged_in = False

    async def _guard(self, call: Callable[[], Awaitable[Any]]) -> Any:
        try:
            async with asyncio.timeout(TIMEOUT):
                return await call()
        except NotLoggedInError:
            raise
        except (SeventeenTrackError, TimeoutError, KeyError, TypeError, ValueError, AttributeError) as err:
            # only the kind of the error: its text can hold what 17TRACK sent
            raise TrackerError(type(err).__name__) from err

    async def async_login(self) -> None:
        """Log in. Raises TrackerAuthError if the account is refused."""
        if not await self._guard(lambda: self._profile.login(self._email, self._password)):
            raise TrackerAuthError
        self._logged_in = True

    async def _call(self, call: Callable[[], Awaitable[Any]]) -> Any:
        if not self._logged_in:
            await self.async_login()
        try:
            return await self._guard(call)
        except NotLoggedInError:
            await self.async_login()  # the session was over
        try:
            return await self._guard(call)
        except NotLoggedInError as err:
            raise TrackerError("NotLoggedInError") from err

    async def async_states(self, archived: bool = False) -> dict[str, TrackState]:
        """Every parcel of the account, either the active or the archived ones."""
        packages = await self._call(lambda: self._profile.packages(show_archived=archived, tz=self._time_zone))
        return {p.tracking_number: _state(p) for p in packages}

    async def async_register(self, barcode: str, name: str | None, carrier: int | None) -> None:
        """Add a parcel to the account."""
        try:
            await self._call(lambda: self._profile.add_package(barcode, name, carrier))
        except TrackerError as err:
            cause = err.__cause__
            # the library raises RequestError for a network error too, but then something has caused it
            if isinstance(cause, InvalidTrackingNumberError) or (
                isinstance(cause, RequestError) and cause.__cause__ is None
            ):
                raise TrackerRefused(str(err)) from err
            raise

    async def async_set_carrier(self, barcode: str, carrier: int) -> None:
        """Tell 17TRACK who carries a parcel it already has."""
        await self._call(lambda: self._profile.set_carrier_by_tracking_number(barcode, carrier))

    async def async_archive(self, barcode: str) -> None:
        """Move a parcel to the archive of the account."""
        await self._call(lambda: self._profile.archive_package(barcode))


def _status(package: Any) -> str:
    status = STATUS_MAP.get(package.status, STATUS_UNKNOWN)
    event = package.info_text or ""
    if status == STATUS_AT_PICKUP_POINT and _WITH_COURIER.search(event) and not _WAITS.search(event):
        return STATUS_OUT_FOR_DELIVERY
    return status


def _state(package: Any) -> TrackState:
    moment = package.timestamp
    return TrackState(
        barcode=package.tracking_number,
        status=_status(package),
        raw_status=package.status or "",
        last_event=package.info_text or "",
        last_event_at=moment.isoformat() if isinstance(moment, datetime) and moment.year > 1970 else "",
        location=package.location or "",
        first_carrier=package.first_carrier or 0,
    )
