"""Registering and polling at 17TRACK."""
from custom_components.multiparcel.tracker import TrackerAuthError, TrackerError, TrackerRefused, TrackState

from .common import DOMAIN, FOX, GLS, mail, now

CODE = "1000000001"


def state(status="in_transit", carrier=100280, barcode=CODE):
    return TrackState(barcode, status, status, "Esemény", "", "", carrier)


async def add(hass, manager, sender=GLS, name="hu/gls_point_info.txt"):
    await manager.async_process(sender, *mail(name), now(), "en@pelda.hu")
    await refresh(hass, manager)


async def refresh(hass, manager):
    await manager.coordinator.async_refresh()
    await hass.async_block_till_done()


async def test_new_parcel_registered_with_carrier_code(hass, manager, tracker):
    await add(hass, manager)
    tracker.async_register.assert_awaited_once_with(CODE, "GLS", 100280)
    await refresh(hass, manager)
    assert tracker.async_register.await_count == 1


async def test_parcel_already_in_account_is_adopted_without_error(hass, manager, tracker):
    tracker.async_states.return_value = {CODE: state()}
    await add(hass, manager)
    tracker.async_register.assert_not_awaited()
    tracker.async_set_carrier.assert_not_awaited()
    assert [p["status"] for p in manager.parcels()] == ["in_transit"]


async def test_adopted_parcel_gets_its_missing_carrier(hass, manager, tracker):
    tracker.async_states.return_value = {CODE: state("registered", carrier=0)}
    await add(hass, manager)
    tracker.async_set_carrier.assert_awaited_once_with(CODE, 100280)


async def test_at_most_ten_registrations_per_refresh(hass, manager, tracker):
    for i in range(12):
        manager.book.apply_mail({"barcode": f"20000000{i:02}", "carrier_key": "gls_hu", "carrier": "GLS",
                                 "status": "registered", "source": "rule"}, now())
    await refresh(hass, manager)
    assert tracker.async_register.await_count == 10
    await refresh(hass, manager)
    assert tracker.async_register.await_count == 12


async def test_received_parcel_is_archived_only_if_we_registered_it(hass, manager, tracker):
    await add(hass, manager)
    manager.async_mark_received(CODE)
    await refresh(hass, manager)
    tracker.async_archive.assert_awaited_once_with(CODE)
    await refresh(hass, manager)
    assert tracker.async_archive.await_count == 1


async def test_adopted_parcel_is_never_archived(hass, manager, tracker):
    tracker.async_states.return_value = {CODE: state()}
    await add(hass, manager)
    manager.async_mark_received(CODE)
    await refresh(hass, manager)
    tracker.async_archive.assert_not_awaited()


async def test_untrackable_carrier_not_registered(hass, manager, tracker):
    await add(hass, manager, "segito@alza.hu", "hu/alza_box.txt")
    assert len(manager.parcels()) == 1
    tracker.async_register.assert_not_awaited()


async def test_one_refused_number_does_not_stop_the_others(hass, manager, tracker):
    async def register(barcode, *_):
        if barcode == CODE:
            raise TrackerRefused("refused")
    tracker.async_register.side_effect = register
    await manager.async_process(GLS, *mail("hu/gls_point_info.txt"), now(), "")
    await add(hass, manager, FOX, "hu/foxpost_pre.txt")
    assert manager.coordinator.last_update_success
    for _ in range(5):
        await refresh(hass, manager)
    tried = [c.args[0] for c in tracker.async_register.await_args_list]
    assert tried.count(CODE) == 3 and tried.count("CLFOX100000000000001") == 1


async def test_auth_error_starts_reauth_and_keeps_parcels(hass, entry, manager, tracker):
    await add(hass, manager)
    tracker.async_states.side_effect = TrackerAuthError("x")
    await refresh(hass, manager)
    assert len(manager.parcels()) == 1
    assert [f["context"]["source"] for f in hass.config_entries.flow.async_progress_by_handler(DOMAIN)] == ["reauth"]


async def test_timeout_keeps_parcels_and_logs_no_error(hass, manager, tracker, caplog):
    await add(hass, manager)
    tracker.async_states.side_effect = TrackerError("timeout")
    await refresh(hass, manager)
    assert len(manager.parcels()) == 1 and manager.coordinator.last_update_success
    assert not [r for r in caplog.records if r.levelname == "ERROR"]
    for _ in range(3):  # but a lasting failure is told
        await refresh(hass, manager)
    assert len(manager.parcels()) == 1 and not manager.coordinator.last_update_success


async def test_setup_works_while_17track_is_down(hass, tracker):
    from .common import make_entry
    tracker.async_states.side_effect = TrackerError("down")
    entry = make_entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)


async def test_status_change_fires_through_manager(hass, manager, tracker):
    await add(hass, manager)
    seen = []
    hass.bus.async_listen("multiparcel_parcel_status_changed", lambda e: seen.append(e.data))
    tracker.async_states.return_value = {CODE: state()}
    await refresh(hass, manager)
    assert seen[0]["old_status"] == "registered" and seen[0]["new_status"] == "in_transit"


def account(tracker, active, archived):
    """The two lists of a 17TRACK account."""
    async def states(archived_ones=False):
        return dict(archived if archived_ones else active)
    tracker.async_states.side_effect = states


async def test_parcel_in_the_archive_of_the_account_is_found_there(hass, manager, tracker):
    account(tracker, {}, {CODE: state("delivered")})  # 17TRACK would refuse it: "already exists"
    await add(hass, manager)
    tracker.async_register.assert_not_awaited()
    assert [p["status"] for p in manager.parcels()] == ["delivered"]


async def test_the_archive_is_only_read_for_a_missing_parcel(hass, manager, tracker):
    account(tracker, {CODE: state()}, {})
    await add(hass, manager)
    await refresh(hass, manager)
    assert not [c for c in tracker.async_states.await_args_list if c.args or c.kwargs]


async def test_unknown_time_of_an_old_delivery_is_not_made_up(hass, manager, tracker):
    from datetime import timedelta
    account(tracker, {CODE: state("delivered")}, {})
    await manager.async_process(GLS, *mail("hu/gls_point_info.txt"), now(), "en@pelda.hu", notify=False)
    await refresh(hass, manager)
    parcel, = manager.parcels()
    assert parcel["delivered"] is True and parcel["delivered_at"] is None
    assert manager.book.prune(now() + timedelta(days=2)) == []
    assert manager.book.prune(now() + timedelta(days=4)) == [CODE]


async def test_time_of_a_delivery_seen_live_is_when_it_was_seen(hass, manager, tracker):
    account(tracker, {CODE: state()}, {})
    await add(hass, manager)
    account(tracker, {CODE: state("delivered")}, {})
    await refresh(hass, manager)
    assert manager.parcels()[0]["delivered_at"]
