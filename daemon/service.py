# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Background Daemon Service for Agent Workspace Bridge.
"""

import json
import logging
import subprocess
import sys
from pathlib import Path

src_dir = Path(__file__).resolve().parent.parent / "src"
if str(src_dir) not in sys.path:
    sys.path.insert(0, str(src_dir))

from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.bridge import WorkspaceBridge
from agent_workspace_bridge.memory import MemorySynchronizer
from agent_workspace_bridge.sidebar import Sidebar

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)


def report_sidebars(config: BridgeConfig, bridge: WorkspaceBridge) -> None:
    """Align the sidebars with the project index; notify once when something new is left to do."""
    left = [f"{app}: {line}" for app, lines in Sidebar(config).reconcile().items() for line in lines]
    state = bridge.load_bridge_state()
    known = state.get("sidebar_differences", [])
    if left == known:
        return
    state["sidebar_differences"] = left
    bridge.save_bridge_state(state)
    for line in left:
        logging.info(f"Sidebar differs: {line}")
    if set(left) - set(known):
        text = f"{len(left)} fark var. Claude'da agent-workspace-bridge sohbetine 'eşitle' yaz."
        script = f"display notification {json.dumps(text, ensure_ascii=False)} with title \"Proje listesi eşit değil\""
        subprocess.run(["/usr/bin/osascript", "-e", script], capture_output=True)


def run_single_pass() -> int:
    """Run one pass of multi-AI project workspace and memory synchronization."""
    logging.info("Agent Workspace Bridge Daemon: checking for project & memory reconciliation...")
    config = BridgeConfig()
    bridge = WorkspaceBridge(config)
    summary = bridge.sync_all()

    logging.info(
        f"Workspace pass completed: scanned={summary.total_projects}, "
        f"antigravity_synced={summary.antigravity_synced}, "
        f"antigravity_bootstrapped={summary.antigravity_bootstrapped}, "
        f"claude_synced={summary.claude_synced}, "
        f"cursor_synced={summary.cursor_synced}, "
        f"cline_synced={summary.cline_synced}"
    )

    memory_report = MemorySynchronizer(config).run_full_sync()
    logging.info(
        f"Memory pass completed: skills_synced={memory_report.skills_synced}, "
        f"claude_notes={memory_report.claude_memories_synced}, "
        f"deja_indexed={memory_report.deja_indexed}"
    )
    summary.errors.extend(memory_report.errors)

    try:
        report_sidebars(config, bridge)
    except Exception as e:
        summary.errors.append(f"sidebar: {e}")

    if summary.errors:
        for err in summary.errors:
            logging.error(f"Sync error: {err}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run_single_pass())
