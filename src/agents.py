"""Agent definitions: loading, the Agent model, and per-agent replies.

Agents are defined in ``config/agents.yaml`` so anyone can edit a role,
change a personality or add a new agent without touching Python code.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover - PyYAML is a declared dependency
    yaml = None  # type: ignore


DEFAULT_CONFIG = Path(__file__).resolve().parent.parent / "config" / "agents.yaml"


@dataclass
class Agent:
    """One role in the company."""

    key: str
    name: str
    role: str
    title: str
    mission: str
    responsibilities: list = field(default_factory=list)
    decision_style: str = ""
    kpis: list = field(default_factory=list)
    system_prompt: str = ""
    emoji: str = "🤖"
    tools: list = field(default_factory=list)
    tool_policy: str = ""

    def can_use_tool(self, name: str) -> bool:
        """True if this agent may call ``name`` (base name before any '.')."""
        return name in self.tools or name.split(".")[0] in self.tools

    def __str__(self) -> str:  # pragma: no cover - convenience
        return f"{self.name} ({self.role})"

    @property
    def display_name(self) -> str:
        return f"{self.emoji} {self.name} — {self.role}"

    def respond(self, provider, prompt: str) -> str:
        """Ask the LLM layer (or the mock provider) for this agent's reply."""
        return provider.generate(self, prompt)

    def intro(self) -> str:
        responsibilities = "; ".join(self.responsibilities) or "—"
        kpis = ", ".join(self.kpis) or "—"
        tools = ", ".join(self.tools) if self.tools else "none"
        return (
            f"{self.display_name}\n"
            f"  Mission: {self.mission}\n"
            f"  Responsibilities: {responsibilities}\n"
            f"  Decision style: {self.decision_style}\n"
            f"  KPIs: {kpis}\n"
            f"  Tools: {tools}"
        )


def load_agents(config_path: str | Path = DEFAULT_CONFIG) -> list[Agent]:
    """Load agents from a YAML file. Raises a clear error if it is missing."""
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Agent config not found: {path}")
    if yaml is None:
        raise ImportError("PyYAML is required. Run: pip install -r requirements.txt")
    with path.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    agents = []
    for item in data.get("agents", []):
        agents.append(
            Agent(
                key=item["key"],
                name=item["name"],
                role=item["role"],
                title=item.get("title", item["role"]),
                mission=item.get("mission", ""),
                responsibilities=item.get("responsibilities", []),
                decision_style=item.get("decision_style", ""),
                kpis=item.get("kpis", []),
                system_prompt=item.get("system_prompt", ""),
                emoji=item.get("emoji", "🤖"),
                tools=item.get("tools", []),
                tool_policy=item.get("tool_policy", ""),
            )
        )
    if not agents:
        raise ValueError(f"No agents defined in {path}")
    return agents


def get_agent(agents: list[Agent], key_or_name: str) -> Agent:
    """Find an agent by key, name or role (case-insensitive)."""
    wanted = key_or_name.strip().lower()
    for agent in agents:
        if wanted in (agent.key.lower(), agent.name.lower(), agent.role.lower()):
            return agent
    raise KeyError(f"No agent matches '{key_or_name}'")
