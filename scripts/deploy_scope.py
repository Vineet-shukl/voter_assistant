"""Conservatively choose Firebase deployment scope for a complete main push."""

import argparse
import json
from pathlib import PurePosixPath
import re
import subprocess

FULL = "functions,hosting,firestore"
HOSTING = "hosting"
VERIFIED_SITE = "voterwise-c0186"
ASSOCIATED = {
    "README.md",
    ".github/workflows/deploy.yml",
    ".github/workflows/privacy-check.yml",
    "scripts/deploy_scope.py",
    "tests/test_deploy_scope.py",
    "tests/test_privacy_notice.py",
    "tests/privacy_browser.py",
}


def choose_scope(paths, *, verified_site_addition=False):
    """Only positively identified static content or the exact site fix skips backend."""
    paths = tuple(paths)
    site_fix = verified_site_addition and "firebase.json" in paths
    if not paths or not (site_fix or any(path.startswith("static/") for path in paths)):
        return FULL
    for path in paths:
        pure = PurePosixPath(path)
        if pure.is_absolute() or ".." in pure.parts or path == "static/":
            return FULL
        if path == "firebase.json" and site_fix:
            continue
        if not path.startswith("static/") and path not in ASSOCIATED:
            return FULL
    return HOSTING


def is_exact_hosting_site_addition(before_config, after_config):
    """Recognize only adding the existing public Hosting site, no other config changes."""
    if not isinstance(before_config, dict) or not isinstance(after_config, dict):
        return False
    hosting = before_config.get("hosting")
    if not isinstance(hosting, dict) or "site" in hosting or "target" in hosting:
        return False
    expected = {**before_config, "hosting": {**hosting, "site": VERIFIED_SITE}}
    return json.dumps(after_config, sort_keys=True) == json.dumps(expected, sort_keys=True)


def _unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("Duplicate config key")
    return obj


def git_scope(before, after, *, cwd=None):
    """Return full scope for unknown history, force pushes or unreadable diffs."""
    if not all(re.fullmatch(r"[0-9a-f]{40}", rev or "") and rev != "0" * 40 for rev in (before, after)):
        return FULL
    try:
        subprocess.run(
            ["git", "merge-base", "--is-ancestor", before, after],
            cwd=cwd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        diff = subprocess.check_output(
            ["git", "diff", "--name-only", "--no-renames", "-z", before, after, "--"],
            cwd=cwd, stderr=subprocess.DEVNULL,
        )
        paths = [path for path in diff.decode("utf-8").split("\0") if path]
        site_fix = False
        if "firebase.json" in paths:
            old, new = (json.loads(subprocess.check_output(
                ["git", "show", f"{rev}:firebase.json"], cwd=cwd, stderr=subprocess.DEVNULL,
            ), object_pairs_hook=_unique_object) for rev in (before, after))
            site_fix = is_exact_hosting_site_addition(old, new)
        return choose_scope(paths, verified_site_addition=site_fix)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError, ValueError):
        return FULL


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    args = parser.parse_args()
    print(git_scope(args.before, args.after))
