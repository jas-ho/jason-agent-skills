# spawn

Lets your agent open more agent sessions in tmux windows. Say "do 1 and 3 in their own windows", and it writes a brief for each task and starts Claude Code, Codex, OMP or agy with it. Your current conversation carries on.

You can also fork the current conversation, reopen an old session, or let a task run on a hidden tmux server until it needs a decision.

The idea comes from Peter Hartree's [pane](https://github.com/HartreeWorks/skill--pane), which does this with Warp split panes on a Mac. This one is for tmux, and works on macOS and Linux.

## Requirements

- tmux 3.4 or newer, Python 3 and bash
- at least one agent command line tool: `claude`, `codex`, `omp` or `agy`
- the `park` skill from this repository, if you want background sessions to leave a handoff note when they stop

## How it works

The agent writes a small JSON file with one entry per window and runs `scripts/spawn_tmux_agents.py`. The windows land in a tmux session named after the task's folder. Your view does not change; you switch when you like. [SKILL.md](SKILL.md) describes all fields.

The brief is passed to the agent as a command-line argument from a temporary file, so nothing is typed into your terminal. If an agent fails to start, its window stays open with the error and the brief is kept.

After about two seconds the script checks each window once and reports what it sees, for example a question about trusting the folder. It never answers such questions.

## Good to know

- Window names stay fixed. If you have a tmux hook that renames windows, it can still override them.
- Background windows are on a second tmux server: `tmux -L delegated attach -t <session>`.
- A session name `concierge` is refused, because the author's server uses it. Change `RESERVED_SESSIONS` in the script if you need it.
- Used daily with Claude Code and Codex on macOS and Ubuntu. Resuming and forking OMP sessions is untested.

Put your own defaults in `~/.claude/context-coding/skill-notes/spawn.md`. The skill reads that file first.

## Codex pane identity contract

The writer is `scripts/spawn_tmux_agents.py`; the reader is `codex-watch`, a private tool of the author that is not in this repository. Without it, this section does not matter to you. Before Codex launches, the wrapper writes pane-local `@codex-spawn` JSON, schema `version: 1`: `launch_id` (32 hex characters), `mode` (`fresh`, `fork`, `resume`; the reader also writes `explicit`), runtime `pane_pid`, epoch `started_at`, canonical `cwd` and effective `codex_home`. Resume records `resume_id`; fork records `parent_id`. Fresh/fork briefs with text end with `[codex-spawn:LAUNCH_ID]`, a short model-visible tracking line. Promptless forks remain idle and require `--thread`; resumes need no footer. Registration is best-effort and does not change the agent's exit/cleanup behavior or the tmux server's CODEX_HOME. Legacy panes without registration fall back to command-line prompt/resume matching.

On the first watch/send, a unique matching user rollout is cached as `binding: {thread_id, pid, started_at, explicit}`; the latter PID/start identify the Codex process. Fresh matching excludes forked rollouts, and fork matching requires `forked_from_id` equal to the recorded parent. Unknown fork formats or duplicate markers require `--thread`; no newest-file inference. Supervisor live acceptance must check that TUI forks emit user-thread metadata with `forked_from_id` and preserve the marker line; those runtime details remain unverified here. The reader validates the pane PID, Codex process, CODEX_HOME and rollout header. An explicit `codex-watch TARGET --thread UUID` also binds older panes after validating the rollout against the pane cwd (or the recorded exact resume ID). It replaces stale/malformed registration when validation succeeds. Before a rebind is validated, the reader invalidates the old cache and launch fallback. If caching cannot be verified, the explicit ID still selects the rollout for that invocation and prints a warning; keep passing it. Later calls without `--thread` fail closed. A different CODEX_HOME leaves its owner's registration untouched and aborts before sending; failed invalidation also aborts. Use the same `-L SOCKET` throughout. The binding lives in tmux only, not in Codex config.

After in-TUI `/new` or `/resume`, use `--thread` again: those switches can keep the same process, so launch metadata cannot discover the new active thread. Until rebound, the cached thread remains the old one, so send busy checks and confirmation can consult the wrong rollout. Rebind before sending. To discard registration manually, clear only that pane's option with `tmux [-L SOCKET] set-option -p -u -t TARGET @codex-spawn`. Process inspection/foreground checks still require supervisor capabilities; `--thread` does not bypass them. Cache writes share the send lock. Concurrent identical resolutions are idempotent; a changed registration during resolution requires retrying. Deploying reader and writer separately is safe: old readers ignore the option and new readers retain legacy matching.
