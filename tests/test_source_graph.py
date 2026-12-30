"""Mails from Microsoft Graph."""
from unittest.mock import AsyncMock, MagicMock

from homeassistant.helpers import issue_registry as ir  # noqa: F401
from homeassistant.helpers.update_coordinator import UpdateFailed
import pytest

from custom_components.multiparcel.sources.graph import GraphMailbox

from .common import ago, mail, now


def message(id_, sender, subject, when=None, folder="inbox"):
    return {"id": id_, "subject": subject, "parentFolderId": folder,
            "from": {"emailAddress": {"address": sender}},
            "receivedDateTime": (when or now()).isoformat()}


class Graph:
    """Answers like Microsoft Graph."""

    def __init__(self):
        self.messages, self.bodies, self.asked, self.status = [], {}, [], 200

    async def request(self, method, url, **kwargs):
        self.asked.append(str(url))
        path = str(url).split("/me/")[1]
        if path.startswith("mailFolders/"):
            data = {"id": path.split("/")[1].split("?")[0]}
        elif path.startswith("messages/"):
            data = {"body": {"content": self.bodies[path.split("/")[1].split("?")[0]]}}
        else:
            data = {"value": self.messages}
        answer = MagicMock(status=self.status)
        answer.json = AsyncMock(return_value=data)
        return answer

    @property
    def read(self):
        return [u for u in self.asked if "/messages/" in u]


@pytest.fixture
def graph():
    return Graph()


@pytest.fixture
def mailbox(hass, entry, manager, graph):
    session = MagicMock(async_request=graph.request)
    return GraphMailbox(hass, entry, manager, session)


def locker(graph, id_="m1", when=None, folder="inbox"):
    subject, text = mail("hu/foxpost_locker.txt")
    text = text.replace("2026-12-27", f"{ago(days=-3):%Y-%m-%d}")  # a parcel past its deadline is forgotten
    graph.messages.append(message(id_, "no-reply@foxpost.hu", subject, when, folder))
    graph.bodies[id_] = "<p>" + text.replace("\n", "</p><p>") + "</p>"


async def test_only_carrier_mail_body_is_fetched(mailbox, manager, graph):
    graph.messages.append(message("private", "friend@example.com", "Szia"))
    locker(graph)
    await mailbox._async_update_data()
    assert len(graph.read) == 1 and "/m1" in graph.read[0]
    assert len(manager.parcels()) == 1


async def test_junk_and_sent_folders_skipped(mailbox, manager, graph):
    for folder in ("junkemail", "sentitems", "drafts"):
        locker(graph, folder, folder=folder)
    await mailbox._async_update_data()
    assert graph.read == [] and manager.parcels() == []


async def test_message_handled_once_across_overlap(mailbox, graph):
    locker(graph)
    await mailbox._async_update_data()
    await mailbox._async_update_data()
    assert len(graph.read) == 1


async def test_first_run_reads_fourteen_days_without_events(hass, mailbox, manager, graph):
    heard = []
    hass.bus.async_listen("multiparcel_parcel_registered", heard.append)
    locker(graph, when=ago(days=3))
    await mailbox._async_update_data()
    await hass.async_block_till_done()
    assert len(manager.parcels()) == 1 and heard == []
    asked = next(u for u in graph.asked if "receivedDateTime" in u)
    assert ago(days=14).astimezone(__import__("datetime").UTC).strftime("%Y-%m-%d") in asked
    subject, text = mail("hu/foxpost_pre.txt")
    graph.messages.append(message("m2", "no-reply@foxpost.hu", subject))
    graph.bodies["m2"] = text.replace("0001", "0002")
    await mailbox._async_update_data()
    await hass.async_block_till_done()
    assert len(heard) == 1


async def test_failed_first_run_starts_over(mailbox, manager, graph):
    graph.status = 503
    with pytest.raises(UpdateFailed):
        await mailbox._async_update_data()
    assert manager.graph_since is None


async def test_401_starts_reauth(hass, entry, mailbox, graph):
    graph.status = 401
    with pytest.raises(UpdateFailed):
        await mailbox._async_update_data()
    await hass.async_block_till_done()
    assert [f["step_id"] for f in hass.config_entries.flow.async_progress()] == ["reauth_microsoft"]


async def test_read_again_brings_back_nothing_received(mailbox, manager, graph):
    locker(graph, when=ago(hours=5))
    await mailbox._async_update_data()
    manager.async_mark_received("CLFOX100000000000001")
    assert await mailbox.async_read_old(7) == 1
    assert manager.parcels() == []
