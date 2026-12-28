"""Read-only Git handoff. Report facts without reading candidate files or fetching refs."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def environment(env):
    declared = env.get("DOORKNOCK_ENV")
    if declared in ("local", "cloud"):
        return declared + " (declared)"
    if env.get("CODESPACES") == "true" or env.get("GITHUB_ACTIONS") == "true":
        return "cloud runner"
    if env.get("CODEX_ELECTRON_RESOURCES_PATH") and env.get("CODEX_WINDOWS_REGISTERED_CORE"):
        return "Windows desktop checkout"
    return "unknown"


def inspect(root=ROOT, live=False):
    def git(*args):
        return subprocess.run(
            ["git", "--no-optional-locks", "-c", "credential.interactive=false", *args],
            cwd=root, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}, timeout=15,
        ).stdout.decode("utf-8", "replace").strip()

    head = git("rev-parse", "HEAD")
    branch = git("branch", "--show-current")
    status = git("status", "--porcelain=v1", "-z", "--untracked-files=normal")
    report = dict(environment=environment(os.environ), os=platform.system(), branch=branch or "detached",
                  head=head, dirty=bool(status), upstream=None, cached_ahead=None, cached_behind=None,
                  live="unchecked", private_tracked=False)
    paths = git("ls-files", "-z").split("\0")
    for path in paths:
        name = path.lower().split("/")[-1]
        if ({"workspace", "data"}.intersection(path.lower().split("/")) or name == ".env"
                or (name.startswith(".env.") and name != ".env.example")
                or name.endswith((".db", ".db-shm", ".db-wal"))):
            report["private_tracked"] = True
            break
    if not branch:
        return report
    tracking = git("for-each-ref", "--format=%(upstream:short)%09%(upstream:remotename)%09%(upstream:remoteref)",
                   "refs/heads/" + branch).splitlines()
    if not tracking or tracking[0].count("\t") != 2:
        return report
    upstream, remote, ref = tracking[0].split("\t")
    report["upstream"] = upstream
    try:
        ahead, behind = git("rev-list", "--left-right", "--count", "HEAD...@{upstream}").split()
        report.update(cached_ahead=int(ahead), cached_behind=int(behind))
    except subprocess.CalledProcessError:
        pass  # A deleted tracking ref cannot establish a clean comparison.
    if live and remote and remote != "." and ref.startswith("refs/heads/"):
        try:
            refs = git("ls-remote", "--exit-code", "--refs", "--", remote, ref)
            sha = next(line.split("\t")[0] for line in refs.splitlines() if line.endswith("\t" + ref))
            report["live"] = "identical" if sha == head else "different"
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired, StopIteration):
            report["live"] = "unavailable"
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Check the configured upstream over the network")
    args = parser.parse_args()
    try:
        result = inspect(live=args.live)
    except (OSError, subprocess.SubprocessError):
        print("Unable to inspect checkout and HEAD.", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2))
    return int(result["dirty"] or result["private_tracked"] or result["cached_ahead"] != 0
               or result["cached_behind"] != 0 or (args.live and result["live"] != "identical"))


if __name__ == "__main__":
    sys.exit(main())
