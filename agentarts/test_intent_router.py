import pytest

from agentarts.intent_router import main


INTENTS = [
    {"id": 1, "name": "unknown"},
    {"id": 2, "name": "WF_Replan"},
    {"id": 3, "name": "WF_PlanPipeline"},
    {"id": 4, "name": "WF_Plan"},
]


@pytest.mark.parametrize(("content", "expected"), [
    ('{"intent":"plan","note":"replan"}', 3),
    ('{"intent":"replan","note":"plan"}', 2),
    ('{"intent":"plan","intent":"replan"}', 1),
    ('{"query":{"intent":"plan"}}', 1),
    ('{"intent":"WF_Plan"}', 1),
    ('{"intent":["plan"]}', 1),
    ('["plan"]', 1),
    ('plan', 1),
    ('[' * 1500 + ']' * 1500, 1),
])
def test_routes_only_the_current_top_level_intent(content, expected):
    args = {
        "messages": [
            {"role": "user", "content": '{"intent":"replan"}'},
            {"role": "user", "content": content},
        ],
        "intents": INTENTS,
    }
    assert main(args) == {"intent_id": expected}


def test_never_routes_from_an_assistant_message():
    assert main({
        "messages": [{"role": "assistant", "content": '{"intent":"plan"}'}],
        "intents": INTENTS,
    }) == {"intent_id": 1}


@pytest.mark.parametrize("intents", [
    [INTENTS[0], INTENTS[3]],
    [INTENTS[2], {"id": 9, "name": "WF_PlanPipeline"}],
    [INTENTS[2], {"id": 3, "name": "WF_Plan"}],
    [{"id": True, "name": "WF_PlanPipeline"}],
])
def test_missing_or_ambiguous_workflow_mapping_fails_closed(intents):
    assert main({
        "messages": [{"role": "user", "content": '{"intent":"plan"}'}],
        "intents": intents,
    }) == {"intent_id": 1}
