# -*- coding: utf-8 -*-
"""自建 MCP stdio 测试客户端：验证 reasonix-cards server 可正常握手并生成卡片。

用法：python scripts/test-client.py [out.png]
"""
from __future__ import annotations

import base64
import json
import subprocess
import sys
import os

OUT = sys.argv[1] if len(sys.argv) > 1 else "examples/taylor-intro.png"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SERVER = os.path.join(ROOT, "src", "server.py")


def write_msg(proc, obj):
    body = json.dumps(obj).encode("utf-8")
    proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii"))
    proc.stdin.write(body)
    proc.stdin.flush()


def read_msg(proc):
    headers = {}
    while True:
        line = proc.stdout.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        name, _, value = line.decode("ascii").partition(":")
        headers[name.strip().lower()] = value.strip()
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    body = proc.stdout.read(length)
    return json.loads(body.decode("utf-8"))


def main():
    proc = subprocess.Popen(
        [sys.executable, SERVER],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    )

    # 1) initialize
    write_msg(proc, {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "test-client", "version": "0.0.1"},
        },
    })
    init = read_msg(proc)
    print("initialize ->", json.dumps(init.get("result", init), ensure_ascii=False))

    # 2) initialized 通知
    write_msg(proc, {
        "jsonrpc": "2.0", "method": "notifications/initialized", "params": {},
    })

    # 3) tools/list
    write_msg(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    tl = read_msg(proc)
    tools = tl["result"]["tools"]
    print("tools/list ->", [t["name"] for t in tools])

    # 4) tools/call render_card
    write_msg(proc, {
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "render_card", "arguments": {"topic": "taylor-intro"}},
    })
    tc = read_msg(proc)
    content = tc.get("result", {}).get("content", [])
    images = [c for c in content if c.get("type") == "image"]
    print("tools/call -> content types:", [c.get("type") for c in content],
          "| isError:", tc.get("result", {}).get("isError"))
    if images:
        png = base64.b64decode(images[0]["data"])
        os.makedirs(os.path.dirname(OUT) or ".", exist_ok=True)
        with open(OUT, "wb") as f:
            f.write(png)
        print(f"已写出卡片 PNG: {OUT} ({len(png)} bytes)")
    else:
        print("!! 未收到 image content")
        print(json.dumps(tc, ensure_ascii=False)[:2000])

    proc.stdin.close()
    proc.wait(timeout=30)


if __name__ == "__main__":
    main()
