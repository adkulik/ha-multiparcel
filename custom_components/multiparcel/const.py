"""Constants for MultiParcel."""
from __future__ import annotations

DOMAIN = "multiparcel"
LOGO_URL = "https://res.17track.net/asset/carrier/logo/120x120/{code}.png"
CARD_URL = f"/{DOMAIN}/multiparcel-card.js"

STATUS_REGISTERED = "registered"
STATUS_IN_TRANSIT = "in_transit"
STATUS_OUT_FOR_DELIVERY = "out_for_delivery"
STATUS_AT_PICKUP_POINT = "at_pickup_point"
STATUS_DELIVERED = "delivered"
STATUS_RETURNING = "returning"
STATUS_PROBLEM = "problem"
STATUS_UNKNOWN = "unknown"

# A parcel only moves forward along this line.
RANK = (
    STATUS_REGISTERED,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_AT_PICKUP_POINT,
    STATUS_DELIVERED,
)

CONF_TRACK_EMAIL = "track_email"
CONF_TRACK_PASSWORD = "track_password"
CONF_IMAP_ENTRIES = "imap_entries"
CONF_FORWARDERS = "forwarders"
CONF_SENDERS = "trusted_senders"  # as "GLS: noreply@example.com"
CONF_COUNTRY = "country"
CONF_SHOW_CODES = "show_codes"

ISSUE_FORWARDER = "unknown_forwarder"
ISSUE_SENDER = "unknown_sender"
ISSUE_BUDGET = "ai_budget_exhausted"
ISSUE_UNREADABLE = "unreadable_parcel_mail"
ISSUE_NOT_TRACKED = "not_tracked"

CONF_AI_ENTITY = "ai_task_entity"
CONF_AI_ALL_MAIL = "ai_all_mail"
CONF_TENANT = "tenant"
CONF_MAILBOX = "mailbox"
PERSONAL_TENANT = "consumers"  # what Microsoft calls the home of personal accounts
MAIL_SCOPES = "openid profile offline_access https://graph.microsoft.com/Mail.Read"
DATA_TENANT = f"{DOMAIN}_tenant"
DATA_WAITING = f"{DOMAIN}_waiting"

SOURCE_TEST = "test"
SOURCE_MANUAL = "manual"
TRACK_URL = "https://t.17track.net/en#nums={id}"
