"""Exercise the previous release layout in an isolated home with either installer."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import tomllib


def migrate(platform):
    root = Path(__file__).resolve().parents[1]
    directory = root / "scripts"
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        (home / "agents").mkdir()
        config = 'model = "local-choice"\n[agents]\nmax_threads = 1\n[[skills.config]]\npath = "/demo"\nenabled = false\n'
        (home / "config.toml").write_text(config, encoding="utf-8")
        previous = ("# Philosophy\nKeep local rules.\n<!-- BEGIN CODEX TASK-AWARE AGENT -->\n"
                    "old managed content\n<!-- END CODEX TASK-AWARE AGENT -->\n# Local footer\n")
        (home / "AGENTS.md").write_bytes(previous.replace("\n", "\r\n").encode())
        retired = ["sol-specialist-max.toml", "luna-task-medium.toml", "astra-architect.toml",
                   "astra-architect-max.toml", "sol-admin-max.toml"]
        rule = home / "rules/task-aware-full-admin.rules"
        rule.parent.mkdir()
        rule.write_bytes(b"# local approval policy\n")
        for name in [*retired, "luna-task.toml", "user-agent.toml"]:
            (home / "agents" / name).write_text("previous copy\n", encoding="utf-8")

        if platform == "bash":
            install = [str(directory / "install-task-aware-agent.sh"), "--codex-home", temp]
            validate = [str(directory / "test-task-aware-agent.sh"), "--codex-home", temp, "--skip-runtime"]
        else:
            install = ["pwsh", "-NoProfile", "-File", str(directory / "Install-TaskAwareAgent.ps1"), "-CodexHome", temp]
            validate = ["pwsh", "-NoProfile", "-File", str(directory / "Test-TaskAwareAgent.ps1"), "-CodexHome", temp, "-SkipRuntime"]

        subprocess.run(install, check=True)
        subprocess.run(validate, check=True)
        first_backup, = (home / "task-aware-backups").iterdir()
        for name in retired:
            assert (first_backup / "agents" / name).read_text() == "previous copy\n"
            assert not (home / "agents" / name).exists()
        assert (first_backup / "agents/luna-task.toml").read_text() == "previous copy\n"
        assert (first_backup / "AGENTS.md").read_text() == previous
        assert (home / "agents/user-agent.toml").read_text() == "previous copy\n"
        subprocess.run(install, check=True)
        subprocess.run(validate, check=True)
        final = (home / "AGENTS.md").read_text(encoding="utf-8")
        assert final.count("BEGIN CODEX TASK-AWARE AGENT") == 1
        assert final.startswith("# Philosophy\nKeep local rules.\n")
        assert "old managed content" not in final and "# Local footer" in final
        assert rule.read_bytes() == b"# local approval policy\n"
        policy = home / "AGENTS.md"
        policy.write_bytes(final.replace("\n", "\r\n").encode())
        subprocess.run(validate, check=True)
        for marker in ("BEGIN", "END"):
            malformed = final + f"<!-- {marker} CODEX TASK-AWARE AGENT -->\n"
            policy.write_bytes(malformed.encode())
            for command in (validate, install):
                result = subprocess.run(command, capture_output=True)
                assert result.returncode != 0, (command, marker)
                assert policy.read_bytes() == malformed.encode()
        settings = tomllib.loads((home / "config.toml").read_text(encoding="utf-8"))
        assert settings["model"] == "local-choice"
        assert settings["skills"]["config"] == [{"path": "/demo", "enabled": False}]
        assert settings["agents"] == {"enabled": True, "max_concurrent_threads_per_session": 3}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("platform", choices=["bash", "powershell"])
    migrate(parser.parse_args().platform)
