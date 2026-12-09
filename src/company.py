"""The Company: the team of agents, plus task routing, tools and memory.

The Company is the single object the CLI, chat, brainstorm and
workflow all use. It owns:

* the agent list and the LLM provider,
* a :class:`~src.memory.Blackboard` — the shared state every agent
  reads from and posts to,
* a :class:`~src.tools.ToolRegistry` — the tools agents may call,
  sandboxed to ``workspace/``,
* task routing: which agents should work on a task.

Tool permissions are enforced here: :meth:`call_tool` refuses a tool
that is not listed for the agent in ``config/agents.yaml``.
"""

from __future__ import annotations

from pathlib import Path

from .agents import Agent, get_agent, load_agents
from .llm import get_provider
from .memory import Blackboard, summarize_deliverables as _summarize
from .tools import ToolRegistry, default_registry, run_tool_loop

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
    """A company made of AI agents, with tools and shared memory."""

    def __init__(self, config_path: str | Path | None = None, provider: str = "mock",
                 workspace: str | Path = "workspace",
                 blackboard_path: str | Path | None = None):
        self.provider_name = provider
        self.provider = get_provider(provider)
        self.agents: list[Agent] = load_agents(config_path) if config_path else load_agents()
        self._by_key = {agent.key: agent for agent in self.agents}
        self.workspace = Path(workspace)
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.blackboard = Blackboard(
            path=blackboard_path or (self.workspace / "blackboard.json")
        )
        # Load the persisted blackboard when one exists, so artifacts
        # and decisions survive across CLI runs.
        self.blackboard.load_or_new()
        self.registry: ToolRegistry = default_registry(self.workspace)

    def __len__(self) -> int:
        return len(self.agents)

    @property
    def ceo(self) -> Agent:
        return self._by_key["ceo"]

    def list_agents(self) -> list[Agent]:
        return list(self.agents)

    def get(self, key_or_name: str) -> Agent:
        return get_agent(self.agents, key_or_name)

    # -- tools -------------------------------------------------------------

    def call_tool(self, agent: Agent, tool_name: str, args: dict) -> dict:
        """Call a tool on behalf of ``agent``, enforcing its allowed list.

        Returns the tool's result dict. A tool the agent may not use
        returns ``{"ok": False, "error": ...}`` instead of running.
        """
        base = tool_name.split(".")[0]
        if not agent.can_use_tool(tool_name) and not agent.can_use_tool(base):
            return {
                "ok": False,
                "result": None,
                "error": (
                    f"Tool '{tool_name}' is not allowed for {agent.name} ({agent.role}). "
                    f"Allowed tools: {agent.tools or 'none'}"
                ),
            }
        try:
            tool = self.registry.get(tool_name)
        except KeyError:
            try:
                tool = self.registry.get(base)
            except KeyError:
                return {"ok": False, "result": None, "error": f"Unknown tool: '{tool_name}'"}
        return tool.run(args if isinstance(args, dict) else {})

    def run_task_with_tools(self, task: str) -> list[dict]:
        """Run a task letting routed agents use their tools.

        Each agent gets a tool loop (max 5 steps). The final text and
        the tool calls are returned per turn, and every turn is posted
        to the blackboard.
        """
        self.blackboard.post("company", "task", "current", task)
        self.blackboard.working.set_task(task)
        agents = self.route_task(task)
        turns: list[dict] = []
        context = ""
        for agent in agents:
            prompt = f"Task: {task}\nGive your view as {agent.role}, in 3-5 sentences."
            if agent.tools:
                result = run_tool_loop(agent, prompt, self.provider,
                                       registry=self.registry, max_steps=5)
                text, calls = result["text"], result["tool_calls"]
            else:
                text = agent.respond(self.provider, prompt)
                calls = []
            turns.append({"agent": agent, "text": text, "tool_calls": calls})
            self.blackboard.post(agent.name, "messages", f"run:{task[:40]}", text)
            context += f"- {agent.name} ({agent.role}): {text}\n"
        return turns

    # -- deliverables ------------------------------------------------------

    def summarize_deliverables(self, agent_key: str = "ceo") -> str:
        """Let the CEO or Project Manager summarise the whole blackboard."""
        agent = self.get(agent_key)
        return _summarize(self.blackboard, agent=agent)

    # -- routing / tasks ----------------------------------------------------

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
        Every turn is also posted to the blackboard.
        """
        self.blackboard.post("company", "task", "current", task)
        self.blackboard.working.set_task(task)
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
            self.blackboard.post(agent.name, "messages", f"run:{task[:40]}", text)
            context += f"- {agent.name} ({agent.role}): {text}\n"
        self.blackboard.post(self.ceo.name, "decisions", f"run:{task[:40]}",
                             turns[-1]["text"] if turns else "")
        return turns
