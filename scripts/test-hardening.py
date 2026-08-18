# -*- coding: utf-8 -*-
"""加固回归测试（Windows 友好，无 select 依赖）。

原理：把一组恶意/畸形输入写入临时文件，以服务器进程的 stdin 喂入，
检查 server 处理完整个文件后是否稳定退出（不崩溃）。

覆盖（对应安全加固点）：
  1. 顶层非 dict 的合法 JSON（数组/字符串/数字）——应被忽略，不崩溃
  2. 超长行（>1 MiB）——应被截断丢弃，不崩溃
  3. 深嵌套 JSON（触发 RecursionError）——应被捕获，不崩溃
  4. 非 JSON 文本——应被忽略

正常功能（initialize/tools/render_card）由 scripts/test-official-sdk.py 覆盖，
本脚本只专注健壮性（不崩溃）。
"""
import json
import os
import subprocess
import sys
import tempfile

SERVER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "src", "server.py")

DE = "%d".encode()  # unused, avoids lint noise
MAX_LINE = 1 << 20


def build_input() -> bytes:
    lines = []
    # 1) 顶层非 dict
    lines.append(json.dumps([1, 2, 3]))
    lines.append(json.dumps("just-a-string"))
    lines.append(json.dumps(12345))
    lines.append(json.dumps(True))
    lines.append(json.dumps(None))
    # 4) 非 JSON 文本
    lines.append("not-json-at-all")
    lines.append("{bad json")
    # 3) 深嵌套 JSON（约 2000 层，触发 RecursionError）——单行
    deep = '{"a":' * 2000 + '1' + '}' * 2000
    lines.append(deep)
    # 一段正常的 initialize，确认文件末尾能正常走到
    lines.append(json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "harden", "version": "1"}},
    }))
    data = ("\n".join(lines) + "\n").encode("utf-8")
    # 2) 超长行（>1 MiB 无换行），附加在末尾
    data += b"{" + b"A" * (MAX_LINE + 100000) + b"}\n"
    return data


def main() -> int:
    payload = build_input()

    with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
        f.write(payload)
        in_path = f.name

    try:
        with open(in_path, "rb") as fin:
            proc = subprocess.run(
                [sys.executable, SERVER],
                stdin=fin,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=60,
            )
    finally:
        os.unlink(in_path)

    rc = proc.returncode
    stderr = proc.stderr.decode("utf-8", errors="replace")
    # stderr 允许出现正常异常日志，但进程必须稳定退出（0），且不能因畸形输入而异常崩溃
    # （若 RecursionError 未捕获，进程会在处理深嵌套行时抛 unhandled 退出非 0）
    print(f"退出码: {rc}")
    print(f"stdout 长度: {len(proc.stdout)} (应含 initialize 响应)")
    ok_stdout = b'"result"' in proc.stdout
    crash_markers = ["RecursionError", "AttributeError", "UnicodeDecodeError",
                     "JSONDecodeError"]
    leaked = [m for m in crash_markers if m in stderr]
    print(f"stderr 中出现未捕获异常关键字: {leaked if leaked else '无'}")
    print(f"stdout 含正常 initialize 响应: {ok_stdout}")

    healthy = (rc == 0 and ok_stdout and not leaked and len(proc.stdout) > 0)
    verdict = "PASS: 加固有效（畸形/超长/深嵌套输入不崩溃）" if healthy else "FAIL: 存在遗漏"
    print("结论:", verdict)
    return 0 if healthy else 1


if __name__ == "__main__":
    sys.exit(main())
