# Quality validation

Discover the repository's toolchain and instructions before choosing commands. In preparation or review mode this discovery is read-only. Start with focused tests for changed behavior, then run configured lint, type-check, test, and build commands only when execution is explicitly requested and the change justifies them.

Common commands are examples, not defaults:

- Node.js: inspect the pinned package manager and `package.json` scripts before running `test`, `lint`, or `build`.
- Python: inspect `pyproject.toml` and use its configured environment, normally through `uv run`.
- Other ecosystems: use checked-in manifests, lockfiles, and task runners as the source of truth.

Before executing a check, inspect its command and configuration to confirm that it runs safely without production access. Repository test names alone do not establish isolation; do not run a configured integration test that writes to live services without authorization. Within an authorized implementation task, run necessary safe local checks without another confirmation.

Always inspect the complete in-scope diff and run git diff --check when local validation is in scope. Report commands exactly, distinguish observed passing checks from failed, skipped, pending, unavailable, and unrun checks, and do not infer CI, review, security, or deployment results from a local command. Do not weaken tests or bypass hooks to obtain a green result.
