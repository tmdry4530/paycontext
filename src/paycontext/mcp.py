"""Optional client for `relate serve --mcp stdio` (newline-delimited JSON-RPC)."""

from __future__ import annotations

import json
import os
import select
import shutil
import subprocess
from pathlib import Path


def find_relate_cli() -> Path | None:
    """Return the Relate CLI if it is on PATH or in the official install dir."""
    found = shutil.which("relate")
    if found:
        return Path(found)
    fallback = Path.home() / ".local" / "bin" / "relate"
    if fallback.is_file() and os.access(fallback, os.X_OK):
        return fallback
    return None


class RelateMCP:
    """Spawn a read-only MCP stdio server and exchange JSON-RPC lines."""

    def __init__(self, database: Path, *, binary: Path | None = None, timeout: float = 8.0):
        self.binary = Path(binary or find_relate_cli() or "relate")
        self.database = Path(database)
        self.timeout = timeout
        self.proc: subprocess.Popen[str] | None = None

    def start(self) -> None:
        self.proc = subprocess.Popen(
            [
                str(self.binary),
                "serve",
                "--mcp",
                "stdio",
                "--database",
                str(self.database),
                "--read-only",
            ],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )

    def close(self) -> None:
        if self.proc is None:
            return
        if self.proc.stdin and not self.proc.stdin.closed:
            self.proc.stdin.close()
        try:
            self.proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=3)
        self.proc = None

    def __enter__(self) -> "RelateMCP":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def send(self, payload: dict) -> None:
        if self.proc is None or self.proc.stdin is None:
            raise RuntimeError("MCP server is not running")
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def receive(self) -> dict:
        if self.proc is None or self.proc.stdout is None:
            raise RuntimeError("MCP server is not running")
        ready, _, _ = select.select([self.proc.stdout], [], [], self.timeout)
        if not ready:
            err = ""
            if self.proc.poll() is not None and self.proc.stderr:
                err = self.proc.stderr.read()
            raise TimeoutError(
                f"no MCP response within {self.timeout}s "
                f"(exit={self.proc.poll()} {err[:500]})"
            )
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("MCP server closed stdout")
        return json.loads(line)

    def initialize(self) -> dict:
        self.send(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "paycontext-tests", "version": "0.1.0"},
                },
            }
        )
        reply = self.receive()
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return reply

    def list_tools(self, *, request_id: int = 2) -> dict:
        self.send({"jsonrpc": "2.0", "id": request_id, "method": "tools/list"})
        return self.receive()

    def call_tool(self, name: str, arguments: dict, *, request_id: int = 3) -> dict:
        self.send(
            {
                "jsonrpc": "2.0",
                "id": request_id,
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
        )
        return self.receive()
