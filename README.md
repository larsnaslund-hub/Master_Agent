# Master Agent

A conversational **Master agent** built with Mistral's Agents SDK
(`mistralai-agents`) and deployed to **Mistral Cloud as a managed deployment**.
It supervises the worker agents running in your Vibe environment.

## What it does

- Lists the worker agents and reads their latest work reports.
- Sends them tasks (`send_work`), changes their schedules (`reschedule_agent`).
- Analyses their output and rewrites their instructions when that helps
  (`update_agent_instructions`).
- Monitors the environment snapshot and queues improvements (`check_environment`,
  `improve_environment`).
- Creates new agents when it sees a gap (`create_agent`).

Every reply ends with an ` ```actions ` JSON block; the bridge applies those
directives to `supervision/state.json`, and the Vibe side executes them.

## Files

- `main.py` — the Master agent definition (model, instructions, tools).
- `vibe_bridge.py` — local bridge: talk to the deployed agent and apply its actions.
- `supervision/state.json` — the supervision board shared between Master and Vibe.
- `pyproject.toml` — project packaging; `agents deploy` builds from this.

## Run / deploy

```bash
# chat with it locally (no deploy needed)
python3 vibe_bridge.py --local "Show me my agents and send the researcher a task"

# deploy to Mistral Cloud as a managed deployment (needs the project pushed to
# a GitHub repo and the GitHub connector enabled in Mistral Studio)
agents deploy

# then talk to the managed deployment from Vibe
python3 vibe_bridge.py "What are my agents doing?"
```

`MISTRAL_API_KEY` must be set in the environment; it is never printed or stored.

## Two Python environments (important)

- The **bridge** (`vibe_bridge.py`) runs with the system `python3` and needs
  `mcp>=2.2,<3` installed there (required by `mistralai-vibe-harness`).
- The **Vibe MCP server** (`mcp_server.py`) uses FastMCP v1 API and runs in the
  project venv `.venv-mcp` with `mcp<2` pinned; `~/.vibe/config.toml` points the
  `master-agent` MCP server at `.venv-mcp/bin/python`. Do not install `mcp<2`
  into the system Python — it breaks the bridge import chain.
