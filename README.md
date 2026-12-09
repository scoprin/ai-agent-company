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
| 🔧 **Real tools** | Agents call sandboxed tools — filesystem, Python REPL, calculator, web fetch/search — with per-role permissions |
| 🗂️ **Blackboard memory** | Shared state (decisions, artifacts, budgets) that outlives one chat; the CEO/PM can summarise all deliverables |
| ✅ **Approval loop** | A Worker proposes an artifact, a Reviewer checks it against acceptance criteria, it is revised (max 3 rounds) and only then committed |
| 🔌 **Pluggable LLM** | `mock` (default, free), `openai`, `anthropic`, `ollama` — swap with one flag |
| ✏️ **Editable team** | Every agent lives in `config/agents.yaml` — change a role or add an agent without touching code |
| ✅ **Tested** | 75 unit tests run with no API key and no network |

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

# Let agents use their tools while working (calculator, files, web)
python main.py run --task "Check the launch budget" --tools

# Run a Worker -> Reviewer approval loop for a budget artifact
python main.py workflow --task "Write a launch budget" --kind budget --title "Launch budget" --worker finance_officer --reviewer ceo

# Produce one approved artifact end-to-end (saved to workspace/ + blackboard)
python main.py artifact --kind spec --title "Launch spec" --task "Write the launch spec"
python main.py artifact --kind code --title "Launch checklist" --task "Write the launch checklist code"

# List tools, or call one directly (permission-checked, as Kai)
python main.py tools --list
python main.py tools --call calculator --args '{"expression": "1200 + 350"}'
python main.py tools --call calculator --args '{"expression": "1200 + 350"}' --as-agent finance_officer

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
    CLI --> Company[src/company.py<br/>Company: team + routing + tools]
    CLI --> Brainstorm[src/brainstorm.py<br/>BrainstormSession]
    CLI --> Chat[src/chat.py<br/>InteractiveChat]
    CLI --> Workflow[src/workflow.py<br/>ApprovalLoop: Worker → Reviewer]
    Company --> Agents[src/agents.py<br/>Agent definitions + tool permissions]
    Agents --> Config[config/agents.yaml<br/>8 roles + tools per role]
    Company --> Tools[src/tools.py<br/>filesystem · python_repl · calculator · web_fetch · web_search]
    Tools --> Sandbox[workspace/<br/>sandboxed scratchpad]
    Company --> Board[src/memory.py<br/>Blackboard: decisions · artifacts · budgets]
    Board --> Persist[workspace/blackboard.json<br/>persisted shared state]
    Workflow --> Board
    Brainstorm --> Board
    Chat --> Board
    Workflow --> Sandbox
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
| `src/cli.py` | Argument parsing: `brainstorm`, `chat`, `run`, `workflow`, `artifact`, `tools`, `--list-agents`, `--provider`, `--demo`, `--workspace` |
| `src/company.py` | `Company`: holds the agents, the provider, the Blackboard and the ToolRegistry; routes tasks, enforces tool permissions, summarises deliverables |
| `src/agents.py` | `Agent` model (incl. `tools` + `tool_policy`) and `load_agents()` — reads `config/agents.yaml` |
| `src/tools.py` | `Tool` interface (schema validation), `FileSystemTool`, `PythonReplTool`, `CalculatorTool`, `WebFetchTool`, `WebSearchTool`, tool-call parsing and `run_tool_loop` |
| `src/memory.py` | `Blackboard` (shared state), `WorkingMemory` (short-term, last 20 messages), artifact storage with JSON persistence, `summarize_deliverables` |
| `src/workflow.py` | `ApprovalLoop`: Worker proposes → Reviewer checks acceptance criteria → revise (max 3) → commit to the Blackboard; `run_workflow` for the CLI |
| `src/brainstorm.py` | `BrainstormSession`: round-robin discussion, CEO moderation, Markdown transcript — every turn is also posted to the Blackboard |
| `src/chat.py` | `InteractiveChat` and `answer_once()`: shared chat with the whole team — messages and decisions go to the Blackboard |
| `src/llm.py` | `get_provider()`: `mock`, `openai`, `anthropic`, `ollama` — all HTTP via the standard library |
| `config/agents.yaml` | The team. Edit this to change the company — no code changes needed |

**Dependencies:** Python 3.10+, only `pyyaml` and `python-dotenv` (both optional at runtime in demo mode — `python-dotenv` is only used to load `.env` if installed, and the mock provider needs no network at all). The tool engine, blackboard and workflow use only the standard library.

---

## 🔧 Tool Execution

Agents are no longer just talkers: they can call tools, and the
results feed back into their context loop.

| Tool | What it does | Who may use it |
|---|---|---|
| `filesystem` | Read / write / list files inside the sandboxed `workspace/` directory (`..` escapes and absolute paths outside it are rejected) | Kai, Ava, Milo, Lena, Leo, Iris, Nora |
| `python_repl` | Evaluate a small Python snippet in a restricted namespace (no `os`/`sys`/`subprocess`, no `open`/`eval`/`exec`, 2 s limit) | Kai, Iris |
| `calculator` | Safe arithmetic (AST-parsed, never `eval`) — budgets, totals, margins | Nora, Kai, Ava, Milo, Iris |
| `web_fetch` | Fetch a URL (stdlib only, 5 s timeout, 200 KB cap); returns a deterministic mock result offline instead of crashing | Kai, Ava, Milo, Lena, Leo, Iris |
| `web_search` | Deterministic mock web search (DuckDuckGo-style, offline, no key) | Ava, Milo, Lena, Leo, Iris, Kai |

Permissions live in `config/agents.yaml` (`tools: [...]` per agent,
plus a `tool_policy` note). Sofia (HR) deliberately has **no tools**:
people decisions are made by conversation. Calling a tool you are not
allowed to use returns a clear error instead of running.

An agent requests a tool call in its output like this:

```
[TOOL: calculator {"expression": "1200 + 350"}]
```

or in a fenced block:

    ```tool
    {"tool": "calculator", "args": {"expression": "1200 + 350"}}
    ```

`run_tool_loop` (in `src/tools.py`) parses the call, executes it,
and feeds the result back to the agent for up to 5 steps. Try it:

```bash
python main.py run --task "Check the launch budget" --tools
python main.py tools --call python_repl --args '{"code": "sum([120, 350, 80])"}' --as-agent software_engineer
```

> **Sandbox limits.** The Python REPL is a *light* sandbox for demo
> code, not a security boundary for untrusted code: it blocks
> dangerous imports and builtins and caps time/output, but it runs in
> the same process. Do not feed it code you would not run yourself.
> The filesystem tool can only touch `workspace/`; the web tools never
> execute downloaded code.

---

## 🗂️ Blackboard — Shared Memory

Instead of concatenating the whole conversation into every prompt,
the company shares one **Blackboard** (`src/memory.py`):

* **Short-term Working Memory** — the current task, the current
  round, and the last 20 messages.
* **Long-term Key-Value artifact storage** — approved specs, code
  snippets and budgets, stored by key and persisted to
  `workspace/blackboard.json`.
* **Sections** — `task`, `decisions`, `artifacts`, `budgets`,
  `notes`, `messages`. Every brainstorm turn, chat reply and
  approved artifact is posted there.

The CEO (Ava) and the Project Manager (Milo) can read the entire
blackboard and summarise what the company has delivered:

```bash
python main.py run --task "Plan our Q1 product launch and budget"
python main.py workflow --task "Write a launch budget" --kind budget --title "Launch budget" --worker finance_officer --reviewer ceo
# the workflow output ends with a deliverables summary from the blackboard
```

```python
from src.company import Company
company = Company(provider="mock")
company.run_task("Plan the launch")
print(company.summarize_deliverables("ceo"))  # only ceo / project_manager may do this
board = company.blackboard
board.save()  # -> workspace/blackboard.json
```

---

## ✅ Approval Loop — Structured Decisions

When the company has to *produce* something, it does not just chat
about it. `src/workflow.py` runs an **Approval Loop**:

1. **Worker** proposes an artifact (e.g. Kai writes code, Nora
   writes a budget, Lena writes a spec).
2. **Reviewer** evaluates it against predefined acceptance criteria
   and returns Pass/Fail + critique + suggestions.
3. **Rejected?** The artifact goes back to the Worker with the
   feedback — at most 3 iterations, then it is marked
   `needs-human-review`.
4. **Approved?** The artifact is committed to the Blackboard and
   saved as a file under `workspace/`.

Acceptance criteria per artifact kind:

| Kind | Criteria |
|---|---|
| `code` | Has tests · No secrets embedded · Readable / structured |
| `budget` | Totals add up · Within the stated limit · Costs cite a source/owner |
| `spec` | Clear and structured · Success is measurable · Scope is stated |

```bash
# Budget: Nora (Finance) proposes, Ava (CEO) reviews
python main.py workflow --task "Write a launch budget" --kind budget --title "Launch budget" --worker finance_officer --reviewer ceo

# Spec: Lena proposes, Iris reviews
python main.py artifact --kind spec --title "Launch spec" --task "Write the launch spec" --worker product_manager --reviewer data_analyst

# Code: Kai proposes, Iris reviews
python main.py artifact --kind code --title "Launch checklist" --task "Write the launch checklist code"
```

Example output (budget, approved in 1 iteration):

```
Workflow result: approved after 1 iteration(s)
  Iteration 1 (v1): PASS
    ✓ totals_add_up: line items sum to $550.00, stated Total is $550.00
    ✓ within_limit: total $550.00 vs limit $2000.00
    ✓ sources_cited: costs cite a source/owner

Approved artifact: Launch budget (v1)
Saved to: workspace/launch-budget.md
Committed to blackboard as: launch-budget
```

See a full worked example with the review trail:
[`examples/artifact_example.md`](examples/artifact_example.md) and
[`examples/workflow_example.md`](examples/workflow_example.md).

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

75 tests, all with no API key and no network:

* `tests/test_agents.py` (11) — agents load, mock replies are role-specific, routing, brainstorm transcripts.
* `tests/test_tools.py` — tool schema validation, filesystem sandbox escapes, Python REPL safety (blocked imports), calculator correctness, web mock fallbacks, tool-call parsing, per-agent permissions, the tool loop.
* `tests/test_memory.py` — blackboard post/get/summary, bounded working memory, artifact storage and JSON persistence, CEO/PM-only deliverables summary.
* `tests/test_workflow.py` — reviewer criteria (code/budget/spec), Pass, Fail → retry → Pass, Fail × 3 → needs-human-review, end-to-end workflow runs that save an artifact and commit it to the blackboard.

---

## 🗺️ Roadmap

- [x] **Agent memory** — Blackboard with short-term working memory and persisted long-term artifacts
- [x] **Tools for agents** — sandboxed filesystem, Python REPL, calculator, web fetch/search, with per-role permissions
- [x] **Approval loop** — Worker → Reviewer with acceptance criteria, max 3 iterations, blackboard commit
- [ ] **More providers** — Gemini, Mistral, local models via llama.cpp
- [ ] **Web UI** — the shared chat as a small web app, with live brainstorming
- [ ] **More tools for agents** — let Kai run tests, let Nora read a real spreadsheet, let Iris query a database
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
They can now write and check things with tools: Kai can write files
and run code in the sandbox, Nora can calculate budgets, and any
artifact they produce must pass a Reviewer before it is committed.
They cannot spend real money or run code outside the sandbox.

**Where do approved artifacts live?**
As files under `workspace/` (e.g. `workspace/launch-budget.md`) and
as long-term entries in the blackboard (`workspace/blackboard.json`).
Generated files are git-ignored by default; commit them deliberately
if you want them in the repo.

**How do I add a 9th agent?**
Add a block to `config/agents.yaml` — see "Add a new agent" above. No Python changes are needed for the agent to appear in `--list-agents`, `chat` and `run`.

**Where are transcripts saved?**
In `transcripts/`, as Markdown, named `<timestamp>-<topic>.md`. They are git-ignored by default.

**Does it work on Windows / macOS / Linux?**
Yes — Python 3.10+ and the standard library do the heavy lifting. The only dependencies are `pyyaml` and `python-dotenv`.

---

## 📄 License

MIT — see [LICENSE](LICENSE). Use it, fork it, build your own company on top of it.
