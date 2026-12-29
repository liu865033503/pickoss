import io
import json
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main, mock
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "pickoss" / "scripts"))
import pickoss as o
import review as v


def row(n="x/ref", stars=1200, **params):
    return dict(full_name=n, stargazers_count=stars, **params)


class Tests(TestCase):
    def test_wait(self):
        h = HTTPError(
            "https://api.github.com",
            403,
            "test",
            {"X-RateLimit-Remaining": "0", "Retry-After": "1"},
            None,
        )
        with (
            mock.patch.object(o.request, "urlopen", side_effect=[h, io.BytesIO(b'{"ok": true}')]),
            mock.patch.object(o.time, "sleep") as sl,
        ):
            self.assertTrue(o.fetch("https://api.github.com", wait=3)["ok"])
            sl.assert_called_once_with(1)

    def test_real_empty(self):
        with mock.patch.object(o, "fetch", return_value={"items": []}):
            self.assertEqual(o.search(self.args())["status"], "ok")

    def args(self):
        return SimpleNamespace(
            query=["a", "b"],
            min_stars=1000,
            expand=False,
            page_size=5,
            wait=0,
            limit=5,
            kind="app",
            term=["arm64|Apple Silicon"],
            depth=0,
        )

    def test_fail(self):
        with mock.patch.object(o, "fetch", side_effect=o.FetchError("limited", 403)):
            self.assertEqual(o.search(self.args())["status"], "failed")

    def test_incomplete(self):
        with mock.patch.object(
            o, "fetch", return_value={"items": [row()], "incomplete_results": True}
        ):
            self.assertEqual(o.search(self.args())["status"], "partial")

    def test_partial(self):
        with mock.patch.object(
            o, "fetch", side_effect=[{"items": [row()]}, o.FetchError("limited", 429)]
        ):
            d = o.search(self.args())
            self.assertEqual(d["status"], "partial")
            self.assertEqual(d["total"], 1)

    def test_gate(self):
        routes = [
            dict(
                query="a",
                items=[
                    row("x/1", 999),
                    row("x/2", archived=True),
                    row("x/3", disabled=True),
                    row("x/FOO", 1000),
                ],
            ),
            dict(query="b", items=[row("X/foo")]),
        ]
        pool = o.collect(routes, 1000)
        self.assertEqual(len(pool), 1)
        self.assertEqual(len(pool[0]["positions"]), 2)

    def test_match(self):
        self.assertTrue(o.hints("Apple Silicon runs", ["arm64|apple silicon"]))
        self.assertFalse(o.hints("planet", ["lan"]))

    def test_redirect(self):
        for n in ["x/..", "../m", "x/%20", "x/y/z", "https://example.com", "x/repo?x=true"]:
            self.assertFalse(o.valid(n))

    def test_missing_readme(self):
        r = o.rank_pool(
            [dict(query="t", items=[row()])], groups=["ab"], loader=lambda n: ("", "404")
        )[0]
        self.assertFalse(r["readme_available"])
        self.assertEqual(r["not_seen"], ["ab"])

    def test_rank(self):
        routes = [dict(query="t", items=[row("a/awesome-test", 99876), row("a/editor", 1010)])]
        self.assertEqual(o.rank_pool(routes, depth=0)[0]["repo"], "a/editor")

    def test_limited_inspect(self):
        with (
            mock.patch.object(o, "fetch", side_effect=o.FetchError("limited", 403)),
            mock.patch.object(o, "readme", return_value=("local cli", "README.md")),
        ):
            d = o.inspect_one("x/package", ["cli"])
            self.assertTrue(d["readme_available"])
            self.assertIn("metadata_error", d)
            self.assertNotIn("stars", d)
            self.assertIn("cli", d["readme_hints"])

    def test_query(self):
        self.assertEqual(len(list(o.routes_for(["abc", "abc", "b in:readme"], 1000, True))), 3)


class Evidence(TestCase):
    def rank(self, body, **kw):
        return o.rank_pool(
            [dict(query="project", items=[row("a/item")])],
            groups=["windows", "offline"],
            loader=lambda n: (body, "README.md"),
            **kw,
        )[0]

    def test_future(self):
        r = self.rank("## Roadmap\n- offline\n## Downloads\nWindows")
        self.assertEqual(r["not_seen"], ["offline"])

    def test_neg(self):
        r = self.rank("Windows is not supported\nOffline processing")
        self.assertEqual(r["conflicting_mentions"], ["windows"])
        self.assertEqual(r["not_seen"], ["windows"])

    def test_badge(self):
        r = self.rank("![Windows](https://abc/windows)\nhttps://docs.xyz/offline")
        self.assertEqual(len(r["not_seen"]), 2)

    def test_close(self):
        pats = [o.pattern("local"), o.pattern("files")]
        self.assertEqual(o._together("local local files", pats), 2)
        self.assertEqual(o._together("local " + "x " * 240 + "files", pats), 1)

    def test_role(self):
        sample = [
            row("x/browser", 99999, description="web browser library"),
            row("x/processor", 1000, description="terminal utility for batch processing"),
        ]
        pool = o.rank_pool([dict(query="a", items=sample)], kind="cli", depth=0)
        self.assertEqual(pool[0]["repo"], "x/processor")

    def test_weak_mention(self):
        sample = [
            row("x/main", 1000, description="image resizer"),
            row("x/other", 90000, description="another app"),
        ]
        pool = o.rank_pool(
            [dict(query="resizing in:readme", items=sample)],
            focus="image resizer|resize images",
            loader=lambda n: ("Documentation. " * 140 + "Image resizer", "ok"),
        )
        self.assertEqual(pool[0]["repo"], "x/main")
        self.assertIn("weak product match", pool[1]["review_flags"])

    def test_depth(self):
        tests = [row("x/item" + str(i)) for i in range(28)]
        for depth, reserve, want in [(0, 8, 0), (12, 8, 20), (12, 0, 12)]:
            loader = mock.Mock(return_value=("does not support offline", "ok"))
            o.rank_pool(
                [dict(query="images", items=tests)],
                groups=["offline"],
                loader=loader,
                depth=depth,
                reserve=reserve,
            )
            self.assertEqual(loader.call_count, want)

    def test_keep_license(self):
        x = self.rank("ok")
        self.assertIn("verify license file", x["review_flags"])

    def test_allstrong(self):
        loader = mock.Mock(return_value=("Desktop application for offline processing", "ok"))
        items = [row("x/y" + str(i)) for i in range(28)]
        o.rank_pool(
            [dict(query="app", items=items)], groups=["offline"], loader=loader, depth=12, reserve=8
        )
        self.assertEqual(loader.call_count, 12)


class Review(TestCase):
    def setUp(self):
        self.terms = ["macos", "record|recording"]
        self.must = ["支持 macOS", "录制"]
        self.rows = [
            dict(
                repo="a/" + str(i),
                stars=1000,
                disabled=False,
                archived=False,
                description="video recording",
                license="MIT",
                branch="stable",
            )
            for i in range(6)
        ]
        self.src = {"status": "ok", "results": self.rows}
        self.positive = {"proof": ["L2", "D"], "why": "Mac recording"}
        self.gap = {"gap": "version not found", "verdict": "unknown"}
        self.packet()

    def packet(self):
        self.p = v.packet(
            self.src,
            self.must,
            self.terms,
            1000,
            lambda n: (
                "## Features\nmacOS supported\n## Limitations\nrecording not supported on Linux",
                "README.md",
            ),
        )

    def runchecks(self, *data, n=3):
        return v.review(
            self.p,
            {"snapshot": self.p["snapshot"], "checks": {f"a/{j}": c for j, c in enumerate(data)}},
            n,
        )

    def test_refill(self):
        d = self.runchecks(
            self.gap, self.positive, dict(self.gap, verdict="fail"), self.positive, self.positive
        )
        self.assertEqual([r["rank"] for r in d["results"]], [2, 4, 5])
        self.assertEqual(d["status"], "ok")
        self.assertEqual(
            d["results"][0]["evidence"][0]["url"], "https://github.com/a/1/blob/stable/README.md#L2"
        )

    def test_avoid_skip(self):
        d = self.runchecks(self.positive, self.gap)
        self.assertEqual((d["status"], len(d["pending"])), ("pending", 4))

    def test_shortlist(self):
        d = self.runchecks(*([self.gap] * 6))
        self.assertEqual(
            (d["status"], d["results"], d["pending"], d["unfilled"]), ("partial", [], [], 3)
        )

    def test_partial(self):
        self.src["status"] = "partial"
        self.packet()
        self.assertEqual(self.runchecks(self.positive, n=1)["status"], "partial")

    def test_broken_ref(self):
        for key in [
            None,
            "https://",
            "L66",
            "L1, L2",
            "https://fake@github.com",
            "file:///etc",
            "javascript:script",
            "https://bad host/c",
        ]:
            with self.assertRaises(ValueError):
                self.runchecks(dict(self.positive, proof=["L2", key]))

    def test_must(self):
        for pf in [["D"], ["D", "L2", "L2"], []]:
            with self.assertRaises(ValueError):
                self.runchecks(dict(self.positive, proof=pf))

    def test_snapshot(self):
        self.p["must"].reverse()
        with self.assertRaises(ValueError):
            self.runchecks(self.positive)

    def test_repeat(self):
        self.rows[2]["repo"] = "A/0"
        with self.assertRaises(ValueError):
            self.packet()
        with self.assertRaises(ValueError):
            json.loads('{"k":1,"k":2}', object_pairs_hook=v.unique)

    def test_license(self):
        self.rows[0]["license"] = "NOASSERTION"
        self.packet()
        with self.assertRaises(ValueError):
            self.runchecks(self.positive)
        c = dict(self.positive, license_url="https://github.com/a/0/blob/main/LICENSE", spdx="MIT")
        self.assertEqual(self.runchecks(c, n=1)["results"][0]["license"], "MIT")
        for lic in ("BUSL-1.1", "NOASSERTION", "CC-BY-NC-4.0", "SSPL-1.0"):
            with self.assertRaises(ValueError):
                self.runchecks(dict(c, spdx=lic, license_check="ok"))

    def test_status(self):
        for key, val in [("stars", 999), ("disabled", True), ("archived", None)]:
            orig = deepcopy(self.rows[0])
            self.rows[0][key] = val
            self.packet()
            d = self.runchecks(self.positive, self.positive, n=1)
            self.assertEqual(d["results"][0]["rank"], 2)
            self.rows[0] = orig

    def test_negative(self):
        self.assertIn("not supported", self.p["candidates"][0]["evidence"]["L4"])

    def test_not_send(self):
        a = Tests().args()
        a.depth = 12
        a.must = ["我的私有条件"]
        a.term = ["test"]
        a.query = ["test"]
        with (
            mock.patch.object(
                o, "fetch", return_value={"items": [row(archived=False, disabled=False)]}
            ) as fetch,
            mock.patch.object(o, "readme", return_value=("word", "README.md")) as loader,
        ):
            p = o.search(a)
            self.assertNotIn("我的私有条件", str(fetch.call_args))
            self.assertEqual(p["must"], a.must)
            self.assertEqual(loader.call_count, 1)
            self.assertEqual(p["snapshot"], v.fingerprint(json.loads(json.dumps(p))))

    def test_external(self):
        self.assertEqual(
            self.runchecks(dict(self.positive, proof=["https://example.org/docs", "D"]), n=1)[
                "status"
            ],
            "ok",
        )

    def test_wrong_name(self):
        with self.assertRaises(ValueError):
            v.review(
                self.p, {"snapshot": self.p["snapshot"], "checks": {"other/name": self.positive}}
            )


if __name__ == "__main__":
    main()
