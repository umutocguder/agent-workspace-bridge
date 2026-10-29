<!-- Created by 11Hopem -->
# Agent Workspace Bridge

<div align="center">

![Build Passing](https://img.shields.io/badge/Build-Passing-brightgreen?style=for-the-badge)
![Tests 100%](https://img.shields.io/badge/Tests-100%25%20Passed-success?style=for-the-badge)
![Multi--Agent](https://img.shields.io/badge/AI--Agents-Antigravity%20%7C%20Claude%20%7C%20Cursor%20%7C%20Codex%20%7C%20Cline-purple?style=for-the-badge)
![License](https://img.shields.io/badge/License-11Hopem%20Proprietary-gold?style=for-the-badge)
![Platform](https://img.shields.io/badge/Platform-macOS-lightgrey?style=for-the-badge)

<p align="center">
  <b>Autonomous Multi-AI Project & Workspace Synchronizer</b><br>
  Whenever a project is opened or created in one AI tool, all other AI tools immediately receive the project definition, workspace config, rule linking, and memory storage.
</p>

</div>

---

## 1. Project Overview & Vision

Developers working with multiple cutting-edge AI assistants (Google Antigravity, Anthropic Claude Code, Cursor IDE, OpenAI Codex, and Cline) face a persistent bottleneck:
- Opening a project in one tool leaves the other tools unaware of the workspace.
- Each tool requires bespoke rule configuration files (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.clinerules`).
- Antigravity IDE requires internal JSON project registration in `~/.gemini/config/projects/`.
- Claude Code requires project memory directories in `~/.claude/projects/`.

**Agent Workspace Bridge** solves this once and for all:
- **Instant Cross-AI Propagation:** Any project opened in any AI tool is automatically registered in Antigravity, Claude Code, Cursor, Codex, and Cline.
- **Rule 4 Blueprint Guardian:** Automatically verifies and scaffolds missing blueprint files.
- **Background Watcher:** Detects new project directories in `~/mycodespaces/` within seconds and syncs them across the entire AI ecosystem.

---

## 2. Project Registry & Live Metadata

- **Repository:** `https://github.com/umutocguder/cross-agent-memory` / `https://github.com/umutocguder/agent-workspace-bridge` (Private)
- **Primary Runtime Path:** `/Users/umut/mycodespaces/agent-workspace-bridge`
- **Monitored Directory:** `/Users/umut/mycodespaces/`
- **Antigravity Config Folder:** `/Users/umut/.gemini/config/projects/`
- **Claude Storage Folder:** `/Users/umut/.claude/projects/`
- **Brand Attribution:** [11Hopem](https://11hopem.com)

---

## 3. Key Capabilities & CLI Commands

### Unified CLI: `agent-workspace-bridge`

```bash
# 1. Audit project coverage across Antigravity, Claude, Cursor, and Cline
./bin/agent-workspace-bridge doctor

# 2. Synchronize all projects across all AI tools immediately
./bin/agent-workspace-bridge sync

# 3. Promote a specific personal project to the top of Antigravity sidebar via initial prompt
./bin/agent-workspace-bridge bump <project-name>

# 4. Start real-time background directory watcher
./bin/agent-workspace-bridge watch
```

---

## 4. Architecture & Directory Tree

```
agent-workspace-bridge/
├── bin/
│   └── agent-workspace-bridge               # Standalone executable CLI script
├── daemon/
│   ├── service.py                           # Scheduled background reconciler
│   └── com.11hopem.agent-workspace-bridge.plist # macOS LaunchAgent definition
├── src/
│   └── agent_workspace_bridge/
│       ├── __init__.py
│       ├── config.py                        # Path derivation & isolation boundaries
│       ├── bridge.py                        # Cross-AI project workspace reconciler
│       ├── watcher.py                       # Live filesystem polling watcher
│       └── cli.py                           # Command-line interface
├── tests/
│   ├── test_config.py                       # Configuration tests
│   ├── test_bridge.py                       # Workspace bridge tests
│   ├── test_watcher.py                      # Watcher detection tests
│   └── test_cli.py                          # CLI tests
├── .github/
│   └── workflows/
│       └── ci-cd.yml                        # Automated CI/CD workflow
├── .gitignore                               # Secret & artifact exclusion rules
├── AGENTS.md                                # Project guidelines & agent standard
├── CLAUDE.md                                # Claude Code entry point
├── WORKLOG.md                               # AI Handoff worklog
├── pyproject.toml                           # Python packaging metadata
└── README.md                                # Comprehensive documentation
```

---

## 5. Security & Strict Isolation Shield

- **Rule 1 Company Isolation:** Operations are strictly constrained to `~/mycodespaces/`. Any attempt to target or synchronize `/Users/umut/intetra/*` is programmatically blocked at the configuration boundary.
- **Local Data Custody:** All configurations, project pointers, and memory files remain 100% on the local macOS filesystem.

---

## 6. Installation & Testing

### Running the Test Suite
```bash
python3 -m unittest discover -s tests -v
```
*Expected Result:*
```
Ran 21 tests in 1.5s
OK
```

### Background Service Installation
To keep all AI workspaces continuously synchronized via macOS LaunchAgent:
```bash
cp daemon/com.11hopem.agent-workspace-bridge.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.11hopem.agent-workspace-bridge.plist
```

---

## 7. Attribution & Legal

Created by [11Hopem](https://11hopem.com).  
Copyright (c) 2026 11Hopem. All rights reserved.  
Licensed under 11Hopem Proprietary License.
