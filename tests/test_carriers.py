"""Carrier registry."""
from custom_components.multiparcel.carriers import carrier_by_name, carrier_of, carriers_for


def test_country_pack_wins_over_international():
    c = carrier_of("noreply@gls-hungary.com", "HU")
    assert c.key == "gls_hu" and c.seventeentrack is not None


def test_international_carrier_without_rules():
    c = carrier_of("no-reply@dhl.com", "DE")
    assert c.key == "dhl" and c.parse is None


def test_subdomain_matches_but_lookalike_does_not():
    assert carrier_of("x@mail.foxpost.hu", "HU").key == "foxpost"
    assert carrier_of("x@notfoxpost.hu", "HU") is None


def test_unknown_sender():
    assert carrier_of("hello@example.com", "HU") is None


def test_carrier_by_name_is_case_insensitive():
    assert carrier_by_name("express one", "HU").key == "expressone"


def test_other_country_does_not_get_hungarian_pack():
    assert "foxpost" not in carriers_for("DE")
    assert "dhl" in carriers_for("DE")


def test_track_url_takes_the_barcode():
    c = carrier_of("noreply@gls-hungary.com", "HU")
    assert c.track_url.format(id="1000000001").endswith("1000000001")


def test_seventeentrack_codes():
    codes = {c.key: c.seventeentrack for c in carriers_for("HU").values()}
    assert codes["gls_hu"] == 100280 and codes["foxpost"] == 100380 and codes["mpl"] == 8051
    assert codes["expressone"] == 100265 and codes["packeta"] == 100132 and codes["dpd_hu"] == 100584
    assert codes["sameday"] == 100416 and codes["ups"] == 100002 and codes["fedex"] == 100003


def test_shop_domains_only_match_their_shipping_addresses():
    assert carrier_of("shipment-tracking@amazon.de", "DE").key == "amazon"
    assert carrier_of("store-news@amazon.de", "DE") is None
