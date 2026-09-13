# Workflow examples

## Bug fix

```text
fix(auth): reject expired sessions

Closes #123
```

## Pull-request summary

```markdown
## Summary

- reject expired sessions before protected handlers run
- add regression coverage for the expiry boundary

## Verification

- `pnpm test auth`: passed

Closes #123
```

## Related work that should not close an issue

```text
Refs #123
```
