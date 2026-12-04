#!/usr/bin/env python3
"""Bridge between Vibe and the deployed Master agent on Mistral Cloud.

Usage:
    python3 vibe_bridge.py "your message to the Master"
    python3 vibe_bridge.py --local "message"     # run the agent in this process (no deploy needed)

What it does:
1. Reads supervision/state.json (the supervision board: worker agents, their
   schedules and last reports, environment snapshot).
2. Sends your message plus the board snapshot to the Master agent (the managed
   deployment on Mistral Cloud by default, or a local run with --local).
3. Parses the ```actions JSON block at the end of the reply and applies every
   directive to supervision/state.json, so the Vibe side can execute them.

Requires MISTRAL_API_KEY in the environment. The key is never printed or stored.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parent
STATE_FILE = PROJECT / "supervision" / "state.json"
AGENT_NAME = "master-agent"


def _load_env_key() -> None:
    """Vibe Desktop signs in with the account and has no MISTRAL_API_KEY in the
    environment; fall back to VIBE_HOME/.env (values stay in the process env,
    never printed or stored)."""
    if os.environ.get("MISTRAL_API_KEY"):
        return
    env_file = Path(os.environ.get("VIBE_HOME") or Path.home() / ".vibe") / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_state() -> dict:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {"agents": [], "directives": [], "environment": {}, "history": []}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def parse_actions(reply: str) -> list[dict]:
    match = re.search(r"```actions\s*(\[.*?\])\s*```", reply, re.DOTALL)
    if not match:
        return []
    try:
        actions = json.loads(match.group(1))
        return actions if isinstance(actions, list) else []
    except json.JSONDecodeError:
        return []


def apply_actions(state: dict, actions: list[dict]) -> list[dict]:
    applied = []
    for action in actions:
        if not isinstance(action, dict) or "type" not in action:
            continue
        state.setdefault("directives", []).append(action)
        applied.append(action)
    return applied


async def run_master(message: str, local: bool) -> str:
    from mistralai import agents

    snapshot = {
        "agents": load_state().get("agents", []),
        "environment": load_state().get("environment", {}),
    }
    full_message = (
        f"Supervision board snapshot (JSON):\n```json\n{json.dumps(snapshot, ensure_ascii=False)}\n```\n\n"
        f"User message:\n{message}"
    )
    if local:
        from main import agent

        result = await agent.run(full_message)
    else:
        deployed = agents.Agent.load_from(agent_name=AGENT_NAME)
        result = await deployed.run(full_message)
    return getattr(result, "text", None) or str(result)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    local = "--local" in sys.argv
    if not args:
        print(__doc__)
        return 1
    message = " ".join(args)
    _load_env_key()
    reply = asyncio.run(run_master(message, local=local))
    state = load_state()
    actions = parse_actions(reply)
    applied = apply_actions(state, actions)
    state.setdefault("history", []).append({"message": message, "reply": reply, "actions": actions})
    save_state(state)
    subprocess.run([sys.executable, str(PROJECT / "scripts" / "apply_directives.py")], check=False)
    print(reply)
    print("\n--- bridge: applied %d directive(s) to supervision/state.json ---" % len(applied))
    for action in applied:
        print(" *", json.dumps(action, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
