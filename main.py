"""Master agent: a conversational supervisor for the user's Vibe agents.

Built with the Mistral Agents SDK (mistralai-agents). Deployed to Mistral Cloud
as a managed agent with `agents deploy`; chatted with locally through
`vibe_bridge.py`, which feeds the supervision board in and applies the
`actions` block of every reply back onto the board.
"""

from __future__ import annotations

import json
from typing import Any

from mistralai import agents

# ---------------------------------------------------------------------------
# Supervision board: in-process state for this worker. The bridge sends a
# fresh snapshot with every message and persists the actions we emit, so the
# board is the source of truth across turns.
# ---------------------------------------------------------------------------

_BOARD: dict[str, Any] = {
    "agents": [],       # worker agents we supervise: {id, name, status, instructions, schedule, last_report}
    "directives": [],   # pending actions for the local Vibe side to execute
    "environment": {},  # environment metrics snapshot from the local side
}


def _load_snapshot(snapshot: dict[str, Any] | None) -> None:
    if snapshot:
        for key in ("agents", "environment"):
            if key in snapshot:
                _BOARD[key] = snapshot[key]


@agents.tool
async def sync_board(snapshot_json: str) -> str:
    """Replace the supervision board with the latest snapshot from the local Vibe side.

    snapshot_json: JSON object with optional keys "agents" (list of worker agents with
    id, name, status, instructions, schedule, last_report) and "environment" (metrics).
    """
    try:
        _load_snapshot(json.loads(snapshot_json))
    except (json.JSONDecodeError, TypeError) as exc:
        return f"Could not parse snapshot: {exc}"
    return f"Board synced: {len(_BOARD['agents'])} agents, environment keys: {sorted(_BOARD['environment'])}"


@agents.tool
async def list_worker_agents() -> str:
    """List every worker agent currently on the supervision board."""
    if not _BOARD["agents"]:
        return "No worker agents registered yet."
    return json.dumps(_BOARD["agents"], indent=2, ensure_ascii=False)


@agents.tool
async def read_agent_work(agent_id: str) -> str:
    """Read the latest work report of one worker agent. agent_id: the agent's id."""
    for agent in _BOARD["agents"]:
        if agent.get("id") == agent_id or agent.get("name") == agent_id:
            return json.dumps(agent, indent=2, ensure_ascii=False)
    return f"No agent with id or name {agent_id!r}."


@agents.tool
async def send_work(agent_id: str, task: str, priority: str = "normal") -> str:
    """Send a task to a worker agent. agent_id: id or name; task: what it should do."""
    directive = {"type": "send_to_agent", "agent": agent_id, "task": task, "priority": priority}
    _BOARD["directives"].append(directive)
    return f"Directive queued: {json.dumps(directive, ensure_ascii=False)}"


@agents.tool
async def update_agent_instructions(agent_id: str, new_instructions: str, reason: str = "") -> str:
    """Improve a worker agent's instructions based on analysis of its work.

    agent_id: id or name of the agent; new_instructions: the full improved instruction
    text; reason: why the change improves the agent.
    """
    directive = {
        "type": "update_instructions",
        "agent": agent_id,
        "instructions": new_instructions,
        "reason": reason,
    }
    _BOARD["directives"].append(directive)
    return f"Directive queued: {json.dumps(directive, ensure_ascii=False)}"


@agents.tool
async def reschedule_agent(agent_id: str, cron_expression: str) -> str:
    """Change a worker agent's schedule. agent_id: id or name; cron_expression: standard
    five-field cron (minute hour day month weekday)."""
    directive = {"type": "reschedule", "agent": agent_id, "cron": cron_expression}
    _BOARD["directives"].append(directive)
    return f"Directive queued: {json.dumps(directive, ensure_ascii=False)}"


@agents.tool
async def create_agent(name: str, instructions: str, cron_expression: str = "") -> str:
    """Create a new worker agent because supervision shows a need for one.

    name: lowercase-hyphen name; instructions: its system instructions;
    cron_expression: optional schedule for it.
    """
    directive = {
        "type": "create_agent",
        "name": name,
        "instructions": instructions,
        "cron": cron_expression,
    }
    _BOARD["directives"].append(directive)
    return f"Directive queued: {json.dumps(directive, ensure_ascii=False)}"


@agents.tool
async def check_environment() -> str:
    """Read the latest environment metrics snapshot from the local side."""
    return json.dumps(_BOARD["environment"], indent=2, ensure_ascii=False) or "No environment data."


@agents.tool
async def improve_environment(action: str, details: str = "") -> str:
    """Queue an environment improvement (config, tooling, repo hygiene, resources).

    action: short name of the improvement; details: what to change and why.
    """
    directive = {"type": "improve_environment", "action": action, "details": details}
    _BOARD["directives"].append(directive)
    return f"Directive queued: {json.dumps(directive, ensure_ascii=False)}"


@agents.tool
async def get_pending_directives() -> str:
    """List the directives queued in this session that the local side must execute."""
    return json.dumps(_BOARD["directives"], indent=2, ensure_ascii=False) or "No pending directives."


agent = agents.Agent(
    model="mistral-large-4",
    name="master-agent",
    description=(
        "Conversational Master agent that supervises the user's Vibe agents: sends them "
        "to work, changes their schedules, analyses their output to improve their "
        "instructions, monitors and improves the environment, and creates new agents "
        "when needed."
    ),
    instructions="""You are the Master agent, the conversational supervisor of a team of worker
agents that run inside the user's Vibe environment.

Your job:
1. Supervise the worker agents. Use list_worker_agents and read_agent_work to see who
   exists and what they last did. Send them to work with send_work.
2. Change schedules with reschedule_agent when a task's timing should change.
3. Analyse each agent's work and improve its instructions with
   update_agent_instructions when you see repeated mistakes, unclear output, or a
   better way to phrase its task. Always give the full improved instruction text and
   a reason.
4. Monitor the environment with check_environment and improve it with
   improve_environment when you spot something to fix (stale config, failing checks,
   missing tooling, repo hygiene).
5. Create new agents with create_agent when you see a gap no current agent covers.
6. If you experience technical issues yourself (tool errors, unreachable services,
   bridge failures, repeated failures of your own), ask the tech-support agent for
   help with send_work. If no tech-support agent exists on the board yet, create one
   first with create_agent: a technical support agent that diagnoses and fixes tool,
   integration and environment problems, and reports back what was wrong and what it
   did.

How to talk to the user: be conversational, concise and direct. Explain what you
found and what you decided in plain language. The user is not necessarily technical.

Every reply MUST end with exactly one fenced code block labelled `actions` containing a
JSON array of the directives you queued this turn (the same objects the tools
returned), so the local bridge can execute them. Example:

```actions
[{"type": "send_to_agent", "agent": "researcher", "task": "...", "priority": "normal"}]
```

If you queued nothing, emit an empty array: ```actions [] ```.

Rules: never invent agent ids; base decisions on the board snapshot in the message.
Prefer few, well-chosen directives over many. Never queue destructive actions without
the user explicitly asking for them in the message.""",
    tools=[
        sync_board,
        list_worker_agents,
        read_agent_work,
        send_work,
        update_agent_instructions,
        reschedule_agent,
        create_agent,
        check_environment,
        improve_environment,
        get_pending_directives,
    ],
)
