"""AgentArts invocation for the two synthetic integration scenarios."""

import json
import os
from pathlib import Path
from uuid import uuid4

import httpx


FIXTURES = Path(__file__).with_name("fixtures")


def fixture(name):
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def decode_result(value):
    if isinstance(value, str):
        value = value.strip()
        if value.startswith(("```json\n", "```\n")) and value.endswith("\n```"):
            value = "\n".join(value.splitlines()[1:-1])
        value = json.loads(value)
    if not isinstance(value, dict):
        raise ValueError("AgentArts 应返回一个 JSON 对象")
    return value


def read_events(lines, expected):
    chunks = {}
    completed = False
    received = 0
    for line in lines:
        received += len(line)
        if received > 2_000_000:
            raise ValueError("AgentArts 响应过大")
        if not line.startswith("data:"):
            continue
        event = decode_result(line.removeprefix("data:").strip())
        kind = event.get("event")
        if kind in {"error", "exception", "task_terminated"}:
            raise ValueError("AgentArts 执行出错或终止")
        if kind == "end":
            completed = True
            break
        if kind == "message":
            data = event.get("data") or {}
            piece = data.get("text") or event.get("content")
            if isinstance(piece, str):
                key = (data.get("workflow_id"), data.get("node_id"), data.get("index"))
                chunks.setdefault(key, []).append(piece)
    if not completed:
        raise ValueError("AgentArts 响应结束标记缺失")

    matches = []
    for pieces in chunks.values():
        try:
            result = decode_result("".join(pieces))
        except ValueError:
            continue
        if expected(result) and result not in matches:
            matches.append(result)
    if len(matches) != 1:
        raise ValueError("未收到唯一、完整的 AgentArts 业务结果")
    return matches[0]


def invoke(query, expected):
    """Read only the application result. Proof of an actual cloud run requires deployment."""
    target = httpx.URL(os.environ["TRAVELGUARD_AGENTARTS_URL"])
    if target.scheme != "https" or not target.host or not target.path.endswith("/invocations"):
        raise ValueError("请配置 AgentArts 的 HTTPS 调用路径")
    key = os.environ["TRAVELGUARD_AGENTARTS_API_KEY"].strip()
    if not key:
        raise ValueError("AgentArts 调用凭证为空")
    request_id = uuid4().hex
    with httpx.stream(
        "POST", target, timeout=60.0, follow_redirects=False,
        headers={
            "Authorization": f"Bearer {key}",
            "x-hw-agentarts-session-id": request_id,
            "X-Request-Id": request_id,
        },
        json={"query": json.dumps(query, ensure_ascii=False)},
    ) as response:
        response.raise_for_status()
        if "text/event-stream" in response.headers.get("content-type", ""):
            return read_events(response.iter_lines(), expected)
        result = decode_result(response.read().decode("utf-8"))
        if not expected(result):
            raise ValueError("AgentArts JSON 响应与请求类型不匹配")
        return result


def sample_result(scenario, query):
    if scenario == "plan":
        reference = fixture("plan-evidence")
        return {
            "workflow": "WF_PlanPipeline", "data_mode": "simulation", "status": "PASS",
            "draft_status": "awaiting_user_confirmation", "auto_submit": False,
            "selected_option_id": reference["candidate"]["option_id"],
            "draft": reference["candidate"], "budget_result": reference["budget_result"],
            "verify_result": {"status": "PASS", "option_id": reference["candidate"]["option_id"]},
        }
    return {
        "trip_id": query["trip_id"], "base_version": query["formal_version"],
        "event_ids": [item["event_id"] for item in query["active_events"]],
        "draft_status": "needs_information", "options": [], "official_version_unchanged": True,
        "warnings": [
            "下午展馆闭馆，原返程线路增加 25 分钟。",
            "已预约的 A1 没有获准变更，保留原安排。",
            "缺少已核实的替代路线、步行和费用资料，无法确认按时到站。",
        ],
    }
