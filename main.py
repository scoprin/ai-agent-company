#!/usr/bin/env python3
"""AI Agent Company — entry point.

Usage:
    python main.py brainstorm --topic "Launch a new AI note-taking app" --rounds 3
    python main.py chat
    python main.py run --task "Plan our Q1 product launch"
    python main.py --list-agents

No API key is needed: the default provider is mock (demo mode).
See README.md for the full guide.
"""

import sys
from pathlib import Path

# Make `src` importable when running from the project root.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
