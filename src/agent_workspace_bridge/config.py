# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Paths and environment configuration for workspace bridging.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List
import json


@dataclass
class BridgeConfig:
    """System and workspace paths for cross-AI project synchronization."""
    home: Path = field(default_factory=Path.home)
    agy_bootstrap_timeout_sec: int = 45

    @property
    def antigravity_categories_file(self) -> Path:
        """Optional JSON file defining consolidated Antigravity sidebar categories."""
        return self.home / ".gemini" / "config" / "antigravity_categories.json"

    def load_antigravity_categories(self) -> Dict[str, Any]:
        """Load consolidated Antigravity category config if present, else return empty dict."""
        cfg_file = self.antigravity_categories_file
        if not cfg_file.exists():
            return {}
        try:
            data = json.loads(cfg_file.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("enabled") and isinstance(data.get("categories"), list):
                return data
        except Exception:
            pass
        return {}

    @property
    def workspace_root(self) -> Path:
        """Personal projects root directory."""
        return self.home / "Job"

    @property
    def agy_binary(self) -> Path:
        """Official Google Antigravity CLI executable path."""
        return self.home / ".local" / "bin" / "agy"

    @property
    def bridge_state_file(self) -> Path:
        """Local state file tracking Antigravity conversation bootstrap status."""
        return self.home / ".cache" / "agent_workspace_bridge_state.json"

    @property
    def company_root(self) -> Path:
        """Company directory (strictly isolated from automated bridging)."""
        return self.home / "Job" / "intetra"

    @property
    def antigravity_projects_dir(self) -> Path:
        """Antigravity IDE project configuration folder."""
        return self.home / ".gemini" / "config" / "projects"

    @property
    def claude_projects_dir(self) -> Path:
        """Claude Code project workspace storage."""
        return self.home / ".claude" / "projects"

    @property
    def claude_app_sessions_dir(self) -> Path:
        """Claude desktop app session records (read-only; source of the app's project folder list)."""
        return self.home / "Library" / "Application Support" / "Claude" / "claude-code-sessions"

    @property
    def codex_config_file(self) -> Path:
        """Codex configuration TOML."""
        return self.home / ".codex" / "config.toml"

    @property
    def ai_context_dir(self) -> Path:
        """Unified AI context master directory."""
        return self.home / "Job" / "ai-context"

    @property
    def master_projects_index(self) -> Path:
        """Markdown index of personal projects."""
        return self.ai_context_dir / "01-projeler.md"

    @property
    def company_projects_index(self) -> Path:
        """Markdown index of company chats; stays on this Mac, never in a repository."""
        return self.ai_context_dir / "projeler" / "intetra-projeler.md"

    @property
    def okf_projects_concept(self) -> Path:
        """OKF v0.2 semantic project concept."""
        return self.ai_context_dir / "hafiza" / "semantic" / "proje-haritasi.md"

    @property
    def okf_bundle(self) -> Path:
        """OKF v0.2 knowledge bundle root directory."""
        return self.ai_context_dir / "hafiza"

    @property
    def deja_binary(self) -> Path:
        """Path to the deja CLI binary."""
        local_bin = self.home / ".local" / "bin" / "deja"
        if local_bin.exists():
            return local_bin
        return Path("/usr/local/bin/deja")

    @property
    def deja_db(self) -> Path:
        """Path to the deja SQLite cache database."""
        return self.home / ".cache" / "deja" / "index.db"

    @property
    def claude_dir(self) -> Path:
        """Claude Code config directory."""
        return self.home / ".claude"

    @property
    def claude_skills_dir(self) -> Path:
        """Claude Code skills directory."""
        return self.claude_dir / "skills"

    @property
    def codex_dir(self) -> Path:
        """Codex config directory."""
        return self.home / ".codex"

    @property
    def codex_skills_dir(self) -> Path:
        """Codex skills directory."""
        return self.codex_dir / "skills"

    @property
    def shared_skills_dir(self) -> Path:
        """Shared skills repository directory."""
        return self.home / ".agents" / "skills"

    @property
    def gemini_config_dir(self) -> Path:
        """Antigravity / Gemini config directory."""
        return self.home / ".gemini" / "config"

    @property
    def cursor_config_dir(self) -> Path:
        """Cursor config directory."""
        return self.home / ".cursor"

    @property
    def cline_config_dir(self) -> Path:
        """Cline config directory."""
        return self.home / ".cline"

    @property
    def cv_workspace(self) -> Path:
        """Personal CV & resume project repository in Google Drive."""
        return self.home / "Library" / "CloudStorage" / "GoogleDrive-umutocgdr@gmail.com" / "My Drive" / "Career" / "CV & Applications" / "MyResume Automation"

    def is_safe_project_path(self, path: Path) -> bool:
        """Ensure the path belongs strictly to personal workspaces and never company/context dirs (Rule 1)."""
        resolved = Path(path).resolve()
        company_resolved = self.company_root.resolve()
        if company_resolved in resolved.parents or resolved == company_resolved:
            return False
        ai_ctx_resolved = self.ai_context_dir.resolve()
        if ai_ctx_resolved in resolved.parents or resolved == ai_ctx_resolved:
            return False
        workspace_resolved = self.workspace_root.resolve()
        if workspace_resolved in resolved.parents or resolved == workspace_resolved:
            return True
        # Personal symlinks anchored in workspace_root or a category subdir (e.g. linkedin-easy-apply -> MyResume)
        if Path(path).parent.resolve() == workspace_resolved or Path(path).parent.parent.resolve() == workspace_resolved:
            return True
        # Personal CV workspace directly
        if self.cv_workspace.exists() and (resolved == self.cv_workspace.resolve() or self.cv_workspace.resolve() in resolved.parents):
            return True
        return False
