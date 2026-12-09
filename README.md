# 🏢 AI Agent Company

**A company made of AI agents — 8 roles, one shared brainstorm room, runnable in minutes with no API key.**

Imagine a whole company where every department is an AI agent: a CEO who decides, a product manager who listens to users, an engineer who builds, a finance officer who watches the numbers — and they can all sit in one chat and brainstorm together, with you.

This project is that company, in a box. It works out of the box in **demo mode** (no key, no network, no cost), and it plugs into a real LLM — OpenAI, Anthropic or local Ollama — when you are ready.

> **Try it in 3 commands. No API key needed.**

```bash
git clone https://github.com/scoprin/ai-agent-company.git
cd ai-agent-company
python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3
```

---

## ✨ What it does

| Feature | What happens |
|---|---|
| 🧠 **Shared brainstorm** | All 8 agents discuss a topic in rounds, the CEO moderates and summarises, and a Markdown transcript is saved to `transcripts/` |
| 💬 **Shared chat** | Talk to the whole company at once — the relevant agents answer, the CEO summarises |
| 📋 **One task, one team** | `python main.py run --task "..."` routes a task to the right agents |
| 🔌 **Pluggable LLM** | `mock` (default, free), `openai`, `anthropic`, `ollama` — swap with one flag |
| ✏️ **Editable team** | Every agent lives in `config/agents.yaml` — change a role or add an agent without touching code |
| ✅ **Tested** | Smoke tests run with no API key and no network |

---

## 🚀 Quickstart

**Requirements:** Python 3.10+ and nothing else to try it. (Optional: `pip install -r requirements.txt` for `python-dotenv`.)

```bash
# 1. Get the code
git clone https://github.com/scoprin/ai-agent-company.git
cd ai-agent-company

# 2. (Optional) install dependencies — demo mode works without them
pip install -r requirements.txt

# 3. Run a brainstorm — works immediately, no API key
python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3
```

You will see all 8 agents discuss the topic, round by round, and a transcript will be saved, for example to `transcripts/20261209-005300-launch-a-new-ai-note-taking-app.md`.

### Other commands

```bash
# See the team
python main.py --list-agents

# Chat with the whole company (interactive)
python main.py chat

# Ask one question in chat, without the loop
python main.py chat --message "How should we price the app?"

# Give the company one task
python main.py run --task "Plan our Q1 product launch and budget"

# Join a brainstorm yourself — comment after each round
python main.py brainstorm --topic "Should we go remote-first?" --rounds 2 --interactive

# Use a real LLM instead of the demo
python main.py brainstorm --topic "Launch a new AI note-taking app" --provider openai
```

---

## 👥 Meet the team

| Agent | Role | Mission |
|---|---|---|
| 👩‍💼 **Ava** | CEO | Set strategy, make final decisions, keep the team aligned |
| 📋 **Milo** | Project Manager | Turn strategy into a plan with owners, milestones and deadlines |
| 🎯 **Lena** | Product Manager | Own the product vision and roadmap, solve a real user problem |
| 💻 **Kai** | Software Engineer | Design and build reliable, maintainable software |
| 💰 **Nora** | Finance Officer | Keep the company healthy: budget, costs, pricing, ROI |
| 🤝 **Sofia** | HR Manager | Hire well, support people, protect the culture |
| 📣 **Leo** | Marketing Manager | Positioning, messaging and growth |
| 📊 **Iris** | Data Analyst | Turn data into decisions: measure, test, report the truth |

Each agent has a human-like name, a clear mission, responsibilities, a decision style and KPIs — all defined in [`config/agents.yaml`](config/agents.yaml). Run `python main.py --list-agents` to see the full profile of each one.

---

## 🏗️ Architecture

```mermaid
flowchart TD
    User([You — CLI]) --> CLI[main.py / src/cli.py]
    CLI --> Company[src/company.py<br/>Company: team + routing]
    CLI --> Brainstorm[src/brainstorm.py<br/>BrainstormSession]
    CLI --> Chat[src/chat.py<br/>InteractiveChat]
    Company --> Agents[src/agents.py<br/>Agent definitions]
    Agents --> Config[config/agents.yaml<br/>8 roles, editable]
    Brainstorm --> Company
    Chat --> Company
    Company --> LLM[src/llm.py<br/>Pluggable LLM layer]
    LLM --> Mock[mock — demo<br/>no key, no network]
    LLM --> OpenAI[openai]
    LLM --> Anthropic[anthropic]
    LLM --> Ollama[ollama — local]
    Brainstorm --> Transcript[transcripts/*.md<br/>saved transcript]
```

### How the pieces fit

| File | What it does |
|---|---|
| `main.py` | Entry point. Adds the project root to `sys.path` and calls the CLI |
| `src/cli.py` | Argument parsing: `brainstorm`, `chat`, `run`, `--list-agents`, `--provider`, `--demo` |
| `src/company.py` | `Company`: holds the agents and the provider; routes tasks to the right agents by keyword, always ending with the CEO |
| `src/agents.py` | `Agent` model and `load_agents()` — reads `config/agents.yaml` |
| `src/brainstorm.py` | `BrainstormSession`: round-robin discussion, CEO moderation, Markdown transcript |
| `src/chat.py` | `InteractiveChat` and `answer_once()`: shared chat with the whole team |
| `src/llm.py` | `get_provider()`: `mock`, `openai`, `anthropic`, `ollama` — all HTTP via the standard library |
| `config/agents.yaml` | The team. Edit this to change the company — no code changes needed |

**Dependencies:** Python 3.10+, only `pyyaml` and `python-dotenv` (both optional at runtime in demo mode — `python-dotenv` is only used to load `.env` if installed, and the mock provider needs no network at all).

---

## 🧠 How brainstorming works

1. **Ava (CEO) opens** — she frames the question and the goal: leave the room with a decision and a next step.
2. **Round-robin, every round** — each agent speaks once, in this order: Lena (Product) → Kai (Engineering) → Nora (Finance) → Leo (Marketing) → Iris (Data) → Sofia (HR) → Milo (Project). Each agent builds on what was said before it; it does not repeat the others.
3. **CEO moderates** — at the end of each round Ava summarises what the team agrees on, what is still open, and the next step.
4. **You can join in** — with `--interactive`, you can comment after each round and your comment is injected into the next round.
5. **Final decision** — after the last round, Ava gives a final call and next steps.
6. **Transcript saved** — the whole discussion is written to `transcripts/<timestamp>-<topic>.md`.

See a full sample: [`examples/brainstorm_example.md`](examples/brainstorm_example.md) — a 3-round brainstorm on launching an AI note-taking app.

### Example output

```
Brainstorm: Launch a new AI note-taking app  (3 rounds, provider: mock)
======================================================================

--- Opening ---

👩‍💼 Ava — CEO: Welcome to today's brainstorm on: Launch a new AI
note-taking app. One question, one goal: leave this room with a
decision and a next step...

--- Round 1 ---

🎯 Lena — Product Manager: Start with the user. The core user is
someone who captures ideas all day — in meetings, on the go — and
then cannot find them again...

💻 Kai — Software Engineer: I would keep the architecture simple:
a clean Python core, a small API, and a database that can grow
from SQLite to Postgres later...

💰 Nora — Finance Officer: The numbers first. A small launch should
cost little: mostly engineering time, plus hosting and a modest
marketing test...

Transcript saved to transcripts/20261209-005300-launch-a-new-ai-note-taking-app.md
```

---

## ⚙️ Configuration

### Change the team — `config/agents.yaml`

Every agent is one block in `config/agents.yaml`. Change the mission, responsibilities, decision style, KPIs or `system_prompt` and restart — no code changes.

```yaml
agents:
  - key: ceo
    name: Ava
    role: CEO
    mission: "Set the company strategy, make final decisions..."
    responsibilities:
      - "Define the company vision, strategy and priorities"
    decision_style: "Decisive and outcome-focused..."
    kpis:
      - "Decision speed (days from question to decision)"
    system_prompt: "You are Ava, the CEO of an AI agent company..."
```

### Add a new agent

1. Add a block to `config/agents.yaml` with a unique `key`, e.g. `legal_counsel`.
2. Give it a `name`, `role`, `mission`, `responsibilities`, `decision_style`, `kpis` and `system_prompt`.
3. (Optional) Add keywords for it in `_TASK_KEYWORDS` in `src/company.py` so `run` and `chat` route relevant tasks to it, and add its key to `ROUND_ORDER` in `src/brainstorm.py` if it should speak in brainstorms.
4. Run `python main.py --list-agents` to check it appears, then `python main.py brainstorm --topic "Test" --rounds 1`.

### Use a real LLM

Demo mode is the default and needs nothing. To use a real model:

```bash
cp .env.example .env
# Edit .env and add your key
```

| Provider | What to set | Command |
|---|---|---|
| OpenAI | `OPENAI_API_KEY` (and optionally `OPENAI_MODEL`, default `gpt-4o-mini`) | `python main.py brainstorm --topic "..." --provider openai` |
| Anthropic | `ANTHROPIC_API_KEY` (optionally `ANTHROPIC_MODEL`) | `... --provider anthropic` |
| Ollama (local) | Run Ollama, optionally `OLLAMA_HOST` / `OLLAMA_MODEL` (default `llama3.1`) | `... --provider ollama` |
| Demo | Nothing | `... --provider mock` or `--demo` |

Keys stay in your local `.env` (which is git-ignored) and are never printed or committed.

---

## 🧪 Tests

No API key, no network — the tests use the mock provider.

```bash
python -m pytest tests/ -q
# or, without pytest:
python -m unittest discover -s tests -v
python -m py_compile main.py src/*.py tests/*.py
```

The tests check that all 8 agents load with missions, KPIs and system prompts, that mock replies are role-specific, that task routing picks the right agents, and that a 2-round brainstorm produces a transcript containing every agent.

---

## 🗺️ Roadmap

- [ ] **Agent memory** — each agent remembers past brainstorms and decisions
- [ ] **More providers** — Gemini, Mistral, local models via llama.cpp
- [ ] **Web UI** — the shared chat as a small web app, with live brainstorming
- [ ] **Tools for agents** — let Kai run tests, let Nora read a real spreadsheet, let Iris query a database
- [ ] **Async brainstorms** — agents discuss in parallel and the CEO merges the results
- [ ] **Meeting mode** — scheduled stand-ups: each agent reports status, blockers and next steps

Ideas welcome — open an issue or a pull request (see [CONTRIBUTING.md](CONTRIBUTING.md)).

---

## ❓ FAQ

**Do I need an API key?**
No. The default `mock` provider generates sensible, role-specific replies with no key and no network. Add a key only if you want a real LLM.

**Are the agents "real" AI?**
In demo mode they are deterministic, role-specific templates built from each agent's definition — good enough to try the flow, see the structure and test ideas. With `--provider openai` (or anthropic/ollama) the same agents, prompts and flow drive a real model.

**Can the agents actually write code or spend money?**
Not yet. This version is a discussion and planning company: the agents plan, decide and write. Tool use (running code, reading files, calling APIs) is on the roadmap.

**How do I add a 9th agent?**
Add a block to `config/agents.yaml` — see "Add a new agent" above. No Python changes are needed for the agent to appear in `--list-agents`, `chat` and `run`.

**Where are transcripts saved?**
In `transcripts/`, as Markdown, named `<timestamp>-<topic>.md`. They are git-ignored by default.

**Does it work on Windows / macOS / Linux?**
Yes — Python 3.10+ and the standard library do the heavy lifting. The only dependencies are `pyyaml` and `python-dotenv`.

---

## 📄 License

MIT — see [LICENSE](LICENSE). Use it, fork it, build your own company on top of it.
