"""Takes mails and tracking states, keeps the book, and tells everyone what changed."""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import hashlib
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import UpdateFailed
from homeassistant.util import dt as dt_util

from .ai_extract import async_extract, looks_like_parcel, mentions_parcel
from .book import ParcelBook, deadline_of
from .carriers import (
    NOT_A_PARCEL,
    Carrier,
    carrier_by_code,
    carrier_by_name,
    carrier_claimed,
    carrier_of,
    carriers_for,
    parse_mail,
)
from .const import (
    CONF_AI_ALL_MAIL,
    CONF_AI_ENTITY,
    CONF_COUNTRY,
    CONF_FORWARDERS,
    CONF_SENDERS,
    CONF_SHOW_CODES,
    DATA_WAITING,
    DOMAIN,
    ISSUE_BUDGET,
    ISSUE_FORWARDER,
    ISSUE_SENDER,
    ISSUE_UNREADABLE,
    LOGO_URL,
    SOURCE_MANUAL,
    STATUS_AT_PICKUP_POINT,
    TRACK_URL,
)
from .mailtext import address_of, is_forward, unwrap_forwarded

if TYPE_CHECKING:
    from .coordinator import TrackingCoordinator
    from .sources.graph import GraphMailbox

_LOGGER = logging.getLogger(__name__)

OLDEST_MAIL = timedelta(days=30)
KEEP_SEEN = timedelta(days=31)
SAVE_DELAY = 2
AI_CALLS_PER_DAY = 40
AI_CALLS_UNKNOWN = 20  # of these, so that shops leave some for the couriers
WARN_BEFORE = timedelta(hours=24)
MAX_QUESTIONS = 5  # at the same time: anyone can send mails
MAX_WAITING = 5  # mails kept for one question
KEEP_QUESTIONS = timedelta(days=14)


def trusted_sender(line: str, country: str) -> tuple[str, Carrier] | None:
    """Address and carrier of a line like "GLS: noreply@example.com"."""
    name, colon, rest = line.partition(":")
    carrier = carrier_by_name(name, country)
    address = address_of(rest)
    return (address, carrier) if colon and carrier and carrier.domains and "@" in address else None


class ParcelManager:
    """One per config entry."""

    coordinator: TrackingCoordinator | None = None
    mailbox: GraphMailbox | None = None

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.book = ParcelBook()
        self.to_archive: list[str] = []
        self.graph_since: str | None = None  # up to when the Microsoft mailbox is read
        self._seen: dict[str, str] = {}  # hash of a mail: when it was handled
        self._ai_calls: list[str] = []
        self._reading: set[str] = set()  # mails that are being handled right now
        self.questions: dict[str, dict[str, str]] = {}  # what we have asked about unknown addresses
        self._refused: list[str] = []
        # their mails: never stored, but a reload must not lose them
        self._waiting: dict[str, dict[str, dict[str, Any]]] = hass.data.setdefault(DATA_WAITING, {})
        self._closed = False
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN)
        self._listeners: list[Callable[[], None]] = []
        self._event_listeners: list[Callable[[str, dict[str, Any]], None]] = []

    @property
    def country(self) -> str:
        """Whose carriers to know."""
        return self.entry.options.get(CONF_COUNTRY) or self.hass.config.country or ""

    async def async_start(self) -> None:
        """Load what is stored and start the hourly tidying."""
        stored = await self._store.async_load() or {}
        self.book = ParcelBook(stored.get("parcels"))
        self._seen = stored.get("seen", {})
        self.to_archive = stored.get("to_archive", [])
        self.graph_since = stored.get("graph_since")
        self._ai_calls = stored.get("ai_calls", [])
        self._refused = stored.get("refused", [])
        self.questions = stored.get("questions", {})
        for issue_id in self.questions:
            self._show_question(issue_id)
        self.async_tidy()
        self.entry.async_on_unload(async_track_time_change(self.hass, self._async_hourly, minute=0, second=5))

    @callback
    def _async_hourly(self, _now: datetime) -> None:
        self.async_tidy()
        self._warn_of_deadlines()

    # storage

    def _data(self) -> dict[str, Any]:
        return {"parcels": self.book.as_storage(), "seen": self._seen, "to_archive": self.to_archive,
                "graph_since": self.graph_since, "ai_calls": self._ai_calls,
                "refused": self._refused, "questions": self.questions}

    @callback
    def async_save(self) -> None:
        """Save soon."""
        if self._closed:  # the file belongs to the next manager, or is gone
            return
        self._store.async_delay_save(self._data, SAVE_DELAY)

    async def async_save_now(self) -> None:
        """Save at once."""
        await self._store.async_save(self._data())

    async def async_close(self) -> None:
        """The entry unloads. What is still under way must not touch anything afterwards."""
        self._closed = True
        await self.async_save_now()

    def _successor(self) -> ParcelManager | None:
        """Who takes over what this one has still been reading during a reload."""
        if not self._closed:
            return self
        new = self.entry.runtime_data if self.entry.state is ConfigEntryState.LOADED else None
        return new if isinstance(new, ParcelManager) and new is not self else None

    # listeners

    @callback
    def async_add_listener(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call this whenever the parcels change."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def async_add_event_listener(self, heard: Callable[[str, dict[str, Any]], None]) -> CALLBACK_TYPE:
        """Call this for every change the user may want to know about."""
        self._event_listeners.append(heard)
        return lambda: self._event_listeners.remove(heard)

    @callback
    def async_updated(self) -> None:
        """The book has changed."""
        self.async_save()
        for update in list(self._listeners):
            update()

    # parcels

    def _public(self, parcel: dict[str, Any]) -> dict[str, Any]:
        carrier = carriers_for(self.country).get(parcel["carrier_key"])
        url = carrier.track_url.replace("{id}", parcel["barcode"]) if carrier and carrier.track_url else None
        if not url and parcel.get("source") == SOURCE_MANUAL:
            url = TRACK_URL.replace("{id}", parcel["barcode"])
        code = (carrier.seventeentrack or carrier.logo) if carrier else self.book.parcels.get(parcel["barcode"], {}).get("carrier_code")
        return {**parcel, "url": url, "carrier_logo": LOGO_URL.format(code=code) if code else None}

    def parcels(self) -> list[dict[str, Any]]:
        """What everyone may see of the parcels."""
        show_codes = self.entry.options.get(CONF_SHOW_CODES, False)
        return [self._public(p) for p in self.book.items(dt_util.now(), show_codes)]

    def _parcel(self, barcode: str) -> dict[str, Any]:
        return next((p for p in self.parcels() if p["barcode"] == barcode), {"barcode": barcode})

    @callback
    def async_learn_carrier(self, barcode: str, code: int) -> bool:
        """17TRACK has found out who carries a parcel that was added without a carrier."""
        parcel = self.book.parcels.get(barcode)
        if (not code or parcel is None or parcel.get("source") != SOURCE_MANUAL or parcel["carrier_key"] != "other"
                or parcel.get("carrier_code") == code):
            return False
        parcel["carrier_code"] = code
        if carrier := carrier_by_code(code, self.country):
            parcel["carrier_key"], parcel["carrier"] = carrier.key, carrier.name
        return True

    @callback
    def async_mark_received(self, barcode: str) -> bool:
        """The user has the parcel."""
        if not self.book.mark_received(barcode, dt_util.now()):
            return False
        self._archive_later(barcode, self.book.parcels[barcode])
        self.async_updated()
        return True

    @callback
    def async_bring_back(self, barcode: str) -> bool:
        """The user has ticked it off by mistake."""
        if not self.book.bring_back(barcode, dt_util.now()):
            return False
        if barcode in self.to_archive:
            self.to_archive.remove(barcode)
        self.async_updated()
        if self.coordinator:
            self.hass.async_create_task(self.coordinator.async_request_refresh())
        return True

    def _archive_later(self, barcode: str, parcel: dict[str, Any]) -> None:
        # a parcel that the user has added to 17TRACK is not ours to archive
        if parcel.get("ours") and barcode not in self.to_archive:
            self.to_archive.append(barcode)
            parcel["ours"] = False

    @callback
    def async_tidy(self) -> None:
        """Forget what is over."""
        now = dt_util.now()
        before = dict(self.book.parcels)
        for barcode in self.book.prune(now):
            self._archive_later(barcode, before[barcode])
        for issue_id, question in list(self.questions.items()):
            if now - datetime.fromisoformat(question["at"]) > KEEP_QUESTIONS:
                del self.questions[issue_id]
                self._waiting.pop(issue_id, None)
                ir.async_delete_issue(self.hass, DOMAIN, issue_id)
        limit = (now - KEEP_SEEN).isoformat()
        self._seen = {key: when for key, when in self._seen.items() if when > limit}
        self.async_updated()

    def _warn_of_deadlines(self) -> None:
        now = dt_util.now()
        for parcel in self.book.parcels.values():
            if parcel["hidden"] or parcel.get("warned") or parcel["status"] != STATUS_AT_PICKUP_POINT:
                continue
            deadline = deadline_of(parcel, now)
            if deadline and now < deadline <= now + WARN_BEFORE:
                parcel["warned"] = True
                self.async_fire(parcel, parcel, ["pickup_deadline_soon"])
                self.async_save()

    # mails

    @property
    def reads_all_mail(self) -> bool:
        """Whether the user lets the AI look at mails of unknown senders too."""
        options = self.entry.options
        return bool(options.get(CONF_AI_ENTITY) and options.get(CONF_AI_ALL_MAIL))

    @property
    def forwarders(self) -> set[str]:
        """Addresses the user forwards mails from."""
        return {address_of(a) for a in self.entry.options.get(CONF_FORWARDERS, [])}

    def _carrier_of(self, sender: str) -> Carrier | None:
        """Who has sent it, as far as that is certain or the user has said so."""
        lines = (trusted_sender(line, self.country) for line in self.entry.options.get(CONF_SENDERS, []))
        return carrier_of(sender, self.country) or dict(filter(None, lines)).get(address_of(sender))

    def wants(self, sender: str, subject: str, name: str = "", preview: str = "") -> bool:
        """Whether the body of this mail is worth fetching."""
        address = address_of(sender)
        if self._carrier_of(sender) or address in self.forwarders:
            return True
        if address in self._refused:
            return False
        return bool(is_forward(subject) or carrier_claimed(name, sender, self.country)
                    or (self.reads_all_mail and mentions_parcel(f"{subject}\n{preview}")))

    @staticmethod
    def _key(sender: str, subject: str, when: datetime, mailbox: str) -> str:
        stamp = dt_util.as_utc(when).isoformat()
        return hashlib.sha256(f"{address_of(sender)}|{subject}|{stamp}|{mailbox}".encode()).hexdigest()[:24]

    def has_seen(self, sender: str, subject: str, when: datetime, mailbox: str) -> bool:
        """Whether this mail has been handled."""
        return self._key(sender, subject, when, mailbox) in self._seen

    async def async_process(
        self, sender: str, subject: str, text: str, when: datetime, mailbox: str, *,
        notify: bool = True, again: bool = False, ask_ai_always: bool = False, name: str = "",
    ) -> bool:
        """Handle one mail. The text is plain text. Returns whether a parcel has changed.

        ask_ai_always: the source passes on every mail, so the "all mail" option applies to it.
        """
        now = dt_util.now()
        if now - when > OLDEST_MAIL:
            return False
        key = self._key(sender, subject, when, mailbox)
        if key in self._reading or (key in self._seen and not again):
            return False

        mail = {"sender": sender, "subject": subject, "text": text, "when": when, "mailbox": mailbox,
                "notify": notify, "again": again, "ask_ai_always": ask_ai_always, "name": name}
        if is_forward(subject):
            original = unwrap_forwarded(subject, text)
            if address_of(sender) in self.forwarders:
                sender, subject = original or (sender, subject)
                name = ""
            elif self._carrier_of(sender) is None:
                # anyone could have made this mail up, whether or not it says who has written it
                if original and (carrier := self._carrier_of(original[0])):
                    self._ask(ISSUE_FORWARDER, address_of(sender), carrier, key, mail)
                return False
        if carrier := self._carrier_of(sender):
            if carrier_of(sender, self.country) is None:
                sender = f"noreply@{carrier.domains[0]}"  # from here on it is a mail like any other of this carrier
        elif (claimed := carrier_claimed(name, sender, self.country)) and looks_like_parcel(subject, text):
            self._ask(ISSUE_SENDER, address_of(sender), claimed, key, mail)  # couriers are what fraudsters pose as
            return False

        self._reading.add(key)
        try:
            update = await self._async_read(sender, subject, text, dt_util.as_local(when), ask_ai_always)
        finally:
            self._reading.discard(key)
        manager = self._successor()  # the entry can have been reloaded while the AI was thinking
        if manager is None:
            return False
        manager.async_remember(key)
        return bool(update) and manager.async_apply({**update, "mailbox": mailbox}, when, notify)

    @callback
    def async_remember(self, key: str) -> None:
        """This mail is done."""
        self._seen[key] = dt_util.now().isoformat()
        self.async_save()

    async def _async_read(
        self, sender: str, subject: str, text: str, when: datetime, ask_ai_always: bool
    ) -> dict[str, Any] | None:
        """What the mail says, from a rule or else from the AI."""
        try:
            carrier, update = parse_mail(sender, subject, text, when, self.country) or (None, None)
        except Exception as err:  # noqa: BLE001 - a mail that nobody has foreseen must not stop the others
            _LOGGER.warning("A rule failed on a mail: %s", type(err).__name__)
            carrier, update = carrier_of(sender, self.country), None
        if update is None and (carrier or (ask_ai_always and self.reads_all_mail)) and looks_like_parcel(subject, text):
            update = await self._async_ask_ai(sender, subject, text, when, AI_CALLS_PER_DAY if carrier else AI_CALLS_UNKNOWN)
            if update is None and carrier and not self._closed:
                self._tell_unreadable(carrier, when)
        if update and update["carrier_key"] == "other" and carrier:
            update = {**update, "carrier_key": carrier.key, "carrier": carrier.name}
        return update

    async def _async_ask_ai(
        self, sender: str, subject: str, text: str, when: datetime, most: int
    ) -> dict[str, Any] | None:
        entity_id = self.entry.options.get(CONF_AI_ENTITY)
        if not entity_id:
            return None
        now = dt_util.utcnow()
        limit = (now - timedelta(days=1)).isoformat()
        self._ai_calls = [call for call in self._ai_calls if call > limit]
        if len(self._ai_calls) >= most:
            ir.async_create_issue(
                self.hass, DOMAIN, ISSUE_BUDGET, is_fixable=False, severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_BUDGET, translation_placeholders={"limit": str(most)},
            )
            return NOT_A_PARCEL  # nobody has read it, so there is nothing to say about this mail
        ir.async_delete_issue(self.hass, DOMAIN, ISSUE_BUDGET)
        self._ai_calls.append(now.isoformat())
        return await async_extract(self.hass, entity_id, sender, subject, text, when, self.country)

    def _tell_unreadable(self, carrier: Carrier, when: datetime) -> None:
        ir.async_create_issue(
            self.hass, DOMAIN, f"{ISSUE_UNREADABLE}_{carrier.key}", is_fixable=False,
            severity=ir.IssueSeverity.WARNING, translation_key=ISSUE_UNREADABLE,
            translation_placeholders={"carrier": carrier.name, "time": when.strftime("%Y-%m-%d %H:%M")},
        )

    @callback
    def async_apply(
        self, update: dict[str, Any], when: datetime, notify: bool = True, only_new: bool = False
    ) -> bool:
        """Put an update into the book and tell about it."""
        old = dict(self.book.parcels.get(update["barcode"]) or {})
        if only_new and old:
            return False
        result = self.book.apply_mail(update, dt_util.as_local(when))
        if result is None:
            return False
        parcel, changes = result
        if not old and not notify:
            self.book.parcels[parcel["barcode"]]["quiet"] = True  # old news: 17TRACK need not announce it either
        self.async_updated()
        if notify:
            self.async_fire(old, parcel, changes)
        if "registered" in changes and self.coordinator:
            self.hass.async_create_task(self.coordinator.async_request_refresh())
        return True

    # questions about unknown addresses

    def _ask(self, kind: str, address: str, carrier: Carrier, key: str, mail: dict[str, Any]) -> None:
        """Let the user decide whether this address may tell us about parcels."""
        if address in self._refused:
            return
        issue_id = f"{kind}_{hashlib.sha256(address.encode()).hexdigest()[:12]}"
        if issue_id not in self.questions:
            if len(self.questions) >= MAX_QUESTIONS:
                return
            self.questions[issue_id] = {"kind": kind, "address": address, "carrier": carrier.name,
                                        "at": dt_util.now().isoformat()}
            self._show_question(issue_id)
            self.async_save()
        waiting = self._waiting.setdefault(issue_id, {})
        if len(waiting) < MAX_WAITING:
            waiting[key] = mail

    def _show_question(self, issue_id: str) -> None:
        question = self.questions[issue_id]
        ir.async_create_issue(
            self.hass, DOMAIN, issue_id, is_fixable=True, severity=ir.IssueSeverity.WARNING,
            translation_key=question["kind"],
            translation_placeholders={"address": question["address"], "carrier": question["carrier"]},
        )

    @callback
    def async_answer(self, issue_id: str, trusted: bool) -> None:
        """The user has decided."""
        question = self.questions.pop(issue_id, None)
        mails = self._waiting.pop(issue_id, {})
        if question is None:
            return
        address = question["address"]
        if not trusted:
            self._refused.append(address)
            self.async_save()
            return
        self.async_save()
        forwards = question["kind"] == ISSUE_FORWARDER
        field = CONF_FORWARDERS if forwards else CONF_SENDERS
        line = address if forwards else f"{question['carrier']}: {address}"
        options = self.entry.options
        self.hass.config_entries.async_update_entry(
            self.entry, options={**options, field: [*options.get(field, []), line]})
        self.hass.async_create_task(self._async_read_waiting(list(mails.values())))

    async def _async_read_waiting(self, mails: list[dict[str, Any]]) -> None:
        """What has waited for the answer. After a restart only a Microsoft mailbox can be asked for it again."""
        for mail in mails:
            await self.async_process(**mail)
        if not mails and self.mailbox:
            try:
                await self.mailbox.async_read_old(14)
            except UpdateFailed as err:
                _LOGGER.debug("Could not read the mails again: %s", err)

    # events

    @callback
    def async_fire(self, old: dict[str, Any], parcel: dict[str, Any], changes: list[str]) -> None:
        """Tell what has changed. A delivery is told once, as a delivery."""
        data = self._parcel(parcel["barcode"])
        for change in changes:
            extra: dict[str, Any] = {}
            if change == "status_changed":
                extra = {"old_status": old.get("status"), "new_status": parcel["status"]}
            elif change == "delivery_time_changed":
                if "registered" in changes:
                    continue  # its first window is no change
                extra = {f"{age}_{key}": of.get(key) for key in ("planned_from", "planned_to")
                         for age, of in (("old", old), ("new", parcel))}
            # the recorder keeps what goes over the bus, so the code does not
            public = {key: value for key, value in data.items() if key != "pickup_code"}
            self.hass.bus.async_fire(f"{DOMAIN}_parcel_{change}", {**public, **extra})
            for heard in list(self._event_listeners):
                heard(change, {**data, **extra})
