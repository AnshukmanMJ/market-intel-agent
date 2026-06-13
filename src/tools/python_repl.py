from __future__ import annotations

import asyncio
import io
import sys
from contextlib import redirect_stdout

import structlog

from src.graph.state import ToolResult

log = structlog.get_logger()

_BLOCKED_IMPORTS = frozenset(["os", "subprocess", "shutil", "socket", "requests", "urllib"])
_MAX_EXECUTION_SECONDS = 10


async def run_python(code: str) -> ToolResult:
    for blocked in _BLOCKED_IMPORTS:
        if f"import {blocked}" in code or f"from {blocked}" in code:
            return ToolResult(
                tool_name="python_repl",
                query=code[:100],
                success=False,
                error=f"Blocked import: {blocked}",
            )

    stdout_capture = io.StringIO()
    local_ns: dict[str, object] = {}

    try:
        loop = asyncio.get_event_loop()
        await asyncio.wait_for(
            loop.run_in_executor(None, _exec_sync, code, local_ns, stdout_capture),
            timeout=_MAX_EXECUTION_SECONDS,
        )
        output = stdout_capture.getvalue()
        log.info("python_repl.success", output_len=len(output))
        return ToolResult(tool_name="python_repl", query=code[:100], success=True, data=output)
    except asyncio.TimeoutError:
        log.error("python_repl.timeout")
        return ToolResult(tool_name="python_repl", query=code[:100], success=False, error="Execution timed out")
    except Exception as exc:
        log.error("python_repl.error", error=str(exc))
        return ToolResult(tool_name="python_repl", query=code[:100], success=False, error=str(exc))


def _exec_sync(code: str, local_ns: dict[str, object], stdout_capture: io.StringIO) -> None:
    with redirect_stdout(stdout_capture):
        exec(compile(code, "<sandboxed>", "exec"), {"__builtins__": __builtins__}, local_ns)  # noqa: S102
