"""Conservatively choose Firebase deployment scope for a complete main push."""

import argparse
from pathlib import PurePosixPath
import re
import subprocess

FULL = "functions,hosting,firestore"
HOSTING = "hosting"
ASSOCIATED = {
    "README.md",
    ".github/workflows/deploy.yml",
    ".github/workflows/privacy-check.yml",
    "scripts/deploy_scope.py",
    "tests/test_deploy_scope.py",
    "tests/test_privacy_notice.py",
    "tests/privacy_browser.py",
}


def choose_scope(paths):
    """Only a nonempty, positively identified static change can skip backend."""
    paths = tuple(paths)
    if not paths or not any(path.startswith("static/") for path in paths):
        return FULL
    for path in paths:
        pure = PurePosixPath(path)
        if pure.is_absolute() or ".." in pure.parts or path == "static/":
            return FULL
        if not path.startswith("static/") and path not in ASSOCIATED:
            return FULL
    return HOSTING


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
        paths = diff.decode("utf-8").split("\0")
        return choose_scope(path for path in paths if path)
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return FULL


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    args = parser.parse_args()
    print(git_scope(args.before, args.after))
