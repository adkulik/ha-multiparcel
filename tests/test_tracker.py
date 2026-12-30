"""The wrapper around the 17TRACK library."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pyseventeentrack.errors import NotLoggedInError, RequestError
import pytest

from custom_components.multiparcel.tracker import SeventeenTrack, TrackerAuthError, TrackerError


@pytest.fixture
def profile():
    with patch("custom_components.multiparcel.tracker.Client") as client:
        p = client.return_value.profile
        for name in ("login", "packages", "add_package", "set_carrier_by_tracking_number", "archive_package"):
            setattr(p, name, AsyncMock())
        p.login.return_value = True
        p.packages.return_value = []
        yield p


@pytest.fixture
def seventeen(profile):
    return SeventeenTrack(None, "en@pelda.hu", "titok")


def package(status="In Transit", **extra):
    return SimpleNamespace(**{"tracking_number": "1000000001", "status": status, "info_text": "Úton",
                              "timestamp": datetime(2026, 12, 24, 7, tzinfo=timezone.utc), "location": "Budapest",
                              "first_carrier": 100280, **extra})


@pytest.mark.parametrize(("theirs", "ours"), [
    ("Not Found", "registered"), ("In Transit", "in_transit"), ("Ready to be Picked Up", "at_pickup_point"),
    ("Undelivered", "problem"), ("Alert", "problem"), ("Delivered", "delivered"), ("Expired", "unknown"),
    ("Something New", "unknown")])
async def test_status_map(profile, seventeen, theirs, ours):
    profile.packages.return_value = [package(theirs)]
    state = (await seventeen.async_states())["1000000001"]
    assert state.status == ours and state.raw_status == theirs


@pytest.mark.parametrize("event", [
    "Kiadva futárnak", "Parcel out for delivery", "A csomag a kézbesítőnél van", "Kiszállítás alatt",
    "Shipment is out with courier for delivery", "Die Sendung wurde in das Zustellfahrzeug geladen"])
async def test_pickup_of_17track_can_mean_out_for_delivery(profile, seventeen, event):
    profile.packages.return_value = [package("Ready to be Picked Up", info_text=event)]
    state = (await seventeen.async_states())["1000000001"]
    assert state.status == "out_for_delivery" and state.raw_status == "Ready to be Picked Up"


@pytest.mark.parametrize("event", [
    None, "", "Csomagautomatában elhelyezve", "Ready for pickup", "Something else",
    "Was out for delivery, now available for pickup", "A futárnál volt, átvehető a csomagponton"])
async def test_pickup_of_17track_stays_a_pickup_otherwise(profile, seventeen, event):
    profile.packages.return_value = [package("Ready to be Picked Up", info_text=event)]
    assert (await seventeen.async_states())["1000000001"].status == "at_pickup_point"


async def test_state_fields(profile, seventeen):
    profile.packages.return_value = [package(info_text=None, timestamp=None)]
    state = (await seventeen.async_states())["1000000001"]
    assert (state.last_event, state.last_event_at, state.location, state.first_carrier) == ("", "", "Budapest", 100280)
    profile.packages.return_value = [package()]
    assert (await seventeen.async_states())["1000000001"].last_event_at == "2026-12-24T07:00:00+00:00"


async def test_login_failure_raises_auth_error(profile, seventeen):
    profile.login.return_value = False
    with pytest.raises(TrackerAuthError):
        await seventeen.async_login()


async def test_logs_in_again_when_the_session_is_over(profile, seventeen):
    profile.packages.side_effect = [NotLoggedInError("x"), [package()]]
    assert list(await seventeen.async_states()) == ["1000000001"]
    assert profile.login.await_count == 2


async def test_errors_become_tracker_errors(profile, seventeen):
    for error in (RequestError("x"), KeyError("x"), asyncio.TimeoutError()):
        profile.packages.side_effect = error
        with pytest.raises(TrackerError):
            await seventeen.async_states()


async def test_timeout(profile, seventeen):
    async def slow(**_):
        await asyncio.sleep(5)
    profile.packages.side_effect = slow
    with patch("custom_components.multiparcel.tracker.TIMEOUT", 0.01), pytest.raises(TrackerError):
        await seventeen.async_states()


async def test_register_passes_first_carrier(profile, seventeen):
    await seventeen.async_register("1000000001", "Minta Bolt", 100280)
    profile.add_package.assert_awaited_once_with("1000000001", "Minta Bolt", 100280)


async def test_set_carrier_and_archive(profile, seventeen):
    await seventeen.async_set_carrier("1000000001", 100280)
    profile.set_carrier_by_tracking_number.assert_awaited_once_with("1000000001", 100280)
    await seventeen.async_archive("1000000001")
    profile.archive_package.assert_awaited_once_with("1000000001")


async def test_archive_can_be_read(profile, seventeen):
    await seventeen.async_states(True)
    assert profile.packages.await_args.kwargs["show_archived"] is True
