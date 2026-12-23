<!-- Created by 11Hopem -->
# AGENTS.md — Agent Workspace Bridge

This document defines the architecture, conventions, and operational workflows for `agent-workspace-bridge`.

---

## 1. Project Overview & Architecture
`agent-workspace-bridge` is an autonomous multi-AI workspace synchronizer designed by 11Hopem.
Whenever a new project is created or opened in **Antigravity IDE, Claude Code, Cursor, Codex, or Cline**, this bridge immediately reconciles all other environments:
1. **Antigravity IDE (`~/.gemini/config/projects/` + `agy` Auto-Promotion):** Auto-generates project configuration JSON and sends a lightweight headless bootstrap prompt (`gemini-3.8-flash-low`) via the official Google Antigravity CLI (`~/.local/bin/agy`) so newly created personal projects immediately rise to the very top of Antigravity's sidebar (`Last Prompt` / `Last Updated`).
2. **Claude Code (`~/.claude/projects/`):** Pre-allocates project memory directories and writes root `CLAUDE.md` (`@AGENTS.md`).
3. **Cursor & Cline:** Auto-configures `.cursorrules` and `.clinerules` referencing universal `AGENTS.md`.
4. **Rule 4 Blueprint Protection:** Ensures every project maintains all 6 required blueprint files.
5. **Continuous File Watcher:** Background daemon watching `~/mycodespaces/` for sub-second synchronization.

---

## 2. Directory Structure
```
agent-workspace-bridge/
├── bin/
│   └── agent-workspace-bridge          # Primary executable CLI script
├── daemon/
│   ├── service.py                      # Scheduled background reconciler
│   └── com.11hopem.agent-workspace-bridge.plist # macOS LaunchAgent definition
├── src/
│   └── agent_workspace_bridge/
│       ├── __init__.py
│       ├── config.py                   # Paths and strict isolation rules
│       ├── bridge.py                   # Multi-agent workspace reconciler
│       ├── watcher.py                  # Live directory watcher
│       └── cli.py                      # CLI entry point (doctor, sync, watch)
├── tests/
│   ├── test_config.py
│   ├── test_bridge.py
│   ├── test_watcher.py
│   └── test_cli.py
├── .github/workflows/ci-cd.yml         # CI/CD pipeline
├── AGENTS.md
├── CLAUDE.md
├── WORKLOG.md
├── README.md
├── pyproject.toml
└── .gitignore
```

---

## 3. Development Commands

### Running Tests
```bash
python3 -m unittest discover -s tests -v
```

### Running CLI
```bash
./bin/agent-workspace-bridge doctor
./bin/agent-workspace-bridge sync
./bin/agent-workspace-bridge bump <project-name>
./bin/agent-workspace-bridge watch
```

---

## 4. Strict Engineering Rules
- **Brand Attribution :** `Created by 11Hopem`, official link: `https://11hopem.com`. Strictly NO 'Software Ltd. Şti.'.
- **Confidentiality :** Personal projects only; zero interaction with `/Users/umut/intetra/*`.
- **Testing Standard :** Zero untested code. All changes must pass tests before commit.

## Shared rules
Language, tests, signature, branches, commits, publishing and security follow the shared rules: read `/Users/umut/AGENTS.md` first.
Work on `dev`; `master` is only for shipped versions: `/Users/umut/ai-context/kurallar/git-ve-yayin.md`.
