# Persistent Partner Threads Across Any AI Client

Avoid spawning dozens of amnesiac one-off partner runs. Keep **one persistent partner thread** per research phase and store its session/thread ID in `.genkit/partner.thread` (gitignored).

## Universal Delta Sync Format (≤10 lines)

Whenever sending a follow-up to the persistent partner thread:
```text
Delta since last sync:
- Done: <entries/searches completed + IDs>
- Changes: <which hypothesis or line priority shifted>
- My next step: <bounded task>
- Need from you: <single task T-0001 path or hypothesis H-0001 to verify>
```

## Client-Agnostic Invocation Patterns

Any agent can act as Judge and invoke any other CLI agent as Partner:

| Partner CLI | Start Fresh Read-Only Thread | Resume Persistent Read-Only Thread | Notes |
|---|---|---|---|
| **Codex CLI** | `codex exec --skip-git-repo-check -s read-only -C <dir> -o <out> - < <brief>` (with images: `codex exec --skip-git-repo-check -s read-only -C <dir> -i crop1.jpg -i crop2.jpg -o <out> - < <brief>`) | `(cd <dir> && codex exec resume --skip-git-repo-check -c sandbox_mode="read-only" -o <out> <thread_id> - < <delta>)` | `-i/--image` is variadic: place `-i ...` **before** `-o <out> -` (never use `--` before `-`), and pass `--skip-git-repo-check` so non-git workspaces work too. |
| **Claude Code CLI** | `(cd <dir> && claude -p --permission-mode plan --output-format json < <brief>)` | `(cd <dir> && claude -p --permission-mode plan --resume <session_id> --output-format json < <delta>)` | `--permission-mode plan` keeps edits disabled; JSON output exposes `session_id` to store in `.genkit/partner.thread`. |
| **Kimi / OpenCode / Qwen / DeepSeek CLI** | `(cd <dir> && <cli> < <brief> > <out>)` | Use the client's native `--resume <id>` / `--session <id>` flag, or pass `BOARD.md` + `team/tasks/T-0001.md` | If a CLI lacks native thread resume, the file-based blackboard (`BOARD.md` + `hypotheses/` + `searches.jsonl`) serves as durable external memory. |
| **Single-Agent Mode (No Second Model)** | Run a fresh subagent or clean session with **only** `team/tasks/T-0001.md`, `H-0001.json`, and the image crop | N/A (clean context is the point!) | Record `verified_by: "clean-context-review"` distinct from `found_by: "primary-session"`. |

If you installed the full repository locally, you can also use the helper script `adapters/generic/partner-run.sh` (supports `codex`, `claude`, or any `GENKIT_PARTNER_CMD`).

## Guardrails

- **Roll over scout threads every 4–5 tasks (~200k tokens):** resume threads grow linearly with every turn; once a small delta costs >200k tokens, reset `.genkit/partner.thread` and seed the fresh thread from `BOARD.md`.
- **Keep Adversarial Verification (`H-NNNN`) in a fresh clean-context run with primary images:** pass ONLY `H-NNNN.json`, cited `E-NNNN.json`, relevant `searches.jsonl` rows, and the zoomed `*_crop.jpg` / viewer screenshots (`partner-run.sh --fresh --image crop1.jpg --image crop2.jpg ...`) — cheaper, genuinely independent, and catches missed homonyms or out-of-range entries on negative searches.
- **Never rely on `--resume-last` when parallel jobs run** in the same workspace: store and pass the explicit thread/session ID in `.genkit/partner.thread`.
- **Check output files + process PID**, not just wrapper status text (background wrappers can leave zombie `running` labels after the worker already exited and wrote `team/out/T-0001.md`).
- **One commit owner:** the partner never mutates canonical data or commits to the shared Git checkout.
