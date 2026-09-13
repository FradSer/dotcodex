# Quality validation

Discover the repository's toolchain and instructions before choosing commands. Start with focused tests for the changed behavior, then run the configured lint, type-check, test, and build commands justified by the change.

Common commands are examples, not defaults:

- Node.js: inspect the pinned package manager and `package.json` scripts before running `test`, `lint`, or `build`.
- Python: inspect `pyproject.toml` and use its configured environment, normally through `uv run`.
- Other ecosystems: use checked-in manifests, lockfiles, and task runners as the source of truth.

Always inspect the complete in-scope diff and run `git diff --check`. Report commands exactly, distinguish passing checks from unrun checks, and do not weaken tests or bypass hooks to obtain a green result.
