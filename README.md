# Git Safety Preflight

A small, **offline and read-only** Python reference implementation for checking whether a local Git worktree meets explicit synchronization *preconditions*.

This demonstration is derived from engineering lessons learned while developing a larger private automation system. It is intentionally **standalone** and contains no private application source, deployment configuration, model assets, personal logs, or operational credentials.

## What it checks

- Actual Git branch, current commit, clean/dirty worktree status, and number of linked worktrees
- Explicitly approved source/target **feature branches** (protected branches are rejected)
- One credential-free HTTPS GitHub destination, matching both configured fetch and push URLs
- Fail-closed errors when local Git state cannot be validated

All checks are local. This project has **no `push`, `fetch`, `merge`, or deploy implementation**. A successful report is never permission to publish. Caller-supplied branch and URL values are **proposals, not trusted authorization policy**.

## Try it locally

Requirements: Python 3.10+ and Git on `PATH`. No paid services or Python package dependencies.

```powershell
python -B -m unittest discover -s tests -v
```

For your own disposable local repository, configure a synthetic or explicitly permitted remote and run:

```powershell
python -B git_safety_preflight.py --repo . `
    --source-branch feature/demo `
    --target-branch feature/demo `
    --remote origin `
    --expected-remote-url https://github.com/example-org/example-project.git
```

The command returns `LOCAL_PREFLIGHT_PASSED` or `BLOCKED`, with no network contact. The example URL is fictitious; replace it with a credential-free URL you own or are authorized to inspect. The script does not use or transmit any tokens. It may return `BLOCKED` in your current directory because the branch, remote, or cleanliness check differs from the explicit example settings.

For a predictable demonstration, create a **disposable local Git repository** following the instructions in [the reproducible case study](docs/CASE_STUDY.md). [Example JSON output](examples/synthetic_report.json) is illustrative, not a result from a real GitHub repository.

## Design and verification

- Allowlist validation rather than assuming any branch is safe
- Separate **observed** Git state from **approved** synchronization settings
- Redact paths and invalid remote addresses from reports
- Prefer an explicit block over an uncertain pass
- Use disposable local Git repositories for behavioral tests
- Validate both configured fetch and push URLs, and reject ambiguous GitHub URLs
- Use consistent line endings for source files across Windows and other platforms

See [Security and limitations](docs/SECURITY.md) for what this tool **does not** protect against. These include ignored files, secrets in repository history, and changes between preflight and a later push.

## Engineering case study

[Why this tool was built and how it was verified](docs/CASE_STUDY.md) summarizes the requirements, trust boundaries, design decisions, tests, and lessons from AI-assisted prototyping and independent review.

## Development note

AI coding assistance was used during the broader engineering workflow. This public educational example has its own tests and is not presented as a production synchronization platform.

## License

MIT — see [LICENSE](LICENSE). This license applies only to the files in **this standalone repository**, not to private projects, brand assets, or other software.
