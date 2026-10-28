# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import unittest
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.bridge import WorkspaceBridge
from agent_workspace_bridge.watcher import WorkspaceWatcher


class TestWorkspaceWatcher(unittest.TestCase):
    """Test filesystem watcher detecting new projects."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fake_home = Path(self.temp_dir.name)
        self.config = BridgeConfig(home=self.fake_home)
        self.bridge = WorkspaceBridge(self.config)
        self.watcher = WorkspaceWatcher(config=self.config, bridge=self.bridge, poll_interval=0.1)

        self.config.workspace_root.mkdir(parents=True, exist_ok=True)
        self.config.antigravity_projects_dir.mkdir(parents=True, exist_ok=True)
        self.config.claude_projects_dir.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_watcher_detection(self):
        """Verify watcher detects and reconciles new directories."""
        self.watcher._known_projects = self.watcher.scan_existing()
        self.assertEqual(len(self.watcher._known_projects), 0)

        # Create a new project directory
        new_proj = self.config.workspace_root / "new-brand-site"
        new_proj.mkdir()

        detected = []
        synced_count = self.watcher.check_and_sync(callback=lambda name: detected.append(name))

        self.assertEqual(synced_count, 1)
        self.assertEqual(detected, ["new-brand-site"])
        self.assertTrue((new_proj / "AGENTS.md").exists())
        self.assertTrue((new_proj / "CLAUDE.md").exists())


if __name__ == "__main__":
    unittest.main()
