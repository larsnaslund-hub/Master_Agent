#!/usr/bin/env python3
"""MCP server that exposes the deployed Master agent to Vibe as a chat tool.

Add to ~/.vibe/config.toml:

    [[mcp_servers]]
    name = "master-agent"
    transport = "stdio"
    command = "<python3 path>"
    args = ["/Users/larsnaslund/Vibe_Projects/Master_Agent/mcp_server.py"]

Then, in Vibe, the tool `master_chat` sends a message to the Master agent on
Mistral Cloud and returns its reply (its actions are also applied to
supervision/state.json by the bridge). Requires MISTRAL_API_KEY in the env.
"""

from __future__ import annotations

import asyncio
import shutil
import subprocess
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

BRIDGE = Path(__file__).resolve().parent / "vibe_bridge.py"
# The bridge needs mistralai + mcp>=2.2,<3, which the MCP venv (mcp<2) must not
# have; run it with the system python3 that provides them.
BRIDGE_PYTHON = shutil.which("python3") or sys.executable

mcp = FastMCP("master-agent")


@mcp.tool()
def master_chat(message: str) -> str:
    """Send a message to the Master agent (managed deployment on Mistral Cloud)
    and return its reply. The Master supervises the worker agents: it can send
    them tasks, change their schedules, improve their instructions, monitor and
    improve the environment, and create new agents."""
    proc = subprocess.run(
        [BRIDGE_PYTHON, str(BRIDGE), message],
        capture_output=True,
        text=True,
        timeout=240,
    )
    output = proc.stdout.strip()
    if proc.returncode != 0:
        output += "\n[bridge error] " + proc.stderr.strip()[-500:]
    return output


if __name__ == "__main__":
    mcp.run(transport="stdio")
