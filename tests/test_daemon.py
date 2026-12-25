# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from agent_workspace_bridge.bridge import BridgeSummary
from agent_workspace_bridge.memory import MemorySyncReport


def _load_daemon_service():
    spec = importlib.util.spec_from_file_location("bridge_daemon_service", REPO_ROOT / "daemon" / "service.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


class TestDaemonService(unittest.TestCase):
    """Verify daemon runs workspace sync, memory sync, and sidebar check in a single pass."""

    def test_run_single_pass_triggers_workspace_and_memory_sync(self):
        service = _load_daemon_service()

        ws_summary = BridgeSummary(total_projects=2, antigravity_synced=1)
        mem_report = MemorySyncReport(skills_synced=3, claude_memories_synced=1, deja_indexed=True)

        with (
            patch.object(service, "WorkspaceBridge") as mock_ws_cls,
            patch.object(service, "MemorySynchronizer") as mock_mem_cls,
            patch.object(service, "report_sidebars") as mock_sidebars,
        ):
            mock_ws_cls.return_value.sync_all.return_value = ws_summary
            mock_mem_cls.return_value.run_full_sync.return_value = mem_report

            rc = service.run_single_pass()

        self.assertEqual(rc, 0)
        mock_ws_cls.return_value.sync_all.assert_called_once()
        mock_mem_cls.return_value.run_full_sync.assert_called_once()
        mock_sidebars.assert_called_once()

    def test_run_single_pass_returns_nonzero_on_memory_error(self):
        service = _load_daemon_service()

        ws_summary = BridgeSummary(total_projects=1)
        mem_report = MemorySyncReport(errors=["Skills sync error: boom"])

        with (
            patch.object(service, "WorkspaceBridge") as mock_ws_cls,
            patch.object(service, "MemorySynchronizer") as mock_mem_cls,
            patch.object(service, "report_sidebars"),
        ):
            mock_ws_cls.return_value.sync_all.return_value = ws_summary
            mock_mem_cls.return_value.run_full_sync.return_value = mem_report

            rc = service.run_single_pass()

        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
