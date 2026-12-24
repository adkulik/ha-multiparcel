"""Mails that claim to come from a courier, but from an address nobody knows."""
from homeassistant.helpers import issue_registry as ir
import pytest

from custom_components.multiparcel.repairs import async_create_fix_flow

from .common import DOMAIN, FOX, ago, mail, now
from .test_source_graph import graph, mailbox, message  # noqa: F401

NEW = "ertesites@foxpost-uj.hu"
BOX = "en@pelda.hu"


def issues(hass):
    return [i for (domain, _), i in ir.async_get(hass).issues.items() if domain == DOMAIN and i.active]


async def answer(hass, issue, choice):
    flow = await async_create_fix_flow(hass, issue.issue_id, issue.data)
    flow.hass, flow.handler, flow.context, flow.flow_id = hass, DOMAIN, {"issue_id": issue.issue_id}, "x"
    result = await flow.async_step_init()
    assert result["type"] == "menu" and result["menu_options"] == ["yes", "no"]
    result = await getattr(flow, f"async_step_{choice}")()
    await hass.async_block_till_done()
    return result


async def ask(manager, sender=NEW, **kwargs):
    return await manager.async_process(sender, *mail("hu/foxpost_locker.txt"), now(), BOX, **kwargs)


async def test_courier_from_an_unknown_address_is_a_question(hass, manager):
    assert not await ask(manager)
    assert manager.parcels() == []
    (issue,) = issues(hass)
    assert issue.is_fixable and issue.translation_key == "unknown_sender"
    assert issue.translation_placeholders == {"address": NEW, "carrier": "Foxpost"}


async def test_yes_reads_the_mail_and_the_next_ones(hass, entry, manager):
    await ask(manager)
    assert (await answer(hass, issues(hass)[0], "yes"))["type"] == "create_entry"
    assert entry.options["trusted_senders"] == [f"Foxpost: {NEW}"]
    (parcel,) = entry.runtime_data.parcels()
    assert parcel["carrier"] == "Foxpost" and parcel["pickup"]
    assert entry.runtime_data.wants(NEW, "bármi")


async def test_no_is_remembered(hass, entry, manager):
    await ask(manager)
    await answer(hass, issues(hass)[0], "no")
    ir.async_delete_issue(hass, DOMAIN, issues(hass)[0].issue_id)  # what Home Assistant does after the flow
    await hass.config_entries.async_reload(entry.entry_id)
    await ask(entry.runtime_data)
    assert issues(hass) == [] and entry.runtime_data.parcels() == []


async def test_forwarder_can_be_accepted_with_one_click(hass, entry, manager):
    subject, text = mail("hu/foxpost_locker.txt")
    await manager.async_process("peter@pelda.hu", f"Fw: {subject}", f"Feladó: {FOX}\n{text}", now(), BOX)
    (issue,) = issues(hass)
    assert issue.translation_key == "unknown_forwarder"
    await answer(hass, issue, "yes")
    assert entry.options["forwarders"] == ["peter@pelda.hu"] and len(entry.runtime_data.parcels()) == 1


async def test_question_survives_a_restart_but_the_text_is_not_stored(hass, entry, manager, hass_storage):
    await ask(manager)
    issue_id = issues(hass)[0].issue_id
    await manager.async_save_now()
    assert "549" not in str(hass_storage[DOMAIN]["data"]["questions"]) and set(
        *[map(str, q) for q in hass_storage[DOMAIN]["data"]["questions"].values()]) == {"kind", "address", "carrier", "at"}
    ir.async_delete_issue(hass, DOMAIN, issue_id)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert [i.issue_id for i in issues(hass)] == [issue_id]


async def test_a_shop_that_mentions_a_courier_is_no_question(hass, manager):
    subject, text = mail("hu/foxpost_locker.txt")
    await manager.async_process("info@bolt.hu", f"Foxpost: {subject}", text, now(), BOX, name="Bolt")
    assert issues(hass) == []


async def test_courier_name_without_a_parcel_is_no_question(hass, manager):
    await manager.async_process(NEW, "Karácsonyi akció", "Vásárolj most", now(), BOX)
    assert issues(hass) == []


@pytest.mark.parametrize("options", [{"ai_task_entity": "ai_task.minta", "ai_all_mail": True}])
async def test_claimed_courier_is_asked_about_before_the_ai_sees_it(hass, manager, ai):
    await ask(manager, ask_ai_always=True)
    assert ai.calls == [] and len(issues(hass)) == 1


async def test_a_name_that_holds_a_courier_address_proves_nothing(hass, manager):
    assert not await ask(manager, "rossz@pelda.com", name="noreply@foxpost.hu")
    assert manager.parcels() == [] and len(issues(hass)) == 1


async def test_flood_of_questions_is_capped(hass, manager):
    for n in range(12):
        await ask(manager, f"foxpost@pelda{n}.hu")
    assert len(issues(hass)) == 5


async def test_issues_go_with_the_entry(hass, entry, manager):
    await ask(manager)
    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()
    assert issues(hass) == []


async def test_microsoft_mailbox_asks_too(hass, mailbox, manager, graph):  # noqa: F811
    subject, text = mail("hu/foxpost_locker.txt")
    found = message("m1", "x@pelda.com", subject)
    found["from"]["emailAddress"]["name"] = "Foxpost"
    graph.messages += [found, message("m2", "peter@pelda.hu", f"Fw: {subject}")]
    graph.bodies |= {"m1": text, "m2": f"Feladó: FOXPOST &lt;no-reply@foxpost.hu&gt;<br>{text}"}
    await mailbox._async_update_data()
    assert {i.translation_key for i in issues(hass)} == {"unknown_sender", "unknown_forwarder"}


@pytest.mark.parametrize("options", [{"ai_task_entity": "ai_task.minta", "ai_all_mail": True}])
async def test_microsoft_mailbox_gives_the_ai_only_what_looks_like_a_parcel(mailbox, manager, graph, ai):  # noqa: F811
    shop, friend = message("m1", "info@bolt.hu", "Your parcel is on its way"), message("m2", "friend@example.com", "Szia")
    friend["bodyPreview"] = "Mikor jössz?"
    graph.messages += [shop, friend]
    graph.bodies["m1"] = "Tracking number 1000000001"
    await mailbox._async_update_data()
    assert len(graph.read) == 1 and "/m1" in graph.read[0] and len(ai.calls) == 1
    await mailbox._async_update_data()
    assert len(ai.calls) == 1


async def test_microsoft_mailbox_without_the_option_leaves_others_alone(mailbox, graph):  # noqa: F811
    graph.messages.append(message("m1", "info@bolt.hu", "Your parcel is on its way"))
    await mailbox._async_update_data()
    assert graph.read == []


@pytest.mark.parametrize("options", [{"ai_task_entity": "ai_task.minta", "ai_all_mail": True}])
async def test_unknown_senders_cannot_use_up_the_ai(hass, manager, ai):
    for n in range(25):
        await manager.async_process(f"info@bolt{n}.hu", "Your parcel", "Tracking number 1000000001", now(), BOX, ask_ai_always=True)
    assert len(ai.calls) == 20
    await manager.async_process("noreply@dhl.com", "Your parcel", "Tracking number 1000000001", now(), BOX)
    assert len(ai.calls) == 21


async def test_questions_without_an_answer_make_room_after_two_weeks(hass, manager):
    for n in range(5):
        await ask(manager, f"foxpost@pelda{n}.hu")
    for question in manager.questions.values():
        question["at"] = ago(days=15).isoformat()
    manager.async_tidy()
    assert issues(hass) == []
    await ask(manager)
    assert len(issues(hass)) == 1


async def test_an_answer_does_not_lose_the_mails_of_the_other_questions(hass, entry, manager):
    await ask(manager)
    await ask(manager, "foxpost@masik.hu")
    await answer(hass, issues(hass)[0], "no")
    first = next(i for i in issues(hass) if i.translation_placeholders["address"] == "foxpost@masik.hu")
    await hass.config_entries.async_reload(entry.entry_id)
    await answer(hass, first, "yes")
    assert len(entry.runtime_data.parcels()) == 1
