# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import unittest
from unittest.mock import patch
import io
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.cli import main
from agent_workspace_bridge.config import BridgeConfig


class TestCLI(unittest.TestCase):
    """Test CLI dispatch and commands."""

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_help_flag(self, mock_stdout):
        """Verify help output."""
        with self.assertRaises(SystemExit) as cm:
            main(["--help"])
        self.assertEqual(cm.exception.code, 0)
        self.assertIn("agent-workspace-bridge", mock_stdout.getvalue())

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_doctor_command(self, mock_stdout):
        """Verify doctor runs without crashing."""
        exit_code = main(["doctor"])
        self.assertEqual(exit_code, 0)
        output = mock_stdout.getvalue()
        self.assertIn("System Doctor", output)
        self.assertIn("11Hopem", output)

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_doctor_reports_claude_app_sessions(self, mock_stdout):
        """Verify doctor lists projects that have no Claude app session yet."""
        with tempfile.TemporaryDirectory() as tmp:
            config = BridgeConfig(home=Path(tmp))
            (config.workspace_root / "with-session").mkdir(parents=True)
            (config.workspace_root / "without-session").mkdir()
            sessions = config.claude_app_sessions_dir / "account-id" / "org-id"
            sessions.mkdir(parents=True)
            (sessions / "local_a.json").write_text(
                json.dumps({"cwd": str(config.workspace_root / "with-session"), "isArchived": False})
            )

            with patch("agent_workspace_bridge.cli.BridgeConfig", return_value=config):
                exit_code = main(["doctor"])

        self.assertEqual(exit_code, 0)
        output = mock_stdout.getvalue()
        self.assertIn("Claude App Sessions: 1 / 2", output)
        self.assertIn("['without-session']", output)

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_doctor_counts_projects_by_category(self, mock_stdout):
        """In category mode a project is registered when its category entry exists."""
        with tempfile.TemporaryDirectory() as tmp:
            config = BridgeConfig(home=Path(tmp))
            (config.workspace_root / "job-bot").mkdir(parents=True)
            (config.workspace_root / "other").mkdir()
            config.antigravity_projects_dir.mkdir(parents=True)
            (config.antigravity_projects_dir / "cat-career.json").write_text(json.dumps({"id": "cat-career"}))
            config.antigravity_categories_file.write_text(json.dumps({
                "enabled": True,
                "default_category": "Personal",
                "categories": [{"id": "cat-career", "name": "Example Bots"}, {"id": "cat-personal", "name": "Personal"}],
                "rules": [{"category": "Example Bots", "keywords": ["job"]}],
            }))

            with patch("agent_workspace_bridge.cli.BridgeConfig", return_value=config):
                exit_code = main(["doctor"])

        self.assertEqual(exit_code, 0)
        output = mock_stdout.getvalue()
        self.assertIn("Antigravity Registered: 1 / 2", output)
        self.assertIn("['other']", output)

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_bump_command_promotes_personal_and_blocks_company(self, mock_stdout):
        """Verify bump command promotes personal project and rejects company directory."""
        with tempfile.TemporaryDirectory() as tmp:
            config = BridgeConfig(home=Path(tmp))
            personal = config.workspace_root / "alpha-project"
            personal.mkdir(parents=True)
            company = config.company_root / "corp-secret"
            company.mkdir(parents=True)

            agy_path = config.agy_binary
            agy_path.parent.mkdir(parents=True, exist_ok=True)
            agy_path.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            agy_path.chmod(0o755)

            with patch("agent_workspace_bridge.cli.BridgeConfig", return_value=config):
                ok_code = main(["bump", "alpha-project"])
                blocked_code = main(["bump", str(company)])

        self.assertEqual(ok_code, 0)
        self.assertEqual(blocked_code, 1)
        self.assertIn("promoted to the top of Antigravity", mock_stdout.getvalue())
        self.assertIn("Rejected by Rule 1", mock_stdout.getvalue())

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_validate_command(self, mock_stdout):
        """Verify validate command checks OKF v0.2 bundle conformance."""
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "hafiza"
            bundle.mkdir()
            (bundle / "concept.md").write_text("---\ntype: Concept\ntitle: T\ndescription: D\n---\nBody")

            exit_code = main(["validate", str(bundle)])

        self.assertEqual(exit_code, 0)
        self.assertIn("fully conformant", mock_stdout.getvalue())

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_recall_fix_stats_commands(self, mock_stdout):
        """Verify recall, fix, and stats dispatch through DejaBridge."""
        ok_resp = {"success": True, "exit_code": 0, "stdout": "matched-result", "stderr": ""}
        with (
            patch("agent_workspace_bridge.cli.DejaBridge.recall", return_value=ok_resp),
            patch("agent_workspace_bridge.cli.DejaBridge.fix", return_value=ok_resp),
            patch("agent_workspace_bridge.cli.DejaBridge.stats", return_value=ok_resp),
        ):
            self.assertEqual(main(["recall", "test-query"]), 0)
            self.assertEqual(main(["fix", "TypeError"]), 0)
            self.assertEqual(main(["stats"]), 0)

        self.assertEqual(mock_stdout.getvalue().count("matched-result"), 3)

    @patch("sys.stdout", new_callable=io.StringIO)
    def test_sync_runs_workspace_and_memory_together(self, mock_stdout):
        """Verify sync triggers both WorkspaceBridge and MemorySynchronizer."""
        with tempfile.TemporaryDirectory() as tmp:
            config = BridgeConfig(home=Path(tmp))
            with (
                patch("agent_workspace_bridge.cli.BridgeConfig", return_value=config),
                patch("agent_workspace_bridge.memory.DejaBridge.warmup", return_value={"success": True, "exit_code": 0, "stdout": "", "stderr": ""}),
            ):
                exit_code = main(["sync"])

        self.assertEqual(exit_code, 0)
        output = mock_stdout.getvalue()
        self.assertIn("Memory skills synchronized:", output)
        self.assertIn("Deja-vu index warmed: True", output)


if __name__ == "__main__":
    unittest.main()
