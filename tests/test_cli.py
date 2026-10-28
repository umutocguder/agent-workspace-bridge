# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import unittest
from unittest.mock import patch
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.cli import main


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


if __name__ == "__main__":
    unittest.main()
