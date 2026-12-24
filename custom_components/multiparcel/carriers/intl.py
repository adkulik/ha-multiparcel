"""Carriers that write from the same domains everywhere. No rules: the AI fallback reads these."""
from __future__ import annotations

from . import Carrier

_AMAZON = ("com", "de", "co.uk", "fr", "it", "es", "nl", "pl", "se", "com.be")

# seventeentrack: https://res.17track.net/asset/carrier/info/apicarrier.all.json
# None where one name covers several 17TRACK carriers: 17TRACK detects those better itself.
PACK: dict[str, Carrier] = {
    c.key: c
    for c in (
        Carrier("dhl", "DHL", ("dhl.com", "dhl.de", "dhl.hu"), None,
                "https://www.dhl.com/global-en/home/tracking.html?tracking-id={id}", logo=101266),
        Carrier("ups", "UPS", ("ups.com",), 100002, "https://www.ups.com/track?tracknum={id}"),
        Carrier("fedex", "FedEx", ("fedex.com",), 100003, "https://www.fedex.com/fedextrack/?trknbr={id}"),
        Carrier("dpd", "DPD", ("dpd.com", "dpd.de", "dpdgroup.com"), None, logo=100007),
        Carrier("gls", "GLS", ("gls-group.eu", "gls-group.com", "gls-pakete.de"), 100005),
        Carrier("cainiao", "Cainiao", ("cainiao.com",), 190271),
        Carrier("amazon", "Amazon Logistics", (), None, trackable=False, senders=tuple(
            f"{name}@amazon.{tld}" for name in ("shipment-tracking", "order-update") for tld in _AMAZON), logo=101392),
    )
}
