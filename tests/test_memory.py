# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.deja_bridge import DejaBridge
from agent_workspace_bridge.memory import MemorySynchronizer, detect_installed_agents


class DummyDejaBridge(DejaBridge):
    """Mock bridge for testing without triggering external binaries."""

    def __init__(self):
        super().__init__(Path("/bin/echo"))

    def warmup(self):
        return {"success": True, "exit_code": 0, "stdout": "warmed", "stderr": ""}


class TestMemorySynchronizer(unittest.TestCase):
    """Test cross-agent memory synchronization and isolation logic."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.fake_home = Path(self.temp_dir.name)
        self.config = BridgeConfig(home=self.fake_home)
        self.bridge = DummyDejaBridge()
        self.synchronizer = MemorySynchronizer(config=self.config, bridge=self.bridge)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_sync_skills(self):
        """Verify core memory skills are copied to Claude and Codex skill stores."""
        sample_skill = self.config.shared_skills_dir / "okf"
        sample_skill.mkdir(parents=True)
        (sample_skill / "SKILL.md").write_text("---\nname: okf\n---\n# OKF")

        synced = self.synchronizer.sync_skills()
        self.assertEqual(synced, 2)
        self.assertTrue((self.config.claude_skills_dir / "okf" / "SKILL.md").exists())
        self.assertTrue((self.config.codex_skills_dir / "okf" / "SKILL.md").exists())

    def test_sync_claude_memories_skips_memory_index_and_company_projects(self):
        """Verify personal Claude memories are synced while MEMORY.md and intetra folders are skipped (Rule 1)."""
        personal_mem = self.config.claude_projects_dir / "-Users-test-Job-personal-app" / "memory"
        personal_mem.mkdir(parents=True)
        (personal_mem / "decision-note.md").write_text("# Decision\nAlways use UTF-8.")
        (personal_mem / "MEMORY.md").write_text("# Memory index (should be skipped)")

        company_encoded = str(self.config.company_root.resolve()).replace("/", "-") + "-secret"
        company_mem = self.config.claude_projects_dir / company_encoded / "memory"
        company_mem.mkdir(parents=True)
        (company_mem / "company-secret.md").write_text("# Confidential")

        synced = self.synchronizer.sync_claude_memories()
        self.assertEqual(synced, 1)

        target_dir = self.config.ai_context_dir / "bilgi-bankasi"
        self.assertTrue((target_dir / "decision-note.md").exists())
        self.assertFalse((target_dir / "MEMORY.md").exists())
        self.assertFalse((target_dir / "company-secret.md").exists())

    def test_detect_installed_agents(self):
        """Verify agent detection reads configured paths."""
        self.config.claude_dir.mkdir(parents=True)
        self.config.gemini_config_dir.mkdir(parents=True)

        agents = detect_installed_agents(self.config)
        self.assertTrue(agents["claude-code"]["installed"])
        self.assertTrue(agents["antigravity"]["installed"])
        self.assertFalse(agents["cursor"]["installed"])

    def test_run_full_sync(self):
        """Verify end-to-end memory sync runs cleanly."""
        report = self.synchronizer.run_full_sync()
        self.assertTrue(report.is_successful)
        self.assertTrue(report.deja_indexed)


if __name__ == "__main__":
    unittest.main()
