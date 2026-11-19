"""Guards the design rule that validators stay deterministic.

Anything in app/validation must be a pure function of its inputs. If one of these files ever
imports an LLM client, the database, OCR, the web framework, or the agents, a "validation"
could start depending on a model's mood or on I/O, and this test fails.
"""

import ast
from pathlib import Path

import app.validation

VALIDATION_DIR = Path(app.validation.__file__).parent

# Top-level modules (or app sub-packages) a validator must never import.
FORBIDDEN = {
    # LLM clients / frameworks
    "langchain", "langchain_core", "langchain_community", "langchain_ollama",
    "langchain_openai", "langchain_anthropic", "langchain_aws", "langgraph",
    "openai", "anthropic", "ollama", "boto3", "botocore",
    # I/O: database, web, network, OCR
    "sqlalchemy", "asyncpg", "psycopg2", "fastapi", "starlette", "httpx", "requests",
    "paddleocr", "paddle",
    # Our own non-deterministic layers
    "app.agents", "app.llm", "app.core.llm", "app.services", "app.db", "app.models",
    "app.api", "app.storage",
}


def _imported_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def _is_forbidden(module: str) -> bool:
    return any(module == bad or module.startswith(bad + ".") for bad in FORBIDDEN)


EXPECTED_MODULES = {
    "admin_checks.py",
    "checklist.py",
    "chat_input.py",
    "eligibility.py",
    "form_mapping.py",
    "identity.py",
    "models.py",
    "rules.py",
    "service_detection.py",
}


def test_validation_modules_exist():
    present = {p.name for p in VALIDATION_DIR.glob("*.py")}
    assert EXPECTED_MODULES <= present


def test_validation_package_imports_nothing_non_deterministic():
    offenders = {}
    for path in VALIDATION_DIR.glob("*.py"):
        bad = sorted(m for m in _imported_modules(path) if _is_forbidden(m))
        if bad:
            offenders[path.name] = bad
    assert not offenders, f"Validators must stay deterministic, but these import: {offenders}"


def test_guard_actually_detects_a_forbidden_import(tmp_path):
    """Make sure the check above isn't vacuous."""
    sample = tmp_path / "bad.py"
    sample.write_text("from langchain_core.messages import HumanMessage\nimport app.agents.x\n")
    bad = sorted(m for m in _imported_modules(sample) if _is_forbidden(m))
    assert bad == ["app.agents.x", "langchain_core.messages"]
