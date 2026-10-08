#!/usr/bin/env bash
# review-loop.sh — CI + PR-comment polling loop for /github:review-pr.
#
# Emits one tagged stdout line per new event for the caller to consume while
# the polling loop is running.
#
# Output format:
#   [ci] <name>: <bucket> <link>           — terminal CI state and observed run link
#   [comment] issue  node=<id> id=<n> @<user>: <body>       — new issue-level comment
#   [comment] inline node=<id> id=<n> @<user> <path>:<line>: <body>  — new inline review comment
#   [comment] review node=<id> id=<n> @<user> [<STATE>]: <body>      — new review summary
#
# Usage:
#   PR=<n> REPO=<owner>/<repo> INTERVAL=<sec> MAX_SECONDS=<sec> bash review-loop.sh
#   bash review-loop.sh --pr <n> --repo <owner>/<repo> [--interval <sec>] [--max-seconds <sec>]
#
# Env vars (PR / REPO / INTERVAL / MAX_SECONDS) take precedence over flags so the skill can
# pass them through the caller's environment.

set -u

PR="${PR:-}"
REPO="${REPO:-}"
INTERVAL="${INTERVAL:-}"
MAX_SECONDS="${MAX_SECONDS:-}"

while [ $# -gt 0 ]; do
  case "$1" in
    # Flags fill in only when the env var is unset, so env vars keep precedence
    # over flags (as the header above documents). Guard `$# -ge 2` BEFORE
    # touching `$2` — under `set -u` an absent `$2` would crash the watch, and
    # `shift 2` with too few args would spin forever. A flag missing its value
    # errors out cleanly instead.
    --pr)        if [ $# -ge 2 ]; then [ -z "${PR:-}" ] && PR="$2"; shift 2; else echo "review-loop.sh: $1 requires a value" >&2; exit 2; fi ;;
    --repo)      if [ $# -ge 2 ]; then [ -z "${REPO:-}" ] && REPO="$2"; shift 2; else echo "review-loop.sh: $1 requires a value" >&2; exit 2; fi ;;
    --interval)  if [ $# -ge 2 ]; then [ -z "${INTERVAL:-}" ] && INTERVAL="$2"; shift 2; else echo "review-loop.sh: $1 requires a value" >&2; exit 2; fi ;;
    --max-seconds) if [ $# -ge 2 ]; then [ -z "${MAX_SECONDS:-}" ] && MAX_SECONDS="$2"; shift 2; else echo "review-loop.sh: $1 requires a value" >&2; exit 2; fi ;;
    -h|--help)
      sed -n '2,22p' "$0"; exit 0 ;;
    *) echo "unknown arg: $1" >&2; exit 2 ;;
  esac
done

# Apply defaults AFTER flag parsing so flags are honored when the environment is unset.
INTERVAL="${INTERVAL:-300}"
MAX_SECONDS="${MAX_SECONDS:-7200}"

if [ -z "$PR" ] || [ -z "$REPO" ]; then
  echo "review-loop.sh: --pr and --repo (or PR/REPO env) are required" >&2
  exit 2
fi

if ! [[ "$PR" =~ ^[0-9]+$ ]] || [ "$PR" -le 0 ]; then
  echo "review-loop.sh: --pr must be a positive integer" >&2
  exit 2
fi

if ! [[ "$REPO" =~ ^[^[:space:]]+/[^[:space:]]+$ ]]; then
  echo "review-loop.sh: --repo must contain an owner/repository value" >&2
  exit 2
fi

# INTERVAL sanity: must be an integer and never faster than once per minute.
if ! [[ "$INTERVAL" =~ ^[0-9]+$ ]]; then
  echo "review-loop.sh: --interval must be an integer" >&2
  exit 2
elif [ "$INTERVAL" -lt 60 ]; then
  INTERVAL=60
fi

if ! [[ "$MAX_SECONDS" =~ ^[0-9]+$ ]] || [ "$MAX_SECONDS" -le 0 ]; then
  echo "review-loop.sh: --max-seconds must be a positive integer" >&2
  exit 2
fi

for dependency in gh jq date sleep uv; do
  if ! command -v "$dependency" >/dev/null 2>&1; then
    echo "review-loop.sh: required command not found: $dependency" >&2
    exit 127
  fi
done

SECONDS=0
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
last_ci=$'\n'
ci_readable=false

deadline_exit() {
  echo "[watch] watch deadline reached: $MAX_SECONDS seconds" >&2
  if [ "$ci_readable" != true ] || [ "$last_ci" = $'\n' ]; then
    echo "[watch] CI status remains unverified" >&2
  fi
  local name bucket link
  while IFS=$'\t' read -r name bucket link; do
    [ -z "$name" ] && continue
    echo "[watch] last observed CI: $name: $bucket${link:+ $link}" >&2
  done <<<"$last_ci"
  exit 124
}

bounded_gh() {
  local remaining=$(( MAX_SECONDS - SECONDS ))
  if [ "$remaining" -le 0 ]; then
    echo "review-loop.sh: watch deadline reached" >&2
    return 124
  fi
  uv run --no-project python "$SCRIPT_DIR/bounded-command.py" "$remaining" gh "$@"
}

# Seed `since` to the PR's creation time (not launch time) so pre-existing
# comments posted before the skill started surface on poll 1. GitHub's ?since=
# is inclusive (>=); we advance it to `now` after each poll so only genuinely
# new comments are fetched next time.
metadata_status=0
since=$(bounded_gh pr view "$PR" --repo "$REPO" --json createdAt --jq '.createdAt') || metadata_status=$?
if [ "$metadata_status" -ne 0 ]; then
  [ "$metadata_status" -eq 124 ] && deadline_exit
  echo "review-loop.sh: unable to read PR metadata; check gh authentication and repository access" >&2
  exit 1
fi

if ! [[ "$since" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}T[^[:space:]]+Z$ ]]; then
  echo "review-loop.sh: gh returned an invalid PR creation timestamp" >&2
  exit 1
fi

# Dedup sets, space-padded so `case *" $key "*` substring-match works.
seen_comments=" "

# Track each check's latest bucket and link so recurring failures and new
# rerun links are reported. Tab-separated fields preserve spaces in names.
# Plain strings keep this compatible with macOS Bash 3.2. Quoting the name
# treats matrix glob characters literally while the trailing * matches fields.
set_ci_bucket() {  # args: name bucket link
  local name="$1" bucket="$2" link="$3" line tmp=$'\n'
  while IFS= read -r line; do
    [ -z "$line" ] && continue
    [[ "$line" == "${name}"$'\t'* ]] || tmp="$tmp$line"$'\n'
  done <<<"$last_ci"
  last_ci="${tmp}${name}"$'\t'"${bucket}"$'\t'"${link}"$'\n'
}

emit_comment() {  # args: id  line
  [ -z "${1:-}" ] && return
  case "$seen_comments" in
    *" $1 "*) ;;
    *) echo "$2"; seen_comments="$seen_comments$1 " ;;
  esac
}

while true; do
  now=$(date -u +%Y-%m-%dT%H:%M:%SZ)

  # --- CI: emit each check whose bucket changed since the last poll (pass/fail/cancel/skip).
  # Only suppress when the bucket is UNCHANGED from last poll, so a regression
  # (fail→pass→fail) re-emits the recurring failure rather than silently dropping it.
  checks_status=0
  checks=$(bounded_gh pr checks "$PR" --repo "$REPO" --json name,bucket,link) || checks_status=$?
  [ "$checks_status" -eq 124 ] && deadline_exit
  # gh returns 1 for failed checks and 8 for pending checks with valid JSON.
  if [[ "$checks_status" =~ ^(0|1|8)$ ]] && jq -e '
      type == "array" and all(.[];
        type == "object"
        and (.name | type == "string" and length > 0)
        and (.bucket | . == "pass" or . == "fail" or . == "pending" or . == "skipping" or . == "cancel")
        and (.link == null or (.link | type == "string")))
      ' >/dev/null 2>&1 <<<"$checks"; then
    ci_readable=true
    while IFS=$'\t' read -r name bucket link; do
      [ -z "$name" ] && continue
      # A rerun can retain its bucket but have a different evidence link.
      case "$last_ci" in *$'\n'"${name}"$'\t'"${bucket}"$'\t'"${link}"$'\n'*) continue ;; esac
      [ "$bucket" != pending ] && echo "[ci] $name: $bucket${link:+ $link}"
      set_ci_bucket "$name" "$bucket" "$link"
    done < <(jq -r '.[] | "\(.name)\t\(.bucket)\t\(.link // "")"' <<<"$checks")
  else
    ci_readable=false
    echo "[watch] CI read failed; checks remain unverified" >&2
  fi

  # Only advance `since` when the comment-fetching API calls all succeeded.
  # If a transient failure (rate limit, network) dropped a call, reusing the
  # old `since` next poll re-fetches that window — `seen_comments` dedups any
  # repeats, so no comment is permanently missed. Failing forward to `now`
  # would silently drop every comment posted during the failed window.
  api_ok=true

  # --- Issue-level comments (?since= is inclusive; dedup by node_id).
  # Comment bodies are untrusted. A response marker quoted by a reviewer does
  # not establish authorship and must not suppress their feedback.
  # `--paginate` walks every page: poll 1 seeds `since` to the PR creation time,
  # so the whole comment history is in scope and a PR with >30 comments (GitHub's
  # default page size) would otherwise have its tail silently dropped before
  # `since` advances to `now`. node_id dedup handles repeats across polls.
  # node=<id> (GraphQL node_id, for hide/resolve) and id=<n> (REST numeric id,
  # for the /comments/<id>/replies endpoint) are both carried on the emitted
  # line so the closeout steps can key on either without a second API fetch.
  if issue_comments=$(bounded_gh api --paginate "repos/$REPO/issues/$PR/comments?since=$since" \
      --jq '.[] | "\(.node_id)\t[comment] issue node=\(.node_id) id=\(.id) @\(.user.login): \(.body | gsub("\n";" "))"'); then
    while IFS=$'\t' read -r id line; do
      emit_comment "$id" "$line"
    done <<<"$issue_comments"
  else
    [ "$?" -eq 124 ] && deadline_exit
    echo "[watch] issue comment read failed; retaining cursor" >&2
    api_ok=false
  fi

  # --- Inline review comments, including feedback quoting response markers.
  if inline_comments=$(bounded_gh api --paginate "repos/$REPO/pulls/$PR/comments?since=$since" \
      --jq '.[] | "\(.node_id)\t[comment] inline node=\(.node_id) id=\(.id) @\(.user.login) \(.path):\(.line // .original_line): \(.body | gsub("\n";" "))"'); then
    while IFS=$'\t' read -r id line; do
      emit_comment "$id" "$line"
    done <<<"$inline_comments"
  else
    [ "$?" -eq 124 ] && deadline_exit
    echo "[watch] inline comment read failed; retaining cursor" >&2
    api_ok=false
  fi

  # --- Review summaries. Fetch all non-PENDING and dedup by node_id client-side,
  # which avoids the fragile `submitted_at > since` string compare (that dropped
  # reviews posted in the launch second). `--paginate` walks every page (GitHub's
  # default page size is 30) so a long-lived PR with >30 reviews doesn't silently
  # drop the tail; node_id dedup handles the repeats across polls.
  if review_summaries=$(bounded_gh api --paginate "repos/$REPO/pulls/$PR/reviews" \
      --jq '.[] | select(.state != "PENDING") | "\(.node_id)\t[comment] review node=\(.node_id) id=\(.id) @\(.user.login) [\(.state)]: \(.body | gsub("\n";" "))"'); then
    while IFS=$'\t' read -r id line; do
      emit_comment "$id" "$line"
    done <<<"$review_summaries"
  else
    [ "$?" -eq 124 ] && deadline_exit
    echo "[watch] review summary read failed; retaining cursor" >&2
    api_ok=false
  fi

  [ "$api_ok" = true ] && since=$now

  remaining=$(( MAX_SECONDS - SECONDS ))
  if [ "$remaining" -le 0 ]; then
    deadline_exit
  fi
  sleep_for="$INTERVAL"
  [ "$sleep_for" -gt "$remaining" ] && sleep_for="$remaining"
  sleep "$sleep_for"
done
