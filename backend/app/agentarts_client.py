"""Server-side transport and a one-request probe for TravelGuard_Main."""

import argparse
from dataclasses import dataclass, field
import json
from math import isfinite
import os
from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from .config import load_local_env


MAX_RESPONSE_BYTES = 2 * 1024 * 1024
ENV_PREFIX = "TRAVELGUARD_AGENTARTS_"


class AgentArtsError(RuntimeError):
    """A safe diagnostic without secrets, query content or upstream response text."""


@dataclass(frozen=True)
class AgentArtsSettings:
    endpoint: str
    runtime_name: str
    api_key: str = field(repr=False)
    timeout_seconds: float

    @classmethod
    def from_env(cls) -> "AgentArtsSettings":
        endpoint, runtime_name, api_key = (
            os.getenv(ENV_PREFIX + name, "").strip()
            for name in ("ENDPOINT", "RUNTIME_NAME", "API_KEY")
        )
        try:
            url = urlsplit(endpoint)
            valid_origin = (
                url.scheme == "https"
                and url.hostname
                and url.username is None
                and url.path in ("", "/")
                and url.port != 0
                and not any(c.isspace() or c in "?#\\" or not c.isprintable() for c in endpoint)
            )
        except ValueError:
            valid_origin = False
        if not valid_origin:
            raise AgentArtsError(f"{ENV_PREFIX}ENDPOINT 需填写部署后提供的 HTTPS 服务地址，不含调用路径")
        if not re.fullmatch(r"[a-z](?:[a-z0-9-]{0,46})[a-z0-9]", runtime_name):
            raise AgentArtsError(f"{ENV_PREFIX}RUNTIME_NAME 需填写部署后显示的运行时名称")
        if not re.fullmatch(r"[!-~]+", api_key):
            raise AgentArtsError(f"{ENV_PREFIX}API_KEY 需填写运行时的入站 API Key")

        try:
            timeout = float(os.getenv(ENV_PREFIX + "TIMEOUT_SECONDS", "") or "90")
        except ValueError:
            timeout = 0
        if not isfinite(timeout) or timeout <= 0:
            raise AgentArtsError(f"{ENV_PREFIX}TIMEOUT_SECONDS 需为正数")
        return cls(f"https://{url.netloc}", runtime_name, api_key, timeout)


@dataclass(frozen=True)
class AgentArtsInvocation:
    trace_id: str
    session_id: str
    status_code: int
    content_type: str
    body: bytes = field(repr=False)


def invoke_agentarts(
    settings: AgentArtsSettings,
    payload: dict,
    *,
    transport: httpx.BaseTransport | None = None,
) -> AgentArtsInvocation:
    """Call the published API once. A transport response does not validate any candidate."""
    if not isinstance(payload, dict) or payload.get("intent") not in ("plan", "replan"):
        raise AgentArtsError("AgentArts 请求的 intent 须为 plan 或 replan")
    request_id = payload.get("request_id")
    if not isinstance(request_id, str) or not request_id.strip():
        raise AgentArtsError("AgentArts 请求缺少 request_id")
    try:
        query = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        request_body = json.dumps({"query": query}, ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError, RecursionError):
        raise AgentArtsError("AgentArts 请求必须是有效的 JSON 对象") from None

    trace_id = uuid4().hex
    session_id = uuid4().hex
    headers = {
        "Accept": "text/event-stream, application/json",
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.api_key}",
        "X-Invoke-Mode": "published",
        "X-Request-Id": trace_id,
        "x-hw-agentarts-session-id": session_id,
    }
    url = f"{settings.endpoint}/runtimes/{settings.runtime_name}/invocations"
    timeout = httpx.Timeout(settings.timeout_seconds, connect=min(5.0, settings.timeout_seconds))
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False, transport=transport) as client:
            with client.stream("POST", url, headers=headers, content=request_body) as response:
                if not response.is_success:
                    raise AgentArtsError(f"AgentArts 返回 HTTP {response.status_code}，追踪 ID {trace_id}")
                media_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
                if media_type not in ("text/event-stream", "application/json"):
                    raise AgentArtsError(f"AgentArts 响应类型不受支持，追踪 ID {trace_id}")
                body = bytearray()
                for chunk in response.iter_bytes():
                    if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise AgentArtsError(f"AgentArts 响应超过大小上限，追踪 ID {trace_id}")
                    body.extend(chunk)
                if not body:
                    raise AgentArtsError(f"AgentArts 响应为空，追踪 ID {trace_id}")
                return AgentArtsInvocation(trace_id, session_id, response.status_code, media_type, bytes(body))
    except httpx.TimeoutException:
        raise AgentArtsError(f"AgentArts 调用超时，追踪 ID {trace_id}") from None
    except (httpx.HTTPError, httpx.InvalidURL):
        raise AgentArtsError(f"AgentArts 连接或读取失败，追踪 ID {trace_id}") from None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="检查 AgentArts 配置或显式调用一次已部署运行时")
    parser.add_argument("--request", type=Path, help="发送这份结构化 JSON，请求可能计费")
    args = parser.parse_args(argv)
    try:
        load_local_env()
        settings = AgentArtsSettings.from_env()
        if args.request is None:
            print("AgentArts 仅检查本地配置，配置格式通过。")
            return 0
        payload = json.loads(args.request.read_text(encoding="utf-8-sig"))
        result = invoke_agentarts(settings, payload)
    except AgentArtsError as error:
        print(error, file=sys.stderr)
        return 1
    except (ValueError, OSError, RecursionError):
        print("无法读取本地配置或解析请求 JSON。", file=sys.stderr)
        return 1
    print(f"收到 HTTP {result.status_code} {result.content_type}，"
          f"{len(result.body)} 字节，追踪 ID {result.trace_id}。业务结果待单独核验。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
