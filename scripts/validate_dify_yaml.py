from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DSL_PATH = ROOT / "dify" / "智能健康生活助手_兼容直导版.yml"

SENSITIVE_PATTERNS = {
    "private IP address": re.compile(
        r"\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|"
        r"192\.168\.\d{1,3}\.\d{1,3}|"
        r"172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b"
    ),
    "localhost binding": re.compile(r"https?://(?:localhost|127\.0\.0\.1)", re.IGNORECASE),
    "RAGFlow API key": re.compile(r"ragflow-[A-Za-z0-9_-]{8,}"),
    "authorization header": re.compile(
        r"authorization.{0,100}(?:bearer|basic)\s+[A-Za-z0-9]",
        re.IGNORECASE | re.DOTALL,
    ),
}


def fail(message: str) -> None:
    print(f"ERROR: {message}")
    raise SystemExit(1)


def main() -> None:
    if not DSL_PATH.exists():
        fail(f"DSL file not found: {DSL_PATH}")

    text = DSL_PATH.read_text(encoding="utf-8")
    for label, pattern in SENSITIVE_PATTERNS.items():
        if pattern.search(text):
            fail(f"possible {label} found")

    data = yaml.safe_load(text)
    if not isinstance(data, dict):
        fail("DSL root must be a mapping")
    if data.get("kind") != "app":
        fail("DSL kind must be 'app'")

    graph = data.get("workflow", {}).get("graph", {})
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    if not nodes or not edges:
        fail("workflow graph must contain nodes and edges")

    node_ids = {str(node.get("id")) for node in nodes}
    if None in node_ids or "None" in node_ids:
        fail("every node must have an id")
    if len(node_ids) != len(nodes):
        fail("node ids must be unique")

    dangling = []
    for edge in edges:
        source = str(edge.get("source"))
        target = str(edge.get("target"))
        if source not in node_ids or target not in node_ids:
            dangling.append(str(edge.get("id", "<unknown>")))
    if dangling:
        fail(f"dangling edges found: {', '.join(dangling)}")

    node_types = {}
    for node in nodes:
        node_type = node.get("data", {}).get("type", "unknown")
        node_types[node_type] = node_types.get(node_type, 0) + 1

    print(f"OK: {DSL_PATH.name}")
    print(f"Nodes: {len(nodes)}")
    print(f"Edges: {len(edges)}")
    print("Node types:")
    for node_type, count in sorted(node_types.items()):
        print(f"  {node_type}: {count}")


if __name__ == "__main__":
    try:
        main()
    except yaml.YAMLError as exc:
        fail(f"invalid YAML: {exc}")
    except UnicodeDecodeError:
        fail("DSL must be UTF-8 encoded")
