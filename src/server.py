# -*- coding: utf-8 -*-
"""reasonix-cards · MCP stdio server

暴露 MCP 工具给 Reasonix。工具返回 PNG 图片卡片，Reasonix 桌面端把
image content 内嵌渲染进聊天。

协议：MCP over stdio（JSON-RPC 2.0），零第三方依赖。
启用方式（Reasonix 全局 config.toml）：
    [[plugins]]
    name    = "reasonix-cards"
    command = "python"
    args    = ["D:\\reasonix-cards\\src\\server.py"]
"""
from __future__ import annotations

import json
import sys
import traceback

# 确保能 import 同目录的 cards 模块
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cards import render_card, png_to_image_content  # noqa: E402

SERVER_INFO = {
    "name": "reasonix-cards",
    "version": "0.1.0",
}

PROTOCOL_VERSION = "2025-06-18"

TOOLS = [
    {
        "name": "render_card",
        "description": (
            "生成一张可视化学习卡片 PNG，Reasonix 桌面端会把它内嵌渲染到聊天中。"
            "当前支持主题：taylor-intro（泰勒级数入门：sin(x) 的麦克劳林多项式逼近图 + 展开公式）。"
            "用于用视觉卡片讲解数学概念。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "enum": ["taylor-intro"],
                    "default": "taylor-intro",
                    "description": "卡片主题。当前支持 taylor-intro（泰勒级数入门）。",
                }
            },
            "additionalProperties": False,
        },
    }
]


def _text(content: str) -> dict:
    return {"type": "text", "text": content}


def _json_rpc(id, result):
    return {"jsonrpc": "2.0", "id": id, "result": result}


def _json_rpc_error(id, code, message):
    return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


def _read_message() -> str | None:
    """从 stdin 读一条 MCP 消息（Content-Length 帧）。"""
    headers = {}
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        name, _, value = line.decode("ascii").partition(":")
        headers[name.strip().lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    body = sys.stdin.buffer.read(length)
    return body.decode("utf-8")


def _send(payload: dict) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii"))
    sys.stdout.buffer.write(body)
    sys.stdout.buffer.flush()


def _handle(method: str, params: dict) -> dict:
    if method == "initialize":
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "tools/call":
        tool_name = params.get("name")
        tool_args = params.get("arguments") or {}
        if tool_name != "render_card":
            raise ValueError(f"unknown tool: {tool_name}")
        png = render_card(tool_args)
        content = [png_to_image_content(png)]
        return {"content": content, "isError": False}
    raise ValueError(f"unsupported method: {method}")


def main() -> int:
    while True:
        raw = _read_message()
        if raw is None:
            return 0
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            continue  # 忽略不可解析的行

        method = msg.get("method")
        params = msg.get("params") or {}
        msg_id = msg.get("id")

        if method == "notifications/initialized":
            continue
        if method == "notifications/cancelled":
            continue
        if method in ("ping", "notifications/ping"):
            # ping 没有 id 时是通知，只有带 id 的请求才回
            if msg_id is not None:
                _send(_json_rpc(msg_id, {}))
            continue

        if msg_id is None:
            # 没有 id 的通知类消息，静默忽略
            continue

        try:
            result = _handle(method, params)
            _send(_json_rpc(msg_id, result))
        except Exception as exc:  # noqa: BLE001
            err = _json_rpc_error(msg_id, -32603, str(exc))
            sys.stderr.write(traceback.format_exc())
            sys.stderr.flush()
            _send(err)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
