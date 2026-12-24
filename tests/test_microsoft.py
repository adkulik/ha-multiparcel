"""Signing in to Microsoft with a code, without an app registration of the user's own."""
import time
from unittest.mock import patch

import pytest

from .common import make_entry
from .test_config_flow import ACCOUNT, go, login, start  # noqa: F401

BASE = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
CODE = {"device_code": "secret-device-code", "user_code": "ABCD1234", "expires_in": 900, "interval": 0,
        "verification_uri": "https://www.microsoft.com/link"}
TOKEN = {"access_token": "a", "refresh_token": "r", "expires_in": 3600, "token_type": "Bearer"}


@pytest.fixture(autouse=True)
def client_id():
    with patch("custom_components.multiparcel.microsoft.CLIENT_ID", "our-id"):
        yield


def answers(aioclient_mock, *replies):
    """What the token address says, one after the other; the last one stays."""
    from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse
    left = list(replies)

    async def reply(method, url, data):
        status, body = left.pop(0) if len(left) > 1 else left[0]
        return AiohttpClientMockResponse(method, url, status=status, json=body)
    aioclient_mock.post(f"{BASE}/token", side_effect=reply)


async def finish(hass, result):
    await hass.async_block_till_done()
    return await hass.config_entries.flow.async_configure(result["flow_id"])


async def test_code_is_shown_and_the_sign_in_leads_to_17track(hass, login, aioclient_mock):  # noqa: F811
    aioclient_mock.post(f"{BASE}/devicecode", json=CODE)
    answers(aioclient_mock, (400, {"error": "authorization_pending"}), (200, dict(TOKEN)))
    result = await start(hass, "microsoft_personal")
    assert result["type"] == "progress"
    assert result["description_placeholders"] == {"url": CODE["verification_uri"], "code": "ABCD1234"}
    result = await finish(hass, result)
    assert result["step_id"] == "tracking"
    result = await go(hass, result, ACCOUNT)
    with patch("custom_components.multiparcel.GraphMailbox.async_refresh"):
        result = await go(hass, result, {"country": "HU", "show_codes": False})
        await hass.async_block_till_done()
    data = result["data"]
    assert data["token"]["access_token"] == "a" and data["token"]["expires_at"] > time.time() + 3000
    assert data["auth_implementation"] == "microsoft_code" and data["tenant"] == "consumers"
    asked = aioclient_mock.mock_calls[0][2]
    assert asked["client_id"] == "our-id" and "Mail.Read" in asked["scope"] and "Write" not in asked["scope"]
    assert all("client_secret" not in call[2] for call in aioclient_mock.mock_calls)


@pytest.mark.parametrize(("error", "reason"), [
    ("authorization_declined", "microsoft_declined"), ("expired_token", "microsoft_expired"),
    ("invalid_client", "microsoft_failed")])
async def test_a_failed_sign_in_says_why(hass, aioclient_mock, error, reason):
    aioclient_mock.post(f"{BASE}/devicecode", json=CODE)
    answers(aioclient_mock, (400, {"error": error}))
    result = await finish(hass, await start(hass, "microsoft_personal"))
    assert result["type"] == "abort" and result["reason"] == reason


async def test_an_outage_while_waiting_is_not_the_end(hass, aioclient_mock):
    aioclient_mock.post(f"{BASE}/devicecode", json=CODE)
    answers(aioclient_mock, (503, {}), (200, dict(TOKEN)))
    assert (await finish(hass, await start(hass, "microsoft_personal")))["step_id"] == "tracking"


async def test_the_wait_ends_when_the_code_expires(hass, aioclient_mock):
    aioclient_mock.post(f"{BASE}/devicecode", json={**CODE, "expires_in": 0})
    answers(aioclient_mock, (400, {"error": "authorization_pending"}))
    assert (await finish(hass, await start(hass, "microsoft_personal")))["reason"] == "microsoft_expired"


@pytest.mark.parametrize("reply", [{"status": 503}, {"exc": TimeoutError()}, {"json": {"error": "x"}}])
async def test_no_code_from_microsoft(hass, aioclient_mock, reply):
    aioclient_mock.post(f"{BASE}/devicecode", **reply)
    assert (await start(hass, "microsoft_personal"))["reason"] == "microsoft_failed"


async def test_reconfigure_adds_the_mailbox(hass, entry, aioclient_mock):
    aioclient_mock.post(f"{BASE}/devicecode", json=CODE)
    answers(aioclient_mock, (200, dict(TOKEN)))
    result = await entry.start_reconfigure_flow(hass)
    result = await go(hass, result, {"next_step_id": "microsoft_personal"})
    with patch("custom_components.multiparcel.GraphMailbox.async_refresh"):
        result = await finish(hass, result)
        await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data["token"]["access_token"] == "a" and entry.data["track_password"] == "titok"


async def test_reauth_goes_the_same_way(hass, aioclient_mock):
    entry = make_entry(data={"token": {**TOKEN, "expires_at": 0}, "tenant": "consumers",
                             "auth_implementation": "microsoft_code"})
    entry.add_to_hass(hass)
    aioclient_mock.post(f"{BASE}/devicecode", json=CODE)
    answers(aioclient_mock, (200, {**TOKEN, "access_token": "new"}))
    entry.async_start_reauth(hass, data={"reauth": "microsoft"})
    await hass.async_block_till_done()
    (flow,) = hass.config_entries.flow.async_progress()
    result = await go(hass, flow, {})
    assert result["type"] == "progress"
    with patch("custom_components.multiparcel.GraphMailbox.async_refresh"):
        assert (await finish(hass, result))["reason"] == "reauth_successful"
        await hass.async_block_till_done()
    assert entry.data["token"]["access_token"] == "new"


async def test_the_token_is_renewed_without_a_secret(hass, aioclient_mock):
    entry = make_entry(data={"token": {**TOKEN, "expires_at": 0}, "tenant": "consumers",
                             "auth_implementation": "microsoft_code"})
    entry.add_to_hass(hass)
    with patch("custom_components.multiparcel.GraphMailbox.async_refresh"):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    answers(aioclient_mock, (200, {**TOKEN, "access_token": "renewed", "refresh_token": "r2"}))
    await entry.runtime_data.mailbox._session.async_ensure_token_valid()
    assert entry.data["token"]["access_token"] == "renewed" and entry.data["token"]["refresh_token"] == "r2"
    sent = aioclient_mock.mock_calls[-1][2]
    assert sent["grant_type"] == "refresh_token" and sent["client_id"] == "our-id" and "client_secret" not in sent


async def test_closing_the_dialog_stops_the_wait(hass, aioclient_mock):
    aioclient_mock.post(f"{BASE}/devicecode", json={**CODE, "interval": 5})
    answers(aioclient_mock, (400, {"error": "authorization_pending"}))
    result = await start(hass, "microsoft_personal")
    hass.config_entries.flow.async_abort(result["flow_id"])
    await hass.async_block_till_done()
    assert not hass.config_entries.flow.async_progress()
