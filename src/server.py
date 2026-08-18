# -*- coding: utf-8 -*-
"""reasonix-cards · MCP stdio server

暴露 MCP 工具给 Reasonix。工具返回 PNG 图片卡片，Reasonix 桌面端把
image content 内嵌渲染进聊天。

协议：MCP over stdio（JSON-RPC 2.0，newline-delimited JSON，NDJSON），零第三方依赖。
当前 MCP stdio transport 用「每行一个 JSON 消息」的 NDJSON 格式（见官方
mcp/client/stdio.py：`data = (json + "\\n").encode(...)`），不再使用旧的
Content-Length 帧。

启用方式（Reasonix 全局 config.toml）：
    [[plugins]]
    name    = "reasonix-cards"
    command = "C:\\Users\\lsy08\\python.exe"
    args    = ["D:\\reasonix-cards\\src\\server.py"]
"""
from __future__ import annotations

import json
import sys
import traceback

# 确保能 import 同目录的 cards 模块
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from cards import (  # noqa: E402
    render_card_to_file,
    markdown_image,
    png_to_image_content,
)

SERVER_INFO = {
    "name": "reasonix-cards",
    "version": "0.1.0",
}

PROTOCOL_VERSION = "2025-06-18"

TOOLS = [
    {
        "name": "render_card",
        "description": (
            "生成一张可视化学习卡片 PNG 并写入磁盘，返回可点击打开/内嵌的 markdown 图片链接"
            "（file:///<绝对路径>），同时附带图片的二进制 image content。"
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
                },
                "output_file": {
                    "type": "string",
                    "description": "PNG 输出文件名（可含子路径），默认写到输出目录。省略则用主题默认名。",
                },
            },
            "additionalProperties": False,
        },
    }
]


def _json_rpc(id, result):
    return {"jsonrpc": "2.0", "id": id, "result": result}


def _json_rpc_error(id, code, message):
    return {"jsonrpc": "2.0", "id": id, "error": {"code": code, "message": message}}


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
        # 写 PNG 到磁盘，返回可打开的 markdown 图片链接 + 二进制 image content
        out_path = render_card_to_file(tool_args)
        markdown_link = markdown_image(out_path, "学习卡片")
        png = open(out_path, "rb").read()
        content = [
            {"type": "text", "text": markdown_link},
            png_to_image_content(png),
        ]
        return {"content": content, "isError": False}
    raise ValueError(f"unsupported method: {method}")


def main() -> int:
    """NDJSON 主循环：stdin 逐行读取 JSON-RPC 消息，stdout 逐行回 JSON。

    全部使用字节级 I/O（sys.stdin.buffer / stdout.buffer）以 UTF-8 传输，
    避免 Windows 控制台代码页（GBK）把中文 json 重新编码坏掉。
    """
    stdin_b = sys.stdin.buffer
    stdout_b = sys.stdout.buffer
    stderr_b = sys.stderr.buffer

    def write_line(obj: dict) -> None:
        payload = json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"
        stdout_b.write(payload)
        stdout_b.flush()

    MAX_LINE = 1 << 20  # 1 MiB

    while True:
        raw_line = stdin_b.readline(MAX_LINE + 1)
        if not raw_line:
            break  # EOF
        # readline(n) 在行超限时返回前 n 字节且未含换行 → 丢弃剩余直到换行
        if len(raw_line) > MAX_LINE:
            rest = stdin_b.readline()  # 读完这一行的剩余部分，避免破坏后续帧边界
            if not rest:
                break
            continue

        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
            continue  # 忽略不可解析或深嵌套的行（防崩溃）

        if not isinstance(msg, dict):  # 顶层只能是 JSON 对象，防非 dict 触发崩溃
            continue

        method = msg.get("method")
        params = msg.get("params") or {}
        msg_id = msg.get("id")

        if method in ("notifications/initialized", "notifications/cancelled"):
            continue
        if method == "ping":
            if msg_id is not None:
                write_line(_json_rpc(msg_id, {}))
            continue
        if method == "notifications/ping":
            continue

        if msg_id is None:
            continue  # 无 id 的通知，静默忽略

        try:
            result = _handle(method, params)
            write_line(_json_rpc(msg_id, result))
        except Exception:  # noqa: BLE001
            # 详情仅写入宿主日志（stderr），客户端只收固定的通用错误标识，不泄露实现细节
            stderr_b.write(traceback.format_exc().encode("utf-8", errors="replace"))
            stderr_b.flush()
            write_line(_json_rpc_error(msg_id, -32603, "InternalError"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
