"""Static AST verification that app/outbound.py imports zero network/HTTP libraries."""

import ast
from pathlib import Path


FORBIDDEN_MODULES = {
    "httpx",
    "requests",
    "urllib",
    "aiohttp",
    "socket",
    "smtplib",
    "http",
}


def test_outbound_module_has_no_network_imports() -> None:
    outbound_path = Path(__file__).resolve().parent.parent / "app" / "outbound.py"
    tree = ast.parse(outbound_path.read_text(encoding="utf-8"))

    found_imports: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found_imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            found_imports.add(node.module.split(".")[0])

    overlap = found_imports.intersection(FORBIDDEN_MODULES)
    assert not overlap, f"Forbidden network imports found in outbound.py: {overlap}"
