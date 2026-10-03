# Issue Structure Requirements

## Title

- Maximum 70 characters
- Imperative mood, no emojis
- Optional prefix: `[Bug]`, `[Feature]`, `[Epic]`

## Labels

Inspect the repository's existing labels. Use a priority or type label only when requested or required by its template; do not create a default taxonomy.

## Body Template

### Bug Report

```markdown
## Description
Clear description of the bug

## Steps to Reproduce
1. Go to '...'
2. Click on '...'
3. See error

## Expected Behavior
What should happen

## Environment
- OS:
- Version:
```

### Feature Request

```markdown
## Problem
What problem does this solve

## Proposed Solution
What you want to happen

## Acceptance Criteria
- [ ] Criterion 1
- [ ] Criterion 2
```

### Epic

```markdown
## Overview
High-level description and business value

## Child Issues
- #123 - Issue title
- #124 - Issue title

## Success Metrics
How to measure success
```

## Issue Forms (YAML)

When project uses YAML forms, detect and follow the schema:

```yaml
name: Bug Report
title: "[Bug]: "
labels: ["bug"]
body:
  - type: textarea
    id: description
    attributes:
      label: Description
    validations:
      required: true
```

## Auto-Closing Keywords

Auto-closing keywords (`Closes`/`Fixes`/`Resolves #N`) only close the linked issue when the PR merges into the default branch — see [auto-closing guidance](../../../references/auto-closing-keywords.md) for the limitation, keyword table, and rules.

## Template Compliance

When project has issue templates:
1. Inspect `.github/ISSUE_TEMPLATE/` and applicable contribution guidance; use `gh issue create --help` to confirm supported template flags.
2. Select appropriate template
3. Fill all required fields
4. Maintain template structure
