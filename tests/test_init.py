"""The integration loads and unloads."""
from homeassistant.config_entries import ConfigEntryState


async def test_entry_sets_up_and_unloads(hass, entry):
    assert entry.state is ConfigEntryState.LOADED
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED
