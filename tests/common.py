"""Helpers shared by the tests."""
from datetime import timedelta
from pathlib import Path

from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "multiparcel"
GLS = "GLS Hungary <noreply@gls-hungary.com>"
FOX = "FOXPOST <no-reply@foxpost.hu>"


def mail(name: str) -> tuple[str, str]:
    subject, _, text = (Path(__file__).parent / "mails" / name).read_text(encoding="utf-8").partition("\n\n")
    return subject, text


def make_entry(options: dict | None = None, data: dict | None = None) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        data={"track_email": "en@pelda.hu", "track_password": "titok", **(data or {})},
        options={"country": "HU", "imap_entries": [], **(options or {})},
    )


def now():
    return dt_util.now()


def ago(**kwargs):
    return dt_util.now() - timedelta(**kwargs)
