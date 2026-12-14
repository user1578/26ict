"""Decode structured TravelGuard results from the published AgentArts API."""

from collections.abc import Iterator
from decimal import Decimal, InvalidOperation
import json

from .agentarts_client import MAX_RESPONSE_BYTES, AgentArtsError


_START_TO_FINAL = {"workflow_started": "workflow_finished", "task_start": "task_end"}
_FAILURE_EVENTS = {"error", "exception", "node_wait", "workflow_blocked"}
_ERROR_FIELDS = ("error", "error_code", "error_msg", "error_message")
_WORKFLOW_SCHEMAS = {"WF_PlanPipeline": "travelguard.plan.v1", "WF_Replan": "travelguard.replan.v1"}
_JOURNEY_SCHEMAS = {"WF_PlanPipeline": "travelguard.journey.plan.v1", "WF_Replan": "travelguard.journey.replan.v1"}


class AgentArtsExecutionError(AgentArtsError):
    """The provider explicitly reported an unsuccessful or interrupted execution."""


def parse_agentarts_response(content_type: str, body: bytes, *, journey=False) -> dict:
    """Require a completed execution and the application-defined result field."""
    media_type = content_type.split(";", 1)[0].strip().lower()
    if media_type not in ("text/event-stream", "application/json"):
        raise AgentArtsError("AgentArts 响应类型不受支持")
    if not body or len(body) > MAX_RESPONSE_BYTES:
        raise AgentArtsError("AgentArts 响应大小无效")
    try:
        decoded = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise AgentArtsError("AgentArts 响应编码无效") from None

    if media_type == "application/json":
        response = _json_object(decoded)
        if _has_error(response):
            raise AgentArtsExecutionError("AgentArts 应用执行失败")
        raise AgentArtsError("AgentArts JSON 响应缺少完整的执行事件")

    result_json, workflow = _completed_output(decoded)
    return _candidate_batch(result_json, workflow, _JOURNEY_SCHEMAS if journey else _WORKFLOW_SCHEMAS)


def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_: str) -> None:
    raise ValueError("Invalid JSON number")


def _json_object(value: str) -> dict:
    try:
        data = json.loads(value, object_pairs_hook=_unique_keys, parse_float=Decimal, parse_constant=_reject_constant)
    except (ValueError, InvalidOperation, RecursionError):
        raise AgentArtsError("AgentArts 响应 JSON 格式无效") from None
    if not isinstance(data, dict):
        raise AgentArtsError("AgentArts 响应必须为 JSON 对象")
    return data


def _stream_events(text: str) -> Iterator[dict]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    partial_line = lines.pop()
    data_lines: list[str] = []
    event_name = ""
    for line in lines:
        if not line:
            if data_lines:
                event = _json_object("\n".join(data_lines))
                kind = event.get("event")
                if not isinstance(kind, str) or not kind or event_name not in ("", "message", kind):
                    raise AgentArtsError("AgentArts 响应事件格式无效")
                yield event
                data_lines.clear()
            event_name = ""
            continue

        field, _, value = line.partition(":")
        if field == "data":
            data_lines.append(value.removeprefix(" "))
        elif field == "event":
            event_name = value.removeprefix(" ")

    if data_lines or partial_line:
        raise AgentArtsError("AgentArts 响应在事件传输中中断")


def _has_error(payload: dict) -> bool:
    return any(payload.get(field) is not None for field in _ERROR_FIELDS)


def _completed_output(text: str) -> tuple[str, str | None]:
    start = None
    final = None
    end_message = None
    previous = None
    ended = False
    for event in _stream_events(text):
        kind = event["event"]
        if (kind in _FAILURE_EVENTS or _has_error(event) or (
            kind == "task_terminated" and not _ended_by_workflow(start, end_message, previous, event)
        )):
            raise AgentArtsExecutionError("AgentArts 应用执行失败、已终止或等待输入")
        if previous is not None and previous["event"] == "task_terminated" and kind != "task_end":
            raise AgentArtsError("AgentArts 响应执行事件顺序无效")
        if final is not None:
            if ended or kind != "end":
                raise AgentArtsError("AgentArts 响应结束事件顺序无效")
            ended = True
        elif start is None:
            if kind not in _START_TO_FINAL:
                raise AgentArtsError("AgentArts 响应缺少工作流或多智能体开始事件")
            start = event
        elif kind == _START_TO_FINAL[start["event"]]:
            final = event
        elif kind in (start["event"], "end"):
            raise AgentArtsError("AgentArts 响应执行事件顺序无效")
        elif start["event"] == "task_start" and kind == "message":
            output = _multi_agent_end_message(event)
            if output is not None:
                if end_message is not None:
                    raise AgentArtsError("AgentArts 多智能体响应包含多个候选输出")
                end_message = output
        previous = event

    if start is None or final is None or not ended:
        raise AgentArtsError("AgentArts 响应缺少完整的执行结果")
    if final["event"] == "workflow_finished":
        return _workflow_output(final), None
    _validate_task_end(start, final)
    if end_message is None:
        raise AgentArtsError("AgentArts 多智能体响应缺少可验证的最终候选输出")
    return end_message["text"], end_message["workflow_name"]


def _ended_by_workflow(start: dict | None, output: dict | None, previous: dict | None, event: dict) -> bool:
    # A route configured to terminate emits this event after its End node returns the answer.
    if start is None or start["event"] != "task_start" or output is None:
        return False
    if previous is None or previous["event"] != "workflow_end":
        return False
    task, completed, terminated = start.get("data"), previous.get("data"), event.get("data")
    if not all(isinstance(data, dict) for data in (task, completed, terminated)):
        return False
    conversation = start.get("conversation_id")
    workflow_id = output.get("workflow_id")
    return (
        isinstance(conversation, str) and bool(conversation.strip())
        and conversation == previous.get("conversation_id") == event.get("conversation_id")
        and isinstance(workflow_id, str) and bool(workflow_id.strip())
        and task.get("executionId") == terminated.get("execution_id")
        and completed.get("node_type") == terminated.get("node_type") == "jiuwen.end"
        and completed.get("should_interrupt") is False
        and completed.get("answer") == output["text"]
        and not _has_error(completed) and not _has_error(terminated)
        and all(completed.get(key) == terminated.get(key) == output[key]
                for key in ("workflow_id", "workflow_name", "node_id"))
    )


def _multi_agent_end_message(event: dict) -> dict | None:
    # TravelGuard binds a designated End reply to a structured result.
    data = event.get("data")
    if not isinstance(data, dict) or data.get("node_type") != "End":
        return None
    workflow = data.get("workflow_name")
    if not isinstance(workflow, str) or workflow not in _WORKFLOW_SCHEMAS:
        return None
    text = data.get("text")
    if text is None or text == "":
        return None
    node_id = data.get("node_id")
    if (
        not isinstance(text, str)
        or not isinstance(node_id, str)
        or not node_id.strip()
        or ("is_finished" in data and data["is_finished"] is not True)
        or _has_error(data)
    ):
        raise AgentArtsError("AgentArts 多智能体的结束节点输出无效")
    return data


def _validate_task_end(start: dict, final: dict) -> None:
    start_data = start.get("data")
    final_data = final.get("data")
    if not isinstance(start_data, dict) or not isinstance(final_data, dict):
        raise AgentArtsError("AgentArts 多智能体响应缺少任务信息")
    if _has_error(start_data) or _has_error(final_data) or final_data.get("status") not in (None, "succeeded"):
        raise AgentArtsError("AgentArts 多智能体任务未成功完成")
    execution_id = start_data.get("executionId")
    if (
        not isinstance(execution_id, str)
        or not execution_id.strip()
        or execution_id != final_data.get("executionId")
        or start.get("conversation_id") != final.get("conversation_id")
    ):
        raise AgentArtsError("AgentArts 多智能体响应任务不一致")


def _workflow_output(final: dict) -> str:
    data = final.get("data")
    if not isinstance(data, dict):
        raise AgentArtsError("AgentArts 工作流响应缺少最终输出")
    status = data.get("status")
    if (
        _has_error(data)
        or not isinstance(status, dict)
        or type(status.get("code")) is not int
        or status["code"] != 1
        or status.get("desc") != "succeeded"
    ):
        raise AgentArtsError("AgentArts 工作流未成功完成")

    outputs = data.get("outputs")
    result_json = outputs.get("responseContent") if isinstance(outputs, dict) else None
    if not isinstance(result_json, str):
        raise AgentArtsError("AgentArts 工作流缺少结构化候选输出")
    return result_json


def _candidate_batch(result_json: str, output_workflow: str | None, schemas: dict[str, str]) -> dict:
    batch = _json_object(result_json)
    workflow = batch.get("workflow")
    request_id = batch.get("request_id")
    options = batch.get("options")
    if (
        _has_error(batch)
        or not isinstance(workflow, str)
        or workflow not in schemas
        or (output_workflow is not None and output_workflow != workflow)
        or batch.get("schema_version") != schemas[workflow]
        or batch.get("status") != "ready_for_backend_verification"
        or not isinstance(request_id, str)
        or not request_id.strip()
        or not isinstance(options, list)
        or not options
        or not all(isinstance(option, dict) for option in options)
    ):
        raise AgentArtsError("AgentArts 最终候选批次不符合约定")
    return batch
