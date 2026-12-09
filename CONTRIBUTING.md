# Contributing

Thanks for helping make the AI Agent Company better. Keep it simple:

## How to contribute

1. Fork the repo and create a branch: `git checkout -b my-change`.
2. Make your change. Keep it small and focused.
3. Run the checks (no API key needed):
   ```bash
   python -m py_compile main.py src/*.py tests/*.py
   python -m pytest tests/ -q
   python main.py brainstorm --topic "Test topic" --rounds 2
   ```
4. Open a pull request and describe what changed and why.

## Good first contributions

- Add a new agent in `config/agents.yaml` (see README, "Add a new agent").
- Improve a mock reply template in `src/llm.py`.
- Add a real LLM provider in `src/llm.py` (follow the `OpenAIProvider` pattern).
- Improve the README, examples or tests.

## Style

- All code and docs in English.
- Python 3.10+, standard library first; new dependencies need a good reason.
- Demo mode must keep working with no API key and no network.
- Be kind in reviews. The CEO (Ava) would want that.
