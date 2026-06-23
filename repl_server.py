#!/usr/bin/env python3
"""Minimal REPL server for nsjail sandbox."""
import sys
import json
import io
import traceback
import signal
import os
from contextlib import redirect_stdout, redirect_stderr

# Force unbuffered stdout so the ready signal reaches the parent immediately
sys.stdout = os.fdopen(sys.stdout.fileno(), 'wb', buffering=0)

DELIMITER = b"\n---END---\n"

def send(obj: dict):
    sys.stdout.write(json.dumps(obj).encode("utf-8") + DELIMITER)
    sys.stdout.flush()

def execute(code: str, timeout: int, working_dir: str) -> dict:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()
    exit_code = 0
    try:
        with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
            exec(compile(code, "<string>", "exec"), {})
    except SystemExit as e:
        exit_code = e.code if isinstance(e.code, int) else 1
    except Exception:
        stderr_buf.write(traceback.format_exc())
        exit_code = 1
    return {
        "exit_code": exit_code,
        "stdout": stdout_buf.getvalue(),
        "stderr": stderr_buf.getvalue(),
    }

def main():
    stdin = os.fdopen(sys.stdin.fileno(), 'rb', buffering=0)
    send({"status": "ready"})

    buf = b""
    while True:
        try:
            chunk = stdin.read(4096)
            if not chunk:
                break
            buf += chunk
            while DELIMITER in buf:
                msg_bytes, buf = buf.split(DELIMITER, 1)
                try:
                    req = json.loads(msg_bytes.decode("utf-8"))
                    result = execute(
                        req.get("code", ""),
                        req.get("timeout", 30),
                        req.get("working_dir", "/mnt/data"),
                    )
                    send(result)
                except json.JSONDecodeError as e:
                    send({"exit_code": 1, "stdout": "", "stderr": f"Protocol error: {e}"})
        except (BrokenPipeError, EOFError):
            break

if __name__ == "__main__":
    signal.signal(sigterm := signal.SIGTERM, lambda *_: sys.exit(0))
    main()