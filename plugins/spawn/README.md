# spawn

Branch a Claude Code, Codex, or OMP conversation into fresh, interactive agent
sessions in tmux windows, each seeded with a handoff prompt composed by the
running agent. tmux adaptation of Peter Hartree's Warp-based
[skill--pane](https://github.com/HartreeWorks/skill--pane); spawn mechanics
modeled on the `resume_in_tmux` idiom from `claude-sessions`.

## What it does

- One tmux **window per task**, in a session keyed to the task's directory
  (`session = basename(dir)`; existing session → windows appended, missing →
  created detached). Never steals focus.
- Prompt delivery is race-free: the brief goes to a temp file and the pane's
  _initial command_ reads it into argv (`claude -- "$(cat FILE)"`) — no
  send-keys, no lost keystrokes. The temp file is trashed on clean agent
  exit when a supported trash tool exists; otherwise retained. Failures retain it for recovery.
- On agent failure the window shows the exit status and waits for a keypress
  instead of vanishing.
- Post-spawn status check (~2s), best-effort: detects launch failure and
  Claude Code's folder-trust prompt, and confirms an agent process started
  (not that it is healthy).
- Window names are pinned (`@custom-name` window option + `automatic-rename
off`) so task names survive Claude Code's auto-titling — full protection
  requires the `window-renamed` hook from the companion tmux config; degrades
  to "mostly stable" without it.
- Spawned panes are tagged with `@spawn-agent <agent>` — a pgrep hint for status
  tooling (e.g. agent-status-bar) to identify agent panes behind wrapper
  shells. Harmless where nothing reads it.
- Claude titles: fresh and branch launches get `-n "<session>/<window>"`.
- `"mode": "delegated"` puts the window on a separate tmux server
  (`tmux -L delegated`) that default-server pickers and status bars don't list;
  attach with `tmux -L delegated attach -t <session>`.
- Remote Control (`"remote": true`, claude only) adds
  `--remote-control=<session>/<window-name>` so the session is watchable/steerable from
  the phone. Off by
  default; see the "Remote Control" section of SKILL.md for the trade-offs and
  the calibrated decision rule. Asymmetry: codex's Remote Control is a machine
  daemon (`codex remote-control start`), not a per-session flag, so the field
  is rejected for Codex and OMP.

## Environment assumptions

- tmux ≥ 3.4 (tested; argv-form pane commands: `tmux new-window … bash -c '…'`).
- `claude` / `codex` / `omp` on PATH; the script prepends `~/.local/bin` and `~/bin`
  for tmux servers started headless (cron/systemd) with a minimal PATH.
- Claude branch mode (`--fork-session`) requires an exact full UUID from `resume` or `CLAUDE_CODE_SESSION_ID`; a missing identity is rejected.
- Codex branch mode requires an exact full UUID from `resume` or `CODEX_THREAD_ID`; no latest-session fallback.
- OMP resume/fork requires an explicit full UUID or absolute transcript path. Its installed parser supports `--resume` and `--fork`; OMP live continuity is not yet verified in this staged migration.
- Session name `concierge` is reserved for a supervised service and refused;
  edit `RESERVED_SESSIONS` in the script if that doesn't apply to your setup.
- Remote Control (`"remote": true`) needs a Pro/Max/Team/Enterprise login on
  api.anthropic.com (not API keys; not Bedrock/Vertex/Foundry). The session
  exits after ~10 min of desktop sleep/outage — a lifecycle cost, not just a
  convenience. The `--remote-control=<name>` (equals) form is used so the
  flag's optional-name slot cannot swallow the positional prompt or be dropped
  when the name looks like an option.

## Usage (direct)

```bash
python3 scripts/spawn_tmux_agents.py manifest.json   # or '-' for stdin
```

Manifest: JSON array of
`{name, prompt?, agent?, dir?, branch?, resume?, model?, remote?}`
(`name` always required; `prompt` unless agent is none or resume is set) — see
`SKILL.md` for the full format. Output: JSON report (`spawned[]` with tmux
target + status per task) on stdout, warnings on stderr. Exit 0 = spawned,
1 = tmux failure mid-spawn, 2 = validation error (nothing spawned).

## Codex pane identity contract

The writer is `scripts/spawn_tmux_agents.py`; the reader is `~/bin/codex-watch` (`codex-send` is its symlink). Before Codex launches, the wrapper writes pane-local `@codex-spawn` JSON, schema `version: 1`: `launch_id` (32 hex characters), `mode` (`fresh`, `fork`, `resume`; the reader also writes `explicit`), runtime `pane_pid`, epoch `started_at`, canonical `cwd` and effective `codex_home`. Resume records `resume_id`; fork records `parent_id`. Fresh/fork briefs with text end with `[codex-spawn:LAUNCH_ID]`, a short model-visible tracking line. Promptless forks remain idle and require `--thread`; resumes need no footer. Registration is best-effort and does not change the agent's exit/cleanup behavior or the tmux server's CODEX_HOME. Legacy panes without registration fall back to command-line prompt/resume matching.

On the first watch/send, a unique matching user rollout is cached as `binding: {thread_id, pid, started_at, explicit}`; the latter PID/start identify the Codex process. Fresh matching excludes forked rollouts, and fork matching requires `forked_from_id` equal to the recorded parent. Unknown fork formats or duplicate markers require `--thread`; no newest-file inference. Supervisor live acceptance must check that TUI forks emit user-thread metadata with `forked_from_id` and preserve the marker line; those runtime details remain unverified here. The reader validates the pane PID, Codex process, CODEX_HOME and rollout header. An explicit `codex-watch TARGET --thread UUID` also binds older panes after validating the rollout against the pane cwd (or the recorded exact resume ID). It replaces stale/malformed registration when validation succeeds. Before a rebind is validated, the reader invalidates the old cache and launch fallback. If caching cannot be verified, the explicit ID still selects the rollout for that invocation and prints a warning; keep passing it. Later calls without `--thread` fail closed. A different CODEX_HOME leaves its owner's registration untouched and aborts before sending; failed invalidation also aborts. Use the same `-L SOCKET` throughout. The binding lives in tmux only, not in Codex config.

After in-TUI `/new` or `/resume`, use `--thread` again: those switches can keep the same process, so launch metadata cannot discover the new active thread. Until rebound, the cached thread remains the old one, so send busy checks and confirmation can consult the wrong rollout. Rebind before sending. To discard registration manually, clear only that pane's option with `tmux [-L SOCKET] set-option -p -u -t TARGET @codex-spawn`. Process inspection/foreground checks still require supervisor capabilities; `--thread` does not bypass them. Cache writes share the send lock. Concurrent identical resolutions are idempotent; a changed registration during resolution requires retrying. Deploying reader and writer separately is safe: old readers ignore the option and new readers retain legacy matching. Supervisor runs agent-config apply/check/audit after the shared skill change.

## Validation status

Created 2026-07-10. Tested on macOS (tmux 3.5a, Ghostty) and Ubuntu 24.04
(tmux 3.4) with Claude Code 2.1.x.

The September 12 portability changes are covered by offline constructor/validation tests in `tests/test_spawn_commands.py`. Those tests launch only fake harness functions and do not imply a real model session succeeded.
