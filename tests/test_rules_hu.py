"""Hungarian rules, on invented mails that follow the couriers' wording."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from custom_components.multiparcel.carriers import parse_mail

WHEN = datetime(2026, 12, 24, 8, 0, tzinfo=timezone(timedelta(hours=1)))
GLS = "GLS Hungary <noreply@gls-hungary.com>"
FOX = "FOXPOST <no-reply@foxpost.hu>"


def load(name: str) -> tuple[str, str]:
    subject, _, text = (Path(__file__).parent / "mails" / name).read_text(encoding="utf-8").partition("\n\n")
    return subject, text


def parse(sender: str, name: str):
    return parse_mail(sender, *load(name), WHEN, "HU")


def test_gls_in_locker():
    carrier, update = parse(GLS, "hu/gls_locker.txt")
    assert carrier.key == "gls_hu"
    assert update == {
        "barcode": "1000000001", "carrier_key": "gls_hu", "carrier": "GLS", "source": "rule",
        "status": "at_pickup_point", "sender": "Minta Bolt Kft.",
        "pickup_point": "GLS Automata Minta Pláza, 1000 MINTAVÁROS Példa utca 1.",
        "pickup_code": "123456", "pickup_deadline": "2026-12-28",
    }


def test_gls_announced_to_delivery_point():
    _, update = parse(GLS, "hu/gls_point_info.txt")
    assert update == {
        "barcode": "1000000001", "carrier_key": "gls_hu", "carrier": "GLS", "source": "rule",
        "status": "registered", "sender": "Minta Bolt Kft.",
        "pickup_point": "GLS Automata Minta Pláza, 1000, MINTAVÁROS, Példa utca 1.",
        "planned_from": "2026-12-21T00:00:00+01:00", "planned_to": "2026-12-21T23:59:59+01:00",
    }


def test_gls_announced_home_delivery_with_pin_and_cod():
    _, update = parse(GLS, "hu/gls_home_info.txt")
    assert update == {
        "barcode": "1000000002", "carrier_key": "gls_hu", "carrier": "GLS", "source": "rule",
        "status": "registered", "sender": "Másik Bolt Kft.", "pickup_code": "A1B2C", "cod_amount": 12990,
        "planned_from": "2026-12-10T00:00:00+01:00", "planned_to": "2026-12-10T23:59:59+01:00",
    }


def test_gls_courier_picked_it_up():
    _, update = parse(GLS, "hu/gls_picked_up_by_courier.txt")
    assert update == {"barcode": "10000000003", "carrier_key": "gls_hu", "carrier": "GLS", "source": "rule",
                      "status": "in_transit", "sender": "Minta Feladó"}


def test_gls_mail_about_a_parcel_the_user_sent_is_not_incoming():
    carrier, update = parse(GLS, "hu/gls_cod_notice.txt")
    assert carrier.key == "gls_hu" and update == {}


def test_foxpost_pre_notification():
    carrier, update = parse(FOX, "hu/foxpost_pre.txt")
    assert carrier.key == "foxpost"
    assert update == {"barcode": "CLFOX100000000000001", "carrier_key": "foxpost", "carrier": "Foxpost",
                      "source": "rule", "status": "registered", "sender": "Minta Bolt",
                      "pickup_point": "FOXPOST A-BOX Mintaváros Pláza"}


def test_foxpost_on_the_way():
    _, update = parse(FOX, "hu/foxpost_on_the_way.txt")
    assert update == {"barcode": "CLFOX100000000000001", "carrier_key": "foxpost", "carrier": "Foxpost",
                      "source": "rule", "status": "in_transit", "sender": "Minta Bolt",
                      "pickup_point": "FOXPOST A-BOX Mintaváros Pláza"}


def test_foxpost_in_warehouse_with_cod():
    _, update = parse(FOX, "hu/foxpost_warehouse.txt")
    assert update == {"barcode": "CLFOX100000000000001", "carrier_key": "foxpost", "carrier": "Foxpost",
                      "source": "rule", "status": "in_transit", "sender": "Minta Bolt",
                      "pickup_point": "FOXPOST A-BOX Mintaváros Pláza", "cod_amount": 4500}


def test_foxpost_in_locker():
    _, update = parse(FOX, "hu/foxpost_locker.txt")
    assert update == {"barcode": "CLFOX100000000000001", "carrier_key": "foxpost", "carrier": "Foxpost",
                      "source": "rule", "status": "at_pickup_point", "sender": "Minta Bolt",
                      "pickup_point": "FOXPOST A-BOX Mintaváros Pláza, 1000 Mintaváros, Példa utca 1.",
                      "pickup_code": "123456789", "pickup_deadline": "2026-12-27T10:28"}


def test_foxpost_survey_names_no_parcel():
    carrier, update = parse(FOX, "hu/foxpost_survey.txt")
    assert carrier.key == "foxpost" and update == {}


def test_unknown_sender_is_no_carrier():
    assert parse("Valaki <valaki@example.com>", "hu/gls_locker.txt") is None


def test_carrier_without_rule_gives_no_update():
    carrier, update = parse_mail("no-reply@dhl.com", "Your parcel", "JD0000000000000001", WHEN, "HU")
    assert carrier.key == "dhl" and update is None


def test_subject_with_non_breaking_spaces_still_matches():
    subject, text = load("hu/gls_locker.txt")
    _, update = parse_mail(GLS, subject.replace(" ", "\xa0"), text, WHEN, "HU")
    assert update["barcode"] == "1000000001" and update["status"] == "at_pickup_point"


MPL, DPD, PACKETA = "kozponti.ertesites@posta.hu", "noreply@dpd.hu", "noreply@packeta.hu"
XONE, SAMEDAY, ALZA = "ertesites@expressone.hu", "easybox@sameday.hu", "segito@alza.hu"


def fields(sender, name):
    """The update without what is the same for every mail of the carrier."""
    _, update = parse(sender, name)
    assert update.pop("source") == "rule"
    update.pop("carrier"), update.pop("carrier_key")
    return update


def test_mpl_registered():
    assert fields(MPL, "hu/mpl_registered.txt") == {
        "barcode": "PNMIN00000001", "status": "registered", "sender": "Minta Bolt e.v."}


def test_mpl_out_for_delivery():
    assert fields(MPL, "hu/mpl_out.txt") == {
        "barcode": "PNMIN00000001", "status": "out_for_delivery", "sender": "Minta GMBH - TESZT",
        "planned_from": "2026-12-24T11:00:00+01:00", "planned_to": "2026-12-24T14:00:00+01:00"}


def test_mpl_out_for_delivery_formal_wording_with_cod():
    update = fields(MPL, "hu/mpl_out_formal.txt")
    assert update["barcode"] == "PNMIN00000002" and update["status"] == "out_for_delivery"
    assert update["cod_amount"] == 7500


def test_mpl_locker():
    assert fields(MPL, "hu/mpl_locker.txt") == {
        "barcode": "PNMIN00000001", "status": "at_pickup_point", "sender": "Minta Bolt e.v.",
        "pickup_point": "000 sz. automata - Mintaváros Coop, 1000 Mintaváros, Példa út 22",
        "pickup_code": "123456", "pickup_deadline": "2026-12-27T08:53"}


def test_mpl_delivered():
    assert fields(MPL, "hu/mpl_delivered.txt") == {"barcode": "PNMIN00000001", "status": "delivered"}


def test_mpl_survey_still_tells_that_it_was_delivered():
    assert fields(MPL, "hu/mpl_survey.txt") == {"barcode": "PNMIN00000002", "status": "delivered"}


def test_dpd_registered():
    assert fields(DPD, "hu/dpd_registered.txt") == {"barcode": "10000000000001", "status": "registered"}


def test_dpd_out_for_delivery():
    assert fields(DPD, "hu/dpd_out.txt") == {
        "barcode": "10000000000001", "status": "out_for_delivery", "sender": "Minta Bolt sro",
        "pickup_code": "1234", "cod_amount": 12990,
        "planned_from": "2026-12-24T13:51:00+01:00", "planned_to": "2026-12-24T14:51:00+01:00"}


def test_packeta_accepted():
    assert fields(PACKETA, "hu/packeta_accepted.txt") == {
        "barcode": "Z1000000001", "status": "in_transit", "sender": "mintabolt.hu"}
    assert fields(PACKETA, "hu/packeta_handed.txt") == {
        "barcode": "Z1000000002", "status": "in_transit", "sender": "mintabolt.hu"}


def test_packeta_ready():
    assert fields(PACKETA, "hu/packeta_ready.txt") == {
        "barcode": "Z1000000001", "status": "at_pickup_point", "sender": "mintabolt.hu",
        "pickup_point": "Minta Papírbolt, Mintaváros, Példa út 5", "pickup_code": "ABC12",
        "pickup_deadline": "2026-12-31"}


def test_expressone():
    number = "100000000000000000000001"
    assert fields(XONE, "hu/expressone_pre.txt") == {
        "barcode": number, "status": "registered", "sender": "MINTA BT.", "cod_amount": 5990}
    assert fields(XONE, "hu/expressone_out.txt") == {
        "barcode": number, "status": "out_for_delivery", "sender": "MINTA BT.",
        "planned_from": "2026-12-24T12:31:00+01:00", "planned_to": "2026-12-24T14:31:00+01:00"}
    assert fields(XONE, "hu/expressone_delivered.txt") == {
        "barcode": number, "status": "delivered", "sender": "MINTA BT."}


def test_sameday_locker_deadline_in_the_next_year():
    assert fields(SAMEDAY, "hu/sameday_locker.txt") == {
        "barcode": "1MINTA00000001", "status": "at_pickup_point", "sender": "Minta.hu Kft.",
        "pickup_point": "easybox Minta Pláza, Példa út 1", "pickup_code": "ABCDEF2",
        "pickup_deadline": "2027-01-02T09:00"}


def test_alzabox():
    assert fields(ALZA, "hu/alza_box.txt") == {
        "barcode": "1000000009", "status": "at_pickup_point", "sender": "Alza.hu",
        "pickup_point": "Mintaváros - Példa u. 1 (PLÁZA) AlzaBox, Példa u. 1, Mintaváros",
        "pickup_code": "123456", "pickup_deadline": "2026-12-26T23:59"}
    assert fields(ALZA, "hu/alza_processing.txt") == {
        "barcode": "1000000009", "status": "registered", "sender": "Alza.hu"}


def test_known_mails_without_a_parcel_are_marked_as_such():
    """{} means: the rule knows this mail, and it is not about a parcel to follow."""
    for sender, name in ((DPD, "hu/dpd_survey.txt"), (GLS, "hu/gls_dynamic.txt"), (GLS, "hu/gls_cod_notice.txt"),
                         (FOX, "hu/foxpost_survey.txt")):
        assert parse(sender, name)[1] == {}, name


def test_unrecognised_mail_of_a_carrier_with_rules_is_none():
    assert parse_mail(MPL, "Valami egészen új", "Ismeretlen levél", WHEN, "HU")[1] is None
