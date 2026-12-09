"""Shared brainstorm: the whole company discusses one topic, in rounds.

How it works
------------
1. The CEO (Ava) opens the session and frames the question.
2. In each round, every agent speaks once, in a fixed order
   (Product -> Engineering -> Finance -> Marketing -> Data -> HR ->
   Project Manager), building on what was said before.
3. The CEO moderates at the end of each round: what the team agrees
   on, what is still open, and what happens next.
4. After the last round, the CEO gives a final decision and next steps.
5. The full transcript is saved as Markdown in ``transcripts/``.

The user can join from the CLI: after each round, ``run_interactive``
asks for a comment and injects it into the next round.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

# Speaking order for a brainstorm round (CEO opens and closes each round).
ROUND_ORDER = [
    "product_manager",
    "software_engineer",
    "finance_officer",
    "marketing_manager",
    "data_analyst",
    "hr_manager",
    "project_manager",
]


def slugify(text: str) -> str:
    """Make a filename-safe slug from a topic."""
    slug = "".join(ch if ch.isalnum() else "-" for ch in text.lower()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug[:50] or "brainstorm"


class BrainstormSession:
    """One brainstorm on one topic."""

    def __init__(self, company, topic: str, rounds: int = 3):
        self.company = company
        self.topic = topic
        self.rounds = max(1, rounds)
        self.turns: list[dict] = []  # {"agent": Agent | None, "text": str, "round": int}
        self.user_comments: list[str] = []
        # Shared memory: every turn is also posted to the blackboard.
        self.blackboard = getattr(company, "blackboard", None)
        if self.blackboard is not None:
            self.blackboard.post("company", "task", "topic", topic)
            self.blackboard.working.set_task(topic)

    # -- internal helpers -------------------------------------------------

    def _say(self, agent, text: str, round_no: int) -> None:
        self.turns.append({"agent": agent, "text": text, "round": round_no})
        if self.blackboard is not None:
            name = agent.name if agent is not None else "User"
            self.blackboard.working.set_round(round_no)
            self.blackboard.post(name, "messages", f"round {round_no}", text)

    def _context(self, round_no: int) -> str:
        lines = []
        for turn in self.turns:
            if turn["round"] < round_no and turn["agent"] is not None:
                lines.append(f"- {turn['agent'].name} ({turn['agent'].role}): {turn['text']}")
        if self.user_comments:
            lines.append("User comments so far:")
            lines.extend(f"- User: {comment}" for comment in self.user_comments)
        return "\n".join(lines)

    # -- main flow --------------------------------------------------------

    def run(self, interactive: bool = False) -> list[dict]:
        """Run all rounds. Returns the list of turns."""
        ceo = self.company.ceo
        opening = (
            f"Welcome to today's brainstorm on: {self.topic}. "
            "One question, one goal: leave this room with a decision and a next step. "
            "Everyone speaks once per round, and I will summarise at the end of each round."
        )
        self._say(ceo, opening, round_no=0)

        for round_no in range(1, self.rounds + 1):
            context = self._context(round_no)
            for key in ROUND_ORDER:
                agent = self.company.get(key)
                prompt = (
                    f"Topic: {self.topic}\n"
                    f"Round: {round_no} of {self.rounds}\n"
                    f"Previous discussion:\n{context or '(first round — no discussion yet)'}\n"
                    "Add your view in 3-5 sentences. Build on what others said; "
                    "do not repeat them. End with one concrete suggestion."
                )
                text = agent.respond(self.company.provider, prompt)
                self._say(agent, text, round_no=round_no)

            # CEO moderates and summarises the round.
            summary_prompt = (
                f"Topic: {self.topic}\n"
                f"Round: {round_no} of {self.rounds}\n"
                f"Discussion so far:\n{self._context(round_no + 1)}\n"
                "Summarise this round in 3-4 sentences: what we agree on, "
                "what is still open, and the next step."
            )
            summary = ceo.respond(self.company.provider, summary_prompt)
            self._say(ceo, summary, round_no=round_no)
            if self.blackboard is not None:
                self.blackboard.post(ceo.name, "decisions", f"round {round_no} summary", summary)

            if interactive:
                try:
                    comment = input("\nYour turn (press Enter to let the agents continue, 'quit' to stop): ").strip()
                except (EOFError, KeyboardInterrupt):
                    comment = "quit"
                if comment.lower() in ("quit", "exit"):
                    break
                if comment:
                    self.user_comments.append(comment)
                    self._say(None, comment, round_no=round_no)

        return self.turns

    # -- blackboard -----------------------------------------------------------

    def save_blackboard(self, path: str | Path | None = None) -> Path | None:
        """Persist the session blackboard (no-op when the company has none)."""
        if self.blackboard is None:
            return None
        return self.blackboard.save(path)

    def to_markdown(self) -> str:
        lines = [
            f"# Brainstorm: {self.topic}",
            "",
            f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            f"Rounds: {self.rounds}",
            f"Provider: {self.company.provider_name}",
            f"Agents: {', '.join(agent.name for agent in self.company.agents)}",
            "",
        ]
        current_round = None
        for turn in self.turns:
            round_no = turn["round"]
            if round_no != current_round:
                current_round = round_no
                lines.append(f"## Round {round_no}" if round_no else "## Opening")
                lines.append("")
            agent = turn["agent"]
            if agent is None:
                lines.append(f"**You:** {turn['text']}")
            else:
                lines.append(f"**{agent.name} ({agent.role}):** {turn['text']}")
            lines.append("")
        return "\n".join(lines)

    def save_transcript(self, output_dir: str | Path = "transcripts") -> Path:
        """Save the transcript as Markdown and return its path."""
        directory = Path(output_dir)
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = directory / f"{stamp}-{slugify(self.topic)}.md"
        path.write_text(self.to_markdown(), encoding="utf-8")
        return path
