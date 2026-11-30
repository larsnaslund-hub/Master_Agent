#!/usr/bin/env python3
"""Materialize pending create_agent directives into Vibe agent files.

Reads supervision/state.json and writes every pending create_agent directive to
<VIBE_HOME or ~/.vibe>/agents/<name>.toml, so the agent shows up under Agents in
Vibe (CLI, desktop, VS Code extension). Marks each directive "applied": true.

Usage:
    python3 scripts/apply_directives.py

vibe_bridge.py runs this automatically after every chat with the Master agent.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

PROJECT = Path(__file__).resolve().parent.parent
STATE_FILE = PROJECT / "supervision" / "state.json"
VIBE_HOME = Path(os.environ.get("VIBE_HOME") or Path.home() / ".vibe")
AGENTS_DIR = VIBE_HOME / "agents"

TEMPLATE = """agent_type = "agent"
display_name = "{display}"
description = "{description}"
safety = "neutral"
instructions = \"\"\"{instructions}\"\"\"
"""


def escape_line(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def escape_multiline(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"""', '\\"\\"\\"')


def render_toml(name: str, instructions: str) -> str:
    display = " ".join(part.capitalize() for part in name.split("-"))
    stripped = instructions.strip()
    first_line = stripped.splitlines()[0] if stripped else name
    description = first_line[:200]
    return TEMPLATE.format(
        display=escape_line(display),
        description=escape_line(description),
        instructions=escape_multiline(instructions),
    )


def main() -> int:
    if not STATE_FILE.is_file():
        print(f"no state file: {STATE_FILE}")
        return 1
    state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    pending = [
        d for d in state.get("directives", [])
        if d.get("type") == "create_agent" and not d.get("applied")
    ]
    if not pending:
        print("no pending create_agent directives")
        return 0
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    for d in pending:
        name = d["name"]
        path = AGENTS_DIR / f"{name}.toml"
        path.write_text(render_toml(name, d.get("instructions", "")) + "\n", encoding="utf-8")
        d["applied"] = True
        print(f"installed Vibe agent: {path}")
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{len(pending)} directive(s) applied")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
