"""Mails from Microsoft 365 and Outlook.com, through Microsoft Graph. Reads only."""
from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any
from urllib.parse import quote

from aiohttp import ClientError, ClientResponseError
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.config_entry_oauth2_flow import OAuth2Session
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from ..const import CONF_MAILBOX, DOMAIN
from ..mailtext import html_to_text
from ..manager import ParcelManager

_LOGGER = logging.getLogger(__name__)

GRAPH = "https://graph.microsoft.com/v1.0/me/"
INTERVAL = timedelta(minutes=2)
OVERLAP = timedelta(minutes=10)  # mails do not always show up in the order of their time
FIRST_READ = timedelta(days=14)
SKIPPED_FOLDERS = ("junkemail", "sentitems", "drafts")
MAX_PAGES = 40


class GraphMailbox(DataUpdateCoordinator[None]):
    """Looks for new mails every two minutes."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, manager: ParcelManager, session: OAuth2Session) -> None:
        super().__init__(hass, _LOGGER, name=f"{DOMAIN} mailbox", config_entry=entry, update_interval=INTERVAL)
        self._address: str = entry.data.get(CONF_MAILBOX, "")
        self.manager = manager
        self._entry = entry
        self._session = session
        self._skip: set[str] | None = None

    async def _get(self, path: str) -> dict[str, Any]:
        url = path if path.startswith("https://graph.microsoft.com/") else GRAPH + path
        try:
            response = await self._session.async_request("get", url)
            status = response.status
            if status == 200:
                return await response.json()
        except ClientResponseError as err:  # the token could not be renewed
            status = 401 if err.status in (400, 401) else err.status
        except (ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Microsoft did not answer: {type(err).__name__}") from err
        if status in (401, 403):
            self._entry.async_start_reauth(self.hass, data={"reauth": "microsoft"})
        raise UpdateFailed(f"Microsoft answered with {status}")

    async def _async_update_data(self) -> None:
        now = dt_util.utcnow()
        since = self.manager.graph_since
        start = datetime.fromisoformat(since) - OVERLAP if since else now - FIRST_READ
        # the first read is about old news: list it, but do not announce it
        await self._async_read(start, notify=since is not None)
        if since is None:
            self.manager.async_tidy()  # what was "today" in an old mail is over
        self.manager.graph_since = now.isoformat()
        self.manager.async_save()

    async def async_read_old(self, days: int) -> int:
        """Read the mails of the last days again. Returns how many were read."""
        count = await self._async_read(dt_util.utcnow() - timedelta(days=days), notify=False, again=True)
        self.manager.async_tidy()
        return count

    async def _async_read(self, start: datetime, *, notify: bool, again: bool = False) -> int:
        if self._skip is None:
            self._skip = {(await self._get(f"mailFolders/{name}?$select=id"))["id"] for name in SKIPPED_FOLDERS}
        query = quote(f"receivedDateTime ge {start.strftime('%Y-%m-%dT%H:%M:%SZ')}", safe=":")
        page: str | None = (
            f"messages?$filter={query}&$orderby=receivedDateTime"
            "&$select=id,from,subject,receivedDateTime,parentFolderId,bodyPreview&$top=100"
        )
        count = 0
        for _ in range(MAX_PAGES):
            data = await self._get(page)
            for message in data.get("value", []):
                count += await self._async_message(message, notify, again)
            if not (page := data.get("@odata.nextLink")):
                break
        return count

    async def _async_message(self, message: dict[str, Any], notify: bool, again: bool) -> bool:
        author = (message.get("from") or {}).get("emailAddress") or {}
        sender, name = author.get("address") or "", author.get("name") or ""
        subject = message.get("subject") or ""
        when = dt_util.parse_datetime(message.get("receivedDateTime") or "")
        if (when is None or message.get("parentFolderId") in (self._skip or ()) or not self.manager.wants(
                    sender, subject, name, message.get("bodyPreview") or "")
                or (not again and self.manager.has_seen(sender, subject, when, self._address))):
            return False
        body = (await self._get(f"messages/{quote(message['id'], safe='')}?$select=body")).get("body") or {}
        await self.manager.async_process(
            sender, subject, html_to_text(body.get("content") or ""), when, self._address,
            notify=notify, again=again, ask_ai_always=True, name=name,
        )
        return True
