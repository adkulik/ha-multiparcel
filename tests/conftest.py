"""Shared fixtures."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

import custom_components  # noqa: F401  (ours must be imported before the loader looks for one)

from .common import make_entry


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Let Home Assistant load the integration from custom_components."""
    return


@pytest.fixture(autouse=True)
def tracker():
    """A 17TRACK account that answers, without the network."""
    with patch("custom_components.multiparcel.coordinator.SeventeenTrack") as cls:
        fake = cls.return_value
        fake.async_login = AsyncMock()
        fake.async_states = AsyncMock(return_value={})
        fake.async_register = AsyncMock()
        fake.async_set_carrier = AsyncMock()
        fake.async_archive = AsyncMock()
        yield fake


@pytest.fixture
def options() -> dict:
    return {}


@pytest.fixture
async def entry(hass, options):
    entry = make_entry(options)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


@pytest.fixture
def manager(entry):
    return entry.runtime_data


@pytest.fixture
def ai():
    """The AI task of Home Assistant, as far as MultiParcel sees it."""
    from .test_ai_extract import GOOD
    fake = SimpleNamespace(answer=dict(GOOD), calls=[], error=None, gate=None)

    async def generate(hass, **kwargs):
        fake.calls.append(kwargs)
        if fake.gate:
            await fake.gate.wait()
        if fake.error:
            raise fake.error
        return SimpleNamespace(data=fake.answer)

    with patch("homeassistant.components.ai_task.async_generate_data", generate):
        yield fake
