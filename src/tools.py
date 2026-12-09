"""Tool Execution Engine.

A small, safe, zero-dependency tool layer for the AI Agent Company.

Every tool follows the same contract::

    Tool(name, description, schema)
      .validate(args)   -> raises ValueError on bad input
      .execute(args)    -> {"ok": bool, "result": ..., "error": str | None}

Tools are registered in a :class:`ToolRegistry` and agents may only
call the tools listed for them in ``config/agents.yaml`` — the
:class:`~src.company.Company` enforces that (see ``call_tool``).

Agent output can request a tool call in either of these formats::

    [TOOL: calculator {"expression": "1200 + 350"}]

    ```tool
    {"tool": "calculator", "args": {"expression": "1200 + 350"}}
    ```

:func:`parse_tool_calls` extracts those calls, and
:func:`run_tool_loop` runs the agent -> tool -> agent loop, feeding
tool results back into the agent's context until it answers or runs
out of steps.

Safety notes
------------
* ``FileSystemTool`` only touches files inside a sandboxed workspace
  directory. ``..`` escapes and absolute paths outside it are rejected.
* ``PythonReplTool`` runs snippets in a restricted namespace: no
  imports of ``os``/``sys``/``subprocess``/``socket`` and friends, no
  ``open``/``eval``/``exec``/``__import__``/``input``/``compile``,
  a 2-second alarm on POSIX, and a capped stdout.
* ``CalculatorTool`` never uses ``eval``: it parses the expression
  with ``ast`` and only allows numbers and arithmetic operators.
* ``WebFetchTool`` uses only the standard library, with a timeout and
  a size cap, and returns a deterministic mock result instead of
  crashing when the network is unavailable.
"""

from __future__ import annotations

import ast
import html
import io
import json
import math
import re
import signal
import urllib.error
import urllib.parse
import urllib.request
from contextlib import redirect_stdout
from pathlib import Path

__all__ = [
    "Tool",
    "ToolRegistry",
    "default_registry",
    "register_tool",
    "get_tool",
    "list_tools",
    "parse_tool_calls",
    "run_tool_loop",
    "FileSystemTool",
    "PythonReplTool",
    "CalculatorTool",
    "WebFetchTool",
    "WebSearchTool",
    "TOOL_CALL_FORMAT",
]

TOOL_CALL_FORMAT = '[TOOL: <name> {"arg": "value"}]'


# ---------------------------------------------------------------------------
# Base interface
# ---------------------------------------------------------------------------

_TYPE_NAMES = {
    "string": str,
    "integer": int,
    "number": (int, float),
    "boolean": bool,
    "array": list,
    "object": dict,
}


class Tool:
    """Base Tool interface. Subclass it and implement ``execute``."""

    name: str = "tool"
    description: str = ""
    # JSON-like schema: {"type": "object", "properties": {...}, "required": [...]}
    schema: dict = {"type": "object", "properties": {}, "required": []}

    def validate(self, args: dict) -> dict:
        """Validate ``args`` against :attr:`schema`.

        Returns the args unchanged. Raises :class:`ValueError` on bad input.
        """
        if not isinstance(args, dict):
            raise ValueError(f"Tool '{self.name}' expects an object of arguments, got {type(args).__name__}")
        properties = self.schema.get("properties", {})
        required = self.schema.get("required", [])
        for key in required:
            if key not in args:
                raise ValueError(f"Tool '{self.name}' is missing required argument: '{key}'")
        for key, value in args.items():
            spec = properties.get(key)
            if spec is None:
                raise ValueError(f"Tool '{self.name}' has no argument named '{key}'")
            expected = spec.get("type")
            if expected and expected in _TYPE_NAMES:
                wanted = _TYPE_NAMES[expected]
                # bool is a subclass of int: reject bools where an int is wanted.
                if expected == "integer" and isinstance(value, bool):
                    raise ValueError(f"Tool '{self.name}': argument '{key}' must be an integer")
                if not isinstance(value, wanted):
                    raise ValueError(
                        f"Tool '{self.name}': argument '{key}' must be {expected}, "
                        f"got {type(value).__name__}"
                    )
            if "enum" in spec and value not in spec["enum"]:
                raise ValueError(
                    f"Tool '{self.name}': argument '{key}' must be one of {spec['enum']}, got {value!r}"
                )
            if expected == "integer" and "minimum" in spec and value < spec["minimum"]:
                raise ValueError(f"Tool '{self.name}': argument '{key}' must be >= {spec['minimum']}")
            if expected == "integer" and "maximum" in spec and value > spec["maximum"]:
                raise ValueError(f"Tool '{self.name}': argument '{key}' must be <= {spec['maximum']}")
        return args

    def execute(self, args: dict) -> dict:  # pragma: no cover - subclasses implement
        raise NotImplementedError

    def run(self, args: dict) -> dict:
        """Validate then execute. Never raises for bad input: returns an error dict."""
        try:
            self.validate(args)
        except ValueError as exc:
            return {"ok": False, "result": None, "error": str(exc)}
        try:
            return self.execute(args)
        except Exception as exc:  # noqa: BLE001 - tools must never crash the loop
            return {"ok": False, "result": None, "error": f"{type(exc).__name__}: {exc}"}

    def describe(self) -> str:
        props = ", ".join(self.schema.get("properties", {}))
        return f"{self.name}: {self.description} (args: {props or 'none'})"


def _ok(result) -> dict:
    return {"ok": True, "result": result, "error": None}


def _fail(error: str, result=None) -> dict:
    return {"ok": False, "result": result, "error": error}


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------

class ToolRegistry:
    """A name -> Tool map. ``default_registry()`` holds the built-in tools."""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError:
            raise KeyError(f"Unknown tool: '{name}'") from None

    def has(self, name: str) -> bool:
        return name in self._tools

    def list(self) -> list[Tool]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return sorted(self._tools)


_DEFAULT_REGISTRIES: dict[str, ToolRegistry] = {}


def default_registry(workspace: str | Path = "workspace") -> ToolRegistry:
    """Return the shared registry of built-in tools (sandboxed to ``workspace``).

    One registry is cached per resolved workspace path, so tests and
    CLI runs with different workspaces never share a sandbox.
    """
    key = str(Path(workspace).resolve())
    if key not in _DEFAULT_REGISTRIES:
        registry = ToolRegistry()
        registry.register(FileSystemTool(key))
        registry.register(PythonReplTool())
        registry.register(CalculatorTool())
        registry.register(WebFetchTool())
        registry.register(WebSearchTool())
        _DEFAULT_REGISTRIES[key] = registry
    return _DEFAULT_REGISTRIES[key]


def register_tool(tool: Tool) -> None:
    default_registry().register(tool)


def get_tool(name: str) -> Tool:
    return default_registry().get(name)


def list_tools() -> list[Tool]:
    return default_registry().list()


# ---------------------------------------------------------------------------
# FileSystemTool — sandboxed scratchpad
# ---------------------------------------------------------------------------

class FileSystemTool(Tool):
    """Read / write / list files inside a sandboxed workspace directory.

    Schema::

        {"operation": "read" | "write" | "list",
         "path": "<relative path inside the workspace>",
         "content": "<text to write — required for write>"}
    """

    name = "filesystem"
    description = "Read, write and list files inside the sandboxed workspace directory."
    schema = {
        "type": "object",
        "properties": {
            "operation": {"type": "string", "enum": ["read", "write", "list"]},
            "path": {"type": "string"},
            "content": {"type": "string"},
        },
        "required": ["operation", "path"],
    }

    def __init__(self, workspace: str | Path = "workspace"):
        self.workspace = Path(workspace).resolve()

    def _resolve(self, rel: str) -> Path:
        """Resolve ``rel`` inside the sandbox, rejecting escapes."""
        if not isinstance(rel, str) or not rel:
            raise ValueError("filesystem: 'path' must be a non-empty string")
        candidate = (self.workspace / rel).resolve()
        if candidate != self.workspace and self.workspace not in candidate.parents:
            raise ValueError(f"filesystem: path '{rel}' escapes the workspace '{self.workspace}'")
        return candidate

    def execute(self, args: dict) -> dict:
        operation = args["operation"]
        target = self._resolve(args["path"])
        if operation == "list":
            directory = target if target.is_dir() else self.workspace
            if not directory.is_dir():
                return _fail(f"filesystem: no such directory: {args['path']}")
            names = sorted(p.name for p in directory.iterdir())
            return _ok({"path": args["path"], "entries": names})
        if operation == "read":
            if not target.is_file():
                return _fail(f"filesystem: no such file: {args['path']}")
            if target.stat().st_size > 1_000_000:
                return _fail(f"filesystem: file too large to read: {args['path']}")
            return _ok({"path": args["path"], "content": target.read_text(encoding="utf-8")})
        if operation == "write":
            if "content" not in args:
                return _fail("filesystem: 'content' is required for write")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(args["content"], encoding="utf-8")
            return _ok({"path": args["path"], "bytes": len(args["content"].encode("utf-8"))})
        return _fail(f"filesystem: unknown operation '{operation}'")


# ---------------------------------------------------------------------------
# PythonReplTool — restricted evaluation
# ---------------------------------------------------------------------------

_BANNED_MODULES = {
    "os", "sys", "subprocess", "socket", "pathlib", "shutil", "importlib",
    "inspect", "ctypes", "multiprocessing", "threading", "urllib", "http",
    "requests", "pty", "code", "codeop", "runpy", "pkgutil",
}
_BANNED_NAMES = {
    "open", "eval", "exec", "compile", "__import__", "input", "globals",
    "locals", "vars", "getattr", "setattr", "delattr", "hasattr",
    "breakpoint", "help", "memoryview", "exit", "quit",
}
_SAFE_BUILTINS = {
    "print": print, "len": len, "range": range, "sum": sum, "min": min,
    "max": max, "abs": abs, "sorted": sorted, "reversed": reversed,
    "list": list, "dict": dict, "set": set, "tuple": tuple, "frozenset": frozenset,
    "str": str, "int": int, "float": float, "bool": bool, "round": round,
    "enumerate": enumerate, "zip": zip, "any": any, "all": all,
    "isinstance": isinstance, "type": type,
}
_SAFE_MODULES = {"math": math, "json": json, "statistics": __import__("statistics")}


class PythonReplTool(Tool):
    """Run a small Python snippet in a restricted namespace.

    Blocked: imports of ``os``/``sys``/``subprocess``/``socket`` and
    similar, ``open``/``eval``/``exec``/``__import__``/``input`` and
    other dangerous builtins, attribute access on dunder names.
    Output is capped; a 2-second alarm applies on POSIX systems.
    This is a *light* sandbox for demo code, not a security boundary
    for untrusted code — see the README.
    """

    name = "python_repl"
    description = "Evaluate a small Python snippet in a restricted namespace and return its stdout / value."
    schema = {
        "type": "object",
        "properties": {"code": {"type": "string"}},
        "required": ["code"],
    }

    def _check_ast(self, tree: ast.AST) -> None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name.split(".")[0] in _BANNED_MODULES:
                        raise ValueError(f"python_repl: import of '{alias.name}' is blocked")
            elif isinstance(node, ast.ImportFrom):
                if (node.module or "").split(".")[0] in _BANNED_MODULES:
                    raise ValueError(f"python_repl: import of '{node.module}' is blocked")
            elif isinstance(node, ast.Name) and node.id in _BANNED_NAMES:
                raise ValueError(f"python_repl: use of '{node.id}' is blocked")
            elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
                raise ValueError(f"python_repl: dunder attribute access '{node.attr}' is blocked")

    def execute(self, args: dict) -> dict:
        code = args["code"]
        if len(code) > 5000:
            return _fail("python_repl: code is too long (max 5000 characters)")
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return _fail(f"python_repl: syntax error: {exc}")
        try:
            self._check_ast(tree)
        except ValueError as exc:
            return _fail(str(exc))

        namespace: dict = {"__builtins__": dict(_SAFE_BUILTINS)}
        namespace.update(_SAFE_MODULES)
        buffer = io.StringIO()
        alarm_set = False
        try:
            if hasattr(signal, "SIGALRM"):
                def _handler(signum, frame):  # noqa: ARG001
                    raise TimeoutError("python_repl: execution timed out (2s)")
                old = signal.signal(signal.SIGALRM, _handler)
                signal.alarm(2)
                alarm_set = True
            try:
                with redirect_stdout(buffer):
                    if len(tree.body) == 1 and isinstance(tree.body[0], ast.Expr):
                        value = eval(compile(ast.Expression(tree.body[0].value), "<repl>", "eval"), namespace)  # noqa: S307
                    else:
                        exec(compile(tree, "<repl>", "exec"), namespace)  # noqa: S102
                        value = None
            finally:
                if alarm_set:
                    signal.alarm(0)
                    signal.signal(signal.SIGALRM, old)
        except TimeoutError as exc:
            return _fail(str(exc))
        except Exception as exc:  # noqa: BLE001 - surface the error, don't crash
            return _fail(f"python_repl: {type(exc).__name__}: {exc}")
        stdout = buffer.getvalue()[:5000]
        result: dict = {"stdout": stdout}
        if "value" in locals() and value is not None:
            result["value"] = repr(value)[:2000]
        return _ok(result)


# ---------------------------------------------------------------------------
# CalculatorTool — safe arithmetic (AST, never eval)
# ---------------------------------------------------------------------------

_ALLOWED_BINOPS = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow)
_ALLOWED_UNARYOPS = (ast.USub, ast.UAdd)


class CalculatorTool(Tool):
    """Evaluate an arithmetic expression safely (AST only, no eval)."""

    name = "calculator"
    description = "Safely evaluate an arithmetic expression, e.g. '1200 + 350 * 1.2'. Use it for budgets and totals."
    schema = {
        "type": "object",
        "properties": {"expression": {"type": "string"}},
        "required": ["expression"],
    }

    def _eval(self, node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return self._eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        if isinstance(node, ast.BinOp) and isinstance(node.op, _ALLOWED_BINOPS):
            left, right = self._eval(node.left), self._eval(node.right)
            if isinstance(node.op, ast.Add):
                return left + right
            if isinstance(node.op, ast.Sub):
                return left - right
            if isinstance(node.op, ast.Mult):
                return left * right
            if isinstance(node.op, ast.Div):
                return left / right
            if isinstance(node.op, ast.FloorDiv):
                return left // right
            if isinstance(node.op, ast.Mod):
                return left % right
            if isinstance(node.op, ast.Pow):
                if abs(right) > 100 or abs(left) > 10**6:
                    raise ValueError("calculator: exponent too large")
                return left ** right
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, _ALLOWED_UNARYOPS):
            value = self._eval(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        raise ValueError(f"calculator: unsupported element {type(node).__name__}")

    def execute(self, args: dict) -> dict:
        expression = args["expression"].strip()
        if not expression or len(expression) > 500:
            return _fail("calculator: expression must be 1-500 characters")
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError as exc:
            return _fail(f"calculator: invalid expression: {exc}")
        try:
            result = self._eval(tree)
        except ZeroDivisionError:
            return _fail("calculator: division by zero")
        except (ValueError, OverflowError) as exc:
            return _fail(f"calculator: {exc}")
        if not math.isfinite(result):
            return _fail("calculator: result is not finite")
        return _ok({"expression": expression, "result": result})


# ---------------------------------------------------------------------------
# WebFetchTool + WebSearchTool (mock-friendly, never crashes)
# ---------------------------------------------------------------------------

class WebFetchTool(Tool):
    """Fetch a URL (stdlib only, timeout + size cap).

    On any network error it returns ``ok=False`` with a deterministic
    mock fallback in ``result`` (``mock: True``), so offline/demo runs
    and tests never crash.
    """

    name = "web_fetch"
    description = "Fetch a web page and return its title and a text snippet (stdlib only, 5s timeout, 200KB cap)."
    schema = {
        "type": "object",
        "properties": {"url": {"type": "string"}},
        "required": ["url"],
    }

    def execute(self, args: dict) -> dict:
        url = args["url"]
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            return _fail("web_fetch: url must be http(s) with a host", {"url": url, "mock": True})
        request = urllib.request.Request(url, headers={"User-Agent": "ai-agent-company/2.0"})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                raw = response.read(200_000)
                content_type = response.headers.get_content_type() or ""
        except Exception as exc:  # noqa: BLE001 - offline is an expected demo case
            return _fail(
                f"web_fetch: could not fetch {url}: {exc}",
                {"url": url, "mock": True, "title": "Mock result (offline)",
                 "snippet": f"Network unavailable in this environment. This is a deterministic mock fallback for {url}."},
            )
        try:
            text = raw.decode("utf-8", errors="replace")
        except Exception:
            text = ""
        title_match = re.search(r"<title[^>]*>(.*?)</title>", text, re.IGNORECASE | re.DOTALL)
        title = html.unescape(title_match.group(1).strip())[:200] if title_match else url
        body = re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", text, flags=re.IGNORECASE | re.DOTALL)
        snippet = re.sub(r"\s+", " ", html.unescape(body)).strip()[:2000]
        return _ok({"url": url, "mock": False, "title": title, "snippet": snippet,
                    "content_type": content_type})


_MOCK_SEARCH_INDEX = [
    {"title": "Note-taking apps: capture fast, find instantly", "url": "https://example.com/notes",
     "snippet": "The best note-taking apps win on capture speed and search quality. Users want one place for ideas, meetings and reading notes."},
    {"title": "Pricing a freemium product", "url": "https://example.com/pricing",
     "snippet": "Freemium works when the free tier proves the core value and the paid tier removes a real limit. Track activation before raising prices."},
    {"title": "Launch checklist for a small product", "url": "https://example.com/launch",
     "snippet": "A small launch needs a landing page, a demo, a waitlist and one distribution channel you already own. Ship, measure, iterate."},
    {"title": "Unit economics for startups", "url": "https://example.com/unit-economics",
     "snippet": "If the cost to serve one user is higher than what that user pays, growth makes the problem worse. Know your margin and break-even first."},
]


class WebSearchTool(Tool):
    """Deterministic mock web search (DuckDuckGo-style, offline).

    Returns canned results in demo mode — no network, no API key.
    A real search provider can replace this tool without changing
    the agent interface.
    """

    name = "web_search"
    description = "Search the web (deterministic mock in demo mode) and return titles, URLs and snippets."
    schema = {
        "type": "object",
        "properties": {
            "query": {"type": "string"},
            "max_results": {"type": "integer", "minimum": 1, "maximum": 5},
        },
        "required": ["query"],
    }

    def execute(self, args: dict) -> dict:
        query = args["query"].strip()
        if not query:
            return _fail("web_search: 'query' must not be empty")
        limit = args.get("max_results", 3)
        words = {w.lower() for w in re.findall(r"[a-z0-9]+", query)}
        scored = []
        for item in _MOCK_SEARCH_INDEX:
            haystack = f"{item['title']} {item['snippet']}".lower()
            score = sum(1 for w in words if w in haystack)
            scored.append((score, item))
        scored.sort(key=lambda pair: -pair[0])
        results = [item for _, item in scored[:limit]]
        return _ok({"query": query, "mock": True, "results": results})


# ---------------------------------------------------------------------------
# Parsing tool calls out of agent text
# ---------------------------------------------------------------------------

_TOOL_INLINE_RE = re.compile(
    r"\[TOOL:\s*([A-Za-z0-9_.-]+)\s+(\{.*?\})\s*\]", re.DOTALL
)
_TOOL_FENCE_RE = re.compile(
    r"```tool\s*\n(\{.*?\})\s*```", re.DOTALL | re.IGNORECASE
)


def parse_tool_calls(text: str) -> list[dict]:
    """Extract tool calls from agent output.

    Supported formats::

        [TOOL: calculator {"expression": "2 + 3"}]
        ```tool
        {"tool": "calculator", "args": {"expression": "2 + 3"}}
        ```

    Returns ``[{"tool": name, "args": {...}}, ...]``. Malformed
    calls are skipped (they are not valid JSON); the agent's plain
    text is returned unchanged by callers.
    """
    calls: list[dict] = []
    if not text:
        return calls
    for match in _TOOL_INLINE_RE.finditer(text):
        try:
            args = json.loads(match.group(2))
        except json.JSONDecodeError:
            continue
        if isinstance(args, dict):
            calls.append({"tool": match.group(1), "args": args})
    for match in _TOOL_FENCE_RE.finditer(text):
        try:
            payload = json.loads(match.group(1))
        except json.JSONDecodeError:
            continue
        if isinstance(payload, dict) and "tool" in payload:
            calls.append({"tool": payload["tool"], "args": payload.get("args", {})})
    return calls


# ---------------------------------------------------------------------------
# The agent -> tool -> agent loop
# ---------------------------------------------------------------------------

def run_tool_loop(agent, prompt: str, provider, registry: ToolRegistry | None = None,
                  max_steps: int = 5) -> dict:
    """Let an agent call tools and continue with the results.

    Returns ``{"text": final_text, "tool_calls": [...], "steps": n}``.
    ``tool_calls`` entries hold ``{"tool", "args", "result"}``.
    If the agent never calls a tool, the first reply is the final text.
    """
    registry = registry or default_registry()
    context = prompt
    history: list[dict] = []
    final_text = ""
    # Only offer the agent its own allowed tools.
    allowed = getattr(agent, "tools", None)
    available = [t for t in registry.list() if allowed is None or t.name in allowed]
    for step in range(max_steps):
        tool_names = ", ".join(t.describe() for t in available)
        full_prompt = (
            f"{context}\n\n"
            f"You may call tools in this format: {TOOL_CALL_FORMAT}\n"
            f"Available tools: {tool_names}\n"
            "If you call a tool, put the call on its own line and stop after it."
        )
        final_text = agent.respond(provider, full_prompt)
        calls = parse_tool_calls(final_text)
        if not calls:
            break
        step_results = []
        for call in calls:
            name, args = call["tool"], call["args"]
            # Permission: the agent may only use its allowed tools.
            allowed = getattr(agent, "tools", None)
            base = name.split(".")[0]
            if allowed is not None and name not in allowed and base not in allowed:
                outcome = {"ok": False, "result": None,
                           "error": f"Tool '{name}' is not allowed for {agent.name} ({agent.role}). Allowed: {allowed}"}
            elif not registry.has(name) and not registry.has(base):
                outcome = {"ok": False, "result": None, "error": f"Unknown tool: '{name}'"}
            else:
                tool = registry.get(name) if registry.has(name) else registry.get(base)
                outcome = tool.run(args if isinstance(args, dict) else {})
            entry = {"tool": name, "args": args, "result": outcome}
            history.append(entry)
            step_results.append(f"- {name} {json.dumps(args)} -> {json.dumps(outcome)[:1000]}")
        context = (
            f"{prompt}\n\nTool results so far:\n" + "\n".join(step_results)
            + "\n\nNow give your final answer in 3-5 sentences, using the tool results."
        )
    return {"text": final_text, "tool_calls": history, "steps": len(history)}
