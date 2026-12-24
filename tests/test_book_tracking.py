"""The parcel book, fed from 17TRACK."""
from datetime import timedelta

from custom_components.multiparcel.book import ParcelBook
from custom_components.multiparcel.tracker import TrackState

from .test_book import NOW, update


def state(status, raw="", event="", barcode="1000000001"):
    return TrackState(barcode, status, raw or status, event, "", "", 100280)


def book_with(**extra):
    book = ParcelBook()
    book.apply_mail(update(**extra), NOW)
    return book


def test_tracking_moves_status_forward():
    parcel, changes = book_with().apply_tracking(state("in_transit", event="Úton"), NOW)
    assert parcel["status"] == "in_transit" and changes == ["status_changed"]
    assert parcel["last_event"] == "Úton"


def test_tracking_delivers():
    parcel, changes = book_with().apply_tracking(state("delivered"), NOW)
    assert changes == ["delivered"] and parcel["delivered"] is True


def test_tracking_does_not_move_status_back():
    book = book_with(status="at_pickup_point")
    parcel, changes = book.apply_tracking(state("in_transit"), NOW)
    assert parcel["status"] == "at_pickup_point" and changes == []


def test_not_found_keeps_mail_status_and_parcel_visible_until_pruned():
    book = book_with(status="in_transit")
    for day in range(1, 21):
        book.apply_tracking(state("registered", raw="Not Found"), NOW + timedelta(days=day))
        assert book.prune(NOW + timedelta(days=day)) == []
    assert book.items(NOW)[0]["status"] == "in_transit"
    assert book.prune(NOW + timedelta(days=22, hours=1)) == ["1000000001"]


def test_problem_replaces_in_transit_not_pickup():
    book = book_with(status="in_transit")
    assert book.apply_tracking(state("problem"), NOW)[0]["status"] == "problem"
    parcel, changes = book.apply_tracking(state("in_transit"), NOW)
    assert parcel["status"] == "in_transit" and changes == ["status_changed"]
    assert book_with(status="at_pickup_point").apply_tracking(state("problem"), NOW)[0]["status"] == "at_pickup_point"


def test_mail_ends_a_problem():
    book = book_with(status="in_transit")
    book.apply_tracking(state("problem"), NOW)
    assert book.apply_mail(update(status="out_for_delivery"), NOW)[0]["status"] == "out_for_delivery"


def test_tracking_keeps_window_and_code():
    book = book_with(status="out_for_delivery", planned_from="2026-12-24T10:00:00+01:00",
                     planned_to="2026-12-24T12:00:00+01:00", pickup_code="1234")
    parcel, _ = book.apply_tracking(state("in_transit", event="x"), NOW)
    assert parcel["planned_from"] == "2026-12-24T10:00:00+01:00" and parcel["pickup_code"] == "1234"


def test_unknown_never_changes_status():
    assert book_with(status="in_transit").apply_tracking(state("unknown"), NOW)[0]["status"] == "in_transit"


def test_unknown_barcode_and_hidden_parcel_ignored():
    book = book_with()
    assert book.apply_tracking(state("in_transit", barcode="9"), NOW) is None
    book.mark_received("1000000001", NOW)
    assert book.apply_tracking(state("delivered"), NOW) is None


def test_identical_state_returns_none():
    book = book_with()
    book.apply_tracking(state("in_transit"), NOW)
    assert book.apply_tracking(state("in_transit"), NOW) is None


def test_code_that_comes_after_17track_is_news_of_its_own():
    book = book_with(status="in_transit")
    assert book.apply_tracking(state("at_pickup_point"), NOW)[1] == ["status_changed"]
    locker = update(status="at_pickup_point", pickup_point="Automata", pickup_code="123456")
    assert book.apply_mail(locker, NOW)[1] == ["pickup_code_received"]
    assert book.apply_mail(locker, NOW) is None  # and only once


def test_code_that_comes_with_the_status_is_no_extra_news():
    locker = update(status="at_pickup_point", pickup_code="123456")
    assert book_with(status="in_transit").apply_mail(locker, NOW)[1] == ["status_changed"]
    assert ParcelBook().apply_mail(locker, NOW)[1] == ["registered"]
