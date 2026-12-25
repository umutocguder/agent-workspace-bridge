# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import unittest
from pathlib import Path
import tempfile
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.config import BridgeConfig


class TestBridgeConfig(unittest.TestCase):
    """Test path resolution and strict isolation boundaries."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fake_home = Path(self.temp_dir.name)
        self.config = BridgeConfig(home=self.fake_home)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_paths_derivation(self):
        """Verify standard workspace paths."""
        self.assertEqual(self.config.workspace_root, self.fake_home / "Job")
        self.assertEqual(self.config.company_root, self.fake_home / "Job" / "intetra")
        self.assertEqual(self.config.ai_context_dir, self.fake_home / "Job" / "ai-context")
        self.assertEqual(self.config.antigravity_projects_dir, self.fake_home / ".gemini" / "config" / "projects")
        self.assertEqual(self.config.claude_projects_dir, self.fake_home / ".claude" / "projects")
        self.assertEqual(self.config.agy_binary, self.fake_home / ".local" / "bin" / "agy")
        self.assertEqual(self.config.bridge_state_file, self.fake_home / ".cache" / "agent_workspace_bridge_state.json")
        self.assertEqual(self.config.okf_bundle, self.fake_home / "Job" / "ai-context" / "hafiza")
        self.assertEqual(self.config.deja_db, self.fake_home / ".cache" / "deja" / "index.db")
        self.assertEqual(self.config.claude_skills_dir, self.fake_home / ".claude" / "skills")
        self.assertEqual(self.config.codex_skills_dir, self.fake_home / ".codex" / "skills")
        self.assertEqual(self.config.shared_skills_dir, self.fake_home / ".agents" / "skills")

    def test_isolation_boundary_enforcement(self):
        """Verify company projects in intetra/ are strictly rejected (Rule 1)."""
        safe_proj = self.config.workspace_root / "my-awesome-app"
        company_proj = self.config.company_root / "aus-system"
        external_proj = self.fake_home / "Desktop" / "random-folder"

        self.assertTrue(self.config.is_safe_project_path(safe_proj))
        self.assertFalse(self.config.is_safe_project_path(company_proj))
        self.assertFalse(self.config.is_safe_project_path(external_proj))


if __name__ == "__main__":
    unittest.main()
