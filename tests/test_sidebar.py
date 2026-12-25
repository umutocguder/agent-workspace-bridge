# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import gc
import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.sidebar import OPENER, Chat, Sidebar, compare, edit_summary, get_field, parse_index, put_field

PERSONAL, FAMILY = "11111111-1111-1111-1111-111111111111", "22222222-2222-2222-2222-222222222222"
INDEX = """
## Personal (`~/Job/personal`)
| Klasör | Ne |
|---|---|
| **app-one** | x |
## Family (`~/Job/family`)
| **app-two** | x |
## Arşivlenen Projeler
| **old-app** | `Personal` |
## Kenar çubuğunda ek sohbetler
| **General** | Personal | x |
"""


class TestSidebar(unittest.TestCase):
    """The project index decides what both sidebars show."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.config = BridgeConfig(home=Path(self.temp.name))
        self.config.antigravity_categories_file.parent.mkdir(parents=True)
        self.config.antigravity_categories_file.write_text(json.dumps({"enabled": True, "categories": [
            {"id": PERSONAL, "name": "Personal"}, {"id": FAMILY, "name": "Family"}]}))
        self.config.master_projects_index.parent.mkdir(parents=True)
        self.config.master_projects_index.write_text(INDEX)
        self.ide = self.config.home / ".gemini" / "antigravity"
        (self.ide / "annotations").mkdir(parents=True)
        with sqlite3.connect(self.ide / "conversation_summaries.db") as db:
            db.execute("PRAGMA journal_mode=WAL")  # as Antigravity's own file
            db.execute("CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT, preview TEXT,"
                       " step_count INT, project_id TEXT, parent_conversation_id TEXT, source TEXT,"
                       " raw_summary BLOB, app_data_dir TEXT)")
        self.sidebar = Sidebar(self.config)
        self.sidebar.antigravity_running = lambda: False

    def tearDown(self):
        self.temp.cleanup()

    def add(self, cid, title, project, steps=50, preview="hi", shown=None, cli=False):
        raw = b"\x10\x05" + edit_summary(b"", shown or title, project) + (b"\xa0\x01\x11" if cli else b"")
        source = "CORTEX_TRAJECTORY_SOURCE_CLI" if cli else ""
        with sqlite3.connect(self.ide / "conversation_summaries.db") as db:
            db.execute("INSERT INTO conversation_summaries VALUES (?,?,?,?,?,'',?,?,'')",
                       (cid, title, preview, steps, project, source, raw))
        with open(self.ide / "agyhub_summaries_proto.pb", "ab") as hub:
            hub.write(put_field(b"", 1, put_field(put_field(b"", 1, cid.encode()), 2, raw)) + b"\x1a\x02\x10\x07")
            if cli:
                hub.write(put_field(b"", 2, put_field(b"", 1, cid.encode())))
        (self.ide / "annotations" / f"{cid}.pbtxt").write_text(f'title:"{title}"\nlast_user_view_time:{{seconds:1}}\n')

    def test_archiving_reaches_the_record_the_app_draws(self):
        self.add("c1", "old talk", PERSONAL)
        note = self.ide / "annotations" / "c1.pbtxt"
        note.write_text(note.read_text() + "archived:true\n")
        self.assertIn("archived but still shown: Personal / old talk", self.sidebar.differences()["Antigravity"])
        self.assertFalse([x for x in self.sidebar.reconcile()["Antigravity"] if "old talk" in x])
        summary = get_field(get_field((self.ide / "agyhub_summaries_proto.pb").read_bytes(), 1), 2)
        self.assertTrue(get_field(summary, 15).endswith(b"\x20\x01"))
        self.assertEqual(note.read_text().count("archived:true"), 1)

    def test_a_hidden_mark_is_removed(self):
        raw = edit_summary(b"", "app-one", PERSONAL)
        hidden = put_field(raw, 17, get_field(raw, 17) + b"\x62\x02\x58\x01" + b"\xc8\x01\x02")
        self.assertEqual(edit_summary(hidden, show=True), raw)

    def test_the_name_the_app_draws_counts_and_command_line_chats_become_visible(self):
        self.add("c1", "app-one", PERSONAL, shown="old-name-" + "x" * 200, cli=True)
        self.add("c2", "app-two", FAMILY)
        conversations = self.ide / "conversations"
        command_line = self.ide.parent / "antigravity-cli" / "conversations"
        for folder, steps in ((conversations, 1), (command_line, 2)):
            folder.mkdir(parents=True)
            with sqlite3.connect(folder / "c1.db") as db:
                db.execute("CREATE TABLE trajectory_metadata_blob (id TEXT, data BLOB)")
                db.execute("CREATE TABLE trajectory_meta (source INT)")
                db.execute("INSERT INTO trajectory_meta VALUES (17)")
                db.execute("CREATE TABLE steps (idx INT)")
                db.executemany("INSERT INTO steps VALUES (?)", [(i,) for i in range(steps)])
        before = self.sidebar.differences()["Antigravity"]
        self.assertIn("not shown: Personal / app-one", before)
        self.assertTrue(any(line.startswith("wrong name: old-name-") for line in before))
        gc.collect()  # "with sqlite3.connect" does not close; removing the files below needs every handle closed
        for left in self.ide.glob("conversation_summaries.db-*"):  # Antigravity removes these when it quits
            left.unlink()
        self.assertEqual(self.sidebar.reconcile()["Antigravity"], ["missing: Personal / General"])
        wanted = b"\x10\x05" + edit_summary(b"", "app-one", PERSONAL)
        hub = (self.ide / "agyhub_summaries_proto.pb").read_bytes()
        entry = get_field(hub, 1)
        self.assertEqual(get_field(entry, 2), wanted)
        self.assertEqual(hub.count(b"\x1a\x02\x10\x07"), 2)
        self.assertEqual(get_field(hub, 2), b"")
        with sqlite3.connect(conversations / "c1.db") as db:
            self.assertEqual(db.execute("SELECT source FROM trajectory_meta").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT count(*) FROM steps").fetchone()[0], 2)  # the longer copy stays
        self.assertFalse((command_line / "c1.db").exists())
        self.assertEqual(len(list(self.config.home.glob(".cache/*/*/antigravity/c1.db"))), 1)

    def test_a_move_reaches_the_chat_files_antigravity_rebuilds_its_list_from(self):
        self.add("c1", "app-one", "33333333-3333-3333-3333-333333333333")
        stores = [self.ide / "conversations", self.ide.parent / "antigravity-cli" / "conversations"]
        for store in stores:
            store.mkdir(parents=True)
            with sqlite3.connect(store / "c1.db") as db:
                db.execute("CREATE TABLE trajectory_metadata_blob (id TEXT, data BLOB)")
                db.execute("INSERT INTO trajectory_metadata_blob VALUES ('main', ?)",
                           (b"\x1a\x24" + FAMILY.encode() + b"\x92\x01\x24" + FAMILY.encode() + b"z",))
        self.assertEqual(self.sidebar.reconcile()["Antigravity"],
                         ["missing: Family / app-two", "missing: Personal / General"])
        for store in stores:
            with sqlite3.connect(store / "c1.db") as db:
                self.assertEqual(db.execute("SELECT data FROM trajectory_metadata_blob").fetchone()[0],
                                 b"\x1a\x24" + FAMILY.encode() + b"\x92\x01\x24" + PERSONAL.encode() + b"z")

    def test_index_rows_become_chats(self):
        self.assertEqual(parse_index(INDEX, ["Personal", "Family"]),
                         {"app-one": "Personal", "app-two": "Family", "General": "Personal"})

    def test_compare_prefers_the_real_chat_over_an_empty_duplicate(self):
        diff = compare({"a": "S"}, [Chat("empty", "a", "S", True), Chat("real", "A", "S")])
        self.assertEqual([c.chat_id for c in diff.extra], ["empty"])
        self.assertEqual([(c.chat_id, n) for c, n in diff.renamed], [("real", "a")])

    def test_reconcile_moves_renames_and_archives_only_empty_chats(self):
        self.add("c1", "App-One", FAMILY)
        self.add("c2", "app-one", PERSONAL, steps=2, preview=OPENER + " x")
        self.add("c3", "app-two", FAMILY)
        self.add("c4", "my own talk", PERSONAL)
        left = self.sidebar.reconcile()["Antigravity"]
        self.assertEqual(left, ["missing: Personal / General", "not in the index: Personal / my own talk"])
        note = (self.ide / "annotations" / "c1.pbtxt").read_text()
        self.assertEqual(note, 'title:"app-one"\nlast_user_view_time:{seconds:1}\n')
        self.assertIn(edit_summary(b"", "app-one", PERSONAL), (self.ide / "agyhub_summaries_proto.pb").read_bytes())
        self.assertIn("archived:true", (self.ide / "annotations" / "c2.pbtxt").read_text())
        self.assertNotIn("archived", (self.ide / "annotations" / "c4.pbtxt").read_text())

    def test_a_new_name_in_the_index_reaches_the_chat_with_the_old_name(self):
        row = "| **{}** | x | `repo` | Public | n |"
        index = self.config.master_projects_index
        index.write_text(INDEX.replace("| **app-one** | x |", row.format("app-one")))
        self.add("c1", "app-one", PERSONAL)
        self.sidebar.reconcile()
        index.write_text(index.read_text().replace("app-one", "11App"))
        self.assertIn("wrong name: app-one should be 11App", self.sidebar.differences()["Antigravity"])
        self.assertEqual(self.sidebar.reconcile()["Antigravity"], ["missing: Family / app-two", "missing: Personal / General"])
        self.assertEqual([c.shown for c in self.sidebar.antigravity_chats()], ["11App"])

    def test_only_the_bridges_own_message_makes_a_longer_chat_disposable(self):
        (self.ide / "conversations").mkdir()
        for cid, user_messages in (("own", 1), ("used", 2)):
            self.add(cid, cid, PERSONAL, steps=4, preview=OPENER)
            with sqlite3.connect(self.ide / "conversations" / f"{cid}.db") as db:
                db.execute("CREATE TABLE steps (step_type INT)")
                db.executemany("INSERT INTO steps VALUES (?)", [(14,)] * user_messages + [(15,)])
        self.assertEqual({c.chat_id: c.disposable for c in self.sidebar.antigravity_chats()}, {"own": True, "used": False})

    def test_nothing_is_written_while_antigravity_is_open(self):
        self.add("c1", "app-one", FAMILY)
        self.sidebar.antigravity_running = lambda: True
        self.assertIn("wrong section: app-one is in Family, belongs in Personal", self.sidebar.reconcile()["Antigravity"])
        with self.assertRaises(RuntimeError):
            self.sidebar.apply_to_antigravity({"c1": {"section": "Personal"}})

    def test_claude_sections_come_from_the_app_settings(self):
        records = self.config.claude_app_sessions_dir / "a" / "b"
        records.mkdir(parents=True)
        for sid, extra in (("local_1", {}), ("local_2", {"isArchived": True}), ("local_3", {"forkedFromSessionId": "x"})):
            (records / f"{sid}.json").write_text(json.dumps({"sessionId": sid, "title": "app-one", **extra}))
        scope = {"groups": [{"id": "cg-1", "name": "Personal"}], "assignments": {"code:local_1": "cg-1"}}
        (self.config.claude_app_sessions_dir.parent / "claude_desktop_config.json").write_text(
            json.dumps({"preferences": {"epitaxyPrefs": {"dframe-group-scopes": {"a/b": scope}}}}))
        self.assertEqual(self.sidebar.claude_chats(), [Chat("local_1", "app-one", "Personal")])


if __name__ == "__main__":
    unittest.main()
