# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.deja_bridge import DejaBridge


class TestDejaBridge(unittest.TestCase):
    """Test DejaBridge subprocess wrapper."""

    def test_missing_binary_reports_unavailable(self):
        bridge = DejaBridge(Path("/nonexistent/path/to/deja"))
        self.assertFalse(bridge.is_available)
        res = bridge.recall("anything")
        self.assertFalse(res["success"])
        self.assertEqual(res["exit_code"], -1)

    @patch("subprocess.run")
    def test_recall_fix_stats_and_warmup(self, mock_run):
        proc = MagicMock(returncode=0, stdout="ok output\n", stderr="")
        mock_run.return_value = proc

        bridge = DejaBridge(Path("/bin/sh"))
        self.assertTrue(bridge.is_available)

        self.assertTrue(bridge.warmup()["success"])
        self.assertEqual(bridge.recall("auth", limit=3)["stdout"], "ok output")
        self.assertTrue(bridge.fix("ModuleNotFoundError")["success"])
        self.assertTrue(bridge.stats()["success"])

        called_args = [call.args[0] for call in mock_run.call_args_list]
        self.assertIn(["/bin/sh", "warmup"], called_args)
        self.assertIn(["/bin/sh", "recall", "auth", "--limit=3"], called_args)
        self.assertIn(["/bin/sh", "fix", "ModuleNotFoundError"], called_args)
        self.assertIn(["/bin/sh", "sources"], called_args)


if __name__ == "__main__":
    unittest.main()
