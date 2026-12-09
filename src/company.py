"""The Company: the team of agents, plus task routing.

The Company is the single object the CLI, chat and brainstorm all use.
It owns the agent list and the LLM provider, and it decides which
agents should work on a task.
"""

from __future__ import annotations

from pathlib import Path

from .agents import Agent, get_agent, load_agents
from .llm import get_provider

# Simple keyword routing: which roles are most relevant to a task.
# Every task also gets the CEO, who summarises at the end.
_TASK_KEYWORDS = {
    "project_manager": ["plan", "deadline", "schedule", "timeline", "milestone", "roadmap", "organise", "organize", "coordinate"],
    "product_manager": ["product", "user", "feature", "roadmap", "launch", "customer", "ux", "persona"],
    "software_engineer": ["code", "build", "software", "app", "api", "bug", "architecture", "deploy", "technical", "engineering"],
    "finance_officer": ["budget", "cost", "price", "pricing", "money", "revenue", "roi", "finance", "profit", "margin"],
    "hr_manager": ["hire", "hiring", "team", "culture", "people", "onboard", "morale", "burnout", "conflict"],
    "marketing_manager": ["marketing", "launch", "brand", "growth", "advertis", "social", "campaign", "positioning", "audience"],
    "data_analyst": ["data", "metric", "analytics", "measure", "experiment", "insight", "report", "kpi", "dashboard"],
    "ceo": ["strategy", "vision", "decision", "company", "priority", "priorities"],
}


class Company:
    """A company made of AI agents."""

    def __init__(self, config_path: str | Path | None = None, provider: str = "mock"):
        self.provider_name = provider
        self.provider = get_provider(provider)
        self.agents: list[Agent] = load_agents(config_path) if config_path else load_agents()
        self._by_key = {agent.key: agent for agent in self.agents}

    def __len__(self) -> int:
        return len(self.agents)

    @property
    def ceo(self) -> Agent:
        return self._by_key["ceo"]

    def list_agents(self) -> list[Agent]:
        return list(self.agents)

    def get(self, key_or_name: str) -> Agent:
        return get_agent(self.agents, key_or_name)

    def route_task(self, task: str) -> list[Agent]:
        """Pick the agents most relevant to a task. Always includes the CEO last."""
        text = task.lower()
        chosen: list[Agent] = []
        for key, keywords in _TASK_KEYWORDS.items():
            if key == "ceo":
                continue
            if any(word in text for word in keywords):
                chosen.append(self._by_key[key])
        if not chosen:
            # No keyword matched: the whole team takes a look.
            chosen = [agent for agent in self.agents if agent.key != "ceo"]
        chosen.append(self.ceo)
        return chosen

    def run_task(self, task: str) -> list[dict]:
        """Run a task: each routed agent replies, then the CEO summarises.

        Returns a list of ``{"agent": Agent, "text": str}`` turns.
        """
        agents = self.route_task(task)
        turns: list[dict] = []
        context = ""
        for agent in agents:
            if agent.key == "ceo" and turns:
                prompt = (
                    f"Task: {task}\n\n"
                    f"Your team has said:\n{context}\n"
                    "Summarise the decision in 3-4 sentences and state the next step."
                )
            else:
                prompt = f"Task: {task}\nGive your view as {agent.role}, in 3-5 sentences."
            text = agent.respond(self.provider, prompt)
            turns.append({"agent": agent, "text": text})
            context += f"- {agent.name} ({agent.role}): {text}\n"
        return turns
