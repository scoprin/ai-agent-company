"""Tests for Shared Memory & Blackboard (src/memory.py)."""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.company import Company  # noqa: E402
from src.memory import Blackboard, WorkingMemory, summarize_deliverables  # noqa: E402


class TestWorkingMemory(unittest.TestCase):
    def test_recent_messages_are_bounded(self):
        memory = WorkingMemory(task="launch", max_recent=5)
        for i in range(10):
            memory.add_message(f"Agent{i}", f"message {i}")
        self.assertEqual(len(memory.recent), 5)
        self.assertEqual(memory.recent[0]["text"], "message 5")
        self.assertEqual(memory.recent[-1]["text"], "message 9")

    def test_context_text_includes_task_and_messages(self):
        memory = WorkingMemory(task="launch")
        memory.add_message("Ava", "Go for it.")
        text = memory.context_text()
        self.assertIn("launch", text)
        self.assertIn("Go for it", text)


class TestBlackboard(unittest.TestCase):
    def test_post_and_get_dict_section(self):
        board = Blackboard()
        board.post("Ava", "task", "goal", "Launch in 6 weeks")
        self.assertEqual(board.get("goal"), "Launch in 6 weeks")

    def test_post_and_get_list_section(self):
        board = Blackboard()
        board.post("Milo", "decisions", "date", "Launch on Friday")
        self.assertEqual(board.get("date"), "Launch on Friday")
        self.assertEqual(len(board.list_all()["decisions"]), 1)

    def test_unknown_section_raises(self):
        with self.assertRaises(ValueError):
            Blackboard().post("Ava", "nope", "k", "v")

    def test_get_missing_key_returns_default(self):
        self.assertIsNone(Blackboard().get("missing"))
        self.assertEqual(Blackboard().get("missing", "fallback"), "fallback")

    def test_list_all_is_a_copy(self):
        board = Blackboard()
        board.post("Ava", "task", "goal", "x")
        snapshot = board.list_all()
        snapshot["task"]["goal"] = "tampered"
        self.assertEqual(board.get("goal"), "x")

    def test_snapshot_counts_sections(self):
        board = Blackboard()
        board.post("Ava", "task", "goal", "x")
        board.post("Nora", "notes", "risk", "budget tight")
        snap = board.snapshot()
        self.assertEqual(snap["sections"]["task"], 1)
        self.assertEqual(snap["sections"]["notes"], 1)

    def test_summary_mentions_decisions_and_artifacts(self):
        board = Blackboard()
        board.post("Ava", "decisions", "launch", "Ship v1 first")
        board.put_artifact("launch-spec", "# Spec", metadata={"title": "Launch spec"})
        summary = board.summary()
        self.assertIn("Ship v1 first", summary)
        self.assertIn("launch-spec", summary)


class TestArtifacts(unittest.TestCase):
    def test_put_get_list_artifacts(self):
        board = Blackboard()
        board.put_artifact("budget-v1", "# Budget\nTotal: $550", metadata={"title": "Launch budget"})
        artifact = board.get_artifact("budget-v1")
        self.assertIsNotNone(artifact)
        self.assertIn("Total: $550", artifact["content"])
        self.assertEqual(artifact["status"], "approved")
        self.assertIn("budget-v1", board.list_artifacts())
        self.assertIsNone(board.get_artifact("missing"))

    def test_put_budget(self):
        board = Blackboard()
        board.put_budget("q1", "Total: $1000")
        self.assertIn("q1", board.list_all()["budgets"])

    def test_persistence_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "blackboard.json"
            board = Blackboard(path=path)
            board.post("Ava", "task", "goal", "Launch")
            board.post("Nora", "decisions", "price", "$9/month")
            board.put_artifact("spec", "# Spec", metadata={"title": "Spec"})
            board.save()
            loaded = Blackboard.load(path)
            self.assertEqual(loaded.get("goal"), "Launch")
            self.assertEqual(loaded.get("price"), "$9/month")
            self.assertIn("spec", loaded.list_artifacts())
            self.assertEqual(loaded.working.task, "")

    def test_load_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            Blackboard.load("/definitely/not/here.json")


class TestSummarizeDeliverables(unittest.TestCase):
    def _board(self):
        board = Blackboard()
        board.put_artifact("launch-budget", "Total: $550", metadata={"title": "Launch budget"})
        board.post("Ava", "decisions", "launch", "Ship v1 first")
        board.put_budget("q1-budget", "Total: $550")
        board.post("Nora", "notes", "risk", "Hosting costs may rise")
        return board

    def test_ceo_and_pm_can_summarize(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = Company(provider="mock", workspace=str(Path(tmp) / "workspace"))
            board = company.blackboard
            board.put_artifact("launch-budget", "Total: $550", metadata={"title": "Launch budget"})
            board.post("Ava", "decisions", "launch", "Ship v1 first")
            board.put_budget("q1-budget", "Total: $550")
            board.post("Nora", "notes", "risk", "Hosting costs may rise")
            for key in ("ceo", "project_manager"):
                text = company.summarize_deliverables(key)
                self.assertIn("Launch budget", text)
                self.assertIn("Ship v1 first", text)
                self.assertIn("q1-budget", text)
                self.assertIn("Hosting costs may rise", text)

    def test_other_agents_cannot_summarize_whole_blackboard(self):
        board = self._board()
        with tempfile.TemporaryDirectory() as tmp:
            company = Company(provider="mock", workspace=str(Path(tmp) / "workspace"))
            sofia = company.get("hr_manager")
            with self.assertRaises(PermissionError):
                summarize_deliverables(board, agent=sofia)

    def test_summary_with_no_artifacts_says_so(self):
        text = summarize_deliverables(Blackboard())
        self.assertIn("none yet", text)


if __name__ == "__main__":
    unittest.main()
