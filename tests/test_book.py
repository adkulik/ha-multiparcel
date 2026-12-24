"""The parcel book, fed from mails."""
from datetime import datetime, timedelta, timezone

from custom_components.multiparcel.book import ParcelBook

TZ = timezone(timedelta(hours=1))
NOW = datetime(2026, 12, 24, 9, 0, tzinfo=TZ)


def update(**extra):
    return {"barcode": "1000000001", "carrier_key": "gls_hu", "carrier": "GLS", "status": "registered",
            "source": "rule", **extra}


def test_first_mail_registers():
    book = ParcelBook()
    parcel, changes = book.apply_mail(update(sender="Minta Bolt"), NOW)
    assert changes == ["registered"]
    assert parcel["barcode"] == "1000000001" and parcel["sender"] == "Minta Bolt"
    assert [p["barcode"] for p in book.items(NOW)] == ["1000000001"]


def test_status_moves_forward_only():
    book = ParcelBook()
    book.apply_mail(update(status="in_transit"), NOW)
    assert book.apply_mail(update(status="registered"), NOW + timedelta(hours=1)) is None
    assert book.items(NOW)[0]["status"] == "in_transit"
    parcel, changes = book.apply_mail(update(status="at_pickup_point"), NOW + timedelta(hours=2))
    assert changes == ["status_changed"] and parcel["status"] == "at_pickup_point"


def test_lower_status_still_updates_window():
    book = ParcelBook()
    book.apply_mail(update(status="out_for_delivery"), NOW)
    parcel, changes = book.apply_mail(
        update(status="in_transit", planned_from="2026-12-24T10:00:00+01:00", planned_to="2026-12-24T12:00:00+01:00"),
        NOW + timedelta(minutes=5),
    )
    assert parcel["status"] == "out_for_delivery"
    assert parcel["planned_from"] == "2026-12-24T10:00:00+01:00"
    assert changes == ["delivery_time_changed"]


def test_window_change_reported():
    book = ParcelBook()
    book.apply_mail(update(status="out_for_delivery", planned_from="2026-12-24T10:00:00+01:00",
                           planned_to="2026-12-24T12:00:00+01:00"), NOW)
    parcel, changes = book.apply_mail(update(status="out_for_delivery", planned_from="2026-12-24T13:00:00+01:00",
                                             planned_to="2026-12-24T15:00:00+01:00", delayed=True),
                                      NOW + timedelta(hours=1))
    assert changes == ["delivery_time_changed", "delayed"]
    assert parcel["planned_to"] == "2026-12-24T15:00:00+01:00"


def test_pickup_point_sets_pickup_flag():
    book = ParcelBook()
    parcel, _ = book.apply_mail(update(status="at_pickup_point", pickup_point="Minta utcai automata"), NOW)
    assert parcel["pickup"] is True
    assert book.apply_mail(update(barcode="1000000002"), NOW)[0]["pickup"] is False


def test_code_hidden_unless_show_codes():
    book = ParcelBook()
    book.apply_mail(update(status="at_pickup_point", pickup_point="Automata", pickup_code="123456"), NOW)
    assert "pickup_code" not in book.items(NOW)[0]
    assert book.items(NOW, show_codes=True)[0]["pickup_code"] == "123456"


def test_received_parcel_is_hidden_and_not_revived_by_old_mail():
    book = ParcelBook()
    book.apply_mail(update(status="at_pickup_point"), NOW)
    assert book.mark_received("1000000001", NOW + timedelta(hours=1)) is True
    assert book.items(NOW + timedelta(hours=1)) == []
    assert book.apply_mail(update(status="at_pickup_point"), NOW + timedelta(hours=2)) is None
    assert book.items(NOW + timedelta(hours=2)) == []
    assert book.mark_received("9999999999", NOW) is False


def test_delivered_reports_only_delivered():
    book = ParcelBook()
    book.apply_mail(update(status="in_transit"), NOW)
    parcel, changes = book.apply_mail(update(status="delivered"), NOW + timedelta(hours=3))
    assert changes == ["delivered"]
    assert parcel["delivered"] is True and parcel["delivered_at"] == (NOW + timedelta(hours=3)).isoformat()


def test_prune_delivered_after_three_days():
    book = ParcelBook()
    book.apply_mail(update(status="delivered"), NOW)
    assert book.prune(NOW + timedelta(days=2, hours=23)) == []
    assert book.prune(NOW + timedelta(days=3, minutes=1)) == ["1000000001"]
    assert book.items(NOW + timedelta(days=4)) == []


def test_prune_unchanged_after_twenty_one_days():
    book = ParcelBook()
    book.apply_mail(update(status="in_transit"), NOW)
    assert book.prune(NOW + timedelta(days=20)) == []
    assert book.prune(NOW + timedelta(days=21, minutes=1)) == ["1000000001"]


def test_hidden_parcel_is_kept_twenty_one_days_then_pruned():
    book = ParcelBook()
    book.apply_mail(update(status="at_pickup_point"), NOW)
    book.mark_received("1000000001", NOW)
    assert book.prune(NOW + timedelta(days=20)) == []
    assert book.apply_mail(update(status="at_pickup_point"), NOW + timedelta(days=20)) is None
    assert book.prune(NOW + timedelta(days=21, minutes=1)) == ["1000000001"]


def test_yesterdays_out_for_delivery_falls_back():
    book = ParcelBook()
    book.apply_mail(update(status="out_for_delivery", planned_from="2026-12-24T10:00:00+01:00",
                           planned_to="2026-12-24T12:00:00+01:00"), NOW)
    book.prune(NOW + timedelta(hours=10))
    assert book.items(NOW + timedelta(hours=10))[0]["status"] == "out_for_delivery"
    book.prune(NOW + timedelta(days=1))
    item = book.items(NOW + timedelta(days=1))[0]
    assert item["status"] == "in_transit" and item["planned_from"] is None and item["planned_to"] is None


def test_same_update_twice_returns_none():
    book = ParcelBook()
    book.apply_mail(update(status="in_transit", sender="Minta Bolt"), NOW)
    assert book.apply_mail(update(status="in_transit", sender="Minta Bolt"), NOW + timedelta(minutes=1)) is None


def test_new_code_without_status_change_is_told():
    book = ParcelBook()
    book.apply_mail(update(status="at_pickup_point"), NOW)
    parcel, changes = book.apply_mail(update(status="at_pickup_point", pickup_code="123456"), NOW)
    assert changes == ["pickup_code_received"] and parcel["pickup_code"] == "123456"


def test_mailboxes_accumulate():
    book = ParcelBook()
    book.apply_mail(update(mailbox="en@pelda.hu"), NOW)
    book.apply_mail(update(status="in_transit", mailbox="te@pelda.hu"), NOW)
    book.apply_mail(update(status="in_transit", mailbox="en@pelda.hu"), NOW)
    assert book.items(NOW)[0]["mailboxes"] == ["en@pelda.hu", "te@pelda.hu"]


def test_storage_roundtrip():
    book = ParcelBook()
    book.apply_mail(update(status="in_transit"), NOW)
    again = ParcelBook(book.as_storage())
    assert again.items(NOW) == book.items(NOW)


def test_day_that_has_passed_is_no_longer_planned():
    book = ParcelBook()
    book.apply_mail(update(planned_from="2026-12-24T00:00:00+01:00", planned_to="2026-12-24T23:59:59+01:00"), NOW)
    book.prune(NOW + timedelta(days=1))
    item = book.items(NOW)[0]
    assert item["status"] == "registered" and item["planned_from"] is None


def test_window_is_not_shown_once_the_parcel_waits():
    book = ParcelBook()
    book.apply_mail(update(planned_from="2026-12-24T00:00:00+01:00", planned_to="2026-12-24T23:59:59+01:00"), NOW)
    _, changes = book.apply_mail(update(status="at_pickup_point"), NOW)
    assert changes == ["status_changed"] and book.items(NOW)[0]["planned_from"] is None


def test_parcel_goes_two_days_after_its_pickup_deadline():
    book = ParcelBook()
    book.apply_mail(update(status="at_pickup_point", pickup_deadline="2026-12-26T10:28"), NOW)
    assert book.prune(datetime(2026, 12, 28, 10, 0, tzinfo=TZ)) == []
    assert book.prune(datetime(2026, 12, 28, 11, 0, tzinfo=TZ)) == ["1000000001"]
