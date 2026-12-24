<!-- Created by 11Hopem -->
# Agent Workspace Bridge

When a project appears in `~/Job`, registers it in Antigravity, Claude Code, Cursor, Codex and Cline, and creates missing base files (`AGENTS.md`, `CLAUDE.md`).

## Use

```bash
./bin/agent-workspace-bridge doctor          # which tool knows which project
./bin/agent-workspace-bridge sync            # sync all now
./bin/agent-workspace-bridge bump <project>  # move to the top in Antigravity
./bin/agent-workspace-bridge rename --apply  # apply ai-context/project-names.json everywhere
./bin/agent-workspace-bridge watch           # watch for new folders
python3 -m unittest discover -s tests
```

## Run in the background

```bash
cp daemon/com.11hopem.agent-workspace-bridge.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.11hopem.agent-workspace-bridge.plist
```

Works only inside `~/Job`; company folders (`~/Job/intetra`) are blocked in code.

---
Created by [11Hopem](https://11hopem.com) · Copyright (c) 2026 11Hopem. All rights reserved.
