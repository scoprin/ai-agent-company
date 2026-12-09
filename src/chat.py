"""Shared chat: talk with the whole company at once.

In a chat session the user writes a message and the relevant agents
reply in turn, with the CEO summarising at the end. Commands:

    /agents   list the team
    /help     show the commands
    /quit     leave the chat (also: quit, exit, Ctrl-C)

A single message can also be answered without the interactive loop
with :func:`answer_once`, which is what the tests use.
"""

from __future__ import annotations


def format_turn(agent, text: str) -> str:
    return f"{agent.display_name}: {text}"


def answer_once(company, message: str) -> list[dict]:
    """Answer one user message: routed agents reply, CEO summarises last.

    Returns a list of ``{"agent": Agent, "text": str}`` turns.
    """
    agents = company.route_task(message)
    turns: list[dict] = []
    context = ""
    board = getattr(company, "blackboard", None)
    if board is not None:
        board.post("User", "messages", "chat", message)
        board.working.set_task(message)
    for agent in agents:
        if agent.key == "ceo" and turns:
            prompt = (
                f"Task: {message}\n\n"
                f"Your team has said:\n{context}\n"
                "Summarise the answer for the user in 3-4 sentences and state the next step."
            )
        else:
            prompt = f"Task: {message}\nAnswer the user as {agent.role}, in 3-5 sentences."
        text = agent.respond(company.provider, prompt)
        turns.append({"agent": agent, "text": text})
        if board is not None:
            board.post(agent.name, "messages", "chat", text)
        context += f"- {agent.name} ({agent.role}): {text}\n"
    if board is not None and turns:
        board.post(turns[-1]["agent"].name, "decisions", "chat answer", turns[-1]["text"])
    return turns


class InteractiveChat:
    """The interactive chat loop used by ``python main.py chat``."""

    def __init__(self, company):
        self.company = company

    def help_text(self) -> str:
        return (
            "Commands: /agents (list the team), /help (this text), "
            "/quit (leave). Otherwise just type a message and the "
            "relevant agents will answer, with Ava (CEO) summarising."
        )

    def run(self) -> None:
        print("Welcome to the AI Agent Company chat.")
        print("You are talking to the whole team at once.")
        print(self.help_text())
        print()
        while True:
            try:
                message = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nGoodbye — the team will keep working.")
                break
            if not message:
                continue
            if message.lower() in ("quit", "exit", "/quit"):
                print("Goodbye — the team will keep working.")
                break
            if message == "/help":
                print(self.help_text())
                continue
            if message == "/agents":
                for agent in self.company.list_agents():
                    print(f"  {agent.display_name} — {agent.mission}")
                continue
            for turn in answer_once(self.company, message):
                print()
                print(format_turn(turn["agent"], turn["text"]))
            print()
