# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import unittest
import json
import sqlite3
import sys
from pathlib import Path
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.bridge import WorkspaceBridge


class TestWorkspaceBridge(unittest.TestCase):
    """Test cross-agent project synchronization logic."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fake_home = Path(self.temp_dir.name)
        self.config = BridgeConfig(home=self.fake_home)
        self.bridge = WorkspaceBridge(self.config)

        # Create workspaces root
        self.config.workspace_root.mkdir(parents=True, exist_ok=True)
        self.config.antigravity_projects_dir.mkdir(parents=True, exist_ok=True)
        self.config.claude_projects_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_discover_projects(self):
        """Verify projects are discovered while ignoring hidden files."""
        (self.config.workspace_root / "proj-a").mkdir()
        (self.config.workspace_root / "proj-b").mkdir()
        (self.config.workspace_root / ".hidden-dir").mkdir()

        projects = self.bridge.discover_projects()
        names = [p.name for p in projects]
        self.assertEqual(len(names), 2)
        self.assertIn("proj-a", names)
        self.assertIn("proj-b", names)
        self.assertNotIn(".hidden-dir", names)

    def test_sync_to_antigravity(self):
        """Verify Antigravity JSON configuration generation."""
        proj = self.config.workspace_root / "my-web-app"
        proj.mkdir()
        registered = {}

        created = self.bridge.sync_project_to_antigravity(proj, registered)
        self.assertTrue(created)

        # Check created file
        files = list(self.config.antigravity_projects_dir.glob("*.json"))
        self.assertEqual(len(files), 1)

        data = json.loads(files[0].read_text())
        self.assertEqual(data["name"], "my-web-app")
        self.assertEqual(data["projectResources"]["resources"][0]["gitFolder"]["folderUri"], f"file://{proj.resolve()}")

        # Second sync should return False (already registered)
        created_again = self.bridge.sync_project_to_antigravity(proj, registered)
        self.assertFalse(created_again)

    def test_sync_to_claude(self):
        """Verify Claude Code workspace memory folder and CLAUDE.md creation."""
        proj = self.config.workspace_root / "mobile-client"
        proj.mkdir()

        created = self.bridge.sync_project_to_claude(proj)
        self.assertTrue(created)

        encoded_name = str(proj.resolve()).replace("/", "-")
        expected_mem = self.config.claude_projects_dir / encoded_name / "memory"
        self.assertTrue(expected_mem.exists())
        self.assertTrue((proj / "CLAUDE.md").exists())
        self.assertIn("@AGENTS.md", (proj / "CLAUDE.md").read_text())

    def test_sync_to_cursor_and_cline(self):
        """Verify .cursorrules and .clinerules creation."""
        proj = self.config.workspace_root / "api-service"
        proj.mkdir()

        self.assertTrue(self.bridge.sync_project_to_cursor(proj))
        self.assertTrue(self.bridge.sync_project_to_cline(proj))
        self.assertTrue((proj / ".cursorrules").exists())
        self.assertTrue((proj / ".clinerules").exists())

    def test_ensure_blueprint_files(self):
        """Verify Rule 4 Blueprint scaffolding on bare directories."""
        proj = self.config.workspace_root / "bare-service"
        proj.mkdir()

        repaired = self.bridge.ensure_blueprint_files(proj)
        self.assertTrue(repaired)
        self.assertTrue((proj / "AGENTS.md").exists())
        self.assertTrue((proj / "CLAUDE.md").exists())
        self.assertTrue((proj / "WORKLOG.md").exists())
        self.assertTrue((proj / ".gitignore").exists())

    def test_sync_all_end_to_end(self):
        """Verify full sync reconciliation pass."""
        (self.config.workspace_root / "proj-one").mkdir()
        (self.config.workspace_root / "proj-two").mkdir()

        summary = self.bridge.sync_all()
        self.assertEqual(summary.total_projects, 2)
        self.assertEqual(summary.antigravity_synced, 2)
        self.assertEqual(summary.claude_synced, 2)
        self.assertEqual(summary.cursor_synced, 2)
        self.assertEqual(summary.cline_synced, 2)
        self.assertEqual(summary.blueprints_repaired, 2)
        self.assertEqual(len(summary.errors), 0)


    def test_company_subprojects_ide_safe_sync(self):
        """Verify company subprojects are registered in IDEs without modifying company files (Rule 1 & 2)."""
        self.config.company_root.mkdir(parents=True, exist_ok=True)
        comp_proj = self.config.company_root / "aus-internal"
        comp_proj.mkdir()
        (comp_proj / "dummy.swift").write_text("// original code", encoding="utf-8")

        copy_proj = self.config.company_root / "aus-internal copy"
        copy_proj.mkdir()

        comp_list = self.bridge.discover_company_projects()
        self.assertEqual(len(comp_list), 1)
        self.assertEqual(comp_list[0].name, "aus-internal")

        synced = self.bridge.sync_company_subprojects()
        self.assertEqual(synced, 1)

        # Registered in Antigravity
        registered = self.bridge.get_registered_antigravity_uris()
        uri = f"file://{comp_proj.resolve()}"
        self.assertIn(uri, registered)

        # Pre-allocated in Claude
        encoded = str(comp_proj.resolve()).replace("/", "-")
        self.assertTrue((self.config.claude_projects_dir / encoded / "memory").exists())

        # STRICT ISOLATION: No 11Hopem blueprint or rule files created inside company dir
        self.assertFalse((comp_proj / "AGENTS.md").exists())
        self.assertFalse((comp_proj / ".cursorrules").exists())
        self.assertFalse((comp_proj / ".clinerules").exists())

    def test_deduplicate_antigravity_projects(self):
        """Verify duplicate project JSONs for the same folder are automatically purged."""
        proj_dir = self.config.antigravity_projects_dir
        target_path = self.config.workspace_root / "my-app"
        target_path.mkdir(parents=True, exist_ok=True)
        uri = f"file://{target_path.resolve()}"

        # Create first config (older/stub)
        f1 = proj_dir / "stub-1.json"
        f1.write_text(json.dumps({
            "id": "stub-1",
            "name": "my-app",
            "projectResources": {"resources": [{"folderUri": uri}]}
        }))

        # Create second config (with updatedAt / full details)
        f2 = proj_dir / "full-2.json"
        f2.write_text(json.dumps({
            "id": "full-2",
            "name": "my-app",
            "projectResources": {"resources": [{"gitFolder": {"folderUri": uri}}]},
            "updatedAt": "2026-10-29T10:00:00Z"
        }))

        self.assertEqual(len(list(proj_dir.glob("*.json"))), 2)
        removed = self.bridge.deduplicate_antigravity_projects()
        self.assertEqual(removed, 1)

        remaining = list(proj_dir.glob("*.json"))
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0].name, "full-2.json")

    def test_get_claude_app_session_paths(self):
        """Verify only non-archived Claude app sessions count, and broken records are skipped."""
        sessions = self.config.claude_app_sessions_dir / "account-id" / "org-id"
        sessions.mkdir(parents=True)
        live = self.config.workspace_root / "live-app"
        archived = self.config.workspace_root / "old-app"
        live.mkdir()
        archived.mkdir()

        (sessions / "local_a.json").write_text(json.dumps({"cwd": str(live), "isArchived": False}))
        (sessions / "local_b.json").write_text(json.dumps({"cwd": str(archived), "isArchived": True}))
        (sessions / "local_c.json").write_text("{not json")
        (sessions / "scheduled-tasks.json").write_text(json.dumps({"cwd": str(archived)}))

        paths = self.bridge.get_claude_app_session_paths()
        self.assertEqual(paths, {str(live.resolve())})

    def test_get_claude_app_session_paths_without_app(self):
        """Verify a machine without the Claude app reports no sessions instead of failing."""
        self.assertEqual(self.bridge.get_claude_app_session_paths(), set())

    def test_bootstrap_antigravity_project_and_idempotency(self):
        """Verify new personal projects trigger a single initial prompt via agy and record state."""
        proj = self.config.workspace_root / "top-ranked-app"
        proj.mkdir()

        # Create executable mock agy script inside fake_home/.local/bin/agy
        agy_path = self.config.agy_binary
        agy_path.parent.mkdir(parents=True, exist_ok=True)
        log_file = self.fake_home / "agy_invocations.jsonl"
        agy_path.write_text(
            "#!/usr/bin/env python3\n"
            "import json, os, sys\n"
            f"with open({repr(str(log_file))}, 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps({'argv': sys.argv[1:], 'cwd': os.getcwd()}) + '\\n')\n"
            "print('Workspace ready.')\n",
            encoding="utf-8",
        )
        agy_path.chmod(0o755)

        first = self.bridge.bootstrap_antigravity_project(proj)
        self.assertTrue(first)

        # Second call without force must be skipped (idempotent)
        second = self.bridge.bootstrap_antigravity_project(proj)
        self.assertFalse(second)

        # Force call should re-trigger
        forced = self.bridge.bootstrap_antigravity_project(proj, force=True)
        self.assertTrue(forced)

        # A product that shares the folder gets a chat under its own name
        self.assertTrue(self.bridge.bootstrap_antigravity_project(proj, force=True, name="11Pings"))

        invocations = [json.loads(line) for line in log_file.read_text(encoding="utf-8").splitlines()]
        self.assertIn("'11Pings' project workspace", invocations.pop()["argv"][-1])
        self.assertEqual(len(invocations), 2)
        self.assertEqual(invocations[0]["cwd"], str(proj.resolve()))
        self.assertIn("--project", invocations[0]["argv"])
        self.assertIn("-p", invocations[0]["argv"])

        # A renamed folder is the same project
        proj = proj.rename(proj.with_name("new-name-app"))
        self.assertFalse(self.bridge.bootstrap_antigravity_project(proj))
        self.assertEqual(list(self.bridge.load_bridge_state()["bootstrapped_projects"]), [str(proj.resolve())])

    def test_moved_project_does_not_open_a_second_chat(self):
        annotations = self.fake_home / ".gemini" / "antigravity" / "annotations"
        annotations.mkdir(parents=True)
        (annotations / "a.pbtxt").write_text('title:"Moved-App"\narchived:true\n')
        self.assertTrue(self.bridge.has_antigravity_chat("moved-app"))
        self.assertFalse(self.bridge.has_antigravity_chat("moved"))

        proj = self.config.workspace_root / "moved-app"
        proj.mkdir()
        agy_path = self.config.agy_binary
        agy_path.parent.mkdir(parents=True, exist_ok=True)
        agy_path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        agy_path.chmod(0o755)
        self.assertFalse(self.bridge.bootstrap_antigravity_project(proj))
        self.assertTrue(self.bridge.bootstrap_antigravity_project(proj, force=True))

    def test_bootstrapped_chat_is_named_after_its_project(self):
        gemini = self.fake_home / ".gemini"
        for name in ("antigravity-cli", "antigravity"):
            (gemini / name).mkdir(parents=True, exist_ok=True)
            with sqlite3.connect(gemini / name / "conversation_summaries.db") as db:
                db.execute("CREATE TABLE conversation_summaries (conversation_id TEXT PRIMARY KEY, title TEXT, preview TEXT, project_id TEXT, app_data_dir TEXT)")
        with sqlite3.connect(gemini / "antigravity-cli" / "conversation_summaries.db") as db:
            db.execute("ALTER TABLE conversation_summaries ADD COLUMN only_in_cli TEXT")
            db.execute("INSERT INTO conversation_summaries VALUES ('a', '', \"confirming that the 'new-app' project workspace is ready.\", 'p', '', '')")
            db.execute("INSERT INTO conversation_summaries VALUES ('b', 'Mine', 'hello', 'p', '', '')")
        self.bridge.sync_cli_conversations_to_antigravity()
        with sqlite3.connect(gemini / "antigravity" / "conversation_summaries.db") as db:
            titles = dict(db.execute("SELECT conversation_id, title FROM conversation_summaries"))
        self.assertEqual(titles, {"a": "new-app", "b": "Mine"})
        annotations = gemini / "antigravity" / "annotations"
        self.assertEqual((annotations / "a.pbtxt").read_text(), 'title:"new-app"\n')
        self.assertFalse((annotations / "b.pbtxt").exists())

    def test_bootstrap_rejects_company_project(self):
        """Verify company projects never trigger automated Antigravity prompts (Rule 1)."""
        self.config.company_root.mkdir(parents=True, exist_ok=True)
        comp = self.config.company_root / "confidential-app"
        comp.mkdir()

        agy_path = self.config.agy_binary
        agy_path.parent.mkdir(parents=True, exist_ok=True)
        agy_path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        agy_path.chmod(0o755)

        self.assertFalse(self.bridge.bootstrap_antigravity_project(comp, force=True))

    def test_deduplicate_preserves_bootstrapped_project_id(self):
        """Verify deduplication keeps the project JSON whose ID owns the bootstrapped conversation."""
        proj_dir = self.config.antigravity_projects_dir
        target = self.config.workspace_root / "calendar-hub"
        target.mkdir(parents=True, exist_ok=True)
        uri = f"file://{target.resolve()}"

        f_boot = proj_dir / "boot-id.json"
        f_boot.write_text(json.dumps({
            "id": "boot-id",
            "name": "calendar-hub",
            "projectResources": {"resources": [{"gitFolder": {"folderUri": uri}}]},
            "permissionGrants": {"v2Migrated": True},
            "updatedAt": "2026-10-29T10:00:00Z",
        }))

        # Record boot-id as bootstrapped
        self.bridge.save_bridge_state({
            "initialized": True,
            "bootstrapped_projects": {
                str(target.resolve()): {
                    "project_id": "boot-id",
                    "project_name": "calendar-hub",
                    "bootstrapped_at": "2026-10-29T10:00:05Z",
                }
            },
        })

        # Newer duplicate written later by another script
        f_dup = proj_dir / "later-dup.json"
        f_dup.write_text(json.dumps({
            "id": "later-dup",
            "name": "calendar-hub",
            "projectResources": {"resources": [{"gitFolder": {"folderUri": uri}}]},
            "permissionGrants": {"v2Migrated": True},
            "updatedAt": "2026-10-29T11:00:00Z",
        }))

        removed = self.bridge.deduplicate_antigravity_projects()
        self.assertEqual(removed, 1)
        remaining = list(proj_dir.glob("*.json"))
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0].name, "boot-id.json")

    def test_sync_all_baselines_existing_and_bootstraps_subsequent_new_projects(self):
        """Verify historical projects are baselined once while newly added projects auto-bootstrap."""
        old_proj = self.config.workspace_root / "historical-app"
        old_proj.mkdir()
        self.bridge.sync_project_to_antigravity(old_proj, {})

        agy_path = self.config.agy_binary
        agy_path.parent.mkdir(parents=True, exist_ok=True)
        agy_path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
        agy_path.chmod(0o755)

        # First sync initializes baseline without prompting historical-app
        first_summary = self.bridge.sync_all()
        self.assertEqual(first_summary.antigravity_bootstrapped, 0)

        # Now a brand-new project appears (even if an external agent wrote its JSON first)
        new_proj = self.config.workspace_root / "fresh-saas"
        new_proj.mkdir()
        self.bridge.sync_project_to_antigravity(new_proj, {})

        second_summary = self.bridge.sync_all()
        self.assertEqual(second_summary.antigravity_bootstrapped, 1)

    def test_antigravity_category_mode_preserves_categories_and_skips_per_repo_projects(self):
        """Verify consolidated category mode keeps shared-URI categories intact and stops per-repo AGY spam."""
        cfg_file = self.config.antigravity_categories_file
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        ws_uri = f"file://{self.config.workspace_root.resolve()}"
        cfg_file.write_text(json.dumps({
            "enabled": True,
            "default_category": "Kişisel",
            "categories": [
                {"id": "cat-personal", "name": "Kişisel", "folder_uri": f"file://{self.fake_home.resolve()}"},
                {"id": "cat-saas", "name": "11Hopem Saas", "folder_uri": ws_uri},
                {"id": "cat-customers", "name": "11Hopem Customers", "folder_uri": ws_uri},
                {"id": "cat-career", "name": "Kariyer & İş Botları", "folder_uri": ws_uri},
            ],
            "rules": [
                {"category": "Kariyer & İş Botları", "keywords": ["job", "cv", "linkedin"]},
            ],
        }), encoding="utf-8")

        (self.config.workspace_root / "my-saas-app").mkdir()
        (self.config.workspace_root / "new-job-bot").mkdir()
        self.config.company_root.mkdir(parents=True, exist_ok=True)
        (self.config.company_root / "corp-ios").mkdir()

        summary = self.bridge.sync_all(bootstrap_new=False)
        self.assertEqual(summary.duplicates_removed, 0)
        self.assertEqual(summary.claude_synced, 2)
        self.assertEqual(summary.cursor_synced, 2)
        self.assertEqual(summary.cline_synced, 2)

        # Only the 4 configured category JSONs should exist (no per-repo project files created!)
        proj_files = sorted(f.name for f in self.config.antigravity_projects_dir.glob("*.json"))
        self.assertEqual(proj_files, ["cat-career.json", "cat-customers.json", "cat-personal.json", "cat-saas.json"])

        # Category routing check
        self.assertEqual(
            self.bridge.resolve_antigravity_category_id(self.config.workspace_root / "new-job-bot"),
            "cat-career",
        )
        self.assertEqual(
            self.bridge.resolve_antigravity_category_id(self.config.workspace_root / "my-saas-app"),
            "cat-personal",
        )


if __name__ == "__main__":
    unittest.main()
