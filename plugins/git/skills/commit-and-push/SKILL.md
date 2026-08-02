---
name: commit-and-push
description: Creates a conventional git commit using git-agent and pushes to the remote repository when the user asks to commit and push changes. The executing AI auto-derives its own co-author string from its runtime model identity (e.g., `DeepSeek V4 Flash <noreply@deepseek.com>`, `Claude Opus 4.7 <noreply@anthropic.com>`, `Grok 4.5 <noreply@x.ai>`) and passes it to `--co-author`.
---

# Commit and Push

CRITICAL:
- Do NOT run `git status`, `git diff`, `git log`, or any other commands before `git-agent commit`.
- Always pass `--co-author` to `git-agent commit`. Self-derive from your own runtime model identity: take the model identifier from your own system prompt, map it to a provider domain via the table below, normalize the variant (see step 2), and build `<Display Name> <noreply@<domain>>`. Never run a commit without `--co-author`.

1. Derive a one-sentence intent from the conversation.
2. Resolve `<co-author>`: pick the row below whose model-prefix matches the model named in your own system prompt, normalize the variant — strip `[...]` context annotations (e.g. `[1m]`), replace `-`/`_` with spaces, join consecutive digit tokens with `.`, title-case each word (e.g. `deepseek-v4-flash[1m]` → `DeepSeek V4 Flash`) — and build `<Display Name> <noreply@<domain>>` (e.g. `Claude Opus 4.7 <noreply@anthropic.com>`, `Grok 4.5 <noreply@x.ai>`, `GLM-4.5 <noreply@zhipuai.cn>`).

   | Model prefix | Display Name | noreply domain |
   |---|---|---|
   | `claude-` / `Claude` (Fable/Opus/Sonnet/Haiku) | Claude <variant> | anthropic.com |
   | `gpt-` / `o1-` / `o3-` / `openai` | GPT <variant> | openai.com |
   | `gemini-` / `Gemini` | Gemini <variant> | google.com |
   | `grok` / `Grok` / `xai` / `xAI` | Grok <variant> | x.ai |
   | `glm-` / `GLM` / `chatglm` | GLM <variant> | zhipuai.cn |
   | `qwen` | Qwen <variant> | qwen.ai |
   | `deepseek` | DeepSeek <variant> | deepseek.com |
   | `moonshot` / `kimi` | Kimi <variant> | moonshot.ai |

   If the model name matches no row, default to `Claude <model-identifier> <noreply@anthropic.com>` (the host that runs this marketplace), using the raw model identifier as the display name, and proceed — do not block the commit on attribution ambiguity.
3. Run: `git-agent commit --intent "<intent>" --co-author "<co-author>"`
4. On auth error (401), retry the same command with `--free` appended; keep the `--co-author` flag.
5. Fallback (binary unavailable): manual `git commit` with Conventional Commits format via HEREDOC, including a `Co-Authored-By: <co-author>` trailer in the message body.
6. `git push` (add `-u origin <branch>` if upstream not set).
7. Report the commit hash, branch, and push result. Stop and report actionable errors for authentication, protected branches, rejected pushes, or conflicts.

CLI reference: `references/cli.md`
