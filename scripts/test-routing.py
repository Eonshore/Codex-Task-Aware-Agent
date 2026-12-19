"""Check routing/role parity, referenced portable resources, and paired trial accounting."""
import importlib.util
import json
from pathlib import Path
import re
import sys
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "task-aware"
SKILL = PLUGIN / "skills/route"
spec = importlib.util.spec_from_file_location("compare", SKILL / "scripts/compare.py")
compare = importlib.util.module_from_spec(spec)
sys.dont_write_bytecode = True
spec.loader.exec_module(compare)


class RoutingTests(unittest.TestCase):
    def test_roles_match_routing_and_supported_settings(self):
        text = (SKILL / "references/routing.md").read_text(encoding="utf-8")
        self.assertLessEqual(len(text.encode("utf-8")), 10 * 1024)
        routed = dict(re.findall(r"^\| [^|]+ \| (\w+) \| (gpt-[\w.-]+ \w+) \|$", text, re.M))
        profiles = {}
        for path in (ROOT / "agents").glob("*.toml"):
            data = tomllib.loads(path.read_text(encoding="utf-8"))
            role = data["name"]
            self.assertEqual(role, path.stem.replace("-", "_"))
            self.assertNotIn(role, profiles)
            profiles[role] = data["model"] + " " + data["model_reasoning_effort"]
            self.assertNotIn("sandbox_mode", data)
            self.assertIn("Do not delegate", data["developer_instructions"])
            if role in {"luna_task", "astra_specialist", "astra_specialist_max", "evidence_auditor"}:
                self.assertIs(data["features"]["shell_tool"], False)
        self.assertEqual(len(profiles), 8)
        self.assertEqual(profiles, routed)

    def test_references_and_version(self):
        for name in re.findall(r"\]\(([^)]+)\)", (SKILL / "SKILL.md").read_text(encoding="utf-8")):
            self.assertTrue((SKILL / name).is_file(), name)
        version = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertIn("## Task-Aware " + version, (SKILL / "references/routing.md").read_text(encoding="utf-8"))

    def test_paired_totals_and_missing_usage(self):
        a = dict(case="p1", stratum="known", unit="credits", arm="A", passed=True, regressed=False, usage=2)
        b = dict(a, arm="B", passed=False, regressed=True, usage=None)
        rows = [a, b, dict(a, case="p2", passed=False, usage=3), dict(b, case="p2", passed=True)]
        group, = compare.summarize(rows)
        self.assertEqual(group["A"]["usage_per_pass"], 5)
        self.assertIsNone(group["B"]["usage_per_pass"])
        self.assertEqual((group["only_A_passed"], group["only_B_passed"]), (1, 1))
        self.assertEqual(group["B"]["regressed"], 2)
        for invalid in ([a], [a, a], [a, dict(b, unit="usd")], [a, dict(b, usage=-1)]):
            with self.assertRaises(ValueError):
                compare.summarize(invalid)


if __name__ == "__main__":
    unittest.main()
