# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Keeps the Antigravity and Claude sidebars equal to the project index notes.

The notes are the only source: a chat's name is the first cell of its row, its section is the heading above.
"""

import json
import re
import sqlite3
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .config import BridgeConfig

EXTRA_HEADING = "Kenar çubuğunda ek sohbetler"
ROW_NAME = re.compile(r"^\|\s*\*\*([^*]+)\*\*")
OUTSIDE = "Outside of Project"
# Field 18 of a conversation's metadata: tag, length 36, project id.
PROJECT_FIELD = re.compile(rb"(\x92\x01\x24)([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})")
OPENER = "Do not call any tools or read any files. Reply in Turkish"


@dataclass
class Chat:
    """One visible sidebar row. `disposable` marks a chat that holds no words of the user."""
    chat_id: str
    title: str
    section: str
    disposable: bool = False


@dataclass
class SidebarDiff:
    """How one app's sidebar differs from the index."""
    missing: List[str] = field(default_factory=list)
    extra: List[Chat] = field(default_factory=list)
    misplaced: List[Tuple[Chat, str]] = field(default_factory=list)
    renamed: List[Tuple[Chat, str]] = field(default_factory=list)

    def lines(self) -> List[str]:
        return (
            [f"missing: {n}" for n in self.missing]
            + [f"not in the index: {c.section} / {c.title or '(untitled)'}" for c in self.extra]
            + [f"wrong section: {c.title} is in {c.section}, belongs in {s}" for c, s in self.misplaced]
            + [f"wrong name: {c.title} should be {n}" for c, n in self.renamed]
        )


def parse_index(text: str, sections: List[str]) -> Dict[str, str]:
    """Return {chat name: section} for every row under a heading named after a section."""
    wanted: Dict[str, str] = {}
    section = None
    for line in text.splitlines():
        if line.startswith("## "):
            heading = re.sub(r"\s*\(.*$", "", line[3:]).strip()
            section = heading if heading in sections or heading == EXTRA_HEADING else None
            continue
        row = ROW_NAME.match(line)
        if not section or not row:
            continue
        target = line.split("|")[2].strip(" `") if section == EXTRA_HEADING else section
        if target in sections:
            wanted[row.group(1).strip()] = target
    return wanted


def compare(wanted: Dict[str, str], chats: List[Chat]) -> SidebarDiff:
    """Match chats to index rows by name, ignoring case; the first real chat wins over an empty one."""
    diff = SidebarDiff()
    by_name = {name.lower(): name for name in wanted}
    seen = set()
    for chat in sorted(chats, key=lambda c: c.disposable):
        name = by_name.get(chat.title.lower())
        if name is None or name in seen:
            diff.extra.append(chat)
            continue
        seen.add(name)
        if chat.section != wanted[name]:
            diff.misplaced.append((chat, wanted[name]))
        if chat.title != name:
            diff.renamed.append((chat, name))
    diff.missing = [f"{wanted[n]} / {n}" for n in wanted if n not in seen]
    return diff


class Sidebar:
    """Reads both sidebars and brings Antigravity's in line with the index."""

    def __init__(self, config: BridgeConfig):
        self.config = config
        self.sections = {
            c["id"]: c["name"] for c in config.load_antigravity_categories().get("categories", [])
        }
        self.ide = config.home / ".gemini" / "antigravity"

    def wanted(self) -> Dict[str, str]:
        rows: Dict[str, str] = {}
        for note in (self.config.master_projects_index, self.config.company_projects_index):
            if note.exists():
                rows.update(parse_index(note.read_text(encoding="utf-8"), list(self.sections.values())))
        return rows

    def antigravity_chats(self) -> List[Chat]:
        db = self.ide / "conversation_summaries.db"
        if not db.exists():
            return []
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        rows = conn.execute(
            "SELECT conversation_id, title, preview, step_count, project_id FROM conversation_summaries"
            " WHERE parent_conversation_id = ''"
        ).fetchall()
        conn.close()
        chats = []
        for cid, title, preview, steps, project in rows:
            note = self._annotation(cid)
            if re.search(r"archived:\s*true", note):
                continue
            named = re.search(r'title:\s*("(?:[^"\\]|\\.)*")', note)
            section = self.sections.get(project, OUTSIDE)
            disposable = steps == 0 or (steps <= 3 and (preview or "").startswith(OPENER))
            chats.append(Chat(cid, json.loads(named.group(1)) if named else title, section, disposable))
        return chats

    def claude_chats(self) -> List[Chat]:
        """Read the Claude app's own records; they are never written, the app would overwrite them."""
        groups: Dict[str, str] = {}
        assigned: Dict[str, str] = {}
        settings = self.config.claude_app_sessions_dir.parent / "claude_desktop_config.json"
        if settings.exists():
            prefs = json.loads(settings.read_text(encoding="utf-8")).get("preferences", {})
            for scope in prefs.get("epitaxyPrefs", {}).get("dframe-group-scopes", {}).values():
                groups.update({g["id"]: g["name"] for g in scope.get("groups", [])})
                assigned.update(scope.get("assignments", {}))
        chats = []
        for record in self.config.claude_app_sessions_dir.glob("*/*/local_*.json"):
            try:
                data: Dict[str, Any] = json.loads(record.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if data.get("isArchived") or data.get("forkedFromSessionId"):
                continue
            sid = data["sessionId"]
            chats.append(Chat(sid, data.get("title") or "", groups.get(assigned.get(f"code:{sid}", ""), "-")))
        return chats

    def antigravity_running(self) -> bool:
        found = subprocess.run(["/usr/bin/pgrep", "-f", "Antigravity.app/Contents/MacOS/Antigravity"], capture_output=True)
        return found.returncode == 0

    def safe_changes(self, diff: SidebarDiff) -> Dict[str, Dict[str, Any]]:
        """Changes that lose nothing: sections, names, and archiving chats without any user text."""
        changes: Dict[str, Dict[str, Any]] = {}
        for chat, section in diff.misplaced:
            changes.setdefault(chat.chat_id, {})["section"] = section
        for chat, name in diff.renamed:
            changes.setdefault(chat.chat_id, {})["title"] = name
        for chat in diff.extra:
            if chat.disposable:
                changes[chat.chat_id] = {"archive": True}
        return changes

    def apply_to_antigravity(self, changes: Dict[str, Dict[str, Any]]) -> int:
        """Apply {chat id: {title, section, archive}}. Antigravity rewrites its files on quit, so it must be closed."""
        if not changes:
            return 0
        if self.antigravity_running():
            raise RuntimeError("Antigravity is open; it would undo the changes when it quits")
        ids = {name: pid for pid, name in self.sections.items()}
        db, hub = self.ide / "conversation_summaries.db", self.ide / "agyhub_summaries_proto.pb"
        backup = self.config.home / ".cache" / "agent_workspace_bridge_backup" / time.strftime("%Y%m%d-%H%M%S")
        backup.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(db))
        try:
            with sqlite3.connect(str(backup / db.name)) as copy:
                conn.backup(copy)
            copy.close()
            blob = hub.read_bytes() if hub.exists() else b""
            (backup / hub.name).write_bytes(blob)
            notes = {cid: self._annotation(cid) for cid in changes}
            (backup / "annotations.json").write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")

            moves: Dict[str, str] = {}
            for cid, change in changes.items():
                if "section" in change:
                    new = ids[change["section"]]
                    old, raw = conn.execute(
                        "SELECT project_id, raw_summary FROM conversation_summaries WHERE conversation_id = ?", (cid,)
                    ).fetchone()
                    moved = (raw or b"").replace(old.encode(), new.encode())
                    if raw and blob:
                        if blob.count(raw) != 1:
                            raise RuntimeError(f"unexpected Antigravity record for {cid}; nothing was changed")
                        blob = blob.replace(raw, moved)
                    moves[cid] = new
                    conn.execute(
                        "UPDATE conversation_summaries SET project_id = ?, raw_summary = ? WHERE conversation_id = ?",
                        (new, moved or raw, cid),
                    )
                if "title" in change:
                    conn.execute(
                        "UPDATE conversation_summaries SET title = ? WHERE conversation_id = ?", (change["title"], cid)
                    )
            conn.commit()
        finally:
            conn.close()
        if blob:
            hub.write_bytes(blob)
        old_projects = {cid: self._move_conversation(cid, new) for cid, new in moves.items()}
        (backup / "projects.json").write_text(json.dumps(old_projects), encoding="utf-8")

        for cid, change in changes.items():
            note = notes[cid]
            if "title" in change:
                rest = re.sub(r'title:\s*"(?:[^"\\]|\\.)*"\s*', "", note)
                note = f"title:{json.dumps(change['title'], ensure_ascii=False)}\n{rest}"
            if change.get("archive"):
                note = f"{note.rstrip()}\narchived:true\narchival_status_timestamp:{{seconds:{int(time.time())}}}\n"
            if note != notes[cid]:
                target = self.ide / "annotations" / f"{cid}.pbtxt"
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(note.lstrip(), encoding="utf-8")
        return len(changes)

    def reconcile(self) -> Dict[str, List[str]]:
        """Fix what can be fixed without the user and return what is still different per app."""
        wanted = self.wanted()
        if not wanted:
            return {}
        if not self.antigravity_running():
            self.apply_to_antigravity(self.safe_changes(compare(wanted, self.antigravity_chats())))
        return self.differences(wanted)

    def differences(self, wanted: Optional[Dict[str, str]] = None) -> Dict[str, List[str]]:
        rows = self.wanted() if wanted is None else wanted
        return {
            "Antigravity": compare(rows, self.antigravity_chats()).lines(),
            "Claude": compare(rows, self.claude_chats()).lines(),
        }

    def _move_conversation(self, cid: str, project: str) -> Dict[str, str]:
        """Set the project in the chat's own files: Antigravity rebuilds its list from them. Returns the old ids."""
        old = {}
        for store in (self.ide, self.ide.parent / "antigravity-cli"):
            path = store / "conversations" / f"{cid}.db"
            if not path.exists():
                continue
            conn = sqlite3.connect(str(path))
            row = conn.execute("SELECT data FROM trajectory_metadata_blob WHERE id = 'main'").fetchone()
            found = PROJECT_FIELD.search(row[0]) if row and row[0] else None
            if found:
                old[store.name] = found.group(2).decode()
                data = row[0][:found.start(2)] + project.encode() + row[0][found.end(2):]
                conn.execute("UPDATE trajectory_metadata_blob SET data = ? WHERE id = 'main'", (data,))
                conn.commit()
            conn.close()
        return old

    def _annotation(self, cid: str) -> str:
        path: Path = self.ide / "annotations" / f"{cid}.pbtxt"
        return path.read_text(encoding="utf-8") if path.exists() else ""
