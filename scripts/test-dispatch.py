"""Exercise named-role dispatch through Codex CLI against a deterministic loopback provider.

No model inference. Verify the actual outgoing child request and evidence delivered to the
parent. This covers configuration and transport, not the quality of a model's decisions.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
from threading import Thread
import tomllib
from uuid import uuid4


def message(text):
    return {"type": "message", "role": "assistant", "content": [
        {"type": "output_text", "text": text, "annotations": []}
    ]}


def tool_call(name, args):
    return {"type": "function_call", "namespace": "collaboration", "name": name,
            "call_id": "call_" + uuid4().hex, "arguments": json.dumps(args)}


class RoleProbe:
    def __init__(self, role):
        self.role = role
        self.dispatched = False
        self.child_request = None
        self.received_evidence = False
        self.sent_audit_evidence = False
        self.waits = 0

    def answer(self, request):
        items = request["input"]
        incoming = [i for i in items if i.get("type") == "agent_message"]
        if any(i.get("recipient") == "/root/probe" for i in incoming):
            if self.child_request is None:
                self.child_request = request
            if self.role["name"] == "evidence_auditor":
                if not any("PHASE_TWO_RESULT" in json.dumps(i) for i in incoming):
                    return message("Independent criterion: sample must equal 17.")
                assert "Independent criterion" in json.dumps(items), "lost auditor context on follow-up"
            return message("Fixture evidence: sample equals 17.")
        if not self.dispatched:
            self.dispatched = True
            return tool_call("spawn_agent", {
                "agent_type": self.role["name"], "task_name": "probe", "fork_turns": "none",
                "message": "Check supplied sample=17. Scoped rule (AGENTS.md): include the unit. Do not delegate.",
            })
        if any(i.get("author") == "/root/probe" and "sample equals 17" in json.dumps(i)
               for i in incoming):
            self.received_evidence = True
            return message("Accepted the child evidence.")
        if not self.sent_audit_evidence and any(i.get("author") == "/root/probe"
                                                and "Independent criterion" in json.dumps(i) for i in incoming):
            self.sent_audit_evidence = True
            return tool_call("followup_task", {"target": "probe", "message": "PHASE_TWO_RESULT: observed 17."})
        self.waits += 1
        if self.waits > 3:
            return message("Evidence was not delivered.")
        return tool_call("wait_agent", {"timeout_ms": 10000})


class FixtureHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        item = self.server.probe.answer(req)
        item["id"] = "item_" + uuid4().hex
        response = {"id": "resp_" + uuid4().hex, "object": "response", "model": req["model"],
                    "created_at": 1, "status": "in_progress", "output": []}
        events = [
            {"type": "response.created", "response": response},
            {"type": "response.output_item.added", "output_index": 0, "item": item},
            {"type": "response.output_item.done", "output_index": 0, "item": item},
            {"type": "response.completed", "response": dict(response, status="completed", output=[item])},
        ]
        data = "".join(f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def verify(role, server, project, home):
    probe = RoleProbe(role)
    server.probe = probe
    subprocess.run([
        "codex", "exec", "--strict-config", "--ephemeral", "--skip-git-repo-check",
        "-s", "read-only", "-C", str(project),
        f"ROOT_ONLY_FIXTURE: use the registered {role['name']} agent to read the supplied fixture.",
    ], env={**os.environ, "CODEX_HOME": str(home)}, stdin=subprocess.DEVNULL,
        capture_output=True, check=True, timeout=35)
    req = probe.child_request
    assert req is not None, f"child was not invoked: {role['name']}"
    assert (req["model"], req["reasoning"]["effort"]) == (role["model"], role["model_reasoning_effort"])
    context = json.dumps(req["input"], ensure_ascii=False) + str(req.get("instructions", ""))
    assert role["developer_instructions"].strip().splitlines()[0] in context
    assert "sample=17" in context and "include the unit" in context
    assert "ROOT_ONLY_FIXTURE" not in context, "parent conversation leaked into the fresh task"
    assert probe.received_evidence, "child result did not reach parent"
    assert "project_instruction_fixture" in context, "workspace AGENTS.md missing from child input"
    if role["name"] == "evidence_auditor":
        assert probe.sent_audit_evidence and "PHASE_TWO_RESULT" not in context
    print(f"Project rule visible; {role['name']}: {req['model']} {req['reasoning']['effort']}; child result received")


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler) as server:
        home = Path(tmp) / "home"
        project = Path(tmp) / "project"
        project.mkdir()
        (project / "AGENTS.md").write_text("project_instruction_fixture: record the unit of each sample.\n")
        subprocess.run([str(root / "scripts/install-task-aware-agent.sh"), "--codex-home", str(home),
                        "--set-sol-default"], check=True, stdout=subprocess.DEVNULL)
        config = home / "config.toml"
        config.write_text('model_provider = "fixture"\n' + config.read_text() +
                          f'\n[model_providers.fixture]\nname = "Loopback"\n'
                          f'base_url = "http://127.0.0.1:{server.server_port}/v1"\n'
                          'wire_api = "responses"\nrequires_openai_auth = false\nsupports_websockets = false\n')
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for role_path in sorted((home / "agents").glob("*.toml")):
                verify(tomllib.loads(role_path.read_text()), server, project, home)
        finally:
            server.shutdown()
            thread.join()
