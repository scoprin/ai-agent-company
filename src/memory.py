"""Shared Memory & Blackboard Architecture.

The company no longer passes a growing blob of concatenated text
between agents. Instead, every agent posts to one shared
:class:`Blackboard`, and reads from it:

* **Short-term Working Memory** — the current task, the current
  round, and the last 20 messages. Bounded, in-memory, and rebuilt
  for every session.
* **Long-term Key-Value artifact storage** — approved specifications,
  code snippets, budgets and other deliverables, stored by key and
  persisted to JSON (default ``workspace/blackboard.json``).

The CEO (Ava) and the Project Manager (Milo) can read the whole
blackboard and summarise the deliverables — see
:func:`summarize_deliverables` and
:meth:`src.company.Company.summarize_deliverables`.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path

__all__ = ["Blackboard", "WorkingMemory", "summarize_deliverables"]

SECTIONS = ("task", "decisions", "artifacts", "budgets", "notes", "messages")
# Sections stored as dicts (key -> value) vs lists (append-only log).
_DICT_SECTIONS = {"task", "artifacts", "budgets"}
_LIST_SECTIONS = {"decisions", "notes", "messages"}
_MAX_RECENT = 20


class WorkingMemory:
    """Short-term memory: current task, round, and recent messages (bounded)."""

    def __init__(self, task: str = "", max_recent: int = _MAX_RECENT):
        self.task = task
        self.round = 0
        self.max_recent = max_recent
        self.recent: list[dict] = []  # {"agent": str, "text": str, "round": int}

    def set_task(self, task: str) -> None:
        self.task = task

    def set_round(self, round_no: int) -> None:
        self.round = round_no

    def add_message(self, agent: str, text: str, round_no: int = 0) -> None:
        self.recent.append({"agent": agent, "text": text, "round": round_no})
        del self.recent[: -self.max_recent]

    def context_text(self) -> str:
        """The recent discussion as plain text, for prompts."""
        lines = []
        if self.task:
            lines.append(f"Current task: {self.task}")
        for item in self.recent:
            lines.append(f"- {item['agent']}: {item['text']}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        return {"task": self.task, "round": self.round, "recent": list(self.recent)}

    @classmethod
    def from_dict(cls, data: dict) -> "WorkingMemory":
        memory = cls(task=data.get("task", ""), max_recent=_MAX_RECENT)
        memory.round = data.get("round", 0)
        memory.recent = list(data.get("recent", []))[-memory.max_recent:]
        return memory


class Blackboard:
    """Shared state for the whole company.

    Sections::

        task       dict   current task context, e.g. {"topic": ..., "goal": ...}
        decisions  list   {"agent", "key", "value"} — what was decided
        artifacts  dict   key -> {"content", "metadata", "status"}
        budgets    dict   key -> {"content", "metadata"} (budgets are artifacts too)
        notes      list   {"agent", "key", "value"} — open notes / risks
        messages   list   {"agent", "text", "round"} — the shared discussion log
    """

    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.working = WorkingMemory()
        self._data: dict = {name: ({} if name in _DICT_SECTIONS else []) for name in SECTIONS}

    # -- posting / reading -------------------------------------------------

    def post(self, agent: str, kind: str, key: str, value) -> None:
        """Post ``value`` under ``key`` in section ``kind``.

        ``kind`` must be one of :data:`SECTIONS`. Dict sections
        overwrite the key; list sections append an entry. Every post
        is also recorded in short-term working memory when it is a
        message, decision or note.
        """
        if kind not in SECTIONS:
            raise ValueError(f"Blackboard: unknown section '{kind}'. Use one of {SECTIONS}")
        if kind in _DICT_SECTIONS:
            self._data[kind][key] = value
        else:
            self._data[kind].append({"agent": agent, "key": key, "value": value})
        if kind in ("messages", "decisions", "notes"):
            self.working.add_message(agent, f"[{kind}] {key}: {value}", self.working.round)

    def get(self, key: str, default=None):
        """Look up ``key`` across artifacts, budgets, task, then list sections."""
        for section in ("artifacts", "budgets", "task"):
            if key in self._data[section]:
                return self._data[section][key]
        for section in ("decisions", "notes", "messages"):
            for entry in reversed(self._data[section]):
                if entry["key"] == key:
                    return entry["value"]
        return default

    def list_all(self) -> dict:
        """A deep copy of the whole blackboard."""
        return copy.deepcopy(self._data)

    def snapshot(self) -> dict:
        """A compact summary: section sizes plus the working memory state."""
        return {
            "sections": {
                name: (len(value) if isinstance(value, (dict, list)) else 0)
                for name, value in self._data.items()
            },
            "task": self.working.task,
            "round": self.working.round,
            "recent_messages": len(self.working.recent),
        }

    def summary(self) -> str:
        """A one-page human-readable summary of the whole blackboard."""
        lines = ["Blackboard summary:"]
        task = self._data["task"]
        if task:
            lines.append(f"Task: {json.dumps(task)}")
        if self._data["decisions"]:
            lines.append("Decisions:")
            for entry in self._data["decisions"]:
                lines.append(f"  - {entry['agent']}: {entry['key']} — {entry['value']}")
        if self._data["artifacts"]:
            lines.append("Artifacts:")
            for key, artifact in self._data["artifacts"].items():
                status = artifact.get("status", "") if isinstance(artifact, dict) else ""
                lines.append(f"  - {key} [{status}]")
        if self._data["budgets"]:
            lines.append("Budgets:")
            for key in self._data["budgets"]:
                lines.append(f"  - {key}")
        if self._data["notes"]:
            lines.append("Notes:")
            for entry in self._data["notes"]:
                lines.append(f"  - {entry['agent']}: {entry['key']} — {entry['value']}")
        return "\n".join(lines)

    # -- long-term artifacts ------------------------------------------------

    def put_artifact(self, key: str, content: str, metadata: dict | None = None,
                     status: str = "approved") -> dict:
        """Store an approved artifact (spec, code snippet, budget, ...)."""
        artifact = {
            "content": content,
            "metadata": metadata or {},
            "status": status,
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
        self._data["artifacts"][key] = artifact
        return artifact

    def get_artifact(self, key: str) -> dict | None:
        artifact = self._data["artifacts"].get(key)
        return copy.deepcopy(artifact) if artifact is not None else None

    def list_artifacts(self) -> dict:
        return copy.deepcopy(self._data["artifacts"])

    def put_budget(self, key: str, content: str, metadata: dict | None = None) -> dict:
        budget = {
            "content": content,
            "metadata": metadata or {},
            "saved_at": datetime.now().isoformat(timespec="seconds"),
        }
        self._data["budgets"][key] = budget
        return budget

    # -- persistence --------------------------------------------------------

    def save(self, path: str | Path | None = None) -> Path:
        """Persist the blackboard (sections + working memory) as JSON."""
        target = Path(path) if path else self.path
        if target is None:
            raise ValueError("Blackboard.save: no path given and no default path set")
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {"sections": self._data, "working": self.working.to_dict()}
        target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        self.path = target
        return target

    @classmethod
    def load(cls, path: str | Path) -> "Blackboard":
        """Load a blackboard previously saved with :meth:`save`."""
        target = Path(path)
        if not target.exists():
            raise FileNotFoundError(f"Blackboard file not found: {target}")
        payload = json.loads(target.read_text(encoding="utf-8"))
        board = cls(path=target)
        sections = payload.get("sections", {})
        for name in SECTIONS:
            if name in sections:
                board._data[name] = sections[name]
        if "working" in payload:
            board.working = WorkingMemory.from_dict(payload["working"])
        return board

    def load_or_new(self, path: str | Path | None = None) -> "Blackboard":
        """Load from ``path`` if it exists, otherwise keep this (empty) board."""
        target = Path(path) if path else self.path
        if target is not None and target.exists():
            loaded = self.load(target)
            self._data, self.working, self.path = loaded._data, loaded.working, loaded.path
        return self


def summarize_deliverables(board: Blackboard, agent=None) -> str:
    """Summarise everything the company has delivered, from the blackboard.

    Intended for the CEO (Ava) and the Project Manager (Milo), who can
    read the entire blackboard. ``agent`` is optional; when given, only
    ``ceo`` and ``project_manager`` may call it — anyone else gets a
    clear error (see :meth:`src.company.Company.summarize_deliverables`).
    """
    if agent is not None and getattr(agent, "key", None) not in ("ceo", "project_manager"):
        raise PermissionError(
            f"Only the CEO or Project Manager may summarise the whole blackboard "
            f"(got {getattr(agent, 'name', agent)})."
        )
    lines = ["Deliverables summary:"]
    artifacts = board.list_artifacts()
    if artifacts:
        lines.append("Approved artifacts:")
        for key, artifact in artifacts.items():
            title = artifact.get("metadata", {}).get("title", key)
            lines.append(f"  - {title} [{key}] — {artifact.get('status', 'approved')}")
    else:
        lines.append("Approved artifacts: none yet.")
    decisions = board.list_all()["decisions"]
    if decisions:
        lines.append("Decisions:")
        for entry in decisions:
            lines.append(f"  - {entry['agent']}: {entry['value']}")
    budgets = board.list_all()["budgets"]
    if budgets:
        lines.append("Budgets:")
        for key in budgets:
            lines.append(f"  - {key}")
    notes = board.list_all()["notes"]
    if notes:
        lines.append("Open notes / risks:")
        for entry in notes:
            lines.append(f"  - {entry['agent']}: {entry['value']}")
    return "\n".join(lines)
