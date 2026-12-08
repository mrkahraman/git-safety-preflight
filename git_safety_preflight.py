"""Offline, read-only Git inspection and publication preflight demonstration.

This module cannot commit, merge, fetch, push, or deploy. Its result NEVER
constitutes authorization to publish or transmit a repository.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

FEATURE_BRANCH = re.compile(r"^feature/[A-Za-z0-9][A-Za-z0-9._/-]*$")
REMOTE_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
SHA = re.compile(r"^[a-fA-F0-9]{40,64}$")
REPO_PART = re.compile(r"^[A-Za-z0-9_.-]+$")


class InspectionError(Exception):
    """The local repository cannot be inspected safely."""


def github_destination(url: str) -> str | None:
    """Accept only credential-free HTTPS GitHub owner/repo URLs."""
    try:
        parsed = urlsplit(url)
    except ValueError:
        return None
    # Do not accept userinfo, alternate hosts, query strings, or fragments.
    if (parsed.scheme != "https" or parsed.netloc != "github.com"
            or parsed.query or parsed.fragment):
        return None
    # Require exactly /owner/repo(.git). Do not normalize misleading paths.
    if (not parsed.path.startswith("/") or parsed.path.startswith("//")
            or parsed.path.endswith("/")):
        return None
    path = parsed.path[1:]
    if path.endswith(".git"):
        path = path[:-4]
    parts = path.split("/")
    if (len(parts) != 2 or any(x in (".", "..") for x in parts)
            or not all(REPO_PART.fullmatch(x) for x in parts)):
        return None
    return "github.com/" + "/".join(parts)


def git_local(repo: Path, args: list[str], *, executable: str = "git") -> str:
    """Run one local-only Git query without exposing stderr or local paths."""
    command = [executable, "--no-optional-locks", "-c", "core.fsmonitor=false",
               "-c", "core.untrackedCache=false", *args]
    try:
        result = subprocess.run(
            command, cwd=repo, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=8,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise InspectionError("Local Git command unavailable or timed out") from exc
    if result.returncode != 0:
        raise InspectionError("Local Git query failed")
    return result.stdout.strip()


def inspect(repo_path: str | Path) -> dict:
    """Return a limited, sanitized local Git snapshot or an error."""
    repo = Path(repo_path).resolve()
    try:
        root = git_local(repo, ["rev-parse", "--show-toplevel"])
        branch = git_local(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
        sha = git_local(repo, ["rev-parse", "--verify", "HEAD"])
        if not SHA.fullmatch(sha):
            raise InspectionError("Invalid local HEAD")
        dirty = bool(git_local(repo, ["status", "--porcelain=v1", "--untracked-files=all"]))
        trees = git_local(repo, ["worktree", "list", "--porcelain"])
        return {
            "repository_name": Path(root).name,  # not the absolute path
            "current_branch": branch,
            "head_commit": sha,
            "working_tree": "DIRTY" if dirty else "CLEAN",
            "worktree_count": sum(line.startswith("worktree ") for line in trees.splitlines()),
        }
    except InspectionError:
        return {"error": "Local Git inspection failed", "working_tree": "UNKNOWN"}


def preflight(repo_path: str | Path, *, source_branch: str, target_branch: str,
              remote_name: str, expected_remote_url: str) -> dict:
    """Evaluate local conditions only. A passing result is not push approval."""
    repo = Path(repo_path).resolve()
    state = inspect(repo)
    checks: dict[str, bool] = {}
    blockers: list[str] = []
    destination = github_destination(expected_remote_url)

    checks["state_available"] = "error" not in state
    if not checks["state_available"]:
        blockers.append("Local repository state unavailable")

    checks["approved_source_branch"] = (
        checks["state_available"] and state["current_branch"] == source_branch
        and bool(FEATURE_BRANCH.fullmatch(source_branch))
    )
    if not checks["approved_source_branch"]:
        blockers.append("Unexpected or protected source branch")

    checks["clean_worktree"] = (
        checks["state_available"] and state["working_tree"] == "CLEAN"
    )
    if not checks["clean_worktree"]:
        blockers.append("Working tree dirty or unknown")

    checks["target_allowed"] = (
        target_branch == source_branch and bool(FEATURE_BRANCH.fullmatch(target_branch))
    )
    if checks["target_allowed"]:
        try:
            git_local(repo, ["check-ref-format", "--branch", target_branch])
        except InspectionError:
            checks["target_allowed"] = False
    if not checks["target_allowed"]:
        blockers.append("Target branch not permitted")

    checks["approved_destination"] = destination is not None
    checks["approved_remote"] = False
    if destination is not None and REMOTE_NAME.fullmatch(remote_name):
        try:
            fetch = git_local(repo, ["remote", "get-url", "--all", remote_name]).splitlines()
            push = git_local(repo, ["remote", "get-url", "--push", "--all", remote_name]).splitlines()
            checks["approved_remote"] = (
                fetch == [expected_remote_url] and push == [expected_remote_url]
            )
        except InspectionError:
            pass
    if not checks["approved_destination"] or not checks["approved_remote"]:
        blockers.append("Remote or destination not verified")

    return {
        "result": "LOCAL_PREFLIGHT_PASSED" if not blockers else "BLOCKED",
        "push_authorized": False,
        "network_requests": 0,
        "observed": state,
        "approved_source_branch": source_branch,
        "proposed_target_branch": target_branch,
        "destination": destination or "[redacted remote]",
        "checks": checks,
        "blockers": blockers,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Offline Git safety preflight demo")
    parser.add_argument("--repo", required=True)
    parser.add_argument("--source-branch", required=True)
    parser.add_argument("--target-branch", required=True)
    parser.add_argument("--remote", required=True)
    parser.add_argument("--expected-remote-url", required=True)
    args = parser.parse_args()
    report = preflight(
        args.repo, source_branch=args.source_branch,
        target_branch=args.target_branch, remote_name=args.remote,
        expected_remote_url=args.expected_remote_url,
    )
    print(json.dumps(report, indent=2, ensure_ascii=True))
    return 0 if report["result"] == "LOCAL_PREFLIGHT_PASSED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
