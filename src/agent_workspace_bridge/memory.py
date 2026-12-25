# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Cross-agent memory synchronizer.
Syncs memory files, skills, and triggers deja index updates across Claude Code, Codex, and Antigravity.
"""

import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Any, Optional

from .config import BridgeConfig
from .deja_bridge import DejaBridge


CORE_MEMORY_SKILLS: List[str] = [
    "okf",
    "okf-backfill",
    "okf-validate",
    "okf-visualize",
    "mem0",
    "mem0-cli",
    "mem0-integrate",
    "mem0-remember",
    "mem0-search",
    "mem0-status",
    "agent-memory",
    "hindsight-architect",
    "hindsight-local",
    "claude-mem-timeline",
    "claude-mem-digests",
    "deja-search",
    "deja-history",
]


@dataclass
class MemorySyncReport:
    skills_synced: int = 0
    claude_memories_synced: int = 0
    deja_indexed: bool = False
    errors: List[str] = field(default_factory=list)

    @property
    def is_successful(self) -> bool:
        return len(self.errors) == 0


def detect_installed_agents(config: Optional[BridgeConfig] = None) -> Dict[str, Dict[str, Any]]:
    """Detect which AI coding agents are installed on the local system."""
    c = config or BridgeConfig()
    agents: Dict[str, Dict[str, Any]] = {}

    agents["claude-code"] = {
        "installed": c.claude_dir.exists(),
        "config_dir": str(c.claude_dir),
        "skills_dir": str(c.claude_skills_dir),
        "mcp_wired": (c.home / ".claude.json").exists(),
    }

    agents["codex"] = {
        "installed": c.codex_dir.exists(),
        "config_dir": str(c.codex_dir),
        "skills_dir": str(c.codex_skills_dir),
        "hooks_wired": (c.codex_dir / "hooks.json").exists(),
    }

    agents["antigravity"] = {
        "installed": c.gemini_config_dir.exists(),
        "config_dir": str(c.gemini_config_dir),
        "mcp_wired": (c.gemini_config_dir / "mcp_config.json").exists(),
    }

    agents["cursor"] = {
        "installed": c.cursor_config_dir.exists(),
        "config_dir": str(c.cursor_config_dir),
        "mcp_wired": (c.cursor_config_dir / "mcp.json").exists(),
    }

    agents["cline"] = {
        "installed": c.cline_config_dir.exists(),
        "config_dir": str(c.cline_config_dir),
    }

    return agents


class MemorySynchronizer:
    """Orchestrates multi-agent memory propagation and index warming."""

    def __init__(self, config: Optional[BridgeConfig] = None, bridge: Optional[DejaBridge] = None):
        self.config = config or BridgeConfig()
        self.bridge = bridge or DejaBridge(self.config.deja_binary)

    def _is_company_claude_folder(self, folder_name: str) -> bool:
        """Check whether an encoded Claude project folder belongs to company workspace (Rule 1)."""
        lowered = folder_name.lower()
        company_encoded = str(self.config.company_root.resolve()).replace("/", "-").lower()
        return lowered == company_encoded or lowered.startswith(company_encoded + "-") or "-intetra-" in lowered or lowered.endswith("-intetra")

    def sync_skills(self) -> int:
        """Sync core memory skills from shared repository to Claude and Codex skill stores."""
        synced_count = 0
        target_dirs = [self.config.claude_skills_dir, self.config.codex_skills_dir]

        for target_dir in target_dirs:
            target_dir.mkdir(parents=True, exist_ok=True)
            for skill_name in CORE_MEMORY_SKILLS:
                source = self.config.shared_skills_dir / skill_name
                if source.exists() and source.is_dir():
                    dest = target_dir / skill_name
                    if not dest.exists():
                        shutil.copytree(source, dest, dirs_exist_ok=True)
                        synced_count += 1
                    else:
                        src_skill = source / "SKILL.md"
                        dst_skill = dest / "SKILL.md"
                        if src_skill.exists() and dst_skill.exists():
                            if src_skill.stat().st_mtime > dst_skill.stat().st_mtime:
                                shutil.copytree(source, dest, dirs_exist_ok=True)
                                synced_count += 1

        return synced_count

    def sync_claude_memories(self) -> int:
        """Collect personal memory notes authored in Claude Code projects into the shared knowledge base."""
        target_dir = self.config.ai_context_dir / "bilgi-bankasi"
        target_dir.mkdir(parents=True, exist_ok=True)
        synced_count = 0

        projects_dir = self.config.claude_projects_dir
        if not projects_dir.exists():
            return 0

        for project_folder in projects_dir.iterdir():
            if not project_folder.is_dir():
                continue
            if self._is_company_claude_folder(project_folder.name):
                continue
            memory_dir = project_folder / "memory"
            if not memory_dir.exists() or not memory_dir.is_dir():
                continue

            for md_file in memory_dir.glob("*.md"):
                if md_file.name == "MEMORY.md":
                    continue
                dest_file = target_dir / md_file.name
                if not dest_file.exists() or md_file.stat().st_mtime > dest_file.stat().st_mtime:
                    shutil.copy2(md_file, dest_file)
                    synced_count += 1

        return synced_count

    def refresh_deja_index(self) -> bool:
        """Trigger deja warmup to index new sessions across Claude, Codex, Antigravity, and Cursor."""
        res = self.bridge.warmup()
        return bool(res["success"])

    def run_full_sync(self) -> MemorySyncReport:
        """Run all memory synchronization steps and compile the report."""
        report = MemorySyncReport()

        try:
            report.skills_synced = self.sync_skills()
        except Exception as e:
            report.errors.append(f"Skills sync error: {e}")

        try:
            report.claude_memories_synced = self.sync_claude_memories()
        except Exception as e:
            report.errors.append(f"Claude memory sync error: {e}")

        try:
            report.deja_indexed = self.refresh_deja_index()
        except Exception as e:
            report.errors.append(f"Deja index refresh error: {e}")

        return report
