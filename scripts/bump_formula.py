#!/usr/bin/env python3
"""Bump a formula of this tap to a new release.

Updates the `url` and `sha256` of Formula/<name>.rb (and drops `revision`),
checks the result with `brew style`, and can commit and push it.

    scripts/bump_formula.py                     # latest tag of the project
    scripts/bump_formula.py 2.0.1               # or v2.0.1
    scripts/bump_formula.py --commit --push     # then `brew update` to use it
    scripts/bump_formula.py --dry-run           # show the diff, change nothing

The version must be a tag already pushed to the project repository (the
formula `homepage` + ".git"), and `url` must contain the current version.
"""

from __future__ import annotations

import argparse
import difflib
import hashlib
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

TAP = Path(__file__).resolve().parent.parent
SEMVER_TAG = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")
URL_LINE = re.compile(r'^(\s*url\s+")([^"]+)(")', re.MULTILINE)
SHA_LINE = re.compile(r'^(\s*sha256\s+")([0-9a-f]{64})(")', re.MULTILINE)
HOMEPAGE_LINE = re.compile(r'^\s*homepage\s+"([^"]+)"', re.MULTILINE)
REVISION_LINE = re.compile(r"^\s*revision\s+\d+\s*\n", re.MULTILINE)


def die(msg: str) -> None:
    sys.exit(f"error: {msg}")


def run(*cmd: str, cwd: Path = TAP, check: bool = True) -> str:
    res = subprocess.run(cmd, cwd=cwd, text=True, capture_output=True)
    if check and res.returncode != 0:
        die(f"{' '.join(cmd)} failed:\n{res.stdout}{res.stderr}")
    return res.stdout


def parse(version: str) -> tuple[int, int, int]:
    match = SEMVER_TAG.match(version)
    if not match:
        die(f"'{version}' is not a release version (X.Y.Z or vX.Y.Z)")
    return tuple(int(x) for x in match.groups())  # type: ignore[return-value]


def remote_tags(repo: str) -> set[str]:
    out = run("git", "ls-remote", "--tags", "--refs", repo)
    return {line.rsplit("refs/tags/", 1)[1] for line in out.splitlines()}


def sha256_of(url: str) -> str:
    digest = hashlib.sha256()
    req = urllib.request.Request(url, headers={"User-Agent": "bump-formula"})
    size = 0
    with urllib.request.urlopen(req, timeout=120) as resp:
        while chunk := resp.read(1 << 16):
            digest.update(chunk)
            size += len(chunk)
    if size == 0:
        die(f"empty download: {url}")
    print(f"Downloaded {size:,} bytes from {url}")
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("version", nargs="?", help="default: latest tag")
    parser.add_argument("-f", "--formula", default="ouranos")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--commit", action="store_true")
    parser.add_argument("--push", action="store_true", help="implies --commit")
    parser.add_argument(
        "--force", action="store_true", help="allow a non-increasing version"
    )
    args = parser.parse_args()

    path = TAP / "Formula" / f"{args.formula}.rb"
    if not path.is_file():
        die(f"no formula {path}")
    old_text = path.read_text()
    if not (url_m := URL_LINE.search(old_text)):
        die("no url line")
    if not SHA_LINE.search(old_text):
        die("no sha256 line")
    if not (home_m := HOMEPAGE_LINE.search(old_text)):
        die("no homepage line")
    old_url = url_m.group(2)
    old_tag_m = re.search(r"v?\d+\.\d+\.\d+", old_url)
    if not old_tag_m:
        die(f"no version in {old_url}")
    old_tag = old_tag_m.group(0)

    repo = home_m.group(1).rstrip("/") + ".git"
    tags = {t for t in remote_tags(repo) if SEMVER_TAG.match(t)}
    if args.version:
        new_tag = args.version
        if new_tag not in tags:
            alt = new_tag[1:] if new_tag.startswith("v") else f"v{new_tag}"
            if alt not in tags:
                die(f"tag {new_tag} is not pushed to {repo}")
            new_tag = alt
    else:
        if not tags:
            die(f"no release tag in {repo}")
        new_tag = max(tags, key=parse)

    if parse(new_tag) <= parse(old_tag) and not args.force:
        die(f"{args.formula} is already at {old_tag} (asked {new_tag})")

    new_url = old_url.replace(old_tag, new_tag)
    new_sha = sha256_of(new_url)
    new_text = URL_LINE.sub(rf"\g<1>{new_url}\g<3>", old_text, count=1)
    new_text = SHA_LINE.sub(rf"\g<1>{new_sha}\g<3>", new_text, count=1)
    new_text = REVISION_LINE.sub("", new_text)

    sys.stdout.writelines(
        difflib.unified_diff(
            old_text.splitlines(keepends=True),
            new_text.splitlines(keepends=True),
            f"a/{path.relative_to(TAP)}",
            f"b/{path.relative_to(TAP)}",
        )
    )
    if args.dry_run:
        return

    path.write_text(new_text)
    style = subprocess.run(["brew", "style", str(path)], cwd=TAP)
    if style.returncode != 0:
        die("brew style failed: the formula is written but not committed")

    if args.commit or args.push:
        version = SEMVER_TAG.match(new_tag).group(0).lstrip("v")  # type: ignore[union-attr]
        run("git", "add", str(path))
        run("git", "commit", "-m", f"{args.formula} {version}", "--", str(path))
        print(f"Committed: {args.formula} {version}")
    if args.push:
        run("git", "push")
        print("Pushed. Then: brew update && brew upgrade " + args.formula)


if __name__ == "__main__":
    main()
