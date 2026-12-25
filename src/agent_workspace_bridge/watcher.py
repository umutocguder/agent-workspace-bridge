# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Filesystem watcher monitoring ~/Job for newly opened or created projects.
"""

import time
import logging
from pathlib import Path
from typing import Set, Optional, Callable

from .config import BridgeConfig
from .bridge import WorkspaceBridge
from .memory import MemorySynchronizer


class WorkspaceWatcher:
    """Watches the workspace directory and triggers instant cross-AI synchronization."""

    def __init__(
        self,
        config: Optional[BridgeConfig] = None,
        bridge: Optional[WorkspaceBridge] = None,
        memory_sync: Optional[MemorySynchronizer] = None,
        poll_interval: float = 2.0,
    ):
        self.config = config or BridgeConfig()
        self.bridge = bridge or WorkspaceBridge(self.config)
        self.memory_sync = memory_sync or MemorySynchronizer(self.config)
        self.poll_interval = poll_interval
        self._known_projects: Set[str] = set()

    def scan_existing(self) -> Set[str]:
        """Record existing project directories."""
        current = set()
        for p in self.bridge.discover_projects():
            current.add(p.name)
        return current

    def check_and_sync(self, callback: Optional[Callable[[str], None]] = None) -> int:
        """Single check pass: detect new directories and sync them."""
        current = self.scan_existing()
        new_projects = current - self._known_projects

        if new_projects:
            registered_uris = self.bridge.get_registered_antigravity_uris()
            for proj_name in new_projects:
                proj_path = self.config.workspace_root / proj_name
                logging.info(f"New project detected: {proj_name}. Synchronizing across all AI agents...")

                self.bridge.sync_project_to_antigravity(proj_path, registered_uris)
                self.bridge.sync_project_to_claude(proj_path)
                self.bridge.sync_project_to_cursor(proj_path)
                self.bridge.sync_project_to_cline(proj_path)
                self.bridge.ensure_blueprint_files(proj_path)
                self.bridge.bootstrap_antigravity_project(proj_path, registered_uris)

                if callback:
                    callback(proj_name)

            self.memory_sync.run_full_sync()
            self._known_projects = current

        return len(new_projects)

    def run_forever(self):
        """Run continuous monitoring loop."""
        logging.info(f"Workspace Watcher started for {self.config.workspace_root} (interval={self.poll_interval}s)")
        self._known_projects = self.scan_existing()
        logging.info(f"Monitoring {len(self._known_projects)} existing projects.")

        try:
            while True:
                self.check_and_sync()
                time.sleep(self.poll_interval)
        except KeyboardInterrupt:
            logging.info("Workspace Watcher stopped by user.")
