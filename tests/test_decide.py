"""Decision cases use fictional tools and local packets. No network or credentials."""

import json
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "pickoss" / "scripts"))
import decide
import review

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "pickoss" / "scripts"


def fixture(name):
    return json.loads((ROOT / "examples" / (name + ".json")).read_text(encoding="utf-8"))


class ImplementationDecisions(unittest.TestCase):
    def setUp(self):
        self.p, self.a = fixture("routes"), fixture("routes-plan")
        self.routes = self.a["routes"]
        self.combo = self.routes["integrate"]
        self.parts = self.combo["parts"]
        self.base = self.p["candidates"][0]

    def update(self):
        self.a["snapshot"] = self.p["snapshot"] = review.fingerprint(self.p)

    def run_plan(self):
        return decide.decide(self.p, self.a)

    def blocked(self, name):
        self.routes[name] = dict(
            status="blocked", why="No new packages permitted.", basis="User constraint"
        )

    def test_public_example_combines_two_partial_components(self):
        result = self.run_plan()
        self.assertEqual((result["choice"], result["status"]), ("integrate", "partial"))
        self.assertEqual(result["unresolved"], ["adapt"])
        route = result["routes"]["integrate"]
        self.assertEqual(route["verified"], self.p["must"])
        self.assertEqual(route["planned"], [])
        self.assertIn("UTF-8 CSV", route["parts"][1]["interface"]["excerpt"])
        self.assertEqual([len(p["evidence"]) for p in route["parts"]], [1, 1])

    def test_direct_reuse_needs_full_coverage(self):
        self.base["evidence"]["L5"] = "Available in version 2.3. Render PDF directly."
        self.update()
        single = dict(self.combo, parts=[deepcopy(self.parts[0])])
        del single["handoff"]
        self.routes["reuse"] = single
        self.a["choice"] = "reuse"
        with self.assertRaisesRegex(ValueError, "unmet"):
            self.run_plan()
        single["parts"][0]["proof"][1] = "L5"
        self.assertEqual(self.run_plan()["choice"], "reuse")

    def test_adaptation_never_relabels_planned_features(self):
        self.base["evidence"]["L5"] = "External output format plug-in API."
        self.update()
        change = dict(
            self.combo,
            parts=self.parts[:1],
            work="Write a PDF renderer plug-in.",
            design={"Write PDF charts": "https://spec.example.org/pdf-format"},
        )
        del change["handoff"]
        self.routes["adapt"] = change
        self.a["choice"] = "adapt"
        with self.assertRaises(ValueError):
            self.run_plan()
        change["extension"] = "L5"
        out = self.run_plan()
        self.assertEqual(out["choice"], "adapt")
        self.assertEqual(out["routes"]["adapt"]["verified"], self.p["must"][:1])
        self.assertEqual(out["routes"]["adapt"]["planned"][0]["must"], self.p["must"][1])
        change["design"] = {}
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_custom_build_requires_positive_design_evidence(self):
        self.blocked("adapt")
        self.blocked("integrate")
        self.a.update(choice="build", rationale="Required minimal runtime. Team owns both formats.")
        out = self.run_plan()
        self.assertEqual((out["choice"], out["status"]), ("build", "ok"))
        self.assertEqual(len(out["routes"]["build"]["planned"]), 2)
        self.assertFalse(out["routes"]["build"]["verified"])
        self.routes["build"]["design"]["Read event logs"] = "a guess"
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_search_outages_never_imply_build(self):
        self.blocked("adapt")
        self.blocked("integrate")
        self.a["choice"] = "build"
        for status, empty in [("ok", True), ("partial", False), ("failed", True)]:
            with self.subTest(status=status):
                self.p.update(status=status, candidates=[] if empty else [self.base])
                self.update()
                d = self.run_plan()
                self.assertEqual(
                    (d["status"], d["outcome"], d["choice"]),
                    ("pending", "insufficient_evidence", None),
                )
                self.assertIsNone(d["rationale"])
                self.assertTrue(d["next_check"])

    def test_unknown_alternative_blocks_unjustified_build(self):
        self.a["choice"] = "build"
        self.assertIsNone(self.run_plan()["choice"])

    def test_incomplete_search_can_preserve_an_evidenced_integration(self):
        self.p["incomplete"] = ["other exporter"]
        self.update()
        d = self.run_plan()
        self.assertEqual((d["status"], d["choice"]), ("partial", "integrate"))
        self.assertTrue(d["search_incomplete"])

    def test_explicit_deferral(self):
        self.a.update(choice=None, rationale="Awaiting proof of compatibility.")
        self.assertEqual(self.run_plan()["status"], "pending")
        del self.a["next_check"]
        with self.assertRaisesRegex(ValueError, "next check"):
            self.run_plan()

    def test_cannot_select_unknown_or_blocked_path(self):
        for key in ("adapt", "reuse", "other"):
            self.a["choice"] = key
            with self.assertRaises(ValueError):
                self.run_plan()

    def test_interface_and_handoff_required_even_with_full_union(self):
        for key in ("handoff", "interface"):
            with self.subTest(key=key):
                obj = self.combo if key == "handoff" else self.parts[1]
                val = obj.pop(key)
                with self.assertRaises(ValueError):
                    self.run_plan()
                obj[key] = val

    def test_gaps_invalid_refs_duplicate_and_noncontributors(self):
        for part in (
            self.parts[0],
            dict(self.parts[1], repo="new/unverified"),
            dict(self.parts[1], proof=[None, None]),
            dict(self.parts[1], proof=["L2", None]),
            dict(self.parts[1], proof=[None, "L99"]),
            dict(self.parts[1], proof=["L2"]),
        ):
            self.combo["parts"] = [self.parts[0], part]
            with self.assertRaises(ValueError):
                self.run_plan()

    def test_roadmap_and_ineligible_component(self):
        self.parts[0]["interface"] = "L4"
        with self.assertRaisesRegex(ValueError, "roadmap"):
            self.run_plan()
        self.parts[0]["interface"] = "L2"
        for attr, value in (
            ("archived", True),
            ("disabled", True),
            ("stars", -1),
            ("license", "NOASSERTION"),
        ):
            before = self.base[attr]
            self.base[attr] = value
            self.update()
            with self.assertRaises(ValueError):
                self.run_plan()
            self.base[attr] = before

    def test_license_scope_recheck(self):
        self.base["license"] = "NOASSERTION"
        self.parts[0].update(
            license_url="https://repo.example.org/LICENSE", spdx="MIT", license_check="Parser"
        )
        self.update()
        self.assertEqual(self.run_plan()["routes"]["integrate"]["parts"][0]["license"], "MIT")
        self.parts[0]["spdx"] = "BUSL-1.1"
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_preferences_are_ordered_and_unconfirmed_is_allowed(self):
        self.p.update(schema=2, preferences=["Compact", "Portable"])
        self.update()
        for route in [self.combo, self.routes["build"]]:
            route["preference_proof"] = [None, "https://test.example.org/portable"]
        prefs = self.run_plan()["routes"]["integrate"]["preferences"]
        self.assertEqual([p["verified"] for p in prefs], [False, True])
        self.combo["preference_proof"].pop()
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_four_routes_and_assessment_required(self):
        for obj, key in [
            (self.a, "inventory"),
            (self.routes, "reuse"),
            (self.routes["reuse"], "basis"),
            *((self.combo, k) for k in decide.TRADEOFFS),
        ]:
            with self.subTest(key=key):
                before = obj[key]
                obj[key] = ""
                with self.assertRaises((ValueError, TypeError)):
                    self.run_plan()
                obj[key] = before
        self.routes.pop("reuse")
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_fingerprint_bound_to_search_and_plan(self):
        self.a["snapshot"] = "old"
        with self.assertRaises(ValueError):
            self.run_plan()
        self.a["snapshot"] = self.p["snapshot"]
        self.p["minimum"] = 300
        with self.assertRaises(ValueError):
            self.run_plan()

    def test_cli_template_example_deferral_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:

            def invoke(arg, code=0):
                r = subprocess.run(
                    [
                        sys.executable,
                        "-B",
                        SCRIPTS / "decide.py",
                        ROOT / "examples/routes.json",
                        arg,
                    ],
                    cwd=tmp,
                    encoding="utf-8",
                    capture_output=True,
                    timeout=15,
                )
                self.assertEqual(r.returncode, code, r.stdout + r.stderr)
                return json.loads(r.stdout)

            self.assertEqual(invoke("--template")["snapshot"], self.p["snapshot"])
            self.assertEqual(invoke(ROOT / "examples/routes-plan.json")["choice"], "integrate")
            path = Path(tmp) / "plan.json"
            path.write_text(json.dumps(dict(self.a, choice=None)))
            self.assertEqual(invoke(path, 2)["status"], "pending")
            path.write_text('{"choice":null,"choice":"reuse"}')
            self.assertEqual(invoke(path, 2)["status"], "failed")
