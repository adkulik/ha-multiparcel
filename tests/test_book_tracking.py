"""The parcel book, fed from 17TRACK."""
from datetime import timedelta

from custom_components.multiparcel.book import ParcelBook
from custom_components.multiparcel.tracker import TrackState

from .test_book import NOW, update


def state(status, raw="", event="", barcode="1000000001", at=""):
    return TrackState(barcode, status, raw or status, event, at, "", 100280)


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


def guessed(at="2026-12-24T07:00:00+01:00"):
    """A pickup only 17TRACK speaks of, and the state it came from."""
    book, said = book_with(status="in_transit"), state("at_pickup_point", event="?", at=at)
    assert book.apply_tracking(said, NOW)[0]["status"] == "at_pickup_point"
    return book, said


def test_mail_takes_back_a_pickup_only_17track_speaks_of():
    book, said = guessed()
    parcel, changes = book.apply_mail(update(status="out_for_delivery"), NOW)
    assert parcel["status"] == "out_for_delivery" and changes == ["status_changed"]
    assert book.apply_tracking(said, NOW + timedelta(hours=1)) is None  # the same old event is no news
    book.prune(NOW + timedelta(days=1))
    assert book.apply_tracking(said, NOW + timedelta(days=1)) is None
    later = state("at_pickup_point", event="??", at="2026-12-24T15:00:00+01:00")
    assert book.apply_tracking(later, NOW + timedelta(hours=7))[0]["status"] == "at_pickup_point"


def test_older_mail_does_not_take_a_pickup_back():
    book, _ = guessed(at="2026-12-24T08:00:00+01:00")
    book.apply_mail(update(status="out_for_delivery"), NOW - timedelta(hours=2))
    assert book.items(NOW)[0]["status"] == "at_pickup_point"
    book, _ = guessed(at="")  # no time of the event: the moment we heard of it counts
    book.apply_mail(update(status="out_for_delivery"), NOW - timedelta(hours=2))
    assert book.items(NOW)[0]["status"] == "at_pickup_point"


def test_pickup_of_a_mail_is_final():
    book, _ = guessed()
    book.apply_mail(update(status="at_pickup_point", pickup_code="123456"), NOW)
    book.apply_mail(update(status="out_for_delivery"), NOW + timedelta(hours=1))
    book.apply_tracking(state("out_for_delivery", event="Kiadva futárnak", at=NOW.isoformat()), NOW)
    assert book.items(NOW)[0]["status"] == "at_pickup_point"


def test_17track_takes_back_its_own_pickup():
    book, _ = guessed()
    parcel, changes = book.apply_tracking(state("out_for_delivery", event="Kiadva futárnak", at=NOW.isoformat()), NOW)
    assert parcel["status"] == "out_for_delivery" and changes == ["status_changed"]


def test_locker_after_the_courier_is_news():
    book = book_with(status="in_transit")
    book.apply_tracking(state("out_for_delivery", event="Kiadva futárnak", at=NOW.isoformat()), NOW)
    parcel, changes = book.apply_mail(update(status="at_pickup_point"), NOW + timedelta(hours=3))
    assert parcel["status"] == "at_pickup_point" and changes == ["status_changed"]


def test_out_for_delivery_of_yesterday_does_not_come_back():
    for at in (NOW.isoformat(), ""):
        book = book_with(status="in_transit")
        said = state("out_for_delivery", event="Kiadva futárnak", at=at)
        assert book.apply_tracking(said, NOW)[0]["status"] == "out_for_delivery"
        tomorrow = NOW + timedelta(days=1)
        book.prune(tomorrow)
        assert book.items(tomorrow)[0]["status"] == "in_transit"
        assert book.apply_tracking(said, tomorrow) is None


def test_what_is_kept_about_a_pickup_is_not_shown():
    book, _ = guessed()
    assert not {"guessed", "refuted"} & set(book.items(NOW)[0])
