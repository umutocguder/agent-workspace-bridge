# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Applies the project names listed in ai-context/project-names.json to every AI tool.

Each entry: {"title": "11Takes", "was": ["Old Name"], "from": "group/old-folder", "to": "group/new-folder"}.
"from"/"to" are optional (a name without a folder), and so are "title"/"was" (a folder that only moves).
"""

import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any, Dict, List

from .config import BridgeConfig

SKIP_DIRS = {
    ".git", "node_modules", "graphify-out", "intetra", "archived", "reference", "arsiv", "receipts", "daily",
    "dist", "build", "public", "Pods", ".next", ".venv", "venv", "vault-kopyalari-2026-12-23",
}
# Repositories, live addresses and vault note files keep their names, so links are never rewritten.
LINK = re.compile(r"(https?://[^\s)>\]]+|\]\([^)]*\)|\[\[[^\]]*\]\])")
# Work logs quote what was said at the time.
LINK_OR_QUOTE = re.compile(r'(https?://[^\s)>\]]+|\]\([^)]*\)|\[\[[^\]]*\]\]|"[^"\n]*")')


def load_names(config: BridgeConfig) -> List[Dict[str, Any]]:
    path = config.ai_context_dir / "project-names.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


def rewrite(text: str, names: List[Dict[str, Any]], keep_quotes: bool = False) -> str:
    """Replace old names and folder paths, leaving links and code identifiers alone."""
    for n in names:
        if n.get("from"):
            text = re.sub(rf"(?<=Job/){re.escape(n['from'])}(?![\w-])", n["to"], text)
    parts = (LINK_OR_QUOTE if keep_quotes else LINK).split(text)
    for i in range(0, len(parts), 2):
        for n in names:
            for old in n.get("was", []):
                parts[i] = re.sub(rf"(?<![\w./@-]){re.escape(old)}(?![\w/-]|\.\w)", n["title"], parts[i])
    return "".join(parts)


def merge_into(old: Path, new: Path) -> None:
    """Move old's files into new; a file that differs on both sides stays where it is."""
    new.mkdir(parents=True, exist_ok=True)
    for child in list(old.iterdir()):
        target = new / child.name
        if not target.exists():
            child.rename(target)
        elif child.is_dir() and target.is_dir():
            merge_into(child, target)
        elif child.is_file() and target.is_file() and child.read_bytes() == target.read_bytes():
            child.unlink()
    if not any(old.iterdir()):
        old.rmdir()


def move_with_alias(old: Path, new: Path) -> bool:
    """Move a folder and leave a link at the old path, so open chats and tools keep working."""
    if old.is_symlink() or not (old.exists() or new.exists()):
        return False
    if old.exists():
        merge_into(old, new)
    if old.exists():
        raise RuntimeError(f"{old} and {new} both hold different files")
    old.symlink_to(new)
    return True


def rename_chats(config: BridgeConfig, old: str, title: str) -> int:
    """Rename the Antigravity chats that carry the project's old name."""
    root = config.home / ".gemini" / "antigravity"
    wanted = re.compile(rf'^title:"{re.escape(old)}"', re.I | re.M)
    changed = 0
    for f in (root / "annotations").glob("*.pbtxt"):
        text = f.read_text(encoding="utf-8")
        new = wanted.sub(lambda _: f"title:{json.dumps(title)}", text)
        if new != text:
            f.write_text(new, encoding="utf-8")
            changed += 1
    db = root / "conversation_summaries.db"
    if db.exists():
        con = sqlite3.connect(db, timeout=10)
        with con:
            con.execute("UPDATE conversation_summaries SET title = ? WHERE lower(title) = lower(?)", (title, old))
        con.close()
    return changed


def markdown_files(config: BridgeConfig):
    for folder, dirs, files in os.walk(config.workspace_root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(folder, d))]
        yield from (Path(folder) / f for f in files if f.endswith(".md"))


def rename_all(config: BridgeConfig, apply: bool = False) -> List[str]:
    """Bring every tool to the listed names. Safe to run again; without apply it only reports."""
    names, report = load_names(config), []
    state_file = config.bridge_state_file
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.exists() else {}
    known = state.get("bootstrapped_projects", {})
    for n in names:
        if not n.get("from"):
            continue
        old, new = config.workspace_root / n["from"], config.workspace_root / n["to"]
        if not old.is_symlink():
            report.append(f"folder {n['from']} -> {n['to']}")
        if not apply:
            continue
        if n.get("title"):
            chats = rename_chats(config, old.name, n["title"])
            if chats:
                report.append(f"antigravity {old.name} -> {n['title']} ({chats} chats)")
        if str(old) in known:
            known[str(new)] = {**known.pop(str(old)), "project_name": new.name}
            state_file.write_text(json.dumps(state, indent=2), encoding="utf-8")
        move_with_alias(old, new)
        history = config.claude_projects_dir
        move_with_alias(history / str(old).replace("/", "-"), history / str(new).replace("/", "-"))
    for f in markdown_files(config):
        try:
            text = f.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        new_text = rewrite(text, names, keep_quotes=f.name.endswith("WORKLOG.md"))
        if new_text != text:
            report.append(f"md {f.relative_to(config.workspace_root)}")
            if apply:
                f.write_bytes(new_text.encode("utf-8"))
    return report
