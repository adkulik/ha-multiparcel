"""Hungarian carriers and the rules that read their mails."""
from __future__ import annotations

from datetime import datetime
import re
from typing import Any

from ..const import (
    STATUS_AT_PICKUP_POINT,
    STATUS_DELIVERED,
    STATUS_IN_TRANSIT,
    STATUS_OUT_FOR_DELIVERY,
    STATUS_REGISTERED,
)
from . import NOT_A_PARCEL, Carrier
from ._fields import (
    after,
    amount,
    compact,
    day_window,
    deadline_without_year,
    iso_day,
    moment,
    two_lines_after,
    whole_day,
)

_WINDOW = r"(\d{1,2}:\d{2})\s*[-–]\s*(\d{1,2}:\d{2})"
_MONTHS = ("jan", "feb", "már", "ápr", "máj", "jún", "júl", "aug", "sze", "okt", "nov", "dec")

# The sender of a mail about a parcel the user has sent out. Outgoing parcels are not followed.
_GLS_OUTGOING = re.compile(r"általad feladott|kedves feladó|sikeres megrendelés", re.I)
_GLS_LOCKER = re.compile(r"(\d{8,12}) számú csomag GLS Automatába helyez", re.I)
_GLS_INFO = re.compile(r"Feladó:\s*\n(.+?)\s+Csomagszám:\s*\n(\d{8,12})")
_GLS_COURIER = re.compile(r"(\d{8,12}) csomagszámon csomagot adtak fel")


def _gls(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    if _GLS_OUTGOING.search(subject) or _GLS_OUTGOING.search(text) or subject.startswith("Dinamikus"):
        return NOT_A_PARCEL
    if found := _GLS_LOCKER.search(subject):
        return compact({
            "barcode": found.group(1),
            "status": STATUS_AT_PICKUP_POINT,
            "sender": after("Feladó", text),
            "pickup_point": two_lines_after("GLS Automata", text),
            "pickup_code": after("Nyitókód", text),
            "pickup_deadline": iso_day(after("Átvételi határidő", text)),
        })
    if found := _GLS_INFO.search(text):
        return compact({
            "barcode": found.group(2),
            "status": STATUS_REGISTERED,
            "sender": found.group(1).strip(),
            "pickup_point": two_lines_after("GLS Átadópont", text),
            "pickup_code": after("Átvételi PIN-kód", text),
            "cod_amount": amount(after("Utánvét összege", text)),
            **whole_day(iso_day(after("Tervezett kézbesítés", text)), when),
        })
    if found := _GLS_COURIER.search(text):
        return compact({
            "barcode": found.group(1),
            "status": STATUS_IN_TRANSIT,
            "sender": after("Feladó neve és címe", text).split(",", 1)[0].strip(),
        })
    return None


_FOX_BARCODE = re.compile(r"(?:Csomagszám|Csomagod azonosítószáma):\s*(\S+)")


def _first(pattern: str, text: str) -> str:
    found = re.search(pattern, text)
    return found.group(1).strip() if found else ""


def _foxpost(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    barcode = _first(_FOX_BARCODE.pattern, text)
    if not barcode:
        return NOT_A_PARCEL if "teljesült" in subject else None
    subject = subject.casefold()
    if "megérkezett" in subject:
        place = ", ".join(p for p in (after("Csomagautomata megnevezése", text),
                                       after("Csomagautomata pontos címe", text)) if p)
        until = after("Csomagátvétel határideje", text)
        return compact({
            "barcode": barcode,
            "status": STATUS_AT_PICKUP_POINT,
            "sender": _first(r"hogy (.+?) által feladott", text),
            "pickup_point": place,
            "pickup_code": _first(r"Nyitókód:\s*(\w+)", text),
            "pickup_deadline": moment(iso_day(until), _first(r"(\d{1,2}:\d{2})", until)),
        })
    if "előértesítés" in subject:
        return compact({
            "barcode": barcode,
            "status": STATUS_REGISTERED,
            "sender": after("Feladó", text),
            "pickup_point": after("Átvételi pont", text),
        })
    if "elindult" in subject:
        return compact({
            "barcode": barcode,
            "status": STATUS_IN_TRANSIT,
            "sender": _first(r"hogy (.+?) csomagot adott fel", text),
            "pickup_point": _first(r"a\(z\) (.+?) átvételi pontra", text),
        })
    if "raktárunkban" in subject:
        return compact({
            "barcode": barcode,
            "status": STATUS_IN_TRANSIT,
            "sender": _first(r"amelyet (.+?) adott fel", text),
            "pickup_point": _first(r"a\(z\) (.+?) FOXPOST csomagautomatába", text)
            or _first(r"kiszállításra kerül ide:\s*(.+)", text),
            "cod_amount": amount(after("Utánvételi összeg", text)),
        })
    return None


def _mpl(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    barcode = (_first(r"(?:Csomagazonosító|Küldeményazonosító|Küldemény azonosítója):\s*(\w+)", text)
               or _first(r"\bA (\w{10,}) (?:azonosítójú csomagod|küldemény) kézbesítése sikeresen", text))
    if not barcode:
        return None
    common = {"barcode": barcode, "sender": after("Feladó", text), "cod_amount": amount(after("Árufizetési összeg", text))}
    subject = subject.casefold()
    if "kézbesítőnél" in subject:
        return compact({**common, "status": STATUS_OUT_FOR_DELIVERY,
                        **day_window(text, r"Várható érkezés:\s*" + _WINDOW, when)})
    if "átvételi határidő:" in text.casefold():
        day, clock = iso_day(after("Átvételi határidő", text)), _first(r"Átvételi határidő:.*?(\d{1,2}:\d{2})", text)
        return compact({**common, "status": STATUS_AT_PICKUP_POINT,
                        "pickup_point": ", ".join(p for p in (after("Átvétel helye", text), after("Átvétel címe", text)) if p),
                        "pickup_code": _first(r"nyitókódot:\s*(\w+)", text),
                        "pickup_deadline": moment(day, clock)})
    if "sikeres kézbesítés" in subject or re.search(r"átvétele sikeres volt|kézbesítése sikeresen megtörtént|sikeres kézbesítés", text):
        return {"barcode": barcode, "status": STATUS_DELIVERED}
    if "adtak fel" in subject or "csomagküldemény" in subject:
        return compact({**common, "status": STATUS_REGISTERED})
    return None


def _dpd(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    barcode = _first(r"^Értesítés (\d{14})\b", subject)
    if not barcode:
        return NOT_A_PARCEL if re.search(r"szolgáltatásait|Csomagautomata rekesz", subject) else None
    if "feladásáról" in subject:
        return {"barcode": barcode, "status": STATUS_REGISTERED}
    if "mai kézbesítéséről" in subject:
        return compact({
            "barcode": barcode,
            "status": STATUS_OUT_FOR_DELIVERY,
            "sender": _first(r"hogy a\(z\) (.+?) partnerünk által", text),
            "pickup_code": _first(r"futárunktól a (\w+) kód megadásával", text),
            "cod_amount": amount(after("Utánvét", text)),
            **day_window(text, r"várhatóan " + _WINDOW, when),
        })
    return None


def _packeta(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    number = _first(r"\b(Z(?: ?\d){10})\b", text)
    if not number:
        return None
    barcode = number.replace(" ", "")
    if "átvételre készen áll" in text:
        name = after("Cím", text)
        address = _first(r"átvevőhelyen:\s*(.+?)\s*\.?\s*\n", text)
        return compact({
            "barcode": barcode,
            "status": STATUS_AT_PICKUP_POINT,
            "sender": _first(r"feladótól (.+?) átvételre", text),
            "pickup_point": ", ".join(p for p in (name, address) if p),
            "pickup_code": _first(r"szükséges jelszó (\w+)", text),
            "pickup_deadline": iso_day(_first(r"legkésőbb az alábbi napon (\S+)", text)),
        })
    if re.search(r"átadta nekünk|átvettük szállításra", text):
        return compact({"barcode": barcode, "status": STATUS_IN_TRANSIT,
                        "sender": _first(r"Webáruház (.+?) átadta nekünk", text)})
    return None


def _expressone(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    if found := re.search(r"(?m)^(.+?) által (\d{12,30}) számon feladott küldemény .+? átadásra került", text):
        return {"barcode": found.group(2), "status": STATUS_DELIVERED, "sender": found.group(1)}
    barcode = _first(r"küldeményszámon \(fuvarlevélszámon\) tart(?:juk|unk) nyilván:\s*(\d{12,30})", text)
    if not barcode:
        return None
    sender = _first(r"hogy a\(z\) (.+?) partnerünk", text)
    if "kézbesítésre átvette" in text:
        return compact({"barcode": barcode, "status": STATUS_OUT_FOR_DELIVERY, "sender": sender,
                        **day_window(text, r"(?:ETA:|előreláthatóan)\s*" + _WINDOW, when)})
    return compact({"barcode": barcode, "status": STATUS_REGISTERED, "sender": sender,
                    "cod_amount": amount(after("fizetendő összeg", text))})


def _sameday(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    if "befizetést" in text or "kifizetéséről" in subject:
        return NOT_A_PARCEL
    found = re.search(r"(?m)^(\w{8,}) sz[aá]m[uú] (.+?) megrendeléseit elhelyeztük az easyboxban", text)
    if not found:
        return None
    # every character of the PIN is a table cell of its own
    pin = _first(r"átvételekor:\s*((?:\w[ \n]+){4,10})Megrendelése", text)
    until = re.search(r"átveheti (\w+) (\d{1,2})\. (\d{1,2}:\d{2})", text)
    deadline = ""
    if until:
        start = until.group(1).casefold()[:3]
        month = next((i for i, m in enumerate(_MONTHS, 1) if _plain(m) == _plain(start)), 0)
        deadline = deadline_without_year(month, int(until.group(2)), until.group(3), when) if month else ""
    place = re.search(r"(?m)^(easybox .+)\n(.+)$", text)
    return compact({
        "barcode": found.group(1),
        "status": STATUS_AT_PICKUP_POINT,
        "sender": found.group(2),
        "pickup_point": ", ".join(place.groups()) if place else "",
        "pickup_code": re.sub(r"\s", "", pin),
        "pickup_deadline": deadline,
    })


def _plain(text: str) -> str:
    return text.translate(str.maketrans("áéíóöőúüű", "aeiooouuu"))


def _alza(subject: str, text: str, when: datetime) -> dict[str, Any] | None:
    order = _first(r"\b(\d{9,11}) sz\. megr", subject)
    if not order or "AlzaBox" not in text:
        return NOT_A_PARCEL  # the shop writes about much more than parcels
    if subject.startswith("Vedd át"):
        place = re.search(r"megérkezett a\(z\) (.+? AlzaBox)ba\s*, melynek címe: (.+?)\s*\.\s*(?:\(|\n)", text)
        last = re.search(r"(?m)^(\d{3} ?\d{3}) .*?(\d{1,2})\.(\d{1,2})\. (\d{1,2}:\d{2})$", text)
        return compact({
            "barcode": order,
            "status": STATUS_AT_PICKUP_POINT,
            "sender": "Alza.hu",
            "pickup_point": ", ".join(place.groups()) if place else "",
            "pickup_code": last.group(1).replace(" ", "") if last else "",
            "pickup_deadline": deadline_without_year(int(last.group(2)), int(last.group(3)), last.group(4), when)
            if last else "",
        })
    return {"barcode": order, "status": STATUS_REGISTERED, "sender": "Alza.hu"}


# seventeentrack: https://res.17track.net/asset/carrier/info/apicarrier.all.json
PACK: dict[str, Carrier] = {
    c.key: c
    for c in (
        Carrier("gls_hu", "GLS", ("gls-hungary.com",), 100280,
                "https://gls-group.eu/HU/hu/csomagkovetes?match={id}", _gls),
        Carrier("foxpost", "Foxpost", ("foxpost.hu",), 100380, "https://foxpost.hu/csomagkovetes?code={id}", _foxpost),
        Carrier("mpl", "MPL", ("posta.hu",), 8051, "https://posta.hu/nyomkovetes/nyitooldal?ids={id}", _mpl,
                aliases=("magyar posta",)),
        Carrier("expressone", "Express One", ("expressone.hu",), 100265, "https://tracking.expressone.hu/", _expressone),
        Carrier("packeta", "Packeta", ("packeta.hu", "packeta.com"), 100132,
                "https://tracking.packeta.com/hu/?id={id}", _packeta),
        Carrier("dpd_hu", "DPD", ("dpd.hu",), 100584, parse=_dpd),
        Carrier("sameday", "Sameday", ("sameday.hu",), 100416, parse=_sameday),
        Carrier("alzabox", "AlzaBox", ("alza.hu",), None, parse=_alza, trackable=False),
    )
}
