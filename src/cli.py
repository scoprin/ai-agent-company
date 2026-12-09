"""Command-line interface for the AI Agent Company.

Commands::

    python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3
    python main.py chat
    python main.py run --task "Plan our Q1 product launch"
    python main.py run --task "Check the launch budget" --tools
    python main.py workflow --task "Write a launch budget" --kind budget --worker finance_officer --reviewer ceo
    python main.py artifact --kind spec --title "Launch spec" --task "Write the launch spec"
    python main.py tools --list
    python main.py tools --call calculator --args '{"expression": "1200 + 350"}'
    python main.py --list-agents

Global flags (work with every command)::

    --demo / --provider mock|openai|anthropic|ollama
    --config config/agents.yaml
    --workspace workspace   (sandboxed scratchpad + blackboard.json)

No API key is needed: the default provider is ``mock`` (demo mode).
To use a real LLM, copy ``.env.example`` to ``.env``, add a key,
and pass ``--provider openai`` (or anthropic / ollama).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agents import load_agents
from .brainstorm import BrainstormSession
from .chat import InteractiveChat, answer_once
from .company import Company
from .llm import PROVIDERS
from .tools import default_registry
from .workflow import run_workflow


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ai-agent-company",
        description="A company made of AI agents — brainstorm, chat, tools and approval workflows.",
    )
    parser.add_argument("--provider", choices=PROVIDERS, default="mock",
                        help="LLM provider (default: mock, no API key needed)")
    parser.add_argument("--demo", action="store_true",
                        help="Force demo mode (same as --provider mock)")
    parser.add_argument("--config", default="config/agents.yaml",
                        help="Path to agents.yaml (default: config/agents.yaml)")
    parser.add_argument("--workspace", default="workspace",
                        help="Sandboxed workspace for tools and the blackboard (default: workspace)")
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
    run.add_argument("--tools", action="store_true",
                     help="Let agents use their tools while working on the task")

    workflow = sub.add_parser("workflow", help="Run a Worker -> Reviewer approval loop")
    workflow.add_argument("--task", required=True, help="What the worker should produce")
    workflow.add_argument("--kind", choices=["code", "budget", "spec"], default="spec",
                          help="Artifact kind and its acceptance criteria (default: spec)")
    workflow.add_argument("--title", help="Artifact title (default: the task)")
    workflow.add_argument("--worker", default="software_engineer",
                          help="Worker agent key (default: software_engineer)")
    workflow.add_argument("--reviewer", default="data_analyst",
                          help="Reviewer agent key (default: data_analyst)")
    workflow.add_argument("--max-iterations", type=int, default=3,
                          help="Max review iterations before human review (default: 3)")

    artifact = sub.add_parser("artifact", help="Produce one approved artifact end-to-end")
    artifact.add_argument("--kind", choices=["code", "budget", "spec"], default="spec",
                          help="Artifact kind (default: spec)")
    artifact.add_argument("--title", required=True, help="Artifact title")
    artifact.add_argument("--task", required=True, help="What the artifact should cover")
    artifact.add_argument("--worker", default="software_engineer",
                          help="Worker agent key (default: software_engineer)")
    artifact.add_argument("--reviewer", default="data_analyst",
                          help="Reviewer agent key (default: data_analyst)")
    artifact.add_argument("--max-iterations", type=int, default=3,
                          help="Max review iterations (default: 3)")

    tools = sub.add_parser("tools", help="List tools or call one directly")
    tools.add_argument("--list", action="store_true", help="List all registered tools")
    tools.add_argument("--call", help="Tool name to call, e.g. calculator")
    tools.add_argument("--args", default="{}", help="JSON arguments for --call (default: {})")
    tools.add_argument("--as-agent", default="software_engineer",
                       help="Agent to call the tool as, for permission checks (default: software_engineer)")

    return parser


def make_company(args) -> Company:
    provider = "mock" if args.demo else args.provider
    return Company(config_path=args.config, provider=provider, workspace=args.workspace)


def _print_workflow_result(result, company) -> None:
    print(f"\nWorkflow result: {result.status} after {result.iterations} iteration(s)")
    for entry in result.history:
        verdict = "PASS" if entry["passed"] else "FAIL"
        print(f"  Iteration {entry['iteration']} (v{entry['version']}): {verdict}")
        for check in entry["criteria"]:
            mark = "✓" if check["passed"] else "✗"
            print(f"    {mark} {check['criterion']}: {check['note']}")
        for note in entry["critique"]:
            print(f"    - {note}")
    if result.status == "approved":
        print(f"\nApproved artifact: {result.artifact.title} (v{result.artifact.version})")
        if result.artifact_path:
            print(f"Saved to: {result.artifact_path}")
        print(f"Committed to blackboard as: {result.artifact.key()}")
        print("\n--- Artifact ---")
        print(result.artifact.content)
    else:
        print("\nNot approved after max iterations — needs human review.")
        print("Last draft kept in the blackboard history; see the critique above.")
    print()
    print(company.summarize_deliverables())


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
        board_path = session.save_blackboard()
        if board_path:
            print(f"Blackboard saved to {board_path}")
        return 0

    if args.command == "chat":
        if args.message:
            for turn in answer_once(company, args.message):
                print(f"\n{turn['agent'].display_name}: {turn['text']}")
            company.blackboard.save()
            return 0
        InteractiveChat(company).run()
        company.blackboard.save()
        return 0

    if args.command == "run":
        if args.tools:
            turns = company.run_task_with_tools(args.task)
            for turn in turns:
                print(f"\n{turn['agent'].display_name}: {turn['text']}")
                for call in turn.get("tool_calls", []):
                    print(f"  [tool {call['tool']} -> ok={call['result'].get('ok')}]")
        else:
            for turn in company.run_task(args.task):
                print(f"\n{turn['agent'].display_name}: {turn['text']}")
        company.blackboard.save()
        return 0

    if args.command == "workflow":
        result = run_workflow(
            company, task=args.task, worker_key=args.worker, reviewer_key=args.reviewer,
            kind=args.kind, title=args.title, workspace=args.workspace,
            max_iterations=args.max_iterations,
        )
        _print_workflow_result(result, company)
        company.blackboard.save()
        return 0 if result.status == "approved" else 1

    if args.command == "artifact":
        result = run_workflow(
            company, task=args.task, worker_key=args.worker, reviewer_key=args.reviewer,
            kind=args.kind, title=args.title, workspace=args.workspace,
            max_iterations=args.max_iterations,
        )
        _print_workflow_result(result, company)
        company.blackboard.save()
        return 0 if result.status == "approved" else 1

    if args.command == "tools":
        registry = default_registry(args.workspace)
        if args.list:
            print("Registered tools:")
            for tool in registry.list():
                print(f"  - {tool.describe()}")
                print(f"    schema: {json.dumps(tool.schema)}")
            print("\nPer-agent permissions live in config/agents.yaml (tools: [...]).")
            return 0
        if args.call:
            agent = company.get(args.as_agent)
            try:
                call_args = json.loads(args.args)
            except json.JSONDecodeError as exc:
                print(f"Invalid --args JSON: {exc}")
                return 2
            outcome = company.call_tool(agent, args.call, call_args)
            print(json.dumps(outcome, indent=2, ensure_ascii=False))
            return 0 if outcome.get("ok") else 1
        print("Use --list to see tools, or --call <tool> --args '{...}' to call one.")
        return 0

    # No subcommand: show help, and list the agents as a friendly default.
    print("No command given. Try one of these:")
    print('  python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3')
    print("  python main.py chat")
    print('  python main.py run --task "Plan our Q1 product launch"')
    print('  python main.py workflow --task "Write a launch budget" --kind budget --worker finance_officer --reviewer ceo')
    print('  python main.py artifact --kind spec --title "Launch spec" --task "Write the launch spec"')
    print("  python main.py --list-agents")
    print()
    print(f"Team ({len(company)} agents):")
    for agent in company.list_agents():
        print(f"  {agent.display_name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
