import json
from decimal import Decimal

import pytest

from app.agentarts_client import AgentArtsError
from app.agentarts_response import parse_agentarts_response


_BATCH = {
    "schema_version": "travelguard.plan.v1",
    "workflow": "WF_PlanPipeline",
    "request_id": "fixture-request",
    "status": "ready_for_backend_verification",
    "options": [
        {
            "option_id": "fixture-option",
            "data_mode": "simulated",
            "status": "UNKNOWN",
            "checks": [{"id": "weather", "status": "UNKNOWN", "detail": "fixture"}],
        }
    ],
}
_RESULT_JSON = json.dumps(_BATCH)
_TASK_SCOPE = {"conversation_id": "fixture-conversation", "data": {"executionId": "fixture-task"}}
_TASK_START = {"event": "task_start", **_TASK_SCOPE}
_TASK_END = {"event": "task_end", **_TASK_SCOPE}
_WORKFLOW_START = {"event": "workflow_started", "data": {"start_time": 1700000000000}}
_END = {"event": "end"}


def _sse(*events: dict) -> bytes:
    return "".join(f"data: {json.dumps(event)}\n\n" for event in events).encode("utf-8")


def _workflow_result(result_json: str = _RESULT_JSON) -> dict:
    return {
        "event": "workflow_finished",
        "data": {
            "status": {"code": 1, "desc": "succeeded"},
            "outputs": {"responseContent": result_json, "user_fields": {}},
            "error_code": None,
            "error_message": None,
        },
    }


def _assumed_multi_agent_end(result_json: str = _RESULT_JSON, **metadata) -> dict:
    # InvokeRuntime documents the End metadata. A published sample with non-null End text is pending.
    return {
        "event": "message",
        "data": {
            "text": result_json,
            "node_type": "End",
            "node_id": "fixture-node-end",
            "workflow_name": "WF_PlanPipeline",
            **metadata,
        },
    }


@pytest.mark.parametrize(
    "workflow,schema_version",
    [("WF_PlanPipeline", "travelguard.plan.v1"), ("WF_Replan", "travelguard.replan.v1")],
)
def test_accepts_the_assumed_designated_end_message_after_multi_agent_completion(workflow, schema_version):
    batch = {**_BATCH, "schema_version": schema_version, "workflow": workflow}
    decoy = {"event": "message", "data": {"node_type": "LLM", "text": _RESULT_JSON}}
    output = _assumed_multi_agent_end(json.dumps(batch), workflow_name=workflow)

    result = parse_agentarts_response("text/event-stream", _sse(_TASK_START, decoy, output, _TASK_END, _END))

    assert result == batch


@pytest.fixture
def finished_multi_agent_stream():
    end_node = {
        "workflow_id": "fixture-workflow",
        "workflow_name": "WF_PlanPipeline",
        "node_id": "fixture-node-end",
        "node_type": "jiuwen.end",
    }
    conversation = {"conversation_id": _TASK_SCOPE["conversation_id"]}
    return [
        _TASK_START,
        _assumed_multi_agent_end(workflow_id="fixture-workflow"),
        _assumed_multi_agent_end("", workflow_id="fixture-workflow", is_finished=True),
        {"event": "workflow_end", **conversation,
         "data": {**end_node, "answer": _RESULT_JSON, "should_interrupt": False}},
        {"event": "task_terminated", **conversation,
         "data": {**end_node, "execution_id": _TASK_SCOPE["data"]["executionId"]}},
        _TASK_END,
        _END,
    ]


def test_reads_completed_workflow_when_end_node_terminates_controller(finished_multi_agent_stream):
    result = parse_agentarts_response("text/event-stream", _sse(*finished_multi_agent_stream))

    assert result == _BATCH


@pytest.mark.parametrize(
    "event_index,field,value",
    [
        (3, "should_interrupt", True),
        (3, "answer", "unexpected output"),
        (4, "execution_id", "other-task"),
        (4, "workflow_id", "other-workflow"),
        (4, "node_id", "other-node"),
        (4, "error_code", "fixture-apikey"),
    ],
)
def test_rejects_termination_without_matching_successful_end(finished_multi_agent_stream, event_index, field, value):
    finished_multi_agent_stream[event_index]["data"][field] = value

    with pytest.raises(AgentArtsError) as raised:
        parse_agentarts_response("text/event-stream", _sse(*finished_multi_agent_stream))

    assert "fixture-apikey" not in str(raised.value)


@pytest.mark.parametrize(
    "metadata",
    [
        {"node_id": None},
        {"node_type": "LLM"},
        {"workflow_name": "WF_Validate_Candidate"},
        {"workflow_name": "WF_Replan"},
        {"is_finished": False},
    ],
    ids=["missing-node", "llm-chunk", "unrelated-workflow", "different-route", "unfinished-output"],
)
def test_multi_agent_requires_matching_workflow_and_complete_end_text(metadata):
    output = _assumed_multi_agent_end(**metadata)

    with pytest.raises(AgentArtsError):
        parse_agentarts_response("text/event-stream", _sse(_TASK_START, output, _TASK_END, _END))


@pytest.mark.parametrize(
    "tail",
    [
        (_TASK_END,),
        (_END,),
        (_assumed_multi_agent_end(), _TASK_END, _END),
        ({"event": "workflow_blocked"}, _TASK_END, _END),
        ({"event": "task_terminated"}, _TASK_END, _END),
        ({"event": "error", "data": {"message": "fixture-apikey"}}, _TASK_END, _END),
        ({**_TASK_END, "data": {"executionId": "other-task"}}, _END),
        ({**_TASK_END, "data": {**_TASK_SCOPE["data"], "error_code": "fixture-apikey"}}, _END),
    ],
    ids=["no-end", "no-task-end", "duplicate", "blocked", "terminated", "error", "different-task", "task-error"],
)
def test_multi_agent_rejects_incomplete_ambiguous_or_failed_execution(tail):
    body = _sse(_TASK_START, _assumed_multi_agent_end(), *tail)

    with pytest.raises(AgentArtsError) as raised:
        parse_agentarts_response("text/event-stream", body)

    assert "fixture-apikey" not in str(raised.value)


def test_reads_the_published_workflow_end_output_with_exact_decimals():
    result_json = _RESULT_JSON.replace('"option_id":', '"cost": 100000000000.123456789, "option_id":')
    decoy = {"event": "message", "data": {"summary": "Synthetic message", "is_finished": True}}
    body = _sse(_WORKFLOW_START, decoy, _workflow_result(result_json), _END)
    body = body.replace(b"\n", b"\r\n")

    batch = parse_agentarts_response("Text/Event-Stream; charset=UTF-8", b": keep-alive\r\n\r\n" + body)

    assert batch["schema_version"] == "travelguard.plan.v1"
    assert batch["options"][0]["option_id"] == "fixture-option"
    assert batch["options"][0]["cost"] == Decimal("100000000000.123456789")


@pytest.mark.parametrize(
    "result_json",
    [
        "Candidate batch follows: " + _RESULT_JSON,
        _RESULT_JSON.replace("travelguard.plan.v1", "travelguard.candidate_batch.v1"),
        _RESULT_JSON.replace('"schema_version":', '"schema_version": "duplicate", "schema_version":'),
        json.dumps({**_BATCH, "options": [True]}),
        json.dumps({**_BATCH, "options": []}),
        json.dumps({**_BATCH, "status": "needs_information"}),
        _RESULT_JSON.replace('"option_id":', '"cost": NaN, "option_id":'),
        _RESULT_JSON.replace('"options":', '"error": "fixture-apikey", "options":'),
    ],
    ids=["prose", "intermediate-schema", "duplicate-key", "non-object-result", "empty", "needs-input", "nan", "batch-error"],
)
def test_rejects_unusable_workflow_batches(result_json):
    with pytest.raises(AgentArtsError) as raised:
        parse_agentarts_response("text/event-stream", _sse(_WORKFLOW_START, _workflow_result(result_json), _END))

    assert "fixture-apikey" not in str(raised.value)


@pytest.mark.parametrize("status", [{"code": 1, "desc": "waiting"}, {"code": 2, "desc": "failed"}])
def test_workflow_output_requires_successful_execution_status(status):
    final = _workflow_result()
    final["data"]["status"] = status

    with pytest.raises(AgentArtsError):
        parse_agentarts_response("text/event-stream", _sse(_WORKFLOW_START, final, _END))


@pytest.mark.parametrize("event", ["error", "exception", "node_wait", "workflow_blocked", "task_terminated"])
def test_terminal_errors_and_blocks_invalidate_a_workflow_batch(event):
    failure = {"event": event, "data": {"message": "fixture-apikey"}}
    with pytest.raises(AgentArtsError) as raised:
        parse_agentarts_response("text/event-stream", _sse(_WORKFLOW_START, _workflow_result(), failure, _END))

    assert "fixture-apikey" not in str(raised.value)


@pytest.mark.parametrize(
    "body",
    [
        _sse(_WORKFLOW_START, _workflow_result()),
        _sse(_WORKFLOW_START, _END),
        _sse(_WORKFLOW_START, _workflow_result(), _workflow_result(), _END),
        _sse(_WORKFLOW_START, _workflow_result(), _END)[:-1],
        _sse(_WORKFLOW_START, _workflow_result(), _END) + b'data: {"event":"error"}',
    ],
    ids=["no-end", "no-final", "duplicate-final", "incomplete-end-frame", "trailing-partial-event"],
)
def test_rejects_incomplete_or_ambiguous_workflow_streams(body):
    with pytest.raises(AgentArtsError):
        parse_agentarts_response("text/event-stream", body)


@pytest.mark.parametrize(
    "decoy",
    [
        {"event": "message", "data": {"text": _RESULT_JSON, "is_finished": True}},
        {"event": "summary_response", "role": "assistant", "content": _RESULT_JSON},
        {"event": "plugin_end", "content": {"result_json": _RESULT_JSON}},
        {"event": "workflow_end", "data": {"outputs": {"result_json": _RESULT_JSON}}},
        {
            "event": "node_finished",
            "data": {"node_type": "End", "status": {"code": 0}, "outputs": {"result_json": _RESULT_JSON}},
        },
        {
            "event": "workflow_node_message",
            "data": {"componentType": "End", "outputs": {"result_json": _RESULT_JSON}},
        },
        {
            "event": "workflow_finished",
            "data": {
                "status": {"code": 1, "desc": "succeeded"},
                "outputs": {"responseContent": _RESULT_JSON},
            },
        },
    ],
    ids=["message", "summary", "plugin", "workflow", "node", "debug", "workflow-mode-final"],
)
def test_multi_agent_ignores_structured_json_in_intermediate_events(decoy):
    with pytest.raises(AgentArtsError):
        parse_agentarts_response("text/event-stream", _sse(_TASK_START, decoy, _TASK_END, _END))


@pytest.mark.parametrize(
    "content_type,body",
    [
        ("application/json", b'{"error_code":"AgentArts.500","error_msg":"fixture-apikey"}'),
        ("application/json", b'{"event":"message","data":{"text":"fixture-apikey"}}'),
        ("application/json", b'{"event":"fixture-apikey"'),
        ("text/event-stream", b'data: {"event":"fixture-apikey"\n\n'),
        ("text/event-stream", b"data: fixture-apikey\xff\n\n"),
        ("text/html; fixture-apikey", b"<html>fixture-apikey</html>"),
    ],
    ids=["json-error", "json-fragment", "broken-json", "broken-sse", "binary", "unsupported-media"],
)
def test_response_errors_exclude_response_content(content_type, body):
    with pytest.raises(AgentArtsError) as raised:
        parse_agentarts_response(content_type, body)

    assert "fixture-apikey" not in str(raised.value)
    assert raised.value.__cause__ is None
