# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Core Workspace Bridge reconciler across Antigravity, Claude Code, Cursor, Codex, and Cline.
"""

import os
import json
import re
import sys
import uuid
import shutil
import sqlite3
import datetime
import subprocess
import urllib.parse
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Dict, Set, Any, Optional, Tuple

from .config import BridgeConfig
from .renamer import load_names, rename_chats

BOOTSTRAP_PREVIEW = re.compile(r"confirming that the '([^']+)' project workspace is ready")


@dataclass
class ProjectSyncReport:
    project_name: str
    project_path: str
    antigravity_created: bool = False
    antigravity_bootstrapped: bool = False
    claude_created: bool = False
    cursor_created: bool = False
    cline_created: bool = False
    blueprint_repaired: bool = False
    errors: List[str] = field(default_factory=list)


@dataclass
class BridgeSummary:
    total_projects: int = 0
    antigravity_synced: int = 0
    antigravity_bootstrapped: int = 0
    claude_synced: int = 0
    cursor_synced: int = 0
    cline_synced: int = 0
    blueprints_repaired: int = 0
    duplicates_removed: int = 0
    reports: List[ProjectSyncReport] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)


class WorkspaceBridge:
    """Manages cross-AI project workspace propagation and synchronization."""

    def __init__(self, config: Optional[BridgeConfig] = None):
        self.config = config or BridgeConfig()

    @staticmethod
    def normalize_uri_path(uri: str) -> str:
        """Extract canonical absolute filesystem path from a folderUri string."""
        if not uri:
            return ""
        unquoted = urllib.parse.unquote(uri)
        if unquoted.startswith("file://"):
            unquoted = unquoted[7:]
        try:
            return str(Path(unquoted).resolve())
        except Exception:
            return unquoted

    @classmethod
    def extract_raw_uris(cls, data: Dict[str, Any]) -> List[str]:
        """Extract all workspace folder URIs from both v2 projectResources and v1 sources."""
        uris: List[str] = []
        for res in data.get("projectResources", {}).get("resources", []):
            if isinstance(res, dict):
                raw_uri = res.get("gitFolder", {}).get("folderUri") if isinstance(res.get("gitFolder"), dict) else None
                raw_uri = raw_uri or res.get("folderUri")
                if raw_uri and isinstance(raw_uri, str):
                    uris.append(raw_uri)
        for src in data.get("sources", []):
            if isinstance(src, dict):
                raw_uri = src.get("uri") or src.get("gitFolder") or src.get("folderUri")
                if raw_uri and isinstance(raw_uri, str):
                    uris.append(raw_uri)
        return uris

    def get_registered_antigravity_uris(self) -> Dict[str, Path]:
        """Map registered folderUris and canonical paths in Antigravity to their json config paths."""
        registered: Dict[str, Path] = {}
        proj_dir = self.config.antigravity_projects_dir
        if not proj_dir.exists():
            return registered

        for f in proj_dir.glob("*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                for raw_uri in self.extract_raw_uris(data):
                    registered[raw_uri] = f
                    norm = self.normalize_uri_path(raw_uri)
                    if norm:
                        registered[norm] = f
                        registered[f"file://{norm}"] = f
            except Exception:
                continue
        return registered

    def load_bridge_state(self) -> Dict[str, Any]:
        """Load persistent state tracking Antigravity conversation bootstrap status."""
        state_file = self.config.bridge_state_file
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    data.setdefault("initialized", False)
                    data.setdefault("bootstrapped_projects", {})
                    return data
            except Exception:
                pass
        return {"initialized": False, "bootstrapped_projects": {}}

    def save_bridge_state(self, state: Dict[str, Any]) -> None:
        """Persist bridge state safely to disk."""
        state_file = self.config.bridge_state_file
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def get_antigravity_project_id(
        self,
        project_path: Path,
        registered_uris: Optional[Dict[str, Path]] = None,
    ) -> Optional[str]:
        """Resolve the registered Antigravity project UUID for a given project path."""
        uris = registered_uris if registered_uris is not None else self.get_registered_antigravity_uris()
        resolved_path = str(project_path.resolve())
        config_file = uris.get(f"file://{resolved_path}") or uris.get(resolved_path)
        if not config_file or not config_file.exists():
            return None
        try:
            data = json.loads(config_file.read_text(encoding="utf-8"))
            return data.get("id")
        except Exception:
            return None

    def is_antigravity_category_mode(self) -> bool:
        """Return True when consolidated Antigravity category mode is enabled."""
        return bool(self.config.load_antigravity_categories())

    def get_protected_antigravity_ids(self) -> Set[str]:
        """Return project IDs that must never be deduplicated or removed."""
        cfg = self.config.load_antigravity_categories()
        ids: Set[str] = set()
        for cat in cfg.get("categories", []):
            if isinstance(cat, dict) and cat.get("id"):
                ids.add(cat["id"])
        return ids

    def ensure_antigravity_categories(self) -> int:
        """Ensure all canonical category project JSONs exist in Antigravity."""
        cfg = self.config.load_antigravity_categories()
        if not cfg:
            return 0
        proj_dir = self.config.antigravity_projects_dir
        proj_dir.mkdir(parents=True, exist_ok=True)
        created = 0
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
        for cat in cfg.get("categories", []):
            cid = cat.get("id")
            name = cat.get("name")
            folder_uri = cat.get("folder_uri")
            if not cid or not name or not folder_uri:
                continue
            cfg_path = proj_dir / f"{cid}.json"
            if not cfg_path.exists():
                data = {
                    "id": cid,
                    "name": name,
                    "projectResources": {"resources": [{"folderUri": folder_uri}]},
                    "permissionGrants": {"v2Migrated": True},
                    "settings": {},
                    "isWorkspaceOnly": False,
                    "updatedAt": now_iso,
                }
                cfg_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                created += 1
        return created

    def resolve_antigravity_category_id(self, project_path: Path) -> Optional[str]:
        """Map a project folder to its consolidated Antigravity category project ID."""
        cfg = self.config.load_antigravity_categories()
        if not cfg:
            return None
        name_lower = project_path.name.lower()
        resolved = str(project_path.resolve())
        by_name = {c.get("name"): c.get("id") for c in cfg.get("categories", []) if isinstance(c, dict)}
        dir_to_cat = {
            "personal": "Personal",
            "11hopem-saas": "11Hopem SaaS",
            "11hopem-family": "11Hopem Family",
            "11hopem-customers": "11Hopem Customers",
        }
        parent_cat = dir_to_cat.get(
            project_path.parent.name, project_path.parent.name.replace("-", " ").title()
        )
        if parent_cat and by_name.get(parent_cat):
            return by_name[parent_cat]
        if str(self.config.company_root.resolve()) in resolved:
            return by_name.get("Intetra")
        for rule in cfg.get("rules", []):
            target = by_name.get(rule.get("category"))
            if not target:
                continue
            for kw in rule.get("keywords", []):
                if kw.lower() in name_lower:
                    return target
        default_cat = cfg.get("default_category", "Kişisel")
        return by_name.get(default_cat)

    def is_registered_in_antigravity(self, project_path: Path, registered_uris: Dict[str, Path]) -> bool:
        """True when the project has its own entry or, in category mode, its category entry exists."""
        if self.is_antigravity_category_mode():
            category_id = self.resolve_antigravity_category_id(project_path)
            return bool(category_id) and (self.config.antigravity_projects_dir / f"{category_id}.json").exists()
        return f"file://{project_path.resolve()}" in registered_uris

    def deduplicate_antigravity_projects(self) -> int:
        """Detect and remove duplicate project configuration files pointing to the same folder."""
        proj_dir = self.config.antigravity_projects_dir
        if not proj_dir.exists():
            return 0

        protected_ids = self.get_protected_antigravity_ids()
        state = self.load_bridge_state()
        bootstrapped_ids = {
            entry.get("project_id")
            for entry in state.get("bootstrapped_projects", {}).values()
            if isinstance(entry, dict) and entry.get("project_id")
        }

        removed_count = 0
        default_cli = proj_dir / "default-cli-project.json"
        if default_cli.exists():
            try:
                default_cli.unlink()
                removed_count += 1
            except Exception:
                pass

        groups: Dict[str, List[Tuple[Path, dict]]] = {}
        for f in sorted(proj_dir.glob("*.json")):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
                if data.get("id") in protected_ids:
                    continue
                found_path = None
                for raw_uri in self.extract_raw_uris(data):
                    found_path = self.normalize_uri_path(raw_uri)
                    if found_path:
                        break
                if found_path:
                    if found_path not in groups:
                        groups[found_path] = []
                    groups[found_path].append((f, data))
            except Exception:
                continue

        db_path = self.config.home / ".gemini" / "antigravity" / "conversation_summaries.db"

        for norm_path, items in groups.items():
            if len(items) > 1:
                # Rank items: preserve v2 projectResources and bootstrapped project IDs first
                def score(item: Tuple[Path, dict]):
                    file_path, d = item
                    has_v2_res = 1 if d.get("projectResources", {}).get("resources") else 0
                    is_bootstrapped = 1 if d.get("id") in bootstrapped_ids else 0
                    has_updated = 1 if d.get("updatedAt") else 0
                    has_perm = 1 if "permissionGrants" in d else 0
                    mtime = file_path.stat().st_mtime
                    return (has_v2_res, is_bootstrapped, has_updated, has_perm, mtime)

                sorted_items = sorted(items, key=score, reverse=True)
                keep_id = sorted_items[0][1].get("id")
                # Keep the top-ranked item, delete stale duplicates and reassign conversations
                for dup_file, dup_data in sorted_items[1:]:
                    dup_id = dup_data.get("id")
                    if keep_id and dup_id and keep_id != dup_id and db_path.exists():
                        try:
                            conn = sqlite3.connect(str(db_path))
                            conn.execute(
                                "UPDATE conversation_summaries SET project_id = ? WHERE project_id = ?",
                                (keep_id, dup_id),
                            )
                            conn.commit()
                            conn.close()
                        except Exception:
                            pass
                    try:
                        dup_file.unlink()
                        removed_count += 1
                    except Exception:
                        pass

        return removed_count

    def discover_projects(self) -> List[Path]:
        """Discover valid project directories inside personal workspace_root (supports flat or categorized layout)."""
        projects = []
        root = self.config.workspace_root
        if not root.exists():
            return projects

        cfg = self.config.load_antigravity_categories()
        category_dirs = set(cfg.get("category_dirs", []))
        skip_categories = {"archived", "reference", "intetra", "ai-context", "graphify-out"}

        for entry in root.iterdir():
            if not entry.is_dir() or entry.name.startswith(".") or entry.name in skip_categories:
                continue
            if entry.name in category_dirs:
                for child in entry.iterdir():
                    if child.is_dir() and not child.name.startswith(".") and child.name != "graphify-out":
                        # A renamed project leaves a link at its old path; only the new folder counts.
                        if child.is_symlink() and root.resolve() in child.resolve().parents:
                            continue
                        if self.config.is_safe_project_path(child):
                            projects.append(child)
            elif self.config.is_safe_project_path(entry):
                projects.append(entry)

        return sorted(projects, key=lambda p: p.name.lower())

    def sync_project_to_antigravity(self, project_path: Path, registered_uris: Dict[str, Path]) -> bool:
        """Register the project in Antigravity IDE if not already registered."""
        if self.is_antigravity_category_mode():
            self.ensure_antigravity_categories()
            return False

        resolved_path = str(project_path.resolve())
        uri = f"file://{resolved_path}"
        if uri in registered_uris or resolved_path in registered_uris:
            return False

        proj_dir = self.config.antigravity_projects_dir
        proj_dir.mkdir(parents=True, exist_ok=True)

        proj_id = str(uuid.uuid4())
        config_path = proj_dir / f"{proj_id}.json"

        # Detect default branch from git if available
        default_branch = "main"
        head_file = project_path / ".git" / "HEAD"
        if head_file.exists():
            try:
                head_content = head_file.read_text().strip()
                if "refs/heads/" in head_content:
                    default_branch = head_content.split("refs/heads/")[-1]
            except Exception:
                pass

        data = {
            "id": proj_id,
            "name": project_path.name,
            "projectResources": {
                "resources": [
                    {
                        "gitFolder": {
                            "folderUri": uri,
                            "defaultBranch": default_branch,
                            "allowWrite": True,
                        }
                    }
                ]
            },
            "permissionGrants": {"v2Migrated": True},
            "settings": {},
            "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z"),
            "isWorkspaceOnly": False,
        }

        config_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        registered_uris[uri] = config_path
        registered_uris[resolved_path] = config_path
        return True

    def has_antigravity_chat(self, project_name: str) -> bool:
        """True when a chat already carries this project's name, archived or not, so a moved folder opens no second one."""
        annotations = self.config.home / ".gemini" / "antigravity" / "annotations"
        wanted = f"title:{json.dumps(project_name)}".lower()
        return any(
            wanted in f.read_text(encoding="utf-8", errors="ignore").lower() for f in annotations.glob("*.pbtxt")
        )

    def bootstrap_antigravity_project(
        self,
        project_path: Path,
        registered_uris: Optional[Dict[str, Path]] = None,
        force: bool = False,
        name: Optional[str] = None,
    ) -> bool:
        """Send an initial headless prompt via official Antigravity CLI so the project rises to the top of the sidebar.

        `name` is the chat's name when several products share the folder; by default the folder's own name.
        """
        if not self.config.is_safe_project_path(project_path):
            return False

        resolved_path = str(project_path.resolve())
        state = self.load_bridge_state()
        bootstrapped_map = state.setdefault("bootstrapped_projects", {})

        # A renamed or moved folder keeps its inode, so it is not taken for a new project.
        inode = project_path.stat().st_ino
        known = next((p for p, e in bootstrapped_map.items() if p == resolved_path or e.get("inode") == inode), None)
        if known and (known != resolved_path or bootstrapped_map[known].get("inode") != inode):
            bootstrapped_map[resolved_path] = {**bootstrapped_map.pop(known), "inode": inode}
            self.save_bridge_state(state)

        if not force and (known or self.has_antigravity_chat(project_path.name)):
            return False

        agy_bin = self.config.agy_binary
        if not agy_bin.exists():
            return False

        uris = registered_uris if registered_uris is not None else self.get_registered_antigravity_uris()
        if self.is_antigravity_category_mode():
            self.ensure_antigravity_categories()
            proj_id = self.resolve_antigravity_category_id(project_path)
        else:
            self.sync_project_to_antigravity(project_path, uris)
            proj_id = self.get_antigravity_project_id(project_path, uris)
        if not proj_id:
            return False

        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
        config_file = uris.get(f"file://{resolved_path}") or uris.get(resolved_path)
        if config_file and config_file.exists():
            try:
                cfg_data = json.loads(config_file.read_text(encoding="utf-8"))
                cfg_data["updatedAt"] = now_iso
                config_file.write_text(json.dumps(cfg_data, indent=2), encoding="utf-8")
            except Exception:
                pass

        env = os.environ.copy()
        extra_paths = [str(agy_bin.parent), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
        existing_path = env.get("PATH", "")
        env["PATH"] = ":".join(extra_paths + ([existing_path] if existing_path else []))
        env["HOME"] = str(self.config.home)

        prompt_text = (
            f"Do not call any tools or read any files. "
            f"Reply in Turkish with a single concise line confirming that the '{name or project_path.name}' project workspace is ready."
        )

        cmd = [
            str(agy_bin),
            "--project",
            proj_id,
            "--disable-slash-commands",
            "--print-timeout",
            f"{self.config.agy_bootstrap_timeout_sec}s",
            "-p",
            prompt_text,
        ]

        try:
            result = subprocess.run(
                cmd,
                cwd=resolved_path,
                env=env,
                capture_output=True,
                text=True,
                timeout=self.config.agy_bootstrap_timeout_sec + 15,
            )
            if result.returncode == 0:
                bootstrapped_map[resolved_path] = {
                    "project_id": proj_id,
                    "project_name": project_path.name,
                    "bootstrapped_at": now_iso,
                    "inode": inode,
                }
                state["initialized"] = True
                self.save_bridge_state(state)
                self.sync_cli_conversations_to_antigravity(proj_id)
                return True
            print(f"✗ agy failed for {project_path.name}: {result.stderr.strip()[:200]}", file=sys.stderr)
        except Exception:
            return False

        return False

    def sync_cli_conversations_to_antigravity(self, project_id: Optional[str] = None) -> int:
        """Bridge conversation history generated by Antigravity CLI into Antigravity IDE UI database."""
        cli_cs_path = self.config.home / ".gemini" / "antigravity-cli" / "conversation_summaries.db"
        ide_cs_path = self.config.home / ".gemini" / "antigravity" / "conversation_summaries.db"
        if not cli_cs_path.exists() or not ide_cs_path.exists():
            return 0

        synced_count = 0
        try:
            cli_conn = sqlite3.connect(str(cli_cs_path))
            cli_conn.row_factory = sqlite3.Row
            query = "SELECT * FROM conversation_summaries"
            params: Tuple[Any, ...] = ()
            if project_id:
                query += " WHERE project_id = ?"
                params = (project_id,)
            rows = cli_conn.execute(query, params).fetchall()
            cli_conn.close()

            ide_conn = sqlite3.connect(str(ide_cs_path))
            # The two databases are upgraded separately, so copy only the columns both have.
            ide_cols = {c[1] for c in ide_conn.execute("PRAGMA table_info(conversation_summaries)")}
            for r in rows:
                row = dict(r)
                cid = row["conversation_id"]
                cli_db = self.config.home / ".gemini" / "antigravity-cli" / "conversations" / f"{cid}.db"
                ide_db = self.config.home / ".gemini" / "antigravity" / "conversations" / f"{cid}.db"
                cli_brain = self.config.home / ".gemini" / "antigravity-cli" / "brain" / cid
                ide_brain = self.config.home / ".gemini" / "antigravity" / "brain" / cid

                if cli_db.exists() and not ide_db.exists():
                    ide_db.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        shutil.copy2(str(cli_db), str(ide_db))
                    except Exception:
                        pass

                if cli_brain.exists() and not ide_brain.exists():
                    ide_brain.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        shutil.copytree(str(cli_brain), str(ide_brain))
                    except Exception:
                        pass

                row["app_data_dir"] = "antigravity"
                bootstrapped = BOOTSTRAP_PREVIEW.search(row.get("preview") or "")
                annotation = ide_cs_path.parent / "annotations" / f"{cid}.pbtxt"
                if bootstrapped and not annotation.exists():
                    # The IDE reads the chat name from here; projects are listed by their plain name.
                    row["title"] = bootstrapped.group(1)
                    ide_conn.execute(
                        "UPDATE conversation_summaries SET title = ? WHERE conversation_id = ?", (row["title"], cid)
                    )
                    annotation.parent.mkdir(parents=True, exist_ok=True)
                    annotation.write_text(f"title:{json.dumps(row['title'])}\n", encoding="utf-8")
                cols = [c for c in row if c in ide_cols]
                placeholders = ", ".join(["?"] * len(cols))
                col_names = ", ".join(cols)
                ide_conn.execute(
                    f"INSERT OR IGNORE INTO conversation_summaries ({col_names}) VALUES ({placeholders})",
                    [row[c] for c in cols],
                )
                synced_count += 1

            ide_conn.commit()
            ide_conn.close()
        except Exception as e:
            print(f"✗ Antigravity chat sync failed: {e}", file=sys.stderr)

        return synced_count

    def sync_project_to_claude(self, project_path: Path) -> bool:
        """Create Claude Code workspace memory directory and ensure CLAUDE.md exists."""
        created = False
        # Encode path using dashes: /Users/umut/Job/personal/foo -> -Users-umut-Job-personal-foo
        encoded_name = str(project_path.resolve()).replace("/", "-")
        claude_mem_dir = self.config.claude_projects_dir / encoded_name / "memory"

        if not claude_mem_dir.exists():
            claude_mem_dir.mkdir(parents=True, exist_ok=True)
            created = True

        claude_md = project_path / "CLAUDE.md"
        if not claude_md.exists():
            claude_md.write_text("@AGENTS.md\n", encoding="utf-8")
            created = True

        return created

    def get_claude_app_session_paths(self) -> Set[str]:
        """Collect canonical folders of non-archived Claude desktop app sessions.

        The app builds its project list only from folders that have a session, so a
        project without one stays invisible there even when its memory folder exists.
        Session records are read, never written.
        """
        paths: Set[str] = set()
        sessions_dir = self.config.claude_app_sessions_dir
        if not sessions_dir.exists():
            return paths

        for f in sessions_dir.glob("*/*/local_*.json"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            if data.get("isArchived"):
                continue
            cwd = data.get("cwd")
            if cwd:
                paths.add(str(Path(cwd).resolve()))
        return paths

    def sync_project_to_cursor(self, project_path: Path) -> bool:
        """Ensure Cursor recognizes the universal AGENTS.md rule."""
        created = False
        cursorrules = project_path / ".cursorrules"
        cursor_dir = project_path / ".cursor" / "rules"

        if not cursorrules.exists() and not cursor_dir.exists():
            cursorrules.write_text("@AGENTS.md\n", encoding="utf-8")
            created = True

        return created

    def sync_project_to_cline(self, project_path: Path) -> bool:
        """Ensure Cline recognizes the universal AGENTS.md rule."""
        clinerules = project_path / ".clinerules"
        if not clinerules.exists():
            clinerules.write_text("@AGENTS.md\n", encoding="utf-8")
            return True
        return False

    def ensure_blueprint_files(self, project_path: Path) -> bool:
        """Ensure the project contains minimal Rule 4 Blueprint files."""
        repaired = False

        # AGENTS.md
        agents_md = project_path / "AGENTS.md"
        if not agents_md.exists():
            agents_md.write_text(
                f"# AGENTS.md — {project_path.name}\n\n"
                f"Architecture and engineering guidelines for {project_path.name}.\n"
                f"Created by 11Hopem (https://11hopem.com).\n",
                encoding="utf-8",
            )
            repaired = True

        # CLAUDE.md
        claude_md = project_path / "CLAUDE.md"
        if not claude_md.exists():
            claude_md.write_text("@AGENTS.md\n", encoding="utf-8")
            repaired = True

        # WORKLOG.md
        worklog_md = project_path / "WORKLOG.md"
        if not worklog_md.exists():
            worklog_md.write_text(
                f"# Worklog — {project_path.name}\n\n"
                f"### [{datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}] Project Initialized\n"
                f"- Initialized multi-agent workspace bridge.\n",
                encoding="utf-8",
            )
            repaired = True

        # .gitignore
        gitignore = project_path / ".gitignore"
        if not gitignore.exists():
            gitignore.write_text(
                "# Created by 11Hopem\n.DS_Store\n__pycache__/\nnode_modules/\n.env\n.env.*\n!.env.example\n",
                encoding="utf-8",
            )
            repaired = True

        return repaired

    def discover_company_projects(self) -> List[Path]:
        """Discover valid company subprojects inside company_root (Rule 1 safe mode)."""
        projects = []
        root = self.config.company_root
        if not root.exists():
            return projects

        excluded_names = {
            "aus-field-android",  # Empty folder superseded by last-aus-field-android
            "aus-field-ios-",     # Stale duplicate ending in '-' superseded by last-aus-field-ios
            "aus-citizen-ios",    # Stale duplicate superseded by last-aus-citizen-ios
            "dmi-dti-web-arsiv",  # Archive folder superseded by dmi-dti-web
        }

        for entry in root.iterdir():
            if (
                entry.is_dir()
                and not entry.name.startswith((".", "__"))
                and "copy" not in entry.name.lower()
                and entry.name not in excluded_names
            ):
                try:
                    if any(entry.iterdir()):
                        projects.append(entry)
                except Exception:
                    projects.append(entry)

        return sorted(projects, key=lambda p: p.name.lower())

    def sync_company_subprojects(self, registered_uris: Optional[Dict[str, Path]] = None) -> int:
        """Register company subprojects in Antigravity and Claude without touching company files (Rule 1 & 2)."""
        if registered_uris is None:
            registered_uris = self.get_registered_antigravity_uris()

        synced_count = 0
        company_projects = self.discover_company_projects()

        for comp_path in company_projects:
            # 1. Antigravity IDE registration (skipped in consolidated category mode)
            if not self.is_antigravity_category_mode():
                if self.sync_project_to_antigravity(comp_path, registered_uris):
                    synced_count += 1

            # 2. Claude Code project memory directory pre-allocation
            encoded_name = str(comp_path.resolve()).replace("/", "-")
            claude_mem_dir = self.config.claude_projects_dir / encoded_name / "memory"
            if not claude_mem_dir.exists():
                claude_mem_dir.mkdir(parents=True, exist_ok=True)

        return synced_count

    def sync_all(self, sync_company: bool = True, bootstrap_new: bool = True) -> BridgeSummary:
        """Scan all projects and reconcile workspaces across all AI platforms."""
        summary = BridgeSummary()

        if self.is_antigravity_category_mode():
            summary.antigravity_synced += self.ensure_antigravity_categories()

        # Antigravity writes the old names back when it quits, so they are applied on every run
        for n in load_names(self.config):
            if n.get("from") and n.get("title"):
                rename_chats(self.config, Path(n["from"]).name, n["title"])

        # Deduplicate existing Antigravity projects before reconciliation
        summary.duplicates_removed = self.deduplicate_antigravity_projects()

        projects = self.discover_projects()
        summary.total_projects = len(projects)

        registered_uris = self.get_registered_antigravity_uris()
        state = self.load_bridge_state()
        if not state.get("initialized"):
            # Baseline already-registered personal projects so historical projects are not mass-prompted
            bootstrapped_map = state.setdefault("bootstrapped_projects", {})
            now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat().replace("+00:00", "Z")
            for project_path in projects:
                resolved = str(project_path.resolve())
                existing_id = self.get_antigravity_project_id(project_path, registered_uris)
                if existing_id and resolved not in bootstrapped_map:
                    bootstrapped_map[resolved] = {
                        "project_id": existing_id,
                        "project_name": project_path.name,
                        "bootstrapped_at": now_iso,
                    }
            state["initialized"] = True
            self.save_bridge_state(state)

        if sync_company:
            self.sync_company_subprojects(registered_uris)

        for project_path in projects:
            report = ProjectSyncReport(
                project_name=project_path.name,
                project_path=str(project_path),
            )

            try:
                # 1. Antigravity
                if self.sync_project_to_antigravity(project_path, registered_uris):
                    report.antigravity_created = True
                    summary.antigravity_synced += 1

                # 2. Claude Code
                if self.sync_project_to_claude(project_path):
                    report.claude_created = True
                    summary.claude_synced += 1

                # 3. Cursor
                if self.sync_project_to_cursor(project_path):
                    report.cursor_created = True
                    summary.cursor_synced += 1

                # 4. Cline
                if self.sync_project_to_cline(project_path):
                    report.cline_created = True
                    summary.cline_synced += 1

                # 5. Rule 4 Blueprint check
                if self.ensure_blueprint_files(project_path):
                    report.blueprint_repaired = True
                    summary.blueprints_repaired += 1

                # 6. Bootstrap newly added personal project in Antigravity so it rises to the top
                if bootstrap_new and self.bootstrap_antigravity_project(project_path, registered_uris):
                    report.antigravity_bootstrapped = True
                    summary.antigravity_bootstrapped += 1

            except Exception as e:
                report.errors.append(str(e))
                summary.errors.append(f"{project_path.name}: {e}")

            summary.reports.append(report)

        # Bridge any pending CLI conversations into the Antigravity IDE UI database
        self.sync_cli_conversations_to_antigravity()

        return summary
