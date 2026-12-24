# Created by 11Hopem
# Copyright (c) 2026 11Hopem. All rights reserved.
# Licensed under 11Hopem Proprietary License.

import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from agent_workspace_bridge.bridge import WorkspaceBridge
from agent_workspace_bridge.config import BridgeConfig
from agent_workspace_bridge.renamer import rename_all, rewrite

NAMES = [{"title": "New One", "was": ["Old One"], "from": "personal/old-one", "to": "personal/new-one"}]


class TestRenamer(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.config = BridgeConfig(home=Path(self.temp_dir.name).resolve())
        self.job = self.config.workspace_root
        self.old = self.job / "personal" / "old-one"
        self.old.mkdir(parents=True)
        (self.old / "README.md").write_text("# Old One\n~/Job/personal/old-one\n", encoding="utf-8")
        (self.job / "intetra").mkdir()
        (self.job / "intetra" / "note.md").write_text("Old One", encoding="utf-8")
        self.config.ai_context_dir.mkdir(parents=True)
        (self.config.ai_context_dir / "project-names.json").write_text(json.dumps(NAMES), encoding="utf-8")
        self.history = self.config.claude_projects_dir / str(self.old).replace("/", "-")
        self.history.mkdir(parents=True)
        (self.history / "chat.jsonl").write_text("{}", encoding="utf-8")
        gemini = self.config.home / ".gemini" / "antigravity"
        (gemini / "annotations").mkdir(parents=True)
        self.chat = gemini / "annotations" / "a.pbtxt"
        self.chat.write_text('title:"old-one"\n', encoding="utf-8")
        self.db = gemini / "conversation_summaries.db"
        con = sqlite3.connect(self.db)
        con.execute("CREATE TABLE conversation_summaries (conversation_id TEXT, title TEXT)")
        con.execute("INSERT INTO conversation_summaries VALUES ('a', 'old-one')")
        con.commit()
        con.close()
        categories = {"enabled": True, "categories": [{"id": "p", "name": "Personal"}], "category_dirs": ["personal"]}
        (self.config.home / ".gemini" / "config").mkdir()
        (self.config.home / ".gemini" / "config" / "antigravity_categories.json").write_text(json.dumps(categories))

    def test_rewrite_keeps_links_and_identifiers(self):
        text = "Old One, Old OneApp, [Old One](https://x.com/Old One) https://old-one.x.com [[Old One]] ~/Job/personal/old-one-ios"
        self.assertEqual(
            rewrite(text, NAMES),
            "New One, Old OneApp, [New One](https://x.com/Old One) https://old-one.x.com [[Old One]] ~/Job/personal/old-one-ios",
        )

    def test_work_log_quotes_stay(self):
        self.assertEqual(rewrite('Old One: "call it Old One"', NAMES, keep_quotes=True), 'New One: "call it Old One"')

    def test_without_apply_nothing_changes(self):
        self.assertTrue(rename_all(self.config))
        self.assertFalse(self.old.is_symlink())
        self.assertIn("Old One", (self.old / "README.md").read_text(encoding="utf-8"))

    def test_apply_renames_everywhere_once(self):
        rename_all(self.config, apply=True)
        new = self.job / "personal" / "new-one"
        self.assertEqual((new / "README.md").read_text(encoding="utf-8"), "# New One\n~/Job/personal/new-one\n")
        self.assertEqual(self.old.resolve(), new)
        self.assertEqual(self.chat.read_text(encoding="utf-8"), 'title:"New One"\n')
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT title FROM conversation_summaries").fetchone()[0], "New One")
        con.close()
        self.assertTrue((self.config.claude_projects_dir / str(new).replace("/", "-") / "chat.jsonl").exists())
        self.assertTrue((self.history / "chat.jsonl").exists())
        self.assertEqual((self.job / "intetra" / "note.md").read_text(encoding="utf-8"), "Old One")
        self.assertEqual([p.name for p in WorkspaceBridge(self.config).discover_projects()], ["new-one"])
        self.assertEqual(rename_all(self.config, apply=True), [])
        self.chat.write_text('title:"old-one"\n', encoding="utf-8")
        WorkspaceBridge(self.config).sync_all(bootstrap_new=False)
        self.assertEqual(self.chat.read_text(encoding="utf-8"), 'title:"New One"\n')


if __name__ == "__main__":
    unittest.main()
