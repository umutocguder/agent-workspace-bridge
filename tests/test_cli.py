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


if __name__ == "__main__":
    unittest.main()
