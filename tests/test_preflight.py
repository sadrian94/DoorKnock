"""Git checks use disposable repositories and never contact the network."""
import subprocess

from scripts.preflight import environment, inspect


def test_preflight_distinguishes_cached_and_live_refs(tmp_path, monkeypatch):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path).strip()

    git("init", "-q", "-b", "main")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-qm", "fixture")
    assert inspect(tmp_path)["upstream"] is None
    git("remote", "add", "fixture", str(tmp_path))
    git("update-ref", "refs/remotes/fixture/source", "HEAD")
    git("branch", "--set-upstream-to=fixture/source")
    run = subprocess.run
    heads = [git("rev-parse", "HEAD"), b"1" * 40]

    def mock_remote(cmd, **kwargs):
        if "ls-remote" not in cmd:
            return run(cmd, **kwargs)
        assert cmd[-2:] == ["fixture", "refs/heads/source"]
        if not heads:
            raise subprocess.TimeoutExpired(cmd, 15)
        return subprocess.CompletedProcess(cmd, 0, heads.pop(0) + b"\trefs/heads/source\n")

    monkeypatch.setattr(subprocess, "run", mock_remote)
    result = inspect(tmp_path, live=True)
    assert not result["dirty"] and result["live"] == "identical"
    assert result["cached_ahead"] == result["cached_behind"] == 0
    assert inspect(tmp_path, live=True)["live"] == "different"
    assert inspect(tmp_path, live=True)["live"] == "unavailable"
    (tmp_path / ".env").write_text("placeholder")
    assert inspect(tmp_path)["dirty"]
    git("add", "-f", ".env")
    assert inspect(tmp_path)["private_tracked"]
    git("checkout", "-q", "--detach")
    assert inspect(tmp_path)["branch"] == "detached"


def test_environment_avoids_guessing_from_os_or_sandbox():
    assert environment({"CODEX_CI": "1"}) == "unknown"
    assert environment({"CODESPACES": "true"}) == "cloud runner"
    assert environment({"DOORKNOCK_ENV": "local"}) == "local (declared)"
