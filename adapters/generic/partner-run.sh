#!/bin/sh
# Universal model-agnostic read-only partner runner with persistent thread ID and image support.
# Supports: codex | claude | custom (via GENKIT_PARTNER_CMD)
# Usage:
#   partner-run.sh --workspace /path/to/tree --brief team/tasks/T-0001.md --out team/out/T-0001.md \
#     [--engine codex|claude|custom] [--fresh] [--image path/to/crop1.jpg ...]
set -eu

WORKSPACE="."
BRIEF=""
OUT=""
ENGINE="${GENKIT_PARTNER_ENGINE:-codex}"
FRESH=0

ORIG_COUNT="$#"
i=0
while [ "$i" -lt "$ORIG_COUNT" ]; do
  arg="$1"
  shift
  i=$((i + 1))
  case "$arg" in
    --workspace) WORKSPACE="$1"; shift; i=$((i + 1)) ;;
    --brief) BRIEF="$1"; shift; i=$((i + 1)) ;;
    --out) OUT="$1"; shift; i=$((i + 1)) ;;
    --engine) ENGINE="$1"; shift; i=$((i + 1)) ;;
    --fresh) FRESH=1 ;;
    --image)
      img="$1"
      shift
      i=$((i + 1))
      set -- "$@" -i "$img"
      ;;
    *) echo "Unknown arg: $arg" >&2; exit 2 ;;
  esac
done

if [ -z "$BRIEF" ] || [ -z "$OUT" ]; then
  echo "Usage: partner-run.sh --workspace <dir> --brief <file> --out <file> [--engine codex|claude|custom] [--fresh] [--image <file>]" >&2
  exit 2
fi

cd "$WORKSPACE"

STATE_DIR=".genkit"
THREAD_FILE="$STATE_DIR/partner.thread"
mkdir -p "$STATE_DIR" "$(dirname "$OUT")"

THREAD_ID=""
if [ "$FRESH" -eq 0 ] && [ -f "$THREAD_FILE" ]; then
  THREAD_ID="$(tr -d '[:space:]' < "$THREAD_FILE")"
fi

case "$ENGINE" in
  codex)
    if [ -n "$THREAD_ID" ]; then
      if [ "$#" -gt 0 ]; then
        codex exec resume --skip-git-repo-check -c sandbox_mode=\"read-only\" "$@" -o "$OUT" "$THREAD_ID" - < "$BRIEF"
      else
        codex exec resume --skip-git-repo-check -c sandbox_mode=\"read-only\" -o "$OUT" "$THREAD_ID" - < "$BRIEF"
      fi
    else
      if [ "$#" -gt 0 ]; then
        codex exec --skip-git-repo-check -s read-only -C "$PWD" "$@" -o "$OUT" - < "$BRIEF"
      else
        codex exec --skip-git-repo-check -s read-only -C "$PWD" -o "$OUT" - < "$BRIEF"
      fi
      echo "Note: save the printed Codex session ID into $THREAD_FILE to resume this thread." >&2
    fi
    ;;
  claude)
    if [ -n "$THREAD_ID" ]; then
      claude -p --permission-mode plan --resume "$THREAD_ID" --output-format json < "$BRIEF" > "$OUT"
    else
      claude -p --permission-mode plan --output-format json < "$BRIEF" > "$OUT"
      echo "Note: save session_id from $OUT into $THREAD_FILE to resume this thread." >&2
    fi
    ;;
  custom)
    if [ -z "${GENKIT_PARTNER_CMD:-}" ]; then
      echo "Set GENKIT_PARTNER_CMD (e.g. 'kimi' or 'opencode run') when using --engine custom." >&2
      exit 2
    fi
    sh -c "$GENKIT_PARTNER_CMD" < "$BRIEF" > "$OUT"
    ;;
  *)
    echo "Unsupported engine '$ENGINE'. Use codex, claude, or custom." >&2
    exit 2
    ;;
esac
