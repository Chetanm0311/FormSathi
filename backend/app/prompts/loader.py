"""Prompt loader: prompts live as Markdown files next to this module, not inside Python code.

    from app.prompts import load_prompt
    system = load_prompt("chat_assistant/core.md", language="English", task=task)

Why files: prompts are product text. They can be reviewed, diffed and changed without
touching agent code, and shared parts (like the safety guardrails) are written once.

Two features, both deliberately tiny:

  * Includes:   <!-- include: shared/guardrails.md -->   is replaced by that file's text.
  * Variables:  {name}   is replaced by the value passed to load_prompt(). Substitution is a
                single pass, so a value that itself contains "{something}" (say, text a user
                typed) is never treated as another placeholder.

A placeholder with no value raises PromptError instead of silently reaching the model.
"""

import re
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent

_INCLUDE = re.compile(r"<!--\s*include:\s*([\w./-]+\.md)\s*-->")
_PLACEHOLDER = re.compile(r"\{([a-z_][a-z0-9_]*)\}")


class PromptError(RuntimeError):
    """A prompt file is missing, outside the prompts folder, or has an unfilled placeholder."""


def _read(rel_path: str) -> str:
    path = (PROMPTS_DIR / rel_path).resolve()
    if PROMPTS_DIR not in path.parents or path.suffix != ".md":
        raise PromptError(f"Not a prompt file inside app/prompts: {rel_path}")
    if not path.is_file():
        raise PromptError(f"Prompt file not found: {rel_path}")
    return path.read_text(encoding="utf-8")


def _expand(rel_path: str, stack: tuple[str, ...]) -> str:
    if rel_path in stack:
        raise PromptError(f"Circular include: {' -> '.join(stack + (rel_path,))}")
    text = _read(rel_path)
    return _INCLUDE.sub(lambda m: _expand(m.group(1), stack + (rel_path,)).strip(), text)


def load_prompt(rel_path: str, **variables: object) -> str:
    """Read a prompt, expand its includes, fill in its variables."""
    text = _expand(rel_path, ())
    missing: set[str] = set()

    def fill(match: re.Match) -> str:
        key = match.group(1)
        if key in variables:
            return str(variables[key])
        missing.add(key)
        return match.group(0)

    rendered = _PLACEHOLDER.sub(fill, text)
    if missing:
        raise PromptError(f"{rel_path} needs values for: {', '.join(sorted(missing))}")
    return rendered.strip()
