"""Tests for the Tool Execution Engine (src/tools.py).

No API key, no network: web tests use unreachable/local addresses
and the deterministic mock fallbacks.
"""

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.agents import load_agents  # noqa: E402
from src.company import Company  # noqa: E402
from src.llm import MockProvider  # noqa: E402
from src.tools import (  # noqa: E402
    CalculatorTool,
    FileSystemTool,
    PythonReplTool,
    ToolRegistry,
    WebFetchTool,
    WebSearchTool,
    default_registry,
    parse_tool_calls,
    run_tool_loop,
)


def _company(tmp):
    return Company(provider="mock", workspace=str(Path(tmp) / "workspace"))


class TestToolSchema(unittest.TestCase):
    def test_valid_args_pass_validation(self):
        tool = CalculatorTool()
        self.assertEqual(tool.validate({"expression": "2 + 3"}), {"expression": "2 + 3"})

    def test_missing_required_arg_raises(self):
        with self.assertRaises(ValueError):
            CalculatorTool().validate({})

    def test_wrong_type_raises(self):
        with self.assertRaises(ValueError):
            WebSearchTool().validate({"query": "x", "max_results": "three"})

    def test_unknown_arg_raises(self):
        with self.assertRaises(ValueError):
            CalculatorTool().validate({"expression": "1", "surprise": True})

    def test_enum_value_rejected(self):
        with self.assertRaises(ValueError):
            FileSystemTool().validate({"operation": "delete", "path": "x.txt"})

    def test_run_returns_error_dict_instead_of_raising(self):
        result = CalculatorTool().run({})
        self.assertFalse(result["ok"])
        self.assertIn("expression", result["error"])


class TestFileSystemTool(unittest.TestCase):
    def test_write_read_list_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = FileSystemTool(Path(tmp) / "ws")
            self.assertTrue(tool.run({"operation": "write", "path": "notes/a.txt", "content": "hello"})["ok"])
            read = tool.run({"operation": "read", "path": "notes/a.txt"})
            self.assertTrue(read["ok"])
            self.assertEqual(read["result"]["content"], "hello")
            listing = tool.run({"operation": "list", "path": "."})
            self.assertIn("notes", listing["result"]["entries"])

    def test_dotdot_escape_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = FileSystemTool(Path(tmp) / "ws")
            for bad in ("../escape.txt", "../../etc/passwd", "a/../../escape.txt"):
                result = tool.run({"operation": "write", "path": bad, "content": "x"})
                self.assertFalse(result["ok"], bad)
                self.assertIn("escapes", result["error"])

    def test_absolute_path_outside_workspace_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = FileSystemTool(Path(tmp) / "ws")
            result = tool.run({"operation": "read", "path": "/etc/passwd"})
            self.assertFalse(result["ok"])

    def test_read_missing_file_is_error_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = FileSystemTool(Path(tmp) / "ws")
            self.assertFalse(tool.run({"operation": "read", "path": "nope.txt"})["ok"])


class TestPythonReplTool(unittest.TestCase):
    def test_expression_value(self):
        result = PythonReplTool().run({"code": "2 + 3 * 4"})
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["result"]["value"], "14")

    def test_statements_and_stdout(self):
        result = PythonReplTool().run({"code": "total = 0\nfor i in range(3):\n    total += i\nprint(total)"})
        self.assertTrue(result["ok"], result)
        self.assertIn("3", result["result"]["stdout"])

    def test_blocked_imports(self):
        for code in ("import os", "import sys", "from subprocess import run",
                     "import socket", "__import__('os')", "open('/etc/passwd')",
                     "eval('1+1')", "exec('x=1')"):
            result = PythonReplTool().run({"code": code})
            self.assertFalse(result["ok"], code)
            self.assertIn("blocked", result["error"])

    def test_allowed_math_module(self):
        result = PythonReplTool().run({"code": "math.sqrt(16)"})
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["result"]["value"], "4.0")

    def test_runtime_error_is_reported_not_raised(self):
        result = PythonReplTool().run({"code": "1 / 0"})
        self.assertFalse(result["ok"])
        self.assertIn("ZeroDivisionError", result["error"])


class TestCalculatorTool(unittest.TestCase):
    def test_arithmetic(self):
        cases = {"2 + 3 * 4": 14, "(1000 + 250) * 1.2": 1500.0, "1200 + 350": 1550, "10 / 4": 2.5, "2 ** 3": 8}
        for expr, expected in cases.items():
            result = CalculatorTool().run({"expression": expr})
            self.assertTrue(result["ok"], expr)
            self.assertAlmostEqual(result["result"]["result"], expected)

    def test_rejects_code_not_arithmetic(self):
        for expr in ("import os", "__import__('os')", "open('x')", "1 +", "os.system('id')"):
            self.assertFalse(CalculatorTool().run({"expression": expr})["ok"], expr)

    def test_division_by_zero(self):
        result = CalculatorTool().run({"expression": "1 / 0"})
        self.assertFalse(result["ok"])
        self.assertIn("zero", result["error"])


class TestWebTools(unittest.TestCase):
    def test_web_fetch_unreachable_returns_mock_fallback(self):
        # Nothing listens on port 9; this must not raise or hang long.
        result = WebFetchTool().run({"url": "http://127.0.0.1:9/nope"})
        self.assertIn("mock", str(result.get("result") or result.get("error")))
        self.assertTrue(result["result"]["mock"])

    def test_web_fetch_rejects_non_http(self):
        self.assertFalse(WebFetchTool().run({"url": "ftp://example.com/x"})["ok"])

    def test_web_search_is_deterministic(self):
        tool = WebSearchTool()
        first = tool.run({"query": "note-taking app pricing"})
        second = tool.run({"query": "note-taking app pricing"})
        self.assertTrue(first["ok"])
        self.assertEqual(first, second)
        self.assertTrue(first["result"]["mock"])
        self.assertLessEqual(len(first["result"]["results"]), 3)


class TestRegistryAndParsing(unittest.TestCase):
    def test_registry_lists_all_builtin_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = default_registry(Path(tmp) / "ws")
            self.assertEqual(
                set(registry.names()),
                {"filesystem", "python_repl", "calculator", "web_fetch", "web_search"},
            )

    def test_unknown_tool_raises(self):
        registry = ToolRegistry()
        with self.assertRaises(KeyError):
            registry.get("nope")

    def test_parse_inline_tool_call(self):
        calls = parse_tool_calls('Thinking... [TOOL: calculator {"expression": "2 + 3"}] done.')
        self.assertEqual(calls, [{"tool": "calculator", "args": {"expression": "2 + 3"}}])

    def test_parse_fenced_tool_block(self):
        text = '```tool\n{"tool": "calculator", "args": {"expression": "10 / 2"}}\n```'
        self.assertEqual(parse_tool_calls(text),
                         [{"tool": "calculator", "args": {"expression": "10 / 2"}}])

    def test_parse_malformed_call_is_skipped(self):
        self.assertEqual(parse_tool_calls('[TOOL: calculator {not json]'), [])
        self.assertEqual(parse_tool_calls("just plain text"), [])

    def test_parse_multiple_calls(self):
        text = '[TOOL: calculator {"expression": "1 + 1"}] and [TOOL: web_search {"query": "x"}]'
        self.assertEqual(len(parse_tool_calls(text)), 2)


class TestPermissionsAndToolLoop(unittest.TestCase):
    def test_agent_may_only_use_its_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            kai = company.get("software_engineer")
            sofia = company.get("hr_manager")
            self.assertTrue(company.call_tool(kai, "python_repl", {"code": "1 + 1"})["ok"])
            denied = company.call_tool(sofia, "python_repl", {"code": "1 + 1"})
            self.assertFalse(denied["ok"])
            self.assertIn("not allowed", denied["error"])
            nora = company.get("finance_officer")
            self.assertFalse(company.call_tool(nora, "python_repl", {"code": "1 + 1"})["ok"])
            self.assertTrue(company.call_tool(nora, "calculator", {"expression": "2 + 2"})["ok"])

    def test_unknown_tool_is_error_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            result = company.call_tool(company.get("software_engineer"), "teleporter", {})
            self.assertFalse(result["ok"])

    def test_tool_loop_emits_calculator_call_for_budget_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            nora = company.get("finance_officer")
            result = run_tool_loop(
                nora,
                "Task: Check the launch budget. Use the calculator to verify the total.",
                MockProvider(), registry=company.registry, max_steps=5,
            )
            self.assertTrue(result["tool_calls"], result)
            self.assertEqual(result["tool_calls"][0]["tool"], "calculator")
            self.assertTrue(result["tool_calls"][0]["result"]["ok"])
            self.assertIn("1550", str(result["tool_calls"][0]["result"]["result"]))
            self.assertTrue(result["text"])

    def test_tool_loop_without_a_call_returns_plain_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            company = _company(tmp)
            sofia = company.get("hr_manager")
            result = run_tool_loop(sofia, "Task: How is team morale?", MockProvider(),
                                   registry=company.registry, max_steps=3)
            self.assertEqual(result["tool_calls"], [])
            self.assertTrue(result["text"])

    def test_all_agents_have_a_tool_policy(self):
        for agent in load_agents():
            self.assertTrue(agent.tool_policy, agent.key)
            self.assertIsInstance(agent.tools, list)


if __name__ == "__main__":
    unittest.main()
