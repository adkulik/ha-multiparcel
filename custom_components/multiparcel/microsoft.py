"""Signing in to a personal Microsoft account with a code.

The app registration is MultiParcel's own and has no secret, so its ID can stand here for everyone to see:
it only names the program. What it may read is decided by the owner of the mailbox, on Microsoft's page.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import time
from typing import Any

from aiohttp import ClientError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import LocalOAuth2Implementation

from .const import DOMAIN, MAIL_SCOPES, PERSONAL_TENANT

CLIENT_ID = "c9115617-a77c-48d8-a440-816784b5a13e"
SIGN_IN = "microsoft_code"  # stands in the entry where the name of the user's own registration would
BASE = f"https://login.microsoftonline.com/{PERSONAL_TENANT}/oauth2/v2.0"
TIMEOUT = ClientTimeout(total=30)
GRANT = "urn:ietf:params:oauth:grant-type:device_code"


class SignInError(Exception):
    """No sign-in. The text is the key of the message for the user."""


@dataclass(frozen=True)
class SignInCode:
    """What the user types in on Microsoft's page, and what we ask with meanwhile."""

    user_code: str
    url: str
    device_code: str
    interval: float
    expires_in: float


async def _async_post(hass: HomeAssistant, path: str, data: dict[str, str]) -> tuple[int, dict[str, Any]]:
    async with async_get_clientsession(hass).post(
            f"{BASE}/{path}", data={"client_id": CLIENT_ID, **data}, timeout=TIMEOUT) as response:
        body = await response.json(content_type=None)
        return response.status, body if isinstance(body, dict) else {}


async def async_get_code(hass: HomeAssistant) -> SignInCode:
    """Ask Microsoft for a code."""
    try:
        status, body = await _async_post(hass, "devicecode", {"scope": MAIL_SCOPES})
        if status != 200:
            raise SignInError("microsoft_failed")
        return SignInCode(body["user_code"], body["verification_uri"], body["device_code"],
                          float(body.get("interval", 5)), float(body.get("expires_in", 900)))
    except (ClientError, TimeoutError, KeyError, ValueError, TypeError) as err:
        raise SignInError("microsoft_failed") from err


async def async_wait_for_token(hass: HomeAssistant, code: SignInCode) -> dict[str, Any]:
    """Wait until the user has typed in the code. Returns the token."""
    end = time.monotonic() + code.expires_in
    interval = code.interval
    while True:
        await asyncio.sleep(interval)
        try:
            status, body = await _async_post(hass, "token", {"grant_type": GRANT, "device_code": code.device_code})
        except (ClientError, TimeoutError, ValueError):
            status, body = 503, {}
        if status == 200 and body.get("access_token"):
            return {**body, "expires_at": time.time() + int(body.get("expires_in", 3600))}
        error = body.get("error")
        if error == "authorization_declined":
            raise SignInError("microsoft_declined")
        if error == "expired_token" or time.monotonic() >= end:
            raise SignInError("microsoft_expired")
        if error == "slow_down":
            interval += 5
        elif error != "authorization_pending" and status < 500 and status != 429:
            raise SignInError("microsoft_failed")


def renewal(hass: HomeAssistant) -> LocalOAuth2Implementation:
    """What Home Assistant renews the token with."""
    return LocalOAuth2Implementation(hass, DOMAIN, CLIENT_ID, "", f"{BASE}/authorize", f"{BASE}/token")
