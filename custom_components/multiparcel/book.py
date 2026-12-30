"""The parcel book: every parcel the integration knows, merged from all its sources."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from .const import (
    RANK,
    STATUS_AT_PICKUP_POINT,
    STATUS_DELIVERED,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_PROBLEM,
)

if TYPE_CHECKING:
    from .tracker import TrackState

KEEP_HIDDEN = timedelta(days=21)  # so a mail that is read again cannot bring a parcel back
KEEP_DELIVERED = timedelta(days=3)
KEEP_UNCHANGED = timedelta(days=21)
KEEP_EXPIRED = timedelta(days=2)  # after the pickup deadline: fetched without a word, or on its way back

# what a mail may set on a parcel besides its status
_MAIL_FIELDS = ("carrier_key", "carrier", "sender", "planned_from", "planned_to", "pickup_point",
                "pickup_code", "pickup_deadline", "cod_amount", "delayed", "source")
_TRACK_FIELDS = ("raw_status", "last_event", "last_event_at", "location")
_INTERNAL = ("hidden", "hidden_at", "created_at", "tracked", "ours", "tries", "warned", "quiet", "carrier_code",
             "guessed", "refuted")


def _rank(status: str) -> int:
    return RANK.index(status) if status in RANK else -1


def _moment(value: Any) -> datetime | None:
    """A stored time with its zone, or None if it is none."""
    try:
        found = datetime.fromisoformat(value)
    except (TypeError, ValueError):
        return None
    return found if found.tzinfo else None


def _sane(parcel: dict[str, Any]) -> dict[str, Any]:
    """Drop times that cannot be read, so that one odd mail cannot stop anything later."""
    parcel = dict(parcel)
    if not (_moment(parcel.get("planned_from")) and _moment(parcel.get("planned_to"))):
        for key in ("planned_from", "planned_to"):
            if key in parcel:
                parcel[key] = None
    if parcel.get("pickup_deadline"):
        try:
            datetime.fromisoformat(parcel["pickup_deadline"])
        except (TypeError, ValueError):
            parcel["pickup_deadline"] = None
    return parcel


def deadline_of(parcel: dict[str, Any], now: datetime) -> datetime | None:
    """When the parcel must be picked up; a deadline without a time is the end of that day."""
    value = parcel.get("pickup_deadline")
    if not value:
        return None
    moment = datetime.fromisoformat(value)
    if len(value) == 10:
        moment = datetime.combine(moment.date(), time(23, 59, 59))
    return moment if moment.tzinfo else moment.replace(tzinfo=now.tzinfo)


def _event_of(parcel: dict[str, Any]) -> list[str | None]:
    """The last event of 17TRACK, to know it again."""
    return [parcel["last_event"], parcel["last_event_at"]]


def _outdates_guess(parcel: dict[str, Any], when: datetime) -> bool:
    """Whether a mail of this time is newer than a pickup that only 17TRACK speaks of."""
    if parcel["status"] != STATUS_AT_PICKUP_POINT or not parcel.get("guessed"):
        return False
    since = _moment(parcel["last_event_at"]) or _moment(parcel["updated_at"])
    return since is None or when >= since


def _is_of_today(state: TrackState, now: datetime, news: bool) -> bool:
    """Whether the event is of today. Without a time, it is when we hear of it."""
    moment = _moment(state.last_event_at)
    return moment.astimezone(now.tzinfo).date() == now.date() if moment else news


class ParcelBook:
    """Parcels by barcode."""

    def __init__(self, parcels: dict[str, dict[str, Any]] | None = None) -> None:
        self.parcels: dict[str, dict[str, Any]] = {k: _sane(v) for k, v in (parcels or {}).items()}

    def as_storage(self) -> dict[str, dict[str, Any]]:
        """What to save."""
        return {k: dict(v) for k, v in self.parcels.items()}

    def apply_mail(self, update: dict[str, Any], when: datetime) -> tuple[dict[str, Any], list[str]] | None:
        """Merge what a mail says. Returns the parcel and what to tell the user, or None if nothing changed."""
        update = _sane(update)
        barcode = update["barcode"]
        stamp = when.isoformat()
        parcel = self.parcels.get(barcode)
        changes: list[str] = []
        changed = False

        if parcel is None:
            parcel = self.parcels[barcode] = {
                "barcode": barcode, "status": update["status"], "planned_from": None, "planned_to": None,
                "pickup": False, "pickup_point": None, "pickup_deadline": None, "sender": None,
                "delivered": False, "delivered_at": None, "mailboxes": [], "hidden": False,
                "raw_status": None, "last_event": None, "last_event_at": None, "location": None,
                "created_at": stamp, "updated_at": stamp,
            }
            changes.append("registered")
            changed = True
        elif parcel["hidden"]:
            return None
        elif update["status"] == STATUS_OUT_FOR_DELIVERY and _outdates_guess(parcel, when):
            parcel["status"] = update["status"]
            parcel["refuted"] = _event_of(parcel)
            changes.append("status_changed")
            changed = True
        elif _rank(update["status"]) > _rank(parcel["status"]):
            parcel["status"] = update["status"]
            if update["status"] != STATUS_DELIVERED:
                changes.append("status_changed")
            changed = True

        if update["status"] == STATUS_AT_PICKUP_POINT or parcel["status"] != STATUS_AT_PICKUP_POINT:
            parcel.pop("guessed", None)
        if parcel["status"] == STATUS_DELIVERED and not parcel["delivered"]:
            parcel["delivered"], parcel["delivered_at"] = True, stamp
            changes.append("delivered")
            changed = True

        window = (parcel["planned_from"], parcel["planned_to"])
        old_code = parcel.get("pickup_code")
        was_delayed = bool(parcel.get("delayed"))
        for key in _MAIL_FIELDS:
            value = update.get(key)
            if value not in (None, "") and parcel.get(key) != value:
                parcel[key] = value
                changed = True
        if parcel["pickup_point"] and not parcel["pickup"]:
            parcel["pickup"] = True
        if (parcel["planned_from"], parcel["planned_to"]) != window:
            changes.append("delivery_time_changed")
        if parcel.get("delayed") and not was_delayed:
            changes.append("delayed")
        # 17TRACK can be quicker than the mail, but only the mail has the code
        if parcel["status"] == STATUS_AT_PICKUP_POINT and parcel.get("pickup_code") != old_code and not changes:
            changes.append("pickup_code_received")

        mailbox = update.get("mailbox")
        if mailbox and mailbox not in parcel["mailboxes"]:
            parcel["mailboxes"].append(mailbox)
            changed = True

        if not changed:
            return None
        parcel["updated_at"] = stamp
        return dict(parcel), changes

    def apply_tracking(self, state: TrackState, when: datetime) -> tuple[dict[str, Any], list[str]] | None:
        """Merge what 17TRACK says. It never takes back what a mail has told.

        A pickup that only 17TRACK speaks of is a guess: it can mean that the courier is on the way.
        """
        parcel = self.parcels.get(state.barcode)
        if parcel is None or parcel["hidden"]:
            return None
        changes: list[str] = []
        changed = False
        for key in _TRACK_FIELDS:
            value = getattr(state, key) or None
            if parcel.get(key) != value:
                parcel[key] = value
                changed = True

        old, new = parcel["status"], state.status
        if new == STATUS_PROBLEM:
            # an old "undelivered" stays on the page while the courier is already trying again
            moves = changed and old not in (STATUS_PROBLEM, STATUS_AT_PICKUP_POINT, STATUS_DELIVERED)
        else:
            if new == STATUS_OUT_FOR_DELIVERY and not _is_of_today(state, when, changed):
                new = STATUS_IN_TRANSIT
            moves = _rank(new) > _rank(old)  # a problem has no rank, so whatever comes next ends it
            if new == STATUS_AT_PICKUP_POINT and parcel.get("refuted") == _event_of(parcel):
                moves = False
            elif new == STATUS_OUT_FOR_DELIVERY and old == STATUS_AT_PICKUP_POINT and parcel.get("guessed"):
                moves = True
        if moves:
            parcel["status"] = new
            changed = True
            parcel.pop("guessed", None)
            if new == STATUS_AT_PICKUP_POINT:
                parcel["guessed"] = True
            if new == STATUS_DELIVERED:
                parcel["delivered"] = True
                # some couriers tell no time; if we have not been watching, we do not know it either
                parcel["delivered_at"] = state.last_event_at or (None if parcel.get("quiet") else when.isoformat())
                changes.append("delivered")
            else:
                changes.append("status_changed")
        if not changed:
            return None
        parcel["updated_at"] = when.isoformat()
        return dict(parcel), changes

    def mark_received(self, barcode: str, now: datetime) -> bool:
        """The user has the parcel: hide it."""
        parcel = self.parcels.get(barcode)
        if parcel is None or parcel["hidden"]:
            return False
        parcel["hidden"], parcel["hidden_at"] = True, now.isoformat()
        return True

    def bring_back(self, barcode: str, now: datetime) -> bool:
        """The user has not got it after all."""
        parcel = self.parcels.get(barcode)
        if parcel is None or not parcel["hidden"]:
            return False
        parcel["hidden"] = False
        parcel["updated_at"] = now.isoformat()
        for key in ("hidden_at", "tracked", "tries"):  # it is in the archive of 17TRACK by now
            parcel.pop(key, None)
        return True

    def prune(self, now: datetime) -> list[str]:
        """Forget what is over, and take yesterday's 'out for delivery' back. Returns the removed barcodes."""
        removed: list[str] = []
        for barcode, parcel in list(self.parcels.items()):
            if parcel["hidden"]:
                gone = now - datetime.fromisoformat(parcel["hidden_at"]) > KEEP_HIDDEN
            elif parcel["delivered"]:
                gone = now - datetime.fromisoformat(parcel["delivered_at"] or parcel["updated_at"]) > KEEP_DELIVERED
            elif parcel["status"] == STATUS_AT_PICKUP_POINT and (deadline := deadline_of(parcel, now)):
                gone = now - deadline > KEEP_EXPIRED
            else:
                gone = now - datetime.fromisoformat(parcel["updated_at"]) > KEEP_UNCHANGED
            if gone:
                del self.parcels[barcode]
                removed.append(barcode)
                continue
            out = parcel["status"] == STATUS_OUT_FOR_DELIVERY
            day = parcel["planned_to"] or (parcel["updated_at"] if out else None)
            if day and datetime.fromisoformat(day).astimezone(now.tzinfo).date() < now.date():
                if out:
                    parcel["status"] = STATUS_IN_TRANSIT
                parcel["planned_from"] = parcel["planned_to"] = None
                parcel.pop("delayed", None)
        return removed

    def items(self, now: datetime, show_codes: bool = False) -> list[dict[str, Any]]:
        """Visible parcels: the soonest window first, then the most recently changed."""
        hide = set(_INTERNAL) | (set() if show_codes else {"pickup_code"})
        visible = [dict(p) for p in self.parcels.values() if not p["hidden"]]
        for parcel in visible:
            if parcel["status"] in (STATUS_AT_PICKUP_POINT, STATUS_DELIVERED):
                parcel["planned_from"] = parcel["planned_to"] = None
        visible.sort(key=lambda p: p["updated_at"], reverse=True)
        visible.sort(key=lambda p: p["planned_from"] or "9999")
        return [{k: v for k, v in p.items() if k not in hide} for p in visible]
