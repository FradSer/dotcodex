# Failure resolution

Record each failure with the exact command, exit status, and relevant output. Separate local code failures from authentication, permission, missing-secret, flaky, timeout, and runner failures.

For a verified local code or test failure in an explicitly requested implementation task:

1. reproduce it;
2. add or update a meaningful regression when the behavior changed;
3. make the smallest fix;
4. rerun the affected check;
5. inspect the full diff and repeat only while the evidence shows a change-caused failure.

In preparation or review mode, do not fix, commit, push, or rerun mutating workflows. Report the blocker and a safe next command.

Stop and report authentication, permission, missing-secret, infrastructure, flaky, or unrelated failures. Do not weaken tests, bypass hooks, retry with a different provider, or claim a check passed because a later command was green. Report unrun checks explicitly.
