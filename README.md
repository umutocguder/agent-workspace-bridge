<!-- Created by 11Hopem -->
# Agent Workspace Bridge

When a project appears in `~/Job`, registers it in Antigravity, Claude Code, Cursor, Codex and Cline, and creates missing base files (`AGENTS.md`, `CLAUDE.md`).

## Use

```bash
./bin/agent-workspace-bridge doctor          # which tool knows which project
./bin/agent-workspace-bridge sync            # sync all now
./bin/agent-workspace-bridge bump <project>  # move to the top in Antigravity
./bin/agent-workspace-bridge sidebar         # compare both sidebars with the project index
./bin/agent-workspace-bridge rename --apply  # apply ai-context/project-names.json everywhere
./bin/agent-workspace-bridge watch           # watch for new folders
python3 -m unittest discover -s tests
```

## Sidebars

`~/Job/ai-context/01-projeler.md` decides what both sidebars show: the first cell of a row is the chat name, the heading is the section. The background service fixes Antigravity while that app is closed. Claude's sidebar can only be changed from a Claude session, so the service sends a macOS notification when it differs.

## Run in the background

```bash
cp daemon/com.11hopem.agent-workspace-bridge.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.11hopem.agent-workspace-bridge.plist
```

Works only inside `~/Job`; company folders (`~/Job/intetra`) are blocked in code.

---
Created by [11Hopem](https://11hopem.com) · Copyright (c) 2026 11Hopem. All rights reserved.
