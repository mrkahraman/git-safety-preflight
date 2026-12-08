# Security and limitations

This package is an educational example, **not an authorization engine** and not a comprehensive secret scanner.

- Commands issued by this package are local Git inspection queries, not network operations.
- It does not upload data or authenticate to GitHub.
- `LOCAL_PREFLIGHT_PASSED` means a few local conditions passed at that instant; it is **never authorization** to push or publish.
- Passing checks cannot guarantee that repository history is free of secrets, proprietary code, third-party material, personal data, or licensing restrictions.
- Git's normal status reporting omits **ignored files**. `CLEAN` means no reported staged, tracked, or untracked changes; it is **not** a data-classification or secret-scan result.
- The approved source branch, destination, and remote URL are provided by the caller. This educational tool **does not cryptographically authenticate approval policy or the user's identity**.
- Git configuration, hooks, and external executables are part of the invoking machine's trust boundary; do not run this on untrusted repositories without additional isolation.
- A future push workflow must independently scan all history and staged content, revalidate remote state, obtain explicit human authorization, and verify the resulting remote commit.
- The demonstrated checks can become stale immediately after inspection and do not lock the repository.
- Repository names and branch names are included in output; avoid publishing reports from private projects without reviewing them.
- Remote URLs must use credential-free HTTPS GitHub paths. Other URL forms are deliberately unsupported.

For vulnerabilities in the demo itself, do not include passwords, tokens, private URLs, or personal documents in a public issue.
