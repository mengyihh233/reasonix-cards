# -*- coding: utf-8 -*-
"""加固验证：确认 server 对畸形输入有弹性（顶层非 dict 不崩、超长行被丢弃、
错误回包不含 traceback 详情），且加固后仍能正常完成一次 render_card 调用。"""
import json
import subprocess
import sys

SERVER = "D:/reasonix-cards/src/server.py"


def send_json(proc, obj, raw=None):
    payload = raw.encode() if raw is not None else json.dumps(obj).encode()
    proc.stdin.write(payload + b"\n")
    proc.stdin.flush()


def send_bytes_line(proc, raw: bytes):
    proc.stdin.write(raw)
    proc.stdin.flush()


def read_bytes(proc, timeout=3.0):
    import select
    r, _, _ = select.select([proc.stdout], [], [], timeout)
    if not r:
        return None
    return proc.stdout.readline()


def check_alive(proc, probe_bytes, label):
    proc.stdin.write(probe_bytes)
    proc.stdin.flush()
    out = read_bytes(proc)
    alive = proc.poll() is None
    resp = out.decode("utf-8", errors="replace")[:120] if out else "(无响应)"
    print(f"[{label}] 进程存活={alive} | 响应={resp}")


def main():
    # 进程 1：弹性的畸形/超长输入
    p = subprocess.Popen([sys.executable, SERVER],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE)
    check_alive(p, json.dumps([1, 2, 3]).encode() + b"\n", "顶层数组")
    check_alive(p, b'"just-a-string"\n', "顶层字符串")
    check_alive(p, b"12345\n", "顶层数字")
    # 超长单行（约 1.5 MiB，仅前导换行转义不换行）——整行 > 1 MiB 应被丢弃
    long_line = b"{" + b"A" * (1_600_000) + b"}\n"
    check_alive(p, long_line, "超长非JSON行")
    p.stdin.close()

    # 进程 2：正常 render_card 仍可用 + 错误回包不含详情
    p2 = subprocess.Popen([sys.executable, SERVER],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE)
    send_json(p2, {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                   "clientInfo": {"name": "harden", "version": "1"}},
    })
    print("  initialize 响应:", read_bytes(p2).decode("utf-8", errors="replace")[:80])

    send_json(p2, {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}})
    send_json(p2, {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    print("  tools/list 响应:", read_bytes(p2).decode("utf-8", errors="replace")[:80])

    send_json(p2, {
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "render_card", "arguments": {"topic": "taylor-intro"}},
    })
    resp = read_bytes(p2, timeout=10)
    txt = resp.decode("utf-8", errors="replace") if resp else ""
    print("  render_card 返回 image?:", 'image/png' in txt)

    # 错误回包：未知工具
    send_json(p2, {
        "jsonrpc": "2.0", "id": 5, "method": "tools/call",
        "params": {"name": "nope", "arguments": {}},
    })
    err_resp = read_bytes(p2)
    err_txt = err_resp.decode("utf-8", errors="replace") if err_resp else ""
    print("  错误回包含 traceback?:", ("Traceback" in err_txt or 'File "' in err_txt))
    print("  错误回包:", err_txt[:160])
    p2.stdin.close()


if __name__ == "__main__":
    main()
