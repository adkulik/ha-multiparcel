"""Setting up MultiParcel."""
from __future__ import annotations

import asyncio
from collections.abc import Mapping
import base64
import json
import logging
from typing import Any

from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, ConfigEntry, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import AbstractOAuth2FlowHandler
from homeassistant.helpers.selector import (
    BooleanSelector,
    CountrySelector,
    EntitySelector,
    EntitySelectorConfig,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)
import voluptuous as vol

from .const import (
    CONF_AI_ALL_MAIL,
    CONF_AI_ENTITY,
    CONF_COUNTRY,
    CONF_FORWARDERS,
    CONF_IMAP_ENTRIES,
    CONF_MAILBOX,
    CONF_SENDERS,
    CONF_SHOW_CODES,
    CONF_TENANT,
    CONF_TRACK_EMAIL,
    CONF_TRACK_PASSWORD,
    DATA_TENANT,
    DOMAIN,
    MAIL_SCOPES,
    PERSONAL_TENANT,
)
from .manager import trusted_sender
from .microsoft import SIGN_IN, SignInCode, SignInError, async_get_code, async_wait_for_token
from .tracker import SeventeenTrack, TrackerAuthError, TrackerError

_LOGGER = logging.getLogger(__name__)

TRACKING_SCHEMA = vol.Schema({
    vol.Required(CONF_TRACK_EMAIL): TextSelector(TextSelectorConfig(type=TextSelectorType.EMAIL)),
    vol.Required(CONF_TRACK_PASSWORD): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
})


def _imap_selector(hass: HomeAssistant) -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(multiple=True, options=[
        SelectOptionDict(value=e.entry_id, label=e.title) for e in hass.config_entries.async_entries("imap")]))


def _options_schema(hass: HomeAssistant) -> dict[Any, Any]:
    country = vol.Required(CONF_COUNTRY, default=hass.config.country) if hass.config.country else vol.Required(CONF_COUNTRY)
    return {
        country: CountrySelector(),
        vol.Optional(CONF_FORWARDERS, default=[]): TextSelector(TextSelectorConfig(multiple=True)),
        vol.Optional(CONF_AI_ENTITY): EntitySelector(EntitySelectorConfig(domain="ai_task")),
        vol.Optional(CONF_AI_ALL_MAIL, default=False): BooleanSelector(),
        vol.Optional(CONF_SHOW_CODES, default=False): BooleanSelector(),
    }


def _address_in(token: dict[str, Any]) -> str:
    """Whose mailbox it is, only to show it: the token comes straight from Microsoft and is not used as proof."""
    try:
        payload = token["id_token"].split(".")[1]
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        return str(claims.get("email") or claims.get("preferred_username") or "")
    except (KeyError, IndexError, ValueError, AttributeError):
        return ""


class MultiParcelConfigFlow(AbstractOAuth2FlowHandler, domain=DOMAIN):
    """Mail source, then the 17TRACK account, then the options."""

    DOMAIN = DOMAIN
    VERSION = 1

    def __init__(self) -> None:
        super().__init__()
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}
        self._by_hand = False
        self._code: SignInCode | None = None
        self._waiting: asyncio.Task[dict[str, Any]] | None = None

    @property
    def logger(self) -> logging.Logger:
        return _LOGGER

    @property
    def extra_authorize_data(self) -> dict[str, Any]:
        return {"scope": MAIL_SCOPES, "prompt": "select_account"}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MultiParcelOptionsFlow()

    # where the mails come from

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="user", menu_options=["imap", "microsoft_personal", "microsoft_work", "by_hand"])

    async def async_step_imap(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if not self.hass.config_entries.async_entries("imap"):
            return self.async_abort(reason="no_imap")
        if user_input is not None:
            self._options[CONF_IMAP_ENTRIES] = user_input[CONF_IMAP_ENTRIES]
            return await self.async_step_tracking()
        return self.async_show_form(step_id="imap", data_schema=vol.Schema(
            {vol.Required(CONF_IMAP_ENTRIES): _imap_selector(self.hass)}))

    async def async_step_by_hand(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._by_hand = True
        return await self.async_step_tracking()

    async def async_step_microsoft_personal(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        try:
            self._code = await async_get_code(self.hass)
        except SignInError as err:
            return self.async_abort(reason=str(err))
        self._waiting = self.hass.async_create_task(async_wait_for_token(self.hass, self._code))
        return await self.async_step_microsoft_code()

    async def async_step_microsoft_code(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the code until it has been typed in on Microsoft's page."""
        assert self._code and self._waiting
        if self._waiting.done():
            return self.async_show_progress_done(next_step_id="microsoft_signed_in")
        return self.async_show_progress(
            step_id="microsoft_code", progress_action="microsoft_code", progress_task=self._waiting,
            description_placeholders={"url": self._code.url, "code": self._code.user_code})

    async def async_step_microsoft_signed_in(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        assert self._waiting
        try:
            token = await self._waiting
        except SignInError as err:
            return self.async_abort(reason=str(err))
        self._data[CONF_TENANT] = PERSONAL_TENANT
        return await self.async_oauth_create_entry({"auth_implementation": SIGN_IN, "token": token})

    async def async_step_microsoft_work(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            tenant = user_input[CONF_TENANT].strip()
            if tenant and all(c.isalnum() or c in ".-" for c in tenant):
                return await self._async_microsoft(tenant)
            errors[CONF_TENANT] = "invalid_tenant"
        return self.async_show_form(
            step_id="microsoft_work", data_schema=vol.Schema({vol.Required(CONF_TENANT): str}), errors=errors)

    async def _async_microsoft(self, tenant: str) -> ConfigFlowResult:
        self._data[CONF_TENANT] = tenant
        self.hass.data[DATA_TENANT] = tenant
        return await self.async_step_pick_implementation()

    async def async_oauth_create_entry(self, data: dict[str, Any]) -> ConfigFlowResult:
        """Microsoft has let us in."""
        self._data.update(data)
        if address := _address_in(data.get("token", {})):
            self._data[CONF_MAILBOX] = address
        if self.source == SOURCE_REAUTH:
            return self._async_done(self._get_reauth_entry(), self._data, "reauth_successful")
        if self.source == SOURCE_RECONFIGURE:
            return self._async_done(self._get_reconfigure_entry(), self._data, "reconfigure_successful")
        return await self.async_step_tracking()

    @callback
    def _async_done(self, entry: ConfigEntry, changes: dict[str, Any], reason: str) -> ConfigFlowResult:
        self.hass.config_entries.async_update_entry(entry, data={**entry.data, **changes})
        self.hass.config_entries.async_schedule_reload(entry.entry_id)
        return self.async_abort(reason=reason)

    # 17TRACK

    async def _async_check_account(self, user_input: dict[str, Any]) -> dict[str, str]:
        tracker = SeventeenTrack(
            async_create_clientsession(self.hass), user_input[CONF_TRACK_EMAIL], user_input[CONF_TRACK_PASSWORD])
        try:
            await tracker.async_login()
        except TrackerAuthError:
            return {"base": "invalid_auth"}
        except TrackerError:
            return {"base": "cannot_connect"}
        return {}

    def _tracking_form(self, step: str, user_input: Mapping[str, Any], errors: dict[str, str]) -> ConfigFlowResult:
        known = {CONF_TRACK_EMAIL: user_input.get(CONF_TRACK_EMAIL)}
        return self.async_show_form(
            step_id=step, data_schema=self.add_suggested_values_to_schema(TRACKING_SCHEMA, known), errors=errors)

    async def async_step_tracking(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._async_check_account(user_input)):
            self._data.update(user_input)
            return await self.async_step_options()
        return self._tracking_form("tracking", user_input or {}, errors)

    async def async_step_options(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="MultiParcel", data=self._data, options={CONF_IMAP_ENTRIES: [], **self._options, **user_input})
        schema = _options_schema(self.hass)
        if self._by_hand:  # the rest is about mails
            schema = {key: field for key, field in schema.items() if key == CONF_COUNTRY}
        return self.async_show_form(step_id="options", data_schema=vol.Schema(schema))

    # later

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        # Home Assistant itself starts one without a word when Microsoft refuses the token
        reason = entry_data.get("reauth")
        if reason == "microsoft" or (reason is None and "token" in entry_data):
            return await self.async_step_reauth_microsoft()
        return await self.async_step_reauth_tracking()

    async def async_step_reauth_microsoft(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="reauth_microsoft")
        data = self._get_reauth_entry().data
        if data.get("auth_implementation") == SIGN_IN:
            return await self.async_step_microsoft_personal()
        return await self._async_microsoft(data.get(CONF_TENANT, PERSONAL_TENANT))

    async def async_step_reauth_tracking(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None and not (errors := await self._async_check_account(user_input)):
            return self._async_done(entry, user_input, "reauth_successful")
        return self._tracking_form("reauth_tracking", user_input or entry.data, errors)

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        return self.async_show_menu(step_id="reconfigure", menu_options=["microsoft_personal", "microsoft_work"])


class MultiParcelOptionsFlow(OptionsFlow):
    """Everything that can change without signing in again."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            country = user_input[CONF_COUNTRY]
            if all(trusted_sender(line, country) for line in user_input.get(CONF_SENDERS, [])):
                return self.async_create_entry(data=user_input)
            errors[CONF_SENDERS] = "invalid_sender"
        schema = vol.Schema({
            vol.Optional(CONF_IMAP_ENTRIES, default=[]): _imap_selector(self.hass), **_options_schema(self.hass),
            vol.Optional(CONF_SENDERS, default=[]): TextSelector(TextSelectorConfig(multiple=True))})
        # a mailbox that has been deleted since then would make the form refuse every answer
        known = {e.entry_id for e in self.hass.config_entries.async_entries("imap")}
        current = {**self.config_entry.options, **(user_input or {})}
        current[CONF_IMAP_ENTRIES] = [i for i in current.get(CONF_IMAP_ENTRIES, []) if i in known]
        return self.async_show_form(
            step_id="init", data_schema=self.add_suggested_values_to_schema(schema, current), errors=errors)
