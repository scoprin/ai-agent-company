"""Pluggable LLM layer.

Providers:
  - ``mock``     (default) — no API key, no network. Produces sensible,
                 role-specific replies from the agent definition and the
                 topic/task in the prompt. This is what makes the project
                 runnable in minutes, out of the box.
  - ``openai``   — OpenAI API, needs ``OPENAI_API_KEY``.
  - ``anthropic``— Anthropic API, needs ``ANTHROPIC_API_KEY``.
  - ``ollama``   — local Ollama server, no key, needs Ollama running
                   (``OLLAMA_HOST``, default http://localhost:11434).

Only the standard library is used for HTTP, so no extra dependency
is needed for any provider. ``python-dotenv`` is optional: if it is
installed, ``.env`` is loaded; if not, environment variables are
read directly.

Usage::

    provider = get_provider("mock")
    reply = provider.generate(agent, prompt)
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

# Optional .env support — never a hard requirement.
try:
    from dotenv import load_dotenv  # type: ignore

    load_dotenv()
except Exception:  # pragma: no cover - dotenv is optional
    pass


PROVIDERS = ("mock", "openai", "anthropic", "ollama")


def _post_json(url: str, payload: dict, headers: dict, timeout: int = 60) -> dict:
    """POST a JSON payload with the standard library and return the JSON body."""
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"LLM request failed ({exc.code}): {body[:500]}") from exc
    except urllib.error.URLError as exc:
        raise RuntimeError(f"LLM request failed: {exc.reason}") from exc


def _extract(prompt: str, label: str) -> str:
    """Extract a ``Label: value`` line from a prompt, or return ''."""
    match = re.search(rf"^{label}:\s*(.+)$", prompt, re.MULTILINE | re.IGNORECASE)
    return match.group(1).strip() if match else ""


# ---------------------------------------------------------------------------
# Mock / demo provider
# ---------------------------------------------------------------------------

_MOCK_TEMPLATES = {
    "ceo": [
        "On '{topic}', my call is this: we go for it, but in a focused way. {topic_cap} is worth doing only if it has one clear audience and one clear promise. I want a single measurable goal for the first 30 days, and I will decide the trade-offs if the team disagrees.",
        "Round {round}: the discussion is converging. For '{topic}', I am choosing focus over breadth — one strong use case first, the rest later. Lena owns the user problem, Kai owns the build, and Nora owns the numbers. If any of those three flags a risk, we pause and I decide.",
        "Final call on '{topic}': proceed, in scope, with a small launch first. The team has a plan, a budget guardrail and a way to measure success. My decision is to ship the smallest version that proves the idea, learn from real users, and only then invest more.",
    ],
    "project_manager": [
        "For '{topic}', here is a workable plan. Phase 1 (weeks 1-2): scope and design, owned by Lena and Kai. Phase 2 (weeks 3-6): build the core, owned by Kai. Phase 3 (week 7): test and launch, owned by me. My main risk is scope creep, so I will keep a written list of what is out of scope.",
        "Round {round}: the plan for '{topic}' is on track if we protect the dates. My dependency watchlist is: Lena's user stories before Kai starts building, and Nora's budget sign-off before any paid tool is bought. I will flag any slip the day it appears, not at the end.",
        "For '{topic}', I would run it as a 6-week project with a demo every Friday. Owners: Lena (product), Kai (build), Leo (launch), Nora (budget), Sofia (team load). If a milestone slips by more than 3 days, we cut scope — never the launch date.",
    ],
    "product_manager": [
        "For '{topic}', start with the user. The core user is someone who wants to capture ideas fast and find them again later. The must-have is effortless capture and search; everything else is a nice-to-have. I would validate this with 10 user interviews before we write a line of code.",
        "Round {round}: on '{topic}', I want to cut one feature the team loves but users do not need yet. The roadmap should be: v1 capture + search, v2 organisation, v3 sharing. Success means a new user reaches their first 'aha' moment in under 2 minutes.",
        "For '{topic}', the product principle is simple: the user should feel smarter, not busier. I will write three user stories with clear acceptance criteria, and I will not approve the launch until 5 out of 5 test users complete the core task without help.",
    ],
    "software_engineer": [
        "For '{topic}', I would keep the architecture simple: a clean Python core, a small API, and a database that can grow from SQLite to Postgres later. The riskiest part is search quality, so I would prototype that first. I will add tests for the core flows from day one.",
        "Round {round}: technically, '{topic}' is feasible with proven tools — no new framework needed. My priorities are: a solid data model, fast search, and a deployment pipeline that lets us ship daily. I will flag any dependency that could become a single point of failure.",
        "For '{topic}', the build order is: data model and storage, then capture, then search, then sync. I would use TypeScript or Python with a well-tested stack, keep the code modular so agents can own separate modules, and review every change before it merges.",
    ],
    "finance_officer": [
        "For '{topic}', the numbers first. A small launch should cost little: mostly engineering time, plus hosting and a modest marketing test. I would set a hard budget cap for the first 3 months and a break-even target: we need enough paying users to cover hosting and support before we scale spend.",
        "Round {round}: on '{topic}', I am watching unit economics. If the cost to serve one user is higher than what that user pays, growth makes the problem worse, not better. I want a price, a margin and a break-even point on one page before we commit more budget.",
        "For '{topic}', my recommendation is a free tier to learn, and a paid tier that starts only when the core value is proven. I will track burn weekly, and if spend passes the cap I set, we stop and re-plan instead of spending quietly.",
    ],
    "hr_manager": [
        "For '{topic}', the people side matters as much as the plan. The workload needs to be realistic: Kai cannot build, test and launch alone in the same week. I would agree clear owners, protect focus time, and check in on energy levels every week so nobody burns out.",
        "Round {round}: for '{topic}', I want to make sure the team has the skills it needs and a fair split of work. If we are missing a skill, we should name it now and plan for it — hire, learn or simplify — instead of discovering it mid-project.",
        "For '{topic}', I would onboard the team with one shared goal, clear roles and a weekly check-in. Culture note: disagree openly, decide once, and then support the decision. That is how a small team stays fast without burning out.",
    ],
    "marketing_manager": [
        "For '{topic}', the pitch has to be sharp. One audience, one sentence: the tool that turns scattered notes into answers in seconds. I would launch with a short demo video, a landing page and posts where note-takers already are. The first goal is 1,000 waitlist sign-ups.",
        "Round {round}: for '{topic}', I would double down on the channel that brings the cheapest sign-ups and stop the rest. The message should be about the outcome — finding anything you wrote, instantly — not about the features. I will test two headlines and keep the winner.",
        "For '{topic}', the launch plan is: a teaser week, a launch day with a live demo, and a week of user stories. I would measure sign-ups, activation and cost per sign-up daily, and put more budget only behind the channel that is already working.",
    ],
    "data_analyst": [
        "For '{topic}', measure what matters: how many people sign up, how many capture their first note, and how many come back in week 2. Without a baseline, every claim is a guess. I would set up those three metrics before launch and report them weekly.",
        "Round {round}: on '{topic}', I want an experiment, not an opinion. Test two onboarding flows with real users and keep the one with higher activation. I will also name what we do not know yet — for example, whether users will pay — and how we will find out.",
        "For '{topic}', success is defined in advance: activation above 40%, week-2 retention above 25%, and a clear signal that users would recommend it. If the numbers miss, we change the product, not the definition of success.",
    ],
}

_GENERIC_TEMPLATES = [
    "On '{topic}', my view as {role} is: focus on the smallest version that proves the idea, measure the result, and decide with evidence. I will own my part of that and flag risks early.",
    "Round {round}: for '{topic}', I agree with the direction so far. My contribution is to keep my area — {role} — clear, measurable and on schedule, and to speak up if the plan drifts from the goal.",
    "For '{topic}', my final take as {role}: proceed in scope, keep the goal visible, and review the numbers before the next step.",
]


@dataclass
class MockProvider:
    """Demo provider: deterministic, role-specific, no key, no network."""

    name: str = "mock"

    def generate(self, agent, prompt: str) -> str:
        # Tool-call demo: when the tool loop invites a call and the task
        # is about numbers/files, the mock agent emits one real tool call
        # (parsed by src/tools.py) instead of plain prose. After tool
        # results arrive, it answers normally.
        if "Tool results so far" not in prompt and "You may call tools" in prompt:
            # Only the task itself (not the tool descriptions, which also
            # mention budgets and files) may trigger a demo tool call,
            # and only with a tool this agent is actually allowed to use.
            task_text = _extract(prompt, "Task") or _extract(prompt, "Topic") or ""
            lowered = task_text.lower()
            allowed = getattr(agent, "tools", None) or []
            if ("budget" in lowered or "calculator" in lowered or "total" in lowered) and "calculator" in allowed:
                return ('[TOOL: calculator {"expression": "1200 + 350"}]\n'
                        "Checking the budget total with the calculator first.")
            if ("file" in lowered or "workspace" in lowered) and "filesystem" in allowed:
                return ('[TOOL: filesystem {"operation": "list", "path": "."}]\n'
                        "Let me check the workspace files first.")
        topic = _extract(prompt, "Topic") or _extract(prompt, "Task") or "this project"
        # "Round: 2 of 3" -> 2. Plain int() would fail on "2 of 3".
        round_match = re.search(r"^Round:\s*(\d+)", prompt, re.MULTILINE | re.IGNORECASE)
        round_no = round_match.group(1) if round_match else "1"
        try:
            round_index = max(0, min(2, int(round_no) - 1))
        except ValueError:
            round_index = 0
        key = getattr(agent, "key", "generic")
        templates = _MOCK_TEMPLATES.get(key, _GENERIC_TEMPLATES)
        text = templates[round_index % len(templates)]
        return text.format(
            topic=topic,
            topic_cap=topic[:1].upper() + topic[1:] if topic else topic,
            round=round_no,
            role=getattr(agent, "role", "team member"),
        )


# ---------------------------------------------------------------------------
# Real providers (standard library HTTP only)
# ---------------------------------------------------------------------------


@dataclass
class OpenAIProvider:
    name: str = "openai"

    def generate(self, agent, prompt: str) -> str:
        api_key = os.environ.get("OPENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is not set. Set it in .env or use --provider mock.")
        model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": agent.system_prompt},
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.7,
        }
        result = _post_json(
            "https://api.openai.com/v1/chat/completions",
            payload,
            {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        )
        return result["choices"][0]["message"]["content"].strip()


@dataclass
class AnthropicProvider:
    name: str = "anthropic"

    def generate(self, agent, prompt: str) -> str:
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set. Set it in .env or use --provider mock.")
        model = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")
        payload = {
            "model": model,
            "max_tokens": 800,
            "system": agent.system_prompt,
            "messages": [{"role": "user", "content": prompt}],
        }
        result = _post_json(
            "https://api.anthropic.com/v1/messages",
            payload,
            {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
                "Content-Type": "application/json",
            },
        )
        return "".join(block.get("text", "") for block in result.get("content", [])).strip()


@dataclass
class OllamaProvider:
    name: str = "ollama"

    def generate(self, agent, prompt: str) -> str:
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
        model = os.environ.get("OLLAMA_MODEL", "llama3.1")
        payload = {
            "model": model,
            "stream": False,
            "messages": [
                {"role": "system", "content": agent.system_prompt},
                {"role": "user", "content": prompt},
            ],
        }
        result = _post_json(
            f"{host}/api/chat", payload, {"Content-Type": "application/json"}, timeout=120
        )
        return result["message"]["content"].strip()


def get_provider(name: str = "mock"):
    """Return a provider by name. Unknown names fall back to mock."""
    name = (name or "mock").lower()
    if name == "openai":
        return OpenAIProvider()
    if name == "anthropic":
        return AnthropicProvider()
    if name == "ollama":
        return OllamaProvider()
    if name != "mock":
        print(f"Unknown provider '{name}', falling back to mock (demo) mode.")
    return MockProvider()
