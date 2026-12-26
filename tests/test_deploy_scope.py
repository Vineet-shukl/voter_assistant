"""Firebase scopes must fail closed to the existing complete deployment."""

import json
import subprocess

from scripts.deploy_scope import FULL, HOSTING, choose_scope, git_scope, is_exact_hosting_site_addition


def test_static_and_associated_artifacts_select_hosting():
    assert choose_scope(["static/index.html", "static/privacy.css", "README.md",
                         "tests/test_privacy_notice.py", ".github/workflows/deploy.yml",
                         "scripts/deploy_scope.py", "tests/test_deploy_scope.py"]) == HOSTING


def test_backend_and_unknown_changes_keep_full_deploy():
    for path in ("functions/main.py", "firestore.rules", "firestore.indexes.json",
                 "firebase.json", ".firebaserc", "tests/test_api.py",
                 ".github/unknown.yml", "new-script.sh", "static/../functions/main.py"):
        assert choose_scope(["static/index.html", path]) == FULL, path
    assert choose_scope([]) == FULL
    assert choose_scope(["README.md"]) == FULL
    assert git_scope("0" * 40, "a" * 40) == FULL
    assert git_scope("HEAD~1", "HEAD") == FULL


def test_whole_push_detects_mixed_commits_and_rejects_unrelated_history(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path).decode().strip()

    git("init", "-q")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "Test fixture")
    (tmp_path / "README.md").write_text("start")
    git("add", ".")
    git("commit", "-qm", "base")
    base = git("rev-parse", "HEAD")
    (tmp_path / "static").mkdir()
    (tmp_path / "static/a b.html").write_text("front")
    git("add", ".")
    git("commit", "-qm", "static")
    static = git("rev-parse", "HEAD")
    assert git_scope(base, static, cwd=tmp_path) == HOSTING
    (tmp_path / "functions").mkdir()
    (tmp_path / "functions/main.py").write_text("backend")
    git("add", ".")
    git("commit", "-qm", "backend")
    backend = git("rev-parse", "HEAD")
    (tmp_path / "static/a b.html").write_text("front2")
    git("add", ".")
    git("commit", "-qm", "static2")
    final = git("rev-parse", "HEAD")
    assert git_scope(backend, final, cwd=tmp_path) == HOSTING
    assert git_scope(base, final, cwd=tmp_path) == FULL
    assert git_scope(final, base, cwd=tmp_path) == FULL
    assert git_scope("e" * 40, final, cwd=tmp_path) == FULL


def test_exact_site_fix_is_the_only_config_exception():
    before = {"hosting": {"public": "static"}, "functions": [{"source": "functions"}],
              "firestore": {"rules": "firestore.rules"}}
    after = {**before, "hosting": {**before["hosting"], "site": "voterwise-c0186"}}
    assert is_exact_hosting_site_addition(before, after)
    assert not is_exact_hosting_site_addition(before, {**after, "functions": []})
    assert not is_exact_hosting_site_addition(before, {**after, "firestore": {}})
    assert not is_exact_hosting_site_addition(before, {**after, "hosting": {"public": "other", "site": "voterwise-c0186"}})
    assert not is_exact_hosting_site_addition(before, {**after, "hosting": {"public": "static", "site": "other"}})
    assert not is_exact_hosting_site_addition({**before, "hosting": {"public": "static", "target": "old"}}, after)
    assert not is_exact_hosting_site_addition(after, after)
    assert choose_scope(["firebase.json", "scripts/deploy_scope.py"], verified_site_addition=True) == HOSTING
    for path in ("functions/main.py", "firestore.rules", ".firebaserc", "unknown.py"):
        assert choose_scope(["firebase.json", path], verified_site_addition=True) == FULL


def test_git_scope_verifies_site_fix_semantics(tmp_path):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path).decode().strip()

    git("init", "-q")
    git("config", "user.email", "fixture@example.invalid")
    git("config", "user.name", "Test fixture")
    config = {"hosting": {"public": "static"}, "functions": [{"source": "functions"}]}
    path = tmp_path / "firebase.json"
    path.write_text(json.dumps(config))
    git("add", ".")
    git("commit", "-qm", "before")
    before = git("rev-parse", "HEAD")
    config["hosting"]["site"] = "voterwise-c0186"
    path.write_text(json.dumps(config))
    git("add", ".")
    git("commit", "-qm", "site mapping")
    site_fix = git("rev-parse", "HEAD")
    assert git_scope(before, site_fix, cwd=tmp_path) == HOSTING
    config["functions"] = []
    path.write_text(json.dumps(config))
    git("add", ".")
    git("commit", "-qm", "unsafe function change")
    after = git("rev-parse", "HEAD")
    assert git_scope(before, after, cwd=tmp_path) == FULL
    assert git_scope(site_fix, after, cwd=tmp_path) == FULL
    path.write_text("not json")
    git("add", ".")
    git("commit", "-qm", "unreadable")
    assert git_scope(site_fix, git("rev-parse", "HEAD"), cwd=tmp_path) == FULL
