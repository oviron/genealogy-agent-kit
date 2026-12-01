#!/bin/sh
# Universal model-agnostic read-only partner runner with persistent thread ID and image support.
# Supports: codex | claude | custom (via GENKIT_PARTNER_CMD)
# Usage:
#   partner-run.sh --workspace /path/to/tree --brief team/tasks/T-0001.md --out team/out/T-0001.md \
#     [--engine codex|claude|custom] [--fresh] [--blind] [--image path/to/crop1.jpg ...]
set -eu

WORKSPACE="."
BRIEF=""
OUT=""
ENGINE="${GENKIT_PARTNER_ENGINE:-codex}"
FRESH=0
BLIND=0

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
    --blind) BLIND=1; FRESH=1 ;;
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
  echo "Usage: partner-run.sh --workspace <dir> --brief <file> --out <file> [--engine codex|claude|custom] [--fresh] [--blind] [--image <file>]" >&2
  exit 2
fi

cd "$WORKSPACE"

BLIND_DIR=""
cleanup_blind() {
  if [ -n "$BLIND_DIR" ] && [ -d "$BLIND_DIR" ]; then
    rm -rf "$BLIND_DIR"
  fi
}

if [ "$BLIND" -eq 1 ] && [ "$#" -gt 0 ]; then
  BLIND_DIR="$(mktemp -d "${TMPDIR:-/tmp}/genkit-blind.XXXXXX")"
  trap cleanup_blind EXIT INT TERM
  PAIR_TOTAL="$#"
  j=0
  img_idx=0
  while [ "$j" -lt "$PAIR_TOTAL" ]; do
    flag="$1"
    img="$2"
    shift 2
    j=$((j + 2))
    img_idx=$((img_idx + 1))
    case "$img" in
      *.*) ext="${img##*.}" ;;
      *) ext="jpg" ;;
    esac
    anon_name="$(printf 'image_%02d.%s' "$img_idx" "$ext")"
    anon_path="$BLIND_DIR/$anon_name"
    cp "$img" "$anon_path"
    echo "Blind image map: $anon_name <- $img" >&2
    set -- "$@" "$flag" "$anon_path"
  done
fi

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
