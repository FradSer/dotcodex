# Global Markdown control plane

Codex and Pi share the task registry, Markdown documents and state under
`~/.sdlc`. The Codex hooks call the engine. The Pi recorder uses the same
task lock when it updates documents. Worktrees hold no SDLC files.

See the [engine contract](../plugins/sdlc/skills/sdlc/references/commands.md)
for task selection, archiving, abort recovery and lock handling.
