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
5. **Continuous File Watcher:** Background daemon watching `~/Job/` for sub-second synchronization.
6. **Sidebars (`sidebar.py`):** `ai-context/01-projeler.md` (and the local company note) is the only source for chat names and sections. Antigravity is written only while closed, with a backup in `~/.cache/agent_workspace_bridge_backup/`; Claude is only compared and reported. Chats that hold user messages are never archived automatically.
7. **Unified Memory Hub (`memory.py`, `deja_bridge.py`, `validator.py`):** Merged from `cross-agent-memory`. Runs in the same `sync`, `watch`, and daemon pass to synchronize core memory skills (`~/.agents/skills/` → Claude & Codex), collect personal Claude project notes into `~/Job/ai-context/bilgi-bankasi/` (strictly excluding `intetra`), warm the `deja` index, and validate OKF v0.2 bundles (`validate`, `recall`, `fix`, `stats`).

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
│       ├── memory.py                   # Cross-agent memory & skills synchronizer
│       ├── deja_bridge.py              # Subprocess bridge to deja CLI
│       ├── validator.py                # Deterministic OKF v0.2 bundle validator
│       ├── sidebar.py                  # Sidebars equal to the project index
│       ├── renamer.py                  # Project name synchronizer
│       ├── watcher.py                  # Live directory watcher
│       └── cli.py                      # CLI entry point (doctor, sync, watch, validate, recall, fix, stats)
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
./bin/agent-workspace-bridge sidebar
./bin/agent-workspace-bridge bump <project-name>
./bin/agent-workspace-bridge watch
./bin/agent-workspace-bridge validate
./bin/agent-workspace-bridge recall "<query>"
./bin/agent-workspace-bridge fix "<error>"
./bin/agent-workspace-bridge stats
```

---

## 4. Strict Engineering Rules
- **Brand Attribution :** `Created by 11Hopem`, official link: `https://11hopem.com`. Strictly NO 'Software Ltd. Şti.'.
- **Confidentiality :** Personal projects only; zero interaction with `/Users/umut/intetra/*`.
- **Testing Standard :** Zero untested code. All changes must pass tests before commit.

## Shared rules
Language, tests, signature, branches, commits, publishing and security follow the shared rules: read `/Users/umut/AGENTS.md` first.
Work on `dev`; `master` is only for shipped versions: `/Users/umut/ai-context/kurallar/git-ve-yayin.md`.
