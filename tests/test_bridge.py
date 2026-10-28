# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import unittest
import json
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


if __name__ == "__main__":
    unittest.main()
