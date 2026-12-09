"""Smoke tests for the AI Agent Company.

These tests run with NO API key and NO network: they use the default
mock (demo) provider. Run with:

    python -m pytest tests/ -q
    # or, without pytest:
    python -m unittest discover -s tests -v
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agents import get_agent, load_agents  # noqa: E402
from src.brainstorm import BrainstormSession  # noqa: E402
from src.chat import answer_once  # noqa: E402
from src.company import Company  # noqa: E402
from src.llm import MockProvider, get_provider  # noqa: E402


class TestAgents(unittest.TestCase):
    def test_eight_agents_load(self):
        agents = load_agents()
        self.assertEqual(len(agents), 8)

    def test_all_expected_roles_present(self):
        agents = load_agents()
        roles = {a.role for a in agents}
        self.assertEqual(
            roles,
            {
                "CEO",
                "Project Manager",
                "Product Manager",
                "Software Engineer",
                "Finance Officer",
                "HR Manager",
                "Marketing Manager",
                "Data Analyst",
            },
        )

    def test_every_agent_has_mission_system_prompt_and_kpis(self):
        for agent in load_agents():
            self.assertTrue(agent.name, agent.key)
            self.assertTrue(agent.mission, agent.key)
            self.assertTrue(agent.system_prompt, agent.key)
            self.assertTrue(agent.responsibilities, agent.key)
            self.assertTrue(agent.kpis, agent.key)
            self.assertTrue(agent.decision_style, agent.key)

    def test_get_agent_by_name_and_role(self):
        agents = load_agents()
        self.assertEqual(get_agent(agents, "Ava").key, "ceo")
        self.assertEqual(get_agent(agents, "Finance Officer").name, "Nora")
        with self.assertRaises(KeyError):
            get_agent(agents, "nobody")


class TestMockProvider(unittest.TestCase):
    def test_mock_replies_are_role_specific(self):
        provider = MockProvider()
        agents = load_agents()
        replies = {
            agent.key: agent.respond(provider, "Topic: Launch a new AI note-taking app\nRound: 1 of 3")
            for agent in agents
        }
        # Every reply mentions the topic and is different from the others.
        self.assertEqual(len(set(replies.values())), 8)
        for text in replies.values():
            self.assertIn("Launch a new AI note-taking app", text)

    def test_get_provider_defaults_to_mock(self):
        self.assertIsInstance(get_provider("mock"), MockProvider)
        self.assertIsInstance(get_provider("not-a-provider"), MockProvider)


class TestCompany(unittest.TestCase):
    def test_run_task_includes_ceo_summary_last(self):
        company = Company(provider="mock")
        turns = company.run_task("Plan our Q1 product launch and budget")
        self.assertTrue(turns)
        self.assertEqual(turns[-1]["agent"].key, "ceo")
        self.assertTrue(all(t["text"] for t in turns))

    def test_route_task_picks_relevant_agents(self):
        company = Company(provider="mock")
        agents = company.route_task("What should our pricing be?")
        keys = [a.key for a in agents]
        self.assertIn("finance_officer", keys)
        self.assertEqual(keys[-1], "ceo")


class TestBrainstorm(unittest.TestCase):
    def test_two_round_brainstorm_has_all_eight_agents(self):
        company = Company(provider="mock")
        session = BrainstormSession(company, topic="Launch a new AI note-taking app", rounds=2)
        turns = session.run()
        speakers = {t["agent"].key for t in turns if t["agent"] is not None}
        self.assertEqual(speakers, {a.key for a in company.agents})

    def test_transcript_is_saved_and_contains_every_agent(self):
        import tempfile

        company = Company(provider="mock")
        session = BrainstormSession(company, topic="Launch a new AI note-taking app", rounds=2)
        session.run()
        with tempfile.TemporaryDirectory() as tmp:
            path = session.save_transcript(tmp)
            self.assertTrue(path.exists())
            text = path.read_text(encoding="utf-8")
            for agent in company.agents:
                self.assertIn(agent.name, text)
            self.assertIn("Launch a new AI note-taking app", text)

    def test_chat_answer_once(self):
        company = Company(provider="mock")
        turns = answer_once(company, "How should we price the app?")
        self.assertTrue(turns)
        self.assertEqual(turns[-1]["agent"].key, "ceo")


if __name__ == "__main__":
    unittest.main()
