<!-- Created by 11Hopem -->
# Worklog — Agent Workspace Bridge

This file tracks all development steps, architectural decisions, and verification records for the `agent-workspace-bridge` project.

---

### [2026-12-26] Several products in one folder
- `11suite` holds 20 products in one folder, but a chat was always named after its folder. `bump <folder> --name <chat>` opens one under its own name.
- In the index such rows need a different repository cell each, for example `11suite` (pings), because names are remembered per repository.
- Run it one at a time: with three at once some opening replies passed the 45 second limit. The chats were created anyway, without the reply.
- Verification: 55 tests, 21 chats in the right section; Antigravity was open, so names and visibility wait for its next close.

### [2026-12-25] Follow a project when its name changes
- A new name in the index left the old chat behind: it was reported as "not in the index" and the new name as "missing". The bridge now remembers every name a repository's row has had (`~/.cache/agent_workspace_bridge_names.json`) and renames the old chat.
- A renamed folder was taken for a new project and got a second, empty Antigravity chat. Folders are now recognised by inode.
- A chat counts as empty when its only user message is the bridge's own opener, whatever its step count.
- The LaunchAgent also watches the project index, so a change there starts a pass at once. Antigravity is still written only while it is closed, and Claude is only reported.

### [2026-12-25] Merge cross-agent-memory into agent-workspace-bridge
- Consolidated `cross-agent-memory` (`MemorySynchronizer`, `DejaBridge`, OKF v0.2 `validator`) directly into `agent_workspace_bridge` so workspace and memory synchronization run together under a single CLI and LaunchAgent daemon.
- Added strict Rule 1 company isolation (`intetra` folder exclusion) to `sync_claude_memories()`.
- Unified triggers: `sync`, `watch`, and `daemon/service.py` (`run_single_pass`) now execute both workspace reconciliation and memory/skill/deja synchronization in the same pass; `doctor` reports both; added `validate`, `recall`, `fix`, and `stats` CLI subcommands.
- Verification: `python3 -m unittest discover -s tests` passed 53/53 tests; `./bin/agent-workspace-bridge doctor` and `validate` verified live.

### [2026-12-25] Compare the names Antigravity really draws
- Antigravity draws names from its summary records (`raw_summary`, `agyhub_summaries_proto.pb`, fields 1 and 15.1), not from the annotation file. The check read the annotation, so it reported 0 differences while 22 names were wrong. It now reads and changes the summary.
- Archiving had the same flaw: only field 15.4 of the summary counts. Chats archived in the note file alone are now reported and archived for real.
- Antigravity hides a chat when its file is in the `antigravity-cli` folder, or when its metadata has field 25 = 2 or 12.11 = 1. The marks are removed and the CLI copy moves to the backup folder; the longer of the two copies stays in the app.
- The closed-app fix failed with "unable to open database file": a WAL database without its `-shm` file cannot be opened read-only. It is opened normally now.
- Verification: read on screen after a restart, 69 of 69 chats with the right name and section.

### [2026-12-25] Sidebars follow the project index
- Both sidebars are compared with `ai-context/01-projeler.md` on every pass; names, sections, missing, extra and duplicate chats are reported by `sidebar`.
- Antigravity rebuilds its list from each chat's own file (`conversations/<id>.db`, metadata field 18), and from `antigravity-cli` for chats opened by the CLI. A section now changes in all of them, so it survives restarts; this removes the limit noted in the entry below.
- Writes happen only while Antigravity is closed. Only empty chats and untouched openers are archived automatically.
- Verification: 0 differences in Antigravity after two restarts (wrong, see the entry above: the check read the wrong file).

### [2026-12-25] Rename projects everywhere from one list
- `rename [--apply]` reads `ai-context/project-names.json` and renames project folders, Antigravity chats, Claude history folders and Markdown files. Old folder paths stay as links, so open chats keep working.
- Every sync applies the Antigravity chat names again, because Antigravity writes its own copy back when it quits.
- Links, repository names, code identifiers, work log quotes and company folders are never rewritten.
- Known limit: Antigravity moves a chat back to its original workspace on restart, so a section set only in its summary files does not last.

### [2026-12-24] Repair new-project promotion in Antigravity
- The pinned Gemini model no longer exists, so every bootstrap prompt failed silently. The model is no longer pinned; `agy` uses the user's default, and failures go to stderr.
- The CLI and IDE chat databases have different columns now; the sync copies only the shared ones and reports errors.
- A bootstrapped chat is named after its project through the IDE annotation file.

### [2026-12-24] Doctor counts projects by Antigravity category
- `doctor` showed 1/60 because it still looked for one Antigravity entry per project. In category mode a project now counts when its category entry exists.
- Company discovery skips `__pycache__`.
- Category keywords in `~/.gemini/config/antigravity_categories.json` aligned with `01-projeler.md` (11 projects resolved to the wrong category).
- Verification: 23/23 tests, doctor 60/60 personal and 16/16 company.

---

### [2026-11-10 11:35] Project Deduplication, Canonical Name Preservation & 1:1 Workspace Reconciliation
- **Objective**: Consolidate duplicate/stale project definitions in Antigravity IDE (`~/.gemini/config/projects/`) and Claude Code so each project has exactly one clean, canonical 1:1 project representation with its most descriptive name, reassigning orphaned SQLite conversations and executing cross-AI synchronization.
- **Architectural & Data Changes**:
  - Identified and merged duplicate/stale project configs pointing to identical or superseded repositories:
    - `aus-field-android` (empty folder config `7a3187d9-e0bf-490d-a603-de1df9eac8a9` deleted; canonical active repo `3a48e87b-3a63-4cfb-bf2a-18a2bfbb7647` preserved with clean name `aus-field-android`).
    - `aus-field-ios` (stale trailing dash config `efe7cc03-d57c-4cae-8b39-8e84a080a418` deleted; active repo `27f76d14-c6d1-481c-9b24-418a572a7666` renamed to clean `aus-field-ios`).
    - `aus-citizen-ios` (stale config `0aa4d8ab-5c27-4f9f-816c-112fe977acf0` deleted; active repo `a88b95d1-fe68-477a-82e2-44e584a68790` renamed to clean `aus-citizen-ios`).
    - `dmi-dti-web` (stale archive `ed0e00b5-2469-4577-a3b6-00c37e148144` deleted; primary project `aa5d9646-8504-4131-8174-38306de038b1` preserved).
    - `aus-internal-ios` (renamed from generic `aus` in `b6ac32ab-50fc-4cbe-91d2-9f6c6989af1e`).
    - `hgs-android` (renamed from truncated `hgs and` in `8a4d91c2-5b1e-4f83-9c2a-7e31b60d4f92`).
    - `cross-agent-memory` (renamed from generic `AI repos` in `ef948245-fb52-4796-8755-b0a98b67b5f4`).
    - `sample-project` (dead GoogleDrive resume config `a2ab08d2-6c62-476b-a399-18396b39c922` deleted and conversations migrated to `df2d885e-43a7-4cd5-8a4a-2d6f4b080213`).
  - Reassigned all orphaned conversation summaries in `~/.gemini/antigravity/conversation_summaries.db` to their canonical project IDs.
  - Enhanced `discover_company_projects()` in `src/agent_workspace_bridge/bridge.py` with safe exclusion filtering for superseded/stale folders.
  - Executed `./bin/agent-workspace-bridge sync` and verified 100% clean reconciliation across all 64 personal projects and 12 company projects.
- **Verification**:
  - `python3 -m unittest discover -s tests`: 21/21 tests passed (100%).
  - `./bin/agent-workspace-bridge doctor`: 64/64 personal projects and 12/12 company projects cleanly recognized without duplicates.

---

### [2026-10-29 15:00] Low-Model Antigravity Promotion & CLI-to-IDE Conversation Synchronization
- **Objective**: Execute lightweight bootstrap prompts via Antigravity low model (`gemini-3.8-flash-low`) across all newly opened and newly registered projects so they immediately rise to the very top (#1 to #24) of Antigravity IDE's sidebar.
- **Root Cause & Architectural Discovery**:
  - `~/.local/bin/agy` CLI records prompt sessions in `~/.gemini/antigravity-cli/conversation_summaries.db`, while the Antigravity IDE sidebar UI reads from `~/.gemini/antigravity/conversation_summaries.db`.
  - Implemented `WorkspaceBridge.sync_cli_conversations_to_antigravity()` to automatically bridge SQLite conversation summaries, conversation databases (`conversations/<id>.db`), and transcripts (`brain/<id>`) into Antigravity IDE.
  - Implemented unified URI extraction supporting both v2 `projectResources.resources` and legacy v1 `sources`, cleaning up duplicate project JSONs and remapping SQLite conversations.
- **Verification Results**:
  - Ran `gemini-3.8-flash-low` prompts across all 23 newly opened projects (including `sample-project`, `dmi-dti-web`, `aus-*`, and all newly created personal projects).
  - All 23 projects responded with 100% success (`[OK]`).
  - Synced 137 conversation records from CLI to IDE.
  - Verified `conversation_summaries.db`: all newly created/opened projects now occupy positions `#1` to `#24` at the very top of Antigravity IDE's project sidebar.
  - Full test suite: 21/21 tests passed (100% success rate).

---

### [2026-10-29 00:45] Initial Project Scaffolding, Autonomous Test Suite, and System Integration
- **Objective**: Build an autonomous cross-AI project workspace synchronizer that connects Antigravity IDE, Claude Code, Cursor, Codex, and Cline so that when any project is created or opened in one tool, all other tools automatically register the workspace, memory folders, and rule configurations.
- **Architectural Decisions**:
  - Zero external dependency design using standard library Python for maximum reliability.
  - Implemented `WorkspaceBridge` to reconcile Antigravity project JSONs, Claude project memory stores, and Cursor/Cline rule configurations.
  - Implemented `WorkspaceWatcher` for continuous polling/event monitoring of `~/mycodespaces/`.
  - Enforced Rule 1 strict isolation boundary: all operations strictly limited to `~/mycodespaces/`, completely rejecting company paths (`~/intetra/`).
  - Added CLI interface (`doctor`, `sync`, `watch`).
- **Files Created**:
  - [`src/agent_workspace_bridge/config.py`](src/agent_workspace_bridge/config.py): Configuration and boundary security.
  - [`src/agent_workspace_bridge/bridge.py`](src/agent_workspace_bridge/bridge.py): Multi-AI workspace synchronizer.
  - [`src/agent_workspace_bridge/watcher.py`](src/agent_workspace_bridge/watcher.py): Real-time directory watcher.
  - [`src/agent_workspace_bridge/cli.py`](src/agent_workspace_bridge/cli.py): CLI dispatcher.
  - [`bin/agent-workspace-bridge`](bin/agent-workspace-bridge): Standalone executable command.
  - [`daemon/service.py`](daemon/service.py) & [`daemon/com.11hopem.agent-workspace-bridge.plist`](daemon/com.11hopem.agent-workspace-bridge.plist): LaunchAgent background daemon.
  - Tests in [`tests/`](tests/): 11 comprehensive unit tests covering config, bridge, watcher, and CLI.
- **Verification Results**:
  - `python3 -m unittest discover -s tests -v`: 11/11 tests passed (100% success rate).
  - `./bin/agent-workspace-bridge doctor`: Successfully audited projects across Antigravity and Claude Code.
- **Next Steps**:
  - Register in Antigravity IDE projects registry (`~/.gemini/config/projects/`).
  - Commit and push to private GitHub repository `umutocguder/agent-workspace-bridge`.

---

### [2026-10-29 13:30] Doctor: Claude Desktop App Session Coverage
- **Objective**: Make `doctor` show which personal projects are still invisible in the Claude desktop app. The app lists only folders that have a session, so the existing "Claude Code Registered" count (memory folders) reported 100% while the app showed none of the projects.
- **Architectural Decisions**:
  - Read-only: `WorkspaceBridge.get_claude_app_session_paths()` reads `~/Library/Application Support/Claude/claude-code-sessions/*/*/local_*.json` and collects `cwd` of non-archived sessions. The bridge never writes app records; sessions are opened from Claude itself (one top-level session per project, `mycodespaces` sidebar group).
  - Personal projects only (Rule 1); company projects are not checked for app sessions.
- **Files Changed**:
  - [`src/agent_workspace_bridge/config.py`](src/agent_workspace_bridge/config.py): `claude_app_sessions_dir`.
  - [`src/agent_workspace_bridge/bridge.py`](src/agent_workspace_bridge/bridge.py): `get_claude_app_session_paths()`.
  - [`src/agent_workspace_bridge/cli.py`](src/agent_workspace_bridge/cli.py): `Claude App Sessions: X / N` line with the missing project list.
  - Tests: archived/broken records, missing app, doctor output on a fake home.
- **Verification Results**:
  - `python3 -m unittest discover -s tests -v`: 16/16 tests passed.
  - `./bin/agent-workspace-bridge doctor`: `Claude App Sessions: 49 / 60`, listing the 11 projects added after the first Claude sync.

---

### [2026-10-29 00:58] LaunchAgent Continuous Triggering & Instant Filesystem Watching
- **Objective**: Configure autonomous regular triggering so that projects are guaranteed to appear across Antigravity, Claude Code, Cursor, and Cline without manual action.
- **Architectural Enhancements**:
  - Added `<key>WatchPaths</key>` targeting `/Users/umut/mycodespaces` to `com.11hopem.agent-workspace-bridge.plist` alongside `StartInterval` (1800s) and `RunAtLoad`. New directories now trigger reconciliation immediately upon folder creation.
  - Deployed updated plist to `~/Library/LaunchAgents/com.11hopem.agent-workspace-bridge.plist` and reloaded via `launchctl`.
  - Updated test files in `tests/` with robust `sys.path` bootstrapping for direct test discovery.
- **Verification Results**:
  - `launchctl list | grep com.11hopem.agent-workspace-bridge`: Active, exit code 0.
  - Daemon execution confirmed in `~/.cache/agent_workspace_bridge.log`: 49 projects scanned, 0 errors.
  - `./bin/agent-workspace-bridge doctor`: 49/49 projects verified across Antigravity and Claude Code.
  - `python3 -m unittest discover -s tests -v`: 11/11 tests passed.

---

### [2026-10-29 01:40] External Workspace Bridging & Company Subproject Multi-AI Synchronization
- **Objective**: Reconcile external personal projects (e.g. Google Drive `MyResume` as `is-basvurusu-cv`) and modular subprojects inside company folders (`~/intetra/`) so that all projects appear cleanly in Antigravity and Claude without lumping them into a single monolithic bucket.
- **Architectural Enhancements**:
  - Expanded `is_safe_project_path` in `config.py` to allow personal symlinks anchored in `workspace_root` targeting whitelisted personal storage (Google Drive `MyResume`).
  - Created symlink `~/mycodespaces/is-basvurusu-cv` pointing to `MyResume`.
  - Added `discover_company_projects()` and `sync_company_subprojects()` in `bridge.py` to discover and register all 10 `~/intetra/` subprojects (`aus`, `aus-citizen-android`, `aus-citizen-ios`, `aus-field-ios-`, `aus-frontend`, `aus-internal-android`, `dmi-dti-web`, `hgs-android`, `hgs-ios`, `Ankara proje`) into Antigravity IDE and pre-allocate memory directories in Claude Code.
  - Enforced strict Rule 1 & 2 isolation: company directories are NEVER touched, zero 11Hopem brand headers, zero `.cursorrules`/`.clinerules` injection.
  - Updated CLI `doctor` to report both personal and company project registration health.
- **Verification Results**:
  - `./bin/agent-workspace-bridge doctor`:
    - Personal Projects: 50 / 50 registered in Antigravity and Claude.
    - Company Projects: 10 / 10 registered in Antigravity and Claude.
  - `python3 -m unittest discover -s tests -v`: 12/12 tests passed (100% success rate).

---

### [2026-10-29 14:22] Antigravity Sidebar Auto-Promotion via Official CLI (`agy`) Bootstrap Prompt
- **Objective**: Ensure every newly created personal project under `~/mycodespaces/` immediately appears at the very top (`#1`) of the Antigravity sidebar instead of sinking below projects with active conversations.
- **Root Cause & Architectural Decisions**:
  - Antigravity's sidebar orders projects by recent conversation activity (`Last Prompt`), placing `0-conversation` projects at the bottom even when `~/.gemini/config/projects/<uuid>.json` has a fresh `updatedAt` timestamp.
  - Installed the official Google Antigravity 2.x CLI (`v1.4.10`) at `~/.local/bin/agy` and repaired the legacy `~/.antigravity/antigravity/bin/agy` symlink.
  - Added `WorkspaceBridge.bootstrap_antigravity_project()` in `bridge.py` using `agy --project <uuid> --model gemini-3.8-flash-low --disable-slash-commands --print-timeout 45s -p ...` (`shell=False`) to initialize a lightweight workspace-ready conversation on new personal projects.
  - Added `~/.cache/agent_workspace_bridge_state.json` state tracking so existing historical projects are baselined once without spam, while every newly added project is promoted once automatically (even if another AI agent created its `<uuid>.json` moments earlier).
  - Updated `deduplicate_antigravity_projects()` to prioritize preserving project IDs that already own bootstrapped conversations over later duplicate JSON files.
  - Added `./bin/agent-workspace-bridge bump <project>` CLI subcommand for explicit on-demand top promotion, enforcing Rule 1 strict company isolation (`~/intetra/*` blocked).
  - Configured `EnvironmentVariables` (`HOME`, `PATH` with `~/.local/bin`) in `com.11hopem.agent-workspace-bridge.plist` and reloaded the LaunchAgent via `launchctl`.
- **Files Changed**:
  - [`src/agent_workspace_bridge/config.py`](src/agent_workspace_bridge/config.py): Added `agy_binary`, `bridge_state_file`, model, and timeout settings.
  - [`src/agent_workspace_bridge/bridge.py`](src/agent_workspace_bridge/bridge.py): Implemented `bootstrap_antigravity_project()`, state persistence, and conversation-aware deduplication ranking.
  - [`src/agent_workspace_bridge/watcher.py`](src/agent_workspace_bridge/watcher.py): Wired automatic bootstrap promotion on live directory creation.
  - [`src/agent_workspace_bridge/cli.py`](src/agent_workspace_bridge/cli.py): Added `bump` subcommand and `agy` status reporting in `doctor`.
  - [`daemon/service.py`](daemon/service.py) & [`daemon/com.11hopem.agent-workspace-bridge.plist`](daemon/com.11hopem.agent-workspace-bridge.plist): Daemon logging and LaunchAgent `PATH` environment.
  - [`tests/test_bridge.py`](tests/test_bridge.py), [`tests/test_cli.py`](tests/test_cli.py), [`tests/test_config.py`](tests/test_config.py): Added 5 new unit tests covering bootstrap idempotency, Rule 1 rejection, deduplication priority, baseline seeding, and CLI `bump`.
- **Verification Results**:
  - `PYTHONPATH=src python3 -m unittest discover -s tests -v`: 21/21 tests passed (100% pass rate).
  - Live verified `marketing-academy` promotion via `agy` and `launchctl` daemon reload (`exit 0`).

---

### [2026-10-29 13:30] Antigravity Project Deduplication Engine & Path Normalization
- **Objective**: Prevent and eliminate duplicate project listings in Antigravity IDE UI caused when Antigravity generates its own configuration file alongside the bridge's pre-registered configuration file, or due to URL encoding discrepancies (`%20` vs space, symlink resolution).
- **Architectural Enhancements**:
  - Implemented `deduplicate_antigravity_projects()` in `bridge.py` to automatically detect multiple configuration files pointing to the same canonical filesystem path.
  - Prioritizes preserving configurations with full metadata, `updatedAt`, and custom naming while safely purging stale duplicate JSONs.
  - Implemented `normalize_uri_path()` with URL unquoting and symlink resolution.
  - Integrated automatic deduplication at the start of every reconciliation pass (`sync_all()`) and doctor audit (`cmd_doctor()`).
  - Added unit test `test_deduplicate_antigravity_projects` in `tests/test_bridge.py`.
- **Verification Results**:
  - Automatically cleaned 9 duplicate configurations across `sample-bot`, `wake-up-for-work`, `ai-todos`, `sample-bot`, `sample-bot`, `sample-bot`, `sample-project`, `git bot`, and `Ankara proje`.
  - Zero duplicate project registrations remaining across `~/.gemini/config/projects/`.
  - `python3 -m unittest discover -s tests -v`: 13/13 tests passed (100% success rate).



