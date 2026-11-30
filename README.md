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

## Worker agents on the board

Registered in `supervision/state.json`:

- `career-watcher` — weekly career digest in Swedish, Mondays 08:00 (`0 8 * * 1`).
- `library-watcher` — keeps the personal document library
  (`~/Vibe_Projects/Library`, skeleton on GitHub as `larsnaslund-hub/Library`)
  healthy: hourly sync of the Google Drive "Library Inbox" and Proton Mail into
  `library/Unsorted/`, filing/categorizing/indexing of new documents, the Gmail
  "Att rensa" cleanup labeling, and an integrity check
  (`scripts/check_library.py`), with a short report on the board after each run.
  Schedule: `0 * * * *` (once per hour).

## Make worker agents visible in Vibe (Agents)

Vibe lists custom agents from `~/.vibe/agents/*.toml` (user-level) or
`./.vibe/agents/*.toml` (project-level) — the supervision board alone does not
create them. To make a board agent show up under **Agents** in Vibe:

- Automatic: `vibe_bridge.py` runs `scripts/apply_directives.py` after every chat,
  which turns each pending `create_agent` directive into `~/.vibe/agents/<name>.toml`.
- Manual (e.g. for `library-watcher` right now):
  ```bash
  cp agents/library-watcher.toml ~/.vibe/agents/
  cp prompts/library-watcher.md ~/.vibe/prompts/
  # or: python3 scripts/apply_directives.py   (writes both files)
  ```
  The prompt must live in `~/.vibe/prompts/<name>.md` and be referenced via
  `system_prompt_id` in the TOML — Vibe 2.x agent files have no inline
  `instructions` key (verified against the v2.11.0 and 3.x loaders).

Then reload/restart Vibe and pick the agent with Shift+Tab or
`vibe --agent library-watcher`. Scheduling stays on the supervision board —
Vibe agent files have no cron key; the hourly library run is the Master's
scheduled sync (`0 * * * *`).

## Files

- `main.py` — the Master agent definition (model, instructions, tools).
- `vibe_bridge.py` — local bridge: talk to the deployed agent, apply its actions,
  and materialize `create_agent` directives into `~/.vibe/agents/`.
- `supervision/state.json` — the supervision board shared between Master and Vibe.
- `agents/library-watcher.toml` — ready-to-install Vibe agent file for the library watcher.
- `prompts/library-watcher.md` — its system prompt, referenced by `system_prompt_id`.
- `scripts/apply_directives.py` — writes pending `create_agent` directives to
  `~/.vibe/agents/<name>.toml` + `~/.vibe/prompts/<name>.md` so they appear under
  Agents in Vibe.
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
