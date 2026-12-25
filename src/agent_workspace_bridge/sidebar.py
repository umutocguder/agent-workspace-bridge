# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

"""
Keeps the Antigravity and Claude sidebars equal to the project index notes.

The notes are the only source: a chat's name is the first cell of its row, its section is the heading above.
"""

import json
import re
import shutil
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
# Antigravity hides every chat whose file is in its command line folder, whatever its records say.
CLI_SOURCE, IDE_SOURCE = 17, 1
USER_STEP = 14  # the step type of a message the user, or the bridge, sent
# In a chat's metadata, field 25 = 2 and field 12.11 = 1 leave it out of the sidebar as well.
HIDDEN_MARKS = (b"\xc8\x01\x02", b"\x62\x02\x58\x01")
ARCHIVED_MARKS = (b"\x20\x01",)  # field 4 = 1 in a chat's notes


def split_message(data: bytes) -> List[Tuple[int, bytes, bytes]]:
    """Split a protobuf message into (field number, whole field, value); the value is empty for numbers."""
    def varint(i: int) -> Tuple[int, int]:
        value = shift = 0
        while True:
            byte = data[i]
            value, shift, i = value | (byte & 127) << shift, shift + 7, i + 1
            if byte < 128:
                return value, i

    parts, start = [], 0
    while start < len(data):
        key, i = varint(start)
        value, kind = b"", key & 7
        if kind == 0:
            i = varint(i)[1]
        elif kind == 2:
            size, i = varint(i)
            value, i = data[i:i + size], i + size
        elif kind in (1, 5):
            i += 8 if kind == 1 else 4
        else:
            raise ValueError(f"unexpected protobuf field type {kind}")
        if i > len(data):
            raise ValueError("cut protobuf message")
        parts.append((key >> 3, data[start:i], value))
        start = i
    return parts


def get_field(data: bytes, number: int) -> bytes:
    return next((value for n, _, value in split_message(data) if n == number), b"")


def put_field(data: bytes, number: int, value: Optional[bytes]) -> bytes:
    """Set a text or message field, or drop it when value is None; other fields stay byte for byte."""
    def varint(n: int) -> bytes:
        out = b""
        while n > 127:
            out, n = out + bytes([n & 127 | 128]), n >> 7
        return out + bytes([n])

    new = b"" if value is None else varint(number << 3 | 2) + varint(len(value)) + value
    parts = split_message(data)
    if not any(n == number for n, _, _ in parts):
        return data + new
    return b"".join(new if n == number else whole for n, whole, _ in parts)


def has_mark(data: bytes, marks: Tuple[bytes, ...]) -> bool:
    return any(whole in marks for _, whole, _ in split_message(data))


def drop_marks(data: bytes, marks: Tuple[bytes, ...]) -> bytes:
    return b"".join(whole for _, whole, _ in split_message(data) if whole not in marks)


def edit_summary(
    raw: bytes, title: Optional[str] = None, project: Optional[str] = None, show: bool = False, archive: bool = False
) -> bytes:
    """Change what the sidebar draws: name (fields 1 and 15.1), section (17.18), hidden (20, 17.25, 17.12), archived (15.4)."""
    if title is not None:
        raw = put_field(raw, 1, title.encode())
        raw = put_field(raw, 15, put_field(get_field(raw, 15), 1, title.encode()))
    if project is not None:
        raw = put_field(raw, 17, put_field(get_field(raw, 17), 18, project.encode()))
    if show:
        raw = put_field(put_field(raw, 20, None), 17, drop_marks(get_field(raw, 17), HIDDEN_MARKS))
    if archive:
        raw = put_field(raw, 15, put_field(get_field(raw, 15), 4, None) + ARCHIVED_MARKS[0])
    return raw


@dataclass
class Chat:
    """One visible sidebar row. `disposable` marks a chat that holds no words of the user."""
    chat_id: str
    title: str
    section: str
    disposable: bool = False
    shown: str = ""  # the name the app draws, when it can differ from the title
    hidden: bool = False  # exists, but the app leaves it out of the sidebar
    archived: bool = False  # archived in its note file, but the app still shows it


@dataclass
class SidebarDiff:
    """How one app's sidebar differs from the index."""
    missing: List[str] = field(default_factory=list)
    extra: List[Chat] = field(default_factory=list)
    misplaced: List[Tuple[Chat, str]] = field(default_factory=list)
    renamed: List[Tuple[Chat, str]] = field(default_factory=list)
    hidden: List[Chat] = field(default_factory=list)
    archived: List[Chat] = field(default_factory=list)

    def lines(self) -> List[str]:
        return (
            [f"missing: {n}" for n in self.missing]
            + [f"not in the index: {c.section} / {c.title or '(untitled)'}" for c in self.extra]
            + [f"wrong section: {c.title} is in {c.section}, belongs in {s}" for c, s in self.misplaced]
            + [f"wrong name: {c.shown or c.title} should be {n}" for c, n in self.renamed]
            + [f"not shown: {c.section} / {c.title}" for c in self.hidden]
            + [f"archived but still shown: {c.section} / {c.title}" for c in self.archived]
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


def row_repos(text: str) -> Dict[str, str]:
    """Return {chat name: repository cell}. The repository stays the same when a row gets a new name."""
    rows = [line.split("|") for line in text.splitlines() if ROW_NAME.match(line)]
    return {row[1].strip(" *"): row[3].strip(" `") for row in rows if len(row) > 4}


def compare(wanted: Dict[str, str], chats: List[Chat], old_names: Optional[Dict[str, str]] = None) -> SidebarDiff:
    """Match chats to index rows by name or earlier name, ignoring case; the first real chat wins over an empty one."""
    diff = SidebarDiff()
    by_name = {**(old_names or {}), **{name.lower(): name for name in wanted}}
    seen = set()
    for chat in sorted(chats, key=lambda c: c.disposable):
        if chat.archived:
            diff.archived.append(chat)
            continue
        name = by_name.get(chat.title.lower())
        if name is None or name in seen:
            diff.extra.append(chat)
            continue
        seen.add(name)
        if chat.section != wanted[name]:
            diff.misplaced.append((chat, wanted[name]))
        if (chat.shown or chat.title) != name:
            diff.renamed.append((chat, name))
        if chat.hidden:
            diff.hidden.append(chat)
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

    def old_names(self) -> Dict[str, str]:
        """Return {earlier name: current name}, remembering every name a repository's row has had."""
        memory = self.config.home / ".cache" / "agent_workspace_bridge_names.json"
        known: Dict[str, List[str]] = json.loads(memory.read_text(encoding="utf-8")) if memory.exists() else {}
        before, wanted = json.dumps(known), self.wanted()
        for note in (self.config.master_projects_index, self.config.company_projects_index):
            for name, repo in (row_repos(note.read_text(encoding="utf-8")) if note.exists() else {}).items():
                if name in wanted and repo:
                    known[repo] = [n for n in known.get(repo, []) if n != name] + [name]
        if json.dumps(known) != before:
            memory.parent.mkdir(parents=True, exist_ok=True)
            memory.write_text(json.dumps(known, ensure_ascii=False, indent=1), encoding="utf-8")
        return {old.lower(): names[-1] for names in known.values() if names[-1] in wanted for old in names[:-1]}

    def _untouched(self, cid: str, steps: int, preview: str) -> bool:
        """True when the chat holds nothing but the bridge's own opening message."""
        if steps == 0:
            return True
        if not preview.startswith(OPENER):
            return False
        for store in (self.ide, self.ide.parent / "antigravity-cli"):
            path = store / "conversations" / f"{cid}.db"
            if path.exists():
                conn = sqlite3.connect(str(path))
                asked = conn.execute("SELECT count(*) FROM steps WHERE step_type = ?", (USER_STEP,)).fetchone()[0]
                conn.close()
                return bool(asked == 1)
        return steps <= 3

    def antigravity_chats(self) -> List[Chat]:
        db = self.ide / "conversation_summaries.db"
        if not db.exists():
            return []
        # Not read-only: once Antigravity has quit, SQLite must recreate its -shm file to open this database.
        conn = sqlite3.connect(str(db))
        rows = conn.execute(
            "SELECT conversation_id, title, preview, step_count, project_id, source, raw_summary FROM conversation_summaries"
            " WHERE parent_conversation_id = ''"
        ).fetchall()
        conn.close()
        chats = []
        for cid, title, preview, steps, project, source, raw in rows:
            note, raw = self._annotation(cid), raw or b""
            hidden = source == "CORTEX_TRAJECTORY_SOURCE_CLI" or has_mark(get_field(raw, 17), HIDDEN_MARKS)
            archived = bool(re.search(r"archived:\s*true", note))
            if has_mark(get_field(raw, 15), ARCHIVED_MARKS) or (archived and (hidden or not raw)):
                continue
            named = re.search(r'title:\s*("(?:[^"\\]|\\.)*")', note)
            section = self.sections.get(project, OUTSIDE)
            disposable = self._untouched(cid, steps, preview or "")
            shown = get_field(get_field(raw, 15), 1) or get_field(raw, 1)
            chats.append(Chat(cid, json.loads(named.group(1)) if named else title, section, disposable,
                              shown.decode(), hidden, archived))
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
        for chat in diff.hidden:
            changes.setdefault(chat.chat_id, {})["show"] = True
        for chat in diff.archived:
            changes[chat.chat_id] = {"archive": True}
        for chat in diff.extra:
            if chat.disposable:
                changes[chat.chat_id] = {"archive": True}
        return changes

    def apply_to_antigravity(self, changes: Dict[str, Dict[str, Any]]) -> int:
        """Apply {chat id: {title, section, show, archive}}. Antigravity rewrites its files on quit, so it must be closed."""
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

            edits = {
                cid: {"title": c.get("title"), "project": ids.get(c.get("section", "")),
                      "show": c.get("show", False), "archive": c.get("archive", False)}
                for cid, c in changes.items()
            }
            for cid, edit in edits.items():
                raw = conn.execute(
                    "SELECT raw_summary FROM conversation_summaries WHERE conversation_id = ?", (cid,)
                ).fetchone()[0]
                conn.execute(
                    "UPDATE conversation_summaries SET raw_summary = ?, title = coalesce(?, title),"
                    " project_id = coalesce(?, project_id), source = CASE WHEN ? THEN '' ELSE source END,"
                    " app_data_dir = CASE WHEN ? THEN 'antigravity' ELSE app_data_dir END"
                    " WHERE conversation_id = ?",
                    (edit_summary(raw, **edit) if raw else raw, edit["title"], edit["project"], edit["show"], edit["show"], cid),
                )
            # Each entry of the list: field 1 holds {1: chat id, 2: summary}, field 2 marks a command line chat.
            entries = []
            for number, whole, entry in split_message(blob):
                cid = get_field(entry, 1).decode() if number in (1, 2) else ""
                if number == 2 and edits.get(cid, {}).get("show"):
                    continue
                if number == 1 and cid in edits:
                    entry = put_field(entry, 2, edit_summary(get_field(entry, 2), **edits[cid]))
                    whole = put_field(b"", 1, entry)
                entries.append(whole)
            conn.commit()
        finally:
            conn.close()
        if blob:
            hub.write_bytes(b"".join(entries))
        old = {cid: self._edit_conversation(cid, e["project"], e["show"]) for cid, e in edits.items()}
        self._leave_command_line([cid for cid, e in edits.items() if e["show"]], backup)
        (backup / "projects.json").write_text(json.dumps(old), encoding="utf-8")

        for cid, change in changes.items():
            note = notes[cid]
            if "title" in change:
                rest = re.sub(r'title:\s*"(?:[^"\\]|\\.)*"\s*', "", note)
                note = f"title:{json.dumps(change['title'], ensure_ascii=False)}\n{rest}"
            if change.get("archive") and not re.search(r"archived:\s*true", note):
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
            self.apply_to_antigravity(self.safe_changes(compare(wanted, self.antigravity_chats(), self.old_names())))
        return self.differences(wanted)

    def differences(self, wanted: Optional[Dict[str, str]] = None) -> Dict[str, List[str]]:
        rows = self.wanted() if wanted is None else wanted
        old = self.old_names()
        return {
            "Antigravity": compare(rows, self.antigravity_chats(), old).lines(),
            "Claude": compare(rows, self.claude_chats(), old).lines(),
        }

    def _edit_conversation(self, cid: str, project: Optional[str], show: bool) -> Dict[str, str]:
        """Change the chat's own files: Antigravity rebuilds its list from them. Returns the old project ids."""
        old: Dict[str, str] = {}
        if not (project or show):
            return old
        for store in (self.ide, self.ide.parent / "antigravity-cli"):
            path = store / "conversations" / f"{cid}.db"
            if not path.exists():
                continue
            conn = sqlite3.connect(str(path))
            row = conn.execute("SELECT data FROM trajectory_metadata_blob WHERE id = 'main'").fetchone()
            found = PROJECT_FIELD.search(row[0]) if project and row and row[0] else None
            if found:
                old[store.name] = found.group(2).decode()
                data = row[0][:found.start(2)] + project.encode() + row[0][found.end(2):]
                conn.execute("UPDATE trajectory_metadata_blob SET data = ? WHERE id = 'main'", (data,))
                row = (data,)
            if show:
                if row and row[0]:
                    conn.execute("UPDATE trajectory_metadata_blob SET data = ? WHERE id = 'main'",
                                 (drop_marks(row[0], HIDDEN_MARKS),))
                conn.execute("UPDATE trajectory_meta SET source = ? WHERE source = ?", (IDE_SOURCE, CLI_SOURCE))
            conn.commit()
            conn.close()
        return old

    def _leave_command_line(self, cids: List[str], backup: Path) -> None:
        """Keep these chats only in the app's own folder; the other copy moves to the backup."""
        cli = self.ide.parent / "antigravity-cli"
        kept = backup / "antigravity-cli"

        def steps(path: Path) -> int:
            conn = sqlite3.connect(str(path))
            count = conn.execute("SELECT count(*) FROM steps").fetchone()[0]
            conn.close()
            return count

        def move(cid: str, source: Path, target: Path) -> None:
            target.mkdir(parents=True, exist_ok=True)
            for f in source.glob(f"{cid}.db*"):
                shutil.move(str(f), str(target / f.name))

        for cid in cids:
            own, other = (root / "conversations" / f"{cid}.db" for root in (self.ide, cli))
            if not other.exists():
                continue
            if not own.exists() or steps(other) > steps(own):
                move(cid, own.parent, backup / "antigravity")
                move(cid, other.parent, own.parent)
            else:
                move(cid, other.parent, kept)
        summaries = cli / "conversation_summaries.db"
        if cids and summaries.exists():
            kept.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(summaries))
            copy = sqlite3.connect(str(kept / summaries.name))
            conn.backup(copy)
            copy.close()
            conn.executemany("DELETE FROM conversation_summaries WHERE conversation_id = ?", [(c,) for c in cids])
            conn.commit()
            conn.close()

    def _annotation(self, cid: str) -> str:
        path: Path = self.ide / "annotations" / f"{cid}.pbtxt"
        return path.read_text(encoding="utf-8") if path.exists() else ""
