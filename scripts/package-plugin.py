"""Build the skills-only plugin ZIP and verify its contents before replacing the output."""
import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1] / "task-aware"
FILES = (
    "plugin.json",
    "LICENSE",
    "skills/route/SKILL.md",
    "skills/route/references/routing.md",
    "skills/route/references/comparison.md",
    "skills/route/scripts/compare.py",
    "skills/route/scripts/inspect-host.py",
)


def build(destination):
    destination = destination.resolve()
    if ROOT in destination.parents or destination.suffix.lower() != ".zip":
        raise ValueError("choose a ZIP destination outside the plugin directory")
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    if manifest["name"] != ROOT.name or manifest["$schema"] != "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json":
        raise ValueError("invalid portable plugin manifest")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
        tmp = Path(stream.name)
    try:
        with ZipFile(tmp, "w", compression=ZIP_DEFLATED) as archive:
            for name in FILES:
                archive.write(ROOT / name, name)
        with ZipFile(tmp) as archive:
            if archive.namelist() != list(FILES) or archive.testzip():
                raise ValueError("plugin archive verification failed")
            for name in FILES:
                if archive.read(name) != (ROOT / name).read_bytes():
                    raise ValueError(f"archive content mismatch: {name}")
        os.replace(tmp, destination)
    finally:
        tmp.unlink(missing_ok=True)
    return destination


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    print(build(parser.parse_args().destination))
