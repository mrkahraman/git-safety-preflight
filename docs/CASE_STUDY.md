# Case study — from AI-generated prototype to verified Git preflight

## The engineering problem

An AI-assisted development workflow may produce correct-looking Git commands while operating in the wrong branch, pointing at an unexpected remote, or leaving uncommitted changes behind. A safe process needs to distinguish **observed repository state** from **proposed synchronization settings** before a human reviews any transmission.

The scope is deliberately limited to **read-only, offline inspection**. This demo makes no GitHub request and performs no commit, push, merge, or deployment.

## Design decisions

| Requirement | Implementation | Remaining boundary |
| --- | --- | --- |
| Unexpected branch must block | Compare observed branch against a `feature/` allowlist | The allowlist comes from user input, not a trusted policy server |
| Uncommitted changes must block | Read Git porcelain status and fail closed on errors | Ignored files and historical secrets are outside this check |
| Wrong destination must block | Compare both fetch and push URLs to one credential-free HTTPS GitHub URL | A later push must independently revalidate remote state |
| Private paths should not leak into reports | Return only repository basename and sanitized destination | Repository/branch names can still reveal information |
| Unknown state must not pass | Return `BLOCKED` and `UNKNOWN` on inspection failure | External Git executable and local Git config must be trusted |

## Lessons from AI-assisted prototyping

An earlier experimental inspector produced superficially convincing output but had defects in parsing Git worktree listings, remote URL sanitization, and treatment of failed Git status queries. Tests initially emphasized output *types* rather than behavioral correctness. Independent review changed the acceptance criteria: real disposable Git repositories, deliberate failure cases, URL mismatch tests, and explicit verification that no push is authorized.

This standalone sample is a fresh, small educational implementation informed by that experience. It does **not** include source or history from a private production system.

## Reproduce the behavior on Windows PowerShell

Run in the root of this standalone project. The following commands create a **new disposable local repository**; use a different folder if it already exists:

```powershell
$demo = Join-Path $env:TEMP 'git-preflight-public-demo'
if (Test-Path $demo) { throw 'Demo path already exists; choose a fresh path.' }
New-Item -ItemType Directory -Path $demo | Out-Null

git -C $demo init -b feature/demo
git -C $demo -c user.name=Demo -c user.email=demo@example.invalid `
    commit --allow-empty -m 'Initial synthetic commit'
git -C $demo remote add origin https://github.com/example-org/example-project.git

python -B git_safety_preflight.py --repo $demo `
    --source-branch feature/demo --target-branch feature/demo `
    --remote origin `
    --expected-remote-url https://github.com/example-org/example-project.git
```

Expected: `LOCAL_PREFLIGHT_PASSED` with `push_authorized: false` and `network_requests: 0`. No remote is contacted. If the demo folder was created incorrectly or Git is unavailable, the result must not be interpreted as a pass.

To demonstrate a blocked state without accessing GitHub:

```powershell
'Untracked local change' | Set-Content (Join-Path $demo 'new.txt')
# Repeat the preflight command above; expected: BLOCKED
```

Run the test suite:

```powershell
python -B -m unittest discover -s tests -v
```

The tests create disposable repositories to cover clean/dirty states, branch restrictions, URL credential leaks, remote mismatches and fail-closed errors.

## What the evidence does not prove

Passing tests does not establish that a repository is free of secrets, licensed correctly, production-ready, or safe to publish. This tool reports **preconditions**, not a security certification or permission to push. A publication workflow still needs a source review, comprehensive secret scan, third-party rights check, explicit human approval, and remote SHA verification after transmission.
