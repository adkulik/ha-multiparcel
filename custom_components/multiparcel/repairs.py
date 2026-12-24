"""Questions that the user answers with a click."""
from __future__ import annotations

from typing import Any

from homeassistant.components.repairs import RepairsFlow, RepairsFlowResult
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN


class AddressFlow(RepairsFlow):
    """May this address tell us about parcels?"""

    def __init__(self, question: str) -> None:
        self._question = question

    async def async_step_init(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        issue = ir.async_get(self.hass).async_get_issue(DOMAIN, self._question)
        return self.async_show_menu(
            step_id="init", menu_options=["yes", "no"],
            description_placeholders=issue.translation_placeholders if issue else None)

    async def async_step_yes(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        return self._answer(True)

    async def async_step_no(self, user_input: dict[str, str] | None = None) -> RepairsFlowResult:
        return self._answer(False)

    def _answer(self, trusted: bool) -> RepairsFlowResult:
        for entry in self.hass.config_entries.async_entries(DOMAIN):
            if entry.state is ConfigEntryState.LOADED:
                entry.runtime_data.async_answer(self._question, trusted)
                return self.async_create_entry(data={})
        return self.async_abort(reason="not_loaded")


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None) -> RepairsFlow:
    """Every issue that can be fixed is such a question."""
    return AddressFlow(issue_id)
