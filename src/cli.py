"""Command-line interface for the AI Agent Company.

Commands::

    python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3
    python main.py chat
    python main.py run --task "Plan our Q1 product launch"
    python main.py --list-agents

Global flags (work with every command)::

    --demo / --provider mock|openai|anthropic|ollama
    --config config/agents.yaml

No API key is needed: the default provider is ``mock`` (demo mode).
To use a real LLM, copy ``.env.example`` to ``.env``, add a key,
and pass ``--provider openai`` (or anthropic / ollama).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .agents import load_agents
from .brainstorm import BrainstormSession
from .chat import InteractiveChat, answer_once
from .company import Company
from .llm import PROVIDERS


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-agent-company",
        description="A company made of AI agents — brainstorm, chat and work together.",
    )
    parser.add_argument("--provider", choices=PROVIDERS, default="mock",
                        help="LLM provider (default: mock, no API key needed)")
    parser.add_argument("--demo", action="store_true",
                        help="Force demo mode (same as --provider mock)")
    parser.add_argument("--config", default="config/agents.yaml",
                        help="Path to agents.yaml (default: config/agents.yaml)")
    parser.add_argument("--list-agents", action="store_true",
                        help="List the team and exit")

    sub = parser.add_subparsers(dest="command")

    brainstorm = sub.add_parser("brainstorm", help="Run a shared brainstorm with all agents")
    brainstorm.add_argument("--topic", required=True, help="Topic to brainstorm")
    brainstorm.add_argument("--rounds", type=int, default=3, help="Discussion rounds (default: 3)")
    brainstorm.add_argument("--interactive", action="store_true",
                            help="Join in after each round")
    brainstorm.add_argument("--output-dir", default="transcripts",
                            help="Where to save the transcript (default: transcripts)")

    chat = sub.add_parser("chat", help="Chat with the whole company")
    chat.add_argument("--message", help="Send one message instead of starting the loop")

    run = sub.add_parser("run", help="Give the company one task to work on")
    run.add_argument("--task", required=True, help="The task for the company")

    return parser


def make_company(args) -> Company:
    provider = "mock" if args.demo else args.provider
    return Company(config_path=args.config, provider=provider)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    company = make_company(args)

    if args.list_agents:
        print(f"AI Agent Company — {len(company)} agents (provider: {company.provider_name})")
        print()
        for agent in company.list_agents():
            print(agent.intro())
            print()
        return 0

    if args.command == "brainstorm":
        print(f"Brainstorm: {args.topic}  ({args.rounds} rounds, provider: {company.provider_name})")
        print("=" * 70)
        session = BrainstormSession(company, topic=args.topic, rounds=args.rounds)
        session.run(interactive=args.interactive)
        current_round = None
        for turn in session.turns:
            if turn["round"] != current_round:
                current_round = turn["round"]
                print(f"\n--- Round {current_round} ---" if current_round else "\n--- Opening ---")
            agent = turn["agent"]
            if agent is None:
                print(f"\nYou: {turn['text']}")
            else:
                print(f"\n{agent.display_name}: {turn['text']}")
        path = session.save_transcript(args.output_dir)
        print(f"\nTranscript saved to {path}")
        return 0

    if args.command == "chat":
        if args.message:
            for turn in answer_once(company, args.message):
                print(f"\n{turn['agent'].display_name}: {turn['text']}")
            return 0
        InteractiveChat(company).run()
        return 0

    if args.command == "run":
        for turn in company.run_task(args.task):
            print(f"\n{turn['agent'].display_name}: {turn['text']}")
        return 0

    # No subcommand: show help, and list the agents as a friendly default.
    print("No command given. Try one of these:")
    print('  python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3')
    print("  python main.py chat")
    print('  python main.py run --task "Plan our Q1 product launch"')
    print("  python main.py --list-agents")
    print()
    print(f"Team ({len(company)} agents):")
    for agent in company.list_agents():
        print(f"  {agent.display_name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
