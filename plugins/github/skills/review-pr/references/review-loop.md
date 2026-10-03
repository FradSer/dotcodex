# Review loop

The bundled Bash poller is read-only. It reports terminal check buckets and new issue-level, inline, and review-summary comments. It does not reply, hide, resolve, commit, push, edit, or merge.

## Scope and duration

Normalize the PR to a number and resolve REPO from PR metadata. Select an interval from the observed PR size:

| additions + deletions | interval |
| --- | --- |
| under 200 | 180 seconds |
| 200–1000 | 300 seconds |
| over 1000 | 480 seconds |

Never pass an interval under 60 seconds. Pass a maximum duration (default 7200 seconds) and stop at the cap or the user’s signal:

```bash
PR=<number> REPO=<owner>/<repo> INTERVAL=<seconds> MAX_SECONDS=<seconds> \
  bash <installed-skill-directory>/scripts/review-loop.sh
```

The script requires `gh`, `jq` and `uv`. Every GitHub command is bounded by the remaining watch duration; exit 124 reports an expired deadline. A transient API failure is reported and keeps the previous comment cursor so the window is retried. Report persistent failures instead of claiming the stream is complete.

## Event handling

- ci pass/fail/cancel/skipping: report the check and link. A terminal bucket is not proof that all checks pass.
- comment: read the full thread and current diff before triage.
- review summary: inspect actionable child comments; an approval summary needs no invented reply.

Review-only mode reports findings and stops. For explicit response/fix mode, verify each comment skeptically, then adopt only safe and demonstrably correct changes. Inline replies use the inline reply endpoint; issue-level replies use a new PR comment. Hide or resolve only after the response succeeds. Keep ambiguous design or scope decisions open for the user.

Do not spawn a second agent merely because comments arrived. Delegate only when the current runtime exposes an agent tool and the user requested parallel review.

## Stop conditions

Normal stop requires the user’s stop signal and a report of the current CI/comment state. The hard cap always stops the poller; surface unsettled checks or comments. An empty poll is not evidence that the PR is settled.
