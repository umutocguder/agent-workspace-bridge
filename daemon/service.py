# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Background Daemon Service for Agent Workspace Bridge.
"""

import sys
import logging
from pathlib import Path

src_dir = Path(__file__).resolve().parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.bridge import WorkspaceBridge

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)


def run_single_pass() -> int:
    """Run one pass of multi-AI project workspace synchronization."""
    logging.info("Agent Workspace Bridge Daemon: checking for project reconciliation...")
    config = BridgeConfig()
    bridge = WorkspaceBridge(config)
    summary = bridge.sync_all()

    logging.info(
        f"Reconciliation pass completed: scanned={summary.total_projects}, "
        f"antigravity_synced={summary.antigravity_synced}, "
        f"antigravity_bootstrapped={summary.antigravity_bootstrapped}, "
        f"claude_synced={summary.claude_synced}, "
        f"cursor_synced={summary.cursor_synced}, "
        f"cline_synced={summary.cline_synced}"
    )

    if summary.errors:
        for err in summary.errors:
            logging.error(f"Sync error: {err}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run_single_pass())
