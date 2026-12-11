"""Static guards on the sync-* slash-command scripts.

Each command resolves the session via bin/claude-slack-bridge-session-id.
A silent fallback to "newest jsonl in some project dir" binds an unrelated
session when the resolver misses, so the scripts must fail loudly instead.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

COMMANDS_DIR = Path(__file__).resolve().parent.parent / "plugins" / "slack-bridge" / "commands"
SYNC_COMMANDS = sorted(COMMANDS_DIR.glob("sync-*.md"))
BINDING_COMMANDS = ["sync-on.md", "sync-summary.md"]


def _bash_blocks(path: Path) -> str:
    return "\n".join(re.findall(r"```bash\n(.*?)```", path.read_text(), re.S))


def test_sync_commands_found() -> None:
    assert {p.name for p in SYNC_COMMANDS} >= {
        "sync-on.md", "sync-off.md", "sync-ring.md", "sync-summary.md",
    }


@pytest.mark.parametrize("path", SYNC_COMMANDS, ids=lambda p: p.name)
def test_no_newest_jsonl_fallback(path: Path) -> None:
    script = _bash_blocks(path)
    assert "claude-slack-bridge-session-id" in script
    assert ".claude/projects" not in script, "must not guess the session from project dirs"
    assert not re.search(r"\bls\s+-d?t\b", script), "must not pick the newest file by mtime"


@pytest.mark.parametrize("path", SYNC_COMMANDS, ids=lambda p: p.name)
def test_resolver_failure_exits_nonzero(path: Path) -> None:
    script = _bash_blocks(path)
    guard = re.search(r'if \[ -z "\$SESSION_ID" \]; then\n(.*?)\nfi', script, re.S)
    assert guard, "missing empty-SESSION_ID guard"
    assert "exit 1" in guard.group(1)


@pytest.mark.parametrize("name", BINDING_COMMANDS)
def test_bind_uses_session_recorded_cwd(name: str) -> None:
    script = _bash_blocks(COMMANDS_DIR / name)
    assert "--with-cwd" in script
    assert '\\"cwd\\": \\"$SESSION_CWD\\"' in script
