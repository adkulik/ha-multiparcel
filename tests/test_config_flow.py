"""Setting it up."""
from unittest.mock import AsyncMock, patch

from homeassistant.components.application_credentials import ClientCredential, async_import_client_credential
from homeassistant.config_entries import SOURCE_USER
from homeassistant.helpers import config_entry_oauth2_flow
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.multiparcel.tracker import TrackerAuthError, TrackerError

from .common import DOMAIN

ACCOUNT = {"track_email": "en@pelda.hu", "track_password": "titok"}


@pytest.fixture
def login():
    with patch("custom_components.multiparcel.config_flow.SeventeenTrack") as cls:
        cls.return_value.async_login = AsyncMock()
        yield cls.return_value.async_login


@pytest.fixture
def imap(hass):
    entry = MockConfigEntry(domain="imap", title="en@pelda.hu", data={"username": "en@pelda.hu"})
    entry.add_to_hass(hass)
    return entry


async def start(hass, choice):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] == "menu" and set(result["menu_options"]) == {"imap", "microsoft_work", "microsoft_personal", "by_hand"}
    return await hass.config_entries.flow.async_configure(result["flow_id"], {"next_step_id": choice})


async def go(hass, result, data):
    return await hass.config_entries.flow.async_configure(result["flow_id"], data)


async def to_tracking(hass, imap):
    return await go(hass, await start(hass, "imap"), {"imap_entries": [imap.entry_id]})


async def test_imap_flow_end_to_end(hass, imap, login):
    hass.config.country = "HU"
    result = await to_tracking(hass, imap)
    assert result["step_id"] == "tracking"
    result = await go(hass, result, ACCOUNT)
    assert result["step_id"] == "options"
    country = next(k for k in result["data_schema"].schema if k == "country")
    assert country.default() == "HU"
    result = await go(hass, result, {"country": "HU", "show_codes": True})
    assert result["type"] == "create_entry" and result["data"] == ACCOUNT
    assert result["options"]["imap_entries"] == [imap.entry_id] and result["options"]["show_codes"] is True


async def test_without_a_mailbox_only_the_country_is_asked(hass, login):
    result = await start(hass, "by_hand")
    assert result["step_id"] == "tracking"
    result = await go(hass, result, ACCOUNT)
    assert result["step_id"] == "options" and [str(k) for k in result["data_schema"].schema] == ["country"]
    result = await go(hass, result, {"country": "HU"})
    assert result["type"] == "create_entry" and result["data"] == ACCOUNT
    assert result["options"] == {"imap_entries": [], "country": "HU"}
    await hass.async_block_till_done()
    await hass.services.async_call(DOMAIN, "add_parcel", {"tracking_number": "RR123456789CN", "name": "Könyv"}, blocking=True)
    assert hass.states.get("sensor.multiparcel_incoming_parcels").state == "1"
    options = await hass.config_entries.options.async_init(result["result"].entry_id)  # a mailbox can come later
    assert "imap_entries" in options["data_schema"].schema


async def test_no_imap_entry_aborts(hass, login):
    result = await start(hass, "imap")
    assert result["type"] == "abort" and result["reason"] == "no_imap"


@pytest.mark.parametrize(("error", "key"), [
    (TrackerAuthError, "invalid_auth"), (TrackerError("x"), "cannot_connect")])
async def test_tracking_step_errors_can_be_corrected(hass, imap, login, error, key):
    result = await to_tracking(hass, imap)
    login.side_effect = error
    result = await go(hass, result, ACCOUNT)
    assert result["errors"] == {"base": key}
    login.side_effect = None
    assert (await go(hass, result, ACCOUNT))["step_id"] == "options"


async def test_reauth_updates_password(hass, entry, login):
    entry.async_start_reauth(hass)
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    result = await go(hass, flow, {"track_email": "en@pelda.hu", "track_password": "uj"})
    assert result["reason"] == "reauth_successful" and entry.data["track_password"] == "uj"
    await hass.async_block_till_done()


async def test_options_flow_roundtrip(hass, entry, imap):
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {
        "imap_entries": [imap.entry_id], "country": "DE", "forwarders": ["en@pelda.hu"], "show_codes": False,
        "ai_task_entity": "ai_task.minta", "ai_all_mail": True})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.options["country"] == "DE" and entry.options["ai_all_mail"] is True
    result = await hass.config_entries.options.async_init(entry.entry_id)  # and the AI can be taken out again
    await hass.config_entries.options.async_configure(result["flow_id"], {
        "imap_entries": [], "country": "DE", "forwarders": [], "show_codes": False, "ai_all_mail": False})
    await hass.async_block_till_done()
    assert "ai_task_entity" not in entry.options


async def test_trusted_sender_needs_a_courier_and_an_address(hass, entry):
    base = {"imap_entries": [], "country": "HU", "forwarders": [], "show_codes": False, "ai_all_mail": False}
    for wrong in ("noreply@uj.hu", "Nincs ilyen: noreply@uj.hu", "GLS"):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(result["flow_id"], {**base, "trusted_senders": [wrong]})
        assert result["errors"] == {"trusted_senders": "invalid_sender"}
    result = await hass.config_entries.options.async_configure(result["flow_id"], {**base, "trusted_senders": ["gls: Noreply@uj.hu"]})
    assert result["type"] == "create_entry"
    await hass.async_block_till_done()
    assert entry.runtime_data.wants("noreply@uj.hu", "")


async def oauth(hass, result, hass_client_no_auth, aioclient_mock, tenant):
    """Walk through the Microsoft login page."""
    assert f"login.microsoftonline.com/{tenant}/" in result["url"] and "Mail.Read" in result["url"]
    state = config_entry_oauth2_flow._encode_jwt(
        hass, {"flow_id": result["flow_id"], "redirect_uri": "https://example.com/auth/external/callback"})
    client = await hass_client_no_auth()
    await client.get(f"/auth/external/callback?code=abcd&state={state}")
    aioclient_mock.post(f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token", json={
        "refresh_token": "r", "access_token": "a", "type": "Bearer", "expires_in": 3600})
    return await hass.config_entries.flow.async_configure(result["flow_id"])


async def credentials(hass):
    assert await async_setup_component(hass, "application_credentials", {})
    await async_import_client_credential(hass, DOMAIN, ClientCredential("id", "secret"), "sajat")


@pytest.mark.usefixtures("current_request_with_host")
async def test_microsoft_work_flow_uses_the_tenant(hass, login, hass_client_no_auth, aioclient_mock):
    await credentials(hass)
    result = await go(hass, await start(hass, "microsoft_work"), {"tenant": " pelda.hu "})
    result = await oauth(hass, result, hass_client_no_auth, aioclient_mock, "pelda.hu")
    assert result["step_id"] == "tracking"


async def test_microsoft_without_credentials_says_so(hass, login):
    result = await go(hass, await start(hass, "microsoft_work"), {"tenant": "pelda.hu"})
    assert result["reason"] == "missing_credentials"


@pytest.mark.usefixtures("current_request_with_host")
async def test_reconfigure_adds_microsoft_to_an_imap_entry(hass, entry, login, hass_client_no_auth, aioclient_mock):
    await credentials(hass)
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] == "menu"
    result = await go(hass, result, {"next_step_id": "microsoft_work"})
    result = await go(hass, result, {"tenant": "pelda.hu"})
    with patch("custom_components.multiparcel.GraphMailbox.async_refresh"):
        result = await oauth(hass, result, hass_client_no_auth, aioclient_mock, "pelda.hu")
        await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["tenant"] == "pelda.hu" and entry.data["track_password"] == "titok"


def test_translations_have_the_same_keys():
    import json
    from pathlib import Path

    def keys(value, path=""):
        return {path} if not isinstance(value, dict) else set().union(
            *(keys(v, f"{path}.{k}") for k, v in value.items()))
    base = Path("custom_components/multiparcel")
    files = [json.loads((base / f).read_text()) for f in ("strings.json", "translations/en.json", "translations/hu.json")]
    assert keys(files[0]) == keys(files[1]) == keys(files[2])
