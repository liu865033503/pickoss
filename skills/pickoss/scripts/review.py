#!/usr/bin/env python3
"""PickOSS | Validate review decisions against a local evidence packet, without network access."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

# Common standalone licenses. Ambiguous and uncommon ones require a human/agent check.
COMMON = set(
    (
        "MIT Apache-2.0 MPL-2.0 ISC Unlicense BSD-2-Clause BSD-3-Clause "
        "0BSD EPL-2.0 EPL-1.0 Zlib BSL-1.0 Artistic-2.0 EUPL-1.2"
    ).split()
)
GPL = re.compile(r"(?:(?:L?GPL-(?:2\.0|3\.0)|LGPL-2\.1|AGPL-3\.0)(?:-only|-or-later|\+)?)")
RESTRICTED = {
    "NONE",
    "NOASSERTION",
    "BUSL-1.1",
    "SSPL-1.0",
    "Elastic-2.0",
    "PolyForm-Noncommercial-1.0.0",
}


def known(s):
    return isinstance(s, str) and (s in COMMON or bool(GPL.fullmatch(s)))


def excerpts(body, groups):
    """Keep README line numbers, nearby warnings and short pieces of context."""
    import pickoss as scout

    pats = [scout.pattern(scout.normalize(g)) for g in groups]
    lines = body[:240000].splitlines()
    select = set()
    counts = [0] * len(pats)
    sections = {}
    heading = 0
    for no, ln in enumerate(lines, 1):
        ln = ln.strip()
        if not ln:
            continue
        if re.match(r"^#{1,6}\s", ln):
            heading = no
        if heading:
            sections[no] = heading
        if ln.startswith(("![", "[![", "<img", "<!--")):
            continue
        plain = re.sub(r"https?://[^\s)]+|<[^>\n]{1,400}>", " ", ln)
        if len(plain.strip()) < 4:
            continue
        if len(select) < 4:
            select.add(no)
        text = scout.normalize(plain)
        for j, pat in enumerate(pats):
            if pat.search(text) and (counts[j] < 4 or (scout.NOISE.search(ln) and counts[j] < 6)):
                select.add(no)
                counts[j] += 1
    context = {sections[n] for n in select if n in sections}
    return {f"L{no}": lines[no - 1].strip()[:500] for no in sorted(select | context)}


def fingerprint(obj):
    body = {k: v for k, v in obj.items() if k != "snapshot"}
    return hashlib.sha256(
        json.dumps(body, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()[:20]


def packet(search, must, groups, minimum, loader):
    import pickoss as scout

    if not must or any(not m.strip() for m in must) or len(must) != len(groups):
        raise ValueError("supply one --must per --term in matching order")
    if len(set(must)) != len(must):
        raise ValueError("duplicate requirements")
    obj = {
        k: search.get(k)
        for k in (
            "status",
            "errors",
            "incomplete",
            "queries",
            "as_of",
            "total",
            "readmes_attempted",
            "readmes_unavailable",
        )
    }
    obj.update(schema=1, must=must, terms=groups, minimum=minimum, candidates=[])
    rows = search["results"]
    names = [r["repo"] for r in rows]
    if any(not scout.valid(n) for n in names) or len({n.lower() for n in names}) != len(names):
        raise ValueError("invalid or duplicate repository")
    with scout.ThreadPoolExecutor(max_workers=4) as workers:
        for r, (body, status) in zip(rows, workers.map(loader, names)):
            c = {
                k: r.get(k)
                for k in (
                    "repo",
                    "stars",
                    "archived",
                    "disabled",
                    "license",
                    "branch",
                    "pushed_at",
                    "review_flags",
                    "conflicting_mentions",
                )
            }
            c.update(
                url="https://github.com/" + r["repo"],
                file=status if body else None,
                readme_status=status,
                needs_license_check=not known(c["license"]),
                evidence={"D": r.get("description", ""), **excerpts(body, groups)},
            )
            obj["candidates"].append(c)
    obj["snapshot"] = fingerprint(obj)
    return obj


def url(s):
    if not isinstance(s, str) or not s.startswith("https://") or re.search(r"[\s\\<>]", s):
        return False
    u = urlsplit(s)
    return bool(u.hostname and "." in u.hostname and "@" not in u.netloc)


def eligible(c, minimum):
    if type(c["stars"]) is not int or c["stars"] < minimum:
        return "star threshold"
    if c["archived"] is not False or c["disabled"] is not False:
        return "archived, disabled or state unverified"


def review(obj, answers, count=3):
    if (
        obj.get("schema") != 1
        or fingerprint(obj) != obj.get("snapshot")
        or obj["snapshot"] != answers.get("snapshot")
    ):
        raise ValueError("changed packet or wrong snapshot")
    if obj["status"] not in ("ok", "partial") or not obj["must"] or not 1 <= count <= 30:
        raise ValueError("invalid search status, requirements or target size")
    checks = answers["checks"]
    rows = obj["candidates"]
    if not isinstance(checks, dict) or set(checks) - {r["repo"] for r in rows}:
        raise ValueError("invalid checks or unknown repository")
    selected, gaps, pending = [], [], []
    for i, c in enumerate(rows, 1):
        n = c["repo"]
        item = dict(rank=i, repo=n, url=c["url"], stars=c["stars"], license=c["license"])
        if len(selected) >= count:
            break
        blocked = eligible(c, obj["minimum"])
        if blocked:
            gaps.append(dict(item, gap=blocked, verdict="blocked"))
            continue
        if n not in checks:
            pending = [r["repo"] for r in rows[i - 1 :]]
            break
        d = checks[n]
        if not isinstance(d, dict):
            raise ValueError(f"{n}: expected an object")
        if "gap" in d:
            if (
                "proof" in d
                or not isinstance(d["gap"], str)
                or not d["gap"].strip()
                or d.get("verdict") not in ("unknown", "fail")
            ):
                raise ValueError(f"{n}: provide verdict unknown/fail and specific gap only")
            gaps.append(dict(item, gap=d["gap"], verdict=d["verdict"]))
            continue
        if set(d) - {"proof", "why", "license_url", "spdx", "license_check"}:
            raise ValueError(f"{n}: unexpected fields in positive review")
        proof = d.get("proof")
        if (
            not isinstance(proof, list)
            or len(proof) != len(obj["must"])
            or not isinstance(d.get("why"), str)
            or not d["why"].strip()
        ):
            raise ValueError(f"{n}: need exactly one proof per requirement and a reason")
        if not known(c["license"]) or any(k in d for k in ("license_url", "spdx", "license_check")):
            spdx = d.get("spdx")
            if (
                not url(d.get("license_url"))
                or not isinstance(spdx, str)
                or not spdx.strip()
                or spdx in RESTRICTED
                or "NC-" in spdx.upper()
                or (not known(spdx) and not str(d.get("license_check") or "").strip())
            ):
                raise ValueError(f"{n}: verify open-source license and its scope, or mark gap")
            item.update(
                license=spdx, license_url=d["license_url"], license_check=d.get("license_check")
            )
        refs = []
        for must, key in zip(obj["must"], proof):
            if url(key):
                refs.append(dict(must=must, url=key))
            elif isinstance(key, str) and c["evidence"].get(key, "").strip():
                src = c["url"]
                if key != "D":
                    src += "/blob/" + (c.get("branch") or "HEAD") + "/" + c["file"] + "#" + key
                refs.append(dict(must=must, source=key, url=src, excerpt=c["evidence"][key]))
            else:
                raise ValueError(f"{n}: invalid or empty reference {key!r}")
        selected.append(dict(item, why=d["why"], evidence=refs))
    status = (
        "pending"
        if pending
        else "partial"
        if obj["status"] == "partial" or len(selected) < count
        else "ok"
    )
    return dict(
        status=status,
        search_status=obj["status"],
        snapshot=obj["snapshot"],
        as_of=obj["as_of"],
        required=count,
        unfilled=count - len(selected),
        pending=pending,
        gaps=gaps,
        results=selected,
    )


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate JSON keys")
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("packet", type=Path)
    ap.add_argument("answers", type=Path)
    ap.add_argument("--count", type=int, default=3)
    a = ap.parse_args()
    try:
        obj, answers = [
            json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique)
            for p in (a.packet, a.answers)
        ]
        out = review(obj, answers, a.count)
    except (OSError, ValueError, KeyError, AttributeError, TypeError) as e:
        out = dict(status="failed", error=str(e))
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 2 if out["status"] in ("failed", "pending") else 0


if __name__ == "__main__":
    raise SystemExit(main())
