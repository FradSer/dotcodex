# Commit standards

Follow the repository's own contribution instructions first. When it has no commit convention, use a lowercase Conventional Commit title under 50 characters:

```text
<type>(<optional-scope>): <imperative summary>
```

Use the narrowest applicable type, such as `feat`, `fix`, `docs`, `refactor`, `test`, `build`, or `chore`. Keep each commit to one logical change, explain non-obvious motivation in the body, and never bypass hooks or include unrelated working-tree changes.

Before committing, run the checks required by the repository and inspect the staged diff for secrets, generated noise, and unintended public-interface changes.
