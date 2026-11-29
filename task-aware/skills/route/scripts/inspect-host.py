"""Report advertised local Codex delegation capabilities without printing prompt contents."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys


def inspect(items, routing):
    roles = re.findall(r"^\| [^|]+ \| (\w+) \| (gpt-[\w.-]+) (\w+) \|$", routing, re.M)
    advertised = {}
    body = []
    for item in items:
        for entry in item.get("tools", []):
            for tool in entry.get("tools", [entry]):
                if tool.get("name") == "spawn_agent":
                    advertised = tool.get("parameters", {}).get("properties", {})
        for part in item.get("content", []):
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                body.append(part["text"])
    catalog = advertised.get("agent_type", {})
    description = catalog.get("description", "")
    registered = set(catalog.get("enum", []))
    registered.update(re.findall(r"^(\w+):\s*\{", description, re.M))
    if "agent_type" in advertised:
        dispatch = "named-role"
    elif {"model", "reasoning_effort"} <= advertised.keys():
        dispatch = "explicit-model-and-effort"
    else:
        dispatch = "parent"
    return {
        "dispatch_interface": dispatch,
        "advertised_role_names": [name for name, _, _ in roles if name in registered],
        "plugin_skill_listed": any("task-aware:route" in text for text in body),
        "managed_policy_in_parent_input": any(routing.strip() in text for text in body),
        "effective_child_permissions": "unverified",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    routing = Path(__file__).resolve().parents[1] / "references/routing.md"
    try:
        process = subprocess.run(["codex", "debug", "prompt-input"], capture_output=True,
                                 check=True, timeout=30, encoding="utf-8")
        report = inspect(json.loads(process.stdout), routing.read_text(encoding="utf-8"))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(f"Codex prompt inspection unavailable ({type(exc).__name__}).")
    print(json.dumps(report, indent=2))
