"""Validation test for n8n/workflow.json structure and credential hygiene."""

import json
from pathlib import Path


def test_n8n_workflow_is_valid_and_credential_free() -> None:
    wf_path = Path(__file__).resolve().parent.parent / "n8n" / "workflow.json"
    raw = wf_path.read_text(encoding="utf-8")
    data = json.loads(raw)

    assert "nodes" in data and len(data["nodes"]) >= 7
    assert "connections" in data
    node_names = {n["name"] for n in data["nodes"]}
    assert "POST /v1/tickets" in node_names
    assert "IF needs_human" in node_names
    assert "Dead-Letter Error Log" in node_names
    assert "Daily 08:30 CET Digest" in node_names
    assert "AIza" not in raw
