"""Mail text helpers."""
from custom_components.multiparcel.mailtext import address_of, html_to_text, unwrap_forwarded


def test_html_to_text_drops_style_and_tags():
    assert html_to_text("<head><style>p{}</style></head><p>Kód: <b>123456</b></p>") == "Kód: 123456"


def test_html_to_text_unescapes_entities_and_keeps_plain_text():
    assert html_to_text("Tom &amp; Jerry&nbsp;Kft.") == "Tom & Jerry Kft."


def test_address_of():
    assert address_of("GLS Hungary <NoReply@GLS-Hungary.com>") == "noreply@gls-hungary.com"


def test_address_of_bare_address():
    assert address_of(" Info@Foxpost.hu ") == "info@foxpost.hu"


def test_unwrap_forwarded_finds_original_sender():
    assert unwrap_forwarded(
        "Fw: Csomagja megérkezett", "Feladó: Foxpost <info@foxpost.hu>\nKedves..."
    ) == ("info@foxpost.hu", "Csomagja megérkezett")


def test_unwrap_forwarded_english_and_repeated_prefix():
    assert unwrap_forwarded("FWD: Fw: Your parcel", "From: DHL <no-reply@dhl.com>\nHello") == (
        "no-reply@dhl.com",
        "Your parcel",
    )


def test_unwrap_not_a_forward():
    assert unwrap_forwarded("Csomagja megérkezett", "From: x@y.hu") is None


def test_unwrap_forward_without_original_sender():
    assert unwrap_forwarded("Fw: Csomag", "nincs benne feladó") is None
