"""Selection and recall checks for PickOSS 4. No external requests."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "pickoss" / "scripts"))
import pickoss as search
import review

PREFER = ["Offline", "Portable"]


class Selection(TestCase):
    def setUp(self):
        self.names = ["demo/first", "demo/second", "demo/third"]
        self.rows = [
            dict(
                repo=name,
                stars=500,
                description="desktop reader",
                license="MIT",
                archived=False,
                disabled=False,
            )
            for name in self.names
        ]
        self.body = "Desktop reader\nOffline support\nPortable build\n## Roadmap\nPlanned mode\n## Notes\nARM not supported"
        self.payload = dict(status="ok", results=self.rows)
        self.accept = {"proof": ["D"], "why": "Desktop reader"}
        self.reject = {"verdict": "fail", "gap": "Wrong format"}
        self.unknown = {"verdict": "unknown", "gap": "Format not confirmed"}

    def packet(self, prefs=()):
        return review.packet(
            self.payload,
            ["Desktop"],
            ["desktop"],
            0,
            lambda _: (self.body, "README.md"),
            preferences=prefs,
        )

    def decide(self, p, checks):
        answers = dict(snapshot=p["snapshot"], checks=dict(zip(self.names, checks)))
        return review.review(p, answers, 1)

    def test_priorities_outrank_early_results(self):
        p = self.packet(PREFER)
        a = dict(self.accept, preference_proof=[None, "L3"])
        b = dict(self.accept, preference_proof=["L2", None], setup="Enable local storage")
        self.assertEqual(self.decide(p, [a])["status"], "pending")
        out = self.decide(p, [a, b, self.reject])
        self.assertEqual(out["results"][0]["rank"], 2)
        self.assertEqual(out["results"][0]["setup"], b["setup"])
        self.assertEqual(len(out["alternatives"]), 1)
        self.assertFalse(out["alternatives"][0]["preferences"][0]["verified"])

    def test_ties_and_missing_preferences(self):
        a = dict(self.accept, preference_proof=[None, None])
        out = self.decide(self.packet(PREFER), [a, a, a])
        self.assertEqual(out["results"][0]["rank"], 1)
        self.assertEqual(len(out["alternatives"]), 2)

    def test_preferences_cannot_replace_requirements(self):
        p = self.packet(PREFER)
        for wrong in [
            self.accept,
            dict(self.accept, preference_proof=["D"]),
            dict(self.accept, proof=[], preference_proof=["L2", "L3"]),
            dict(self.accept, preference_proof=["L99", None]),
        ]:
            with self.assertRaises(ValueError):
                self.decide(p, [wrong])

    def test_preferences_must_be_distinct(self):
        for labels in [["desktop"], ["OFFLINE", "offline "], [""]]:
            with self.assertRaises(ValueError):
                self.packet(labels)

    def test_no_match_differs_from_unknown(self):
        self.assertEqual(
            self.decide(self.packet(), [self.reject] * 3)["outcome"], "no_match_in_reviewed_set"
        )
        self.assertEqual(
            self.decide(self.packet(), [self.reject, self.unknown, self.reject])["outcome"],
            "insufficient_evidence",
        )
        self.payload["status"] = "partial"
        self.assertEqual(
            self.decide(self.packet(), [self.reject] * 3)["outcome"], "insufficient_evidence"
        )

    def test_no_candidates(self):
        self.payload["results"] = []
        self.assertEqual(self.decide(self.packet(), [])["outcome"], "insufficient_evidence")

    def test_roadmap_proof_rejected(self):
        self.body = "## Roadmap\n### Later\nDesktop reader\n## Current support\nDesktop on Linux"
        p = self.packet()
        self.assertEqual(p["candidates"][0]["cautions"]["L3"], "planned")
        with self.assertRaises(ValueError):
            self.decide(p, [dict(self.accept, proof=["L3"])])
        self.assertEqual(self.decide(p, [dict(self.accept, proof=["L5"])])["status"], "ok")

    def test_roadmap_preference_rejected(self):
        self.body = "## 未来计划\nDesktop offline\n## Usage\n- [ ] Offline mode"
        p = self.packet(["Offline"])
        for key in ["L2", "L4"]:
            with self.assertRaises(ValueError):
                self.decide(p, [dict(self.accept, preference_proof=[key])])

    def test_negation_requires_attention(self):
        self.body = "Desktop is not supported on ARM"
        p = self.packet()
        self.assertEqual(p["candidates"][0]["cautions"]["L1"], "check negation")

    def test_no_preference_keeps_early_stop(self):
        out = self.decide(self.packet(), [self.accept])
        self.assertEqual(out["status"], "ok")
        self.assertEqual(out["alternatives"], [])

    def test_preference_not_sent(self):
        args = SimpleNamespace(
            query=["reader"],
            min_stars=0,
            expand=False,
            term=["desktop"],
            kind="app",
            depth=0,
            page_size=5,
            limit=5,
            wait=0,
            must=["Desktop"],
            prefer=["内部偏好"],
        )
        with mock.patch.object(search, "fetch", return_value={"items": []}) as fetch:
            p = search.search(args)
            self.assertEqual(p["preferences"], args.prefer)
            self.assertNotIn("内部偏好", str(fetch.call_args))
            self.assertEqual(p["snapshot"], review.fingerprint(json.loads(json.dumps(p))))

    def test_chinese_phrases_inside_sentence(self):
        self.assertEqual(search._topic("一款桌面词典应用", [["桌面词典"]]), 1)
        self.assertEqual(search._topic("planet", [["lan"]]), 0)

    def test_popularity_cannot_rescue_directory(self):
        candidates = [
            dict(
                full_name="sample/awesome-viewers",
                description="A curated list of desktop viewers",
                stargazers_count=800000,
            ),
            dict(full_name="sample/viewer", description="Desktop viewer", stargazers_count=500),
        ]
        out = search.rank_pool(
            [dict(query="desktop viewer", items=candidates)], depth=0, focus="viewer"
        )
        self.assertEqual(out[0]["repo"], "sample/viewer")

    def test_local_synonyms_find_late_preference_evidence(self):
        body = "Reader\nDescription\nLicense\nOverview\nFeatures\nSupports zh-CN"
        p = review.packet(
            self.payload,
            ["Desktop"],
            ["desktop"],
            0,
            lambda name: (body, "README.md"),
            preferences=["中文界面"],
            preference_terms=["Chinese|zh-CN"],
        )
        self.assertEqual(p["candidates"][0]["evidence"]["L6"], "Supports zh-CN")
        self.assertEqual(p["terms"], ["desktop"])

    def test_synonyms_need_preferences(self):
        with self.assertRaises(ValueError):
            review.packet(
                self.payload,
                ["Desktop"],
                ["desktop"],
                0,
                lambda name: ("", ""),
                preference_terms=["Chinese|zh-CN"],
            )

    def test_release_limit_preserves_verification_path(self):
        with (
            mock.patch.object(
                search,
                "fetch",
                side_effect=[
                    dict(full_name="demo/tool", stargazers_count=3000),
                    search.FetchError("rate limited", 403),
                ],
            ),
            mock.patch.object(search, "readme", return_value=("Reader", "README.md")),
        ):
            r = search.inspect_one("demo/tool", [])
        self.assertEqual(r["releases_url"], "https://github.com/demo/tool/releases")
        self.assertNotIn("release", r)
        self.assertEqual(r["stars"], 3000)

    def test_broaden_is_opt_in(self):
        args = SimpleNamespace(
            query=["reader"],
            min_stars=0,
            expand=False,
            term=[],
            kind="app",
            depth=0,
            page_size=15,
            limit=10,
            wait=0,
        )
        for option, expected in ((False, 15), (True, 30)):
            args.broaden = option
            with (
                mock.patch.object(search, "fetch", return_value={"items": []}) as fetch,
                mock.patch.object(search, "rank_pool", return_value=[]) as rank,
            ):
                search.search(args)
                self.assertIn("per_page=" + str(expected), fetch.call_args.args[0])
                self.assertEqual(rank.call_args.kwargs["broaden"], option)
