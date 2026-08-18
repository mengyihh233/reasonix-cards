# -*- coding: utf-8 -*-
"""用官方 MCP SDK 客户端验证（带逐步日志 + asyncio 总超时，防无限卡）。"""
import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    params = StdioServerParameters(
        command=sys.executable,
        args=["D:/reasonix-cards/src/server.py"],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            print(">> calling initialize", flush=True)
            init = await asyncio.wait_for(session.initialize(), timeout=20)
            print(">> initialize OK:", init, flush=True)

            print(">> calling list_tools", flush=True)
            tools = await asyncio.wait_for(session.list_tools(), timeout=20)
            print(">> list_tools:", [t.name for t in tools.tools], flush=True)

            print(">> calling render_card", flush=True)
            res = await asyncio.wait_for(
                session.call_tool("render_card", {"topic": "taylor-intro"}), timeout=30)
            print(">> call_tool content types:", [c.type for c in res.content], flush=True)
            for c in res.content:
                if c.type == "image":
                    print("   image mime:", c.mime_type, " data len:", getattr(c, 'data', None) and len(c.data or b""), flush=True)


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), timeout=90))
