"""The AI fallback through the real AI task integration, with a pretended model."""
from homeassistant.components.ai_task import AITaskEntity, AITaskEntityFeature, GenDataTaskResult
from homeassistant.setup import async_setup_component
import pytest

from .common import now
from .test_ai_extract import DHL, GOOD, SUBJECT, TEXT


@pytest.fixture
def options():
    return {"country": "DE", "ai_task_entity": "ai_task.minta"}


async def test_real_ai_task_gets_a_structure_it_can_check(hass, manager):
    asked = []

    class Model(AITaskEntity):
        _attr_name = "minta"
        _attr_supported_features = AITaskEntityFeature.GENERATE_DATA

        async def _async_generate_data(self, task, chat_log):
            asked.append(task)
            return GenDataTaskResult(conversation_id=chat_log.conversation_id, data=task.structure(dict(GOOD)))

    for name in ("homeassistant", "conversation", "ai_task"):
        assert await async_setup_component(hass, name, {})
    await hass.data["ai_task"].async_add_entities([Model()])
    assert await manager.async_process(DHL, SUBJECT, TEXT, now(), "")
    assert manager.parcels()[0]["barcode"] == "JD0100000000000001"
    assert TEXT in asked[0].instructions
