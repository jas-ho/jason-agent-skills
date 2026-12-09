---
name: spawn
description: Branch the current conversation into fresh agent sessions in tmux windows. Use when the user says "spawn a session/window for X", "peel this off into its own session", "branch/fork this into a new window", or wants to hand tasks to parallel interactive Claude/Codex/OMP sessions they can steer. Also "delegate X" / "run X in the background in its own session": delegated mode runs it on a hidden tmux server until it parks. For a quick fire-and-forget subtask whose result comes back here, use the host's subagent mechanism instead.
---

# Spawn agent sessions in new tmux windows

Branch the current conversation into one or more fresh agent sessions, each in
its own tmux window, seeded with a handoff prompt. Useful when a session ends
with a menu of next actions, or has become a hub accumulating side-tasks, and
the user wants to peel work off into parallel _interactive_ sessions without
losing the current thread.

The mechanism is bundled: `scripts/spawn_tmux_agents.py` creates the windows
and launches the agents race-free (prompt passed as argv via a temp file — no
send-keys). This skill's job is to translate the request into a good handoff
prompt per task, then call that script.

## Workflow

1. **Resolve the tasks.** If the request references list numbers ("1 and 3",
   "do 2"), map them to the most recent enumerated list in the conversation.
   Otherwise treat the free-text request as the task(s). If numbers are
   referenced but no enumerated list exists, ask which tasks rather than
   guessing. One window is spawned per task.

2. **Read the modifiers** from the request:
   - **Agent**: default to the current host (`claude` from Claude Code,
     `codex` from Codex, `omp` from OMP). Use the other host only if the user asks. Always put
     the resolved `agent` in the manifest because the bundled script's
     compatibility default is `claude`.
     `agy` (Antigravity CLI, Gemini) runs on the Mac and cairn when the user
     asks for Gemini or agy; always set `"model"`, picked per
     `~/.claude/context-coding/ai-tools.md`: Neon is the mid tier (`-high` for
     real work), Hydrogen the cheapest (`-low` for tests), Carbon premium (only
     when asked); exact names via `agy models`. agy has no fork (`branch`
     is refused), resumes only by full conversation UUID, needs
     `"permission_mode": "auto"` for delegated runs, and with `remote` takes no
     prompt (so delegated plus remote is impossible). Spawn adds the folder to
     agy's trusted workspaces. The commit-review and co-edit guards run in agy
     through a hook adapter. Details: "agy" in
     `~/.claude/context-coding/ai-tools.md`.
     `none` if the user says they'll drive the window themselves ("no agent",
     "I'll take it from there") — the window opens with a plain shell.
   - **Branch**: set `"branch": true` if the user says "branch" or "fork" —
     the new session then forks the _current_ one (shared history) instead of
     starting fresh. Only branch from the main session. Claude uses
     `CLAUDE_CODE_SESSION_ID`; Codex uses `CODEX_THREAD_ID`. For OMP, explicitly set `resume` to the current full session UUID or absolute transcript path; the launcher does not guess OMP identity. Inside a
     subagent, these can identify the wrong conversation. When the relevant
     current-session ID is unavailable or you are unsure, use fresh mode with
     a full standalone prompt.
   - **Resume**: set `"resume": "<session-id>"` if the user wants a _specific
     old session_ reopened in the window ("reopen/resume session X", "continue
     the votingfacts session in a window"). Prompt becomes optional — include
     one only if the user gives a directive for the resumed session.
     For Claude, `resume` must be a full session UUID (short ids do not work)
     and `dir` MUST be that session's own project directory (resume is
     project-scoped); resolve a nickname to the UUID by content (session-search search),
     or take the newest session in that project's `~/.claude/projects/` dir
     only when the user clearly means the latest one — otherwise ask.
     For Codex, resolve a thread name to its full UUID before launch. For OMP, use a full UUID or an absolute `.jsonl` transcript path; prefixes and picker shortcuts are not accepted by this launcher. Resume only a session without another running owner. Combine with
     `"branch": true` to fork the old session instead of continuing it.
   - **Model**: set `"model"` only when the user explicitly names one
     ("with opus"); otherwise omit it and let the selected agent CLI use
     its default. Do not change the requested harness or model based on
     routing guidance alone. If already-available routing guidance (e.g.
     the routing section of `context-coding/ai-tools.md`, when loaded)
     identifies a worthwhile alternative to sample, mention it briefly in
     the post-spawn summary as an option for a future run. Never delay,
     block, or auto-reroute the current spawn to consult routing guidance.
   - **Directory**: default to the current working directory — do not infer
     or look anything up. If the user names a project or path, resolve it
     (search `~/Projects` / `~/Code` only if needed); never invent a path.
     `dir` must be absolute and existing. The directory determines placement:
     session name = basename of dir; existing session gains windows, missing
     session is created (the same convention as claude-sessions and /start).
   - **Window name**: derive a short kebab-case task name (≤ 20 chars) per
     task. The script pins it against auto-renaming, and fresh/branch Claude
     launches get the title `<session>/<name>` (`claude -n`), so the session
     is findable later with `claude --resume <session>` from that folder.
     A fresh start from a park block reuses the title, so several sessions
     can share it; exact recovery uses the UUID in the park block.
   - **Mode**: `"thinking"` (default) for sessions the user steers live; they
     go to the default tmux server. `"delegated"` for research/admin/
     implementation work that runs to a decision point on its own; it goes to
     a separate server (`tmux -L delegated`) that the user's pickers and status
     bar don't show. Use delegated when the user says "delegate", "in the
     background", or the task needs no live steering.
   - **Remote Control** (`"remote": true`, claude and agy): enables Claude Code's
     Remote Control so the user can watch and steer the spawned session from
     their phone or claude.ai/code. On by default for every claude spawn and
     opt-in for agy; the conditions are under "Remote Control" below.

3. **Compose the prompt per task** — the part only the running agent can do
   well, because it has the conversation context the new session lacks:
   - **Fresh mode** (default): a standalone handoff brief. The new agent
     starts with zero context (see checklist below).
   - **Branch mode**: a terse directive ("Now focus on: …"). The fork carries
     the full history — do not restate what it already has.

4. **Write the manifest** to a temp JSON file and run the bundled script
   (`scripts/spawn_tmux_agents.py` under this skill's base directory):

   ```bash
   python3 <skill-base-dir>/scripts/spawn_tmux_agents.py /path/to/manifest.json
   ```

   (Also accepts the manifest on stdin via `-`.) The script prints a JSON
   report with a per-window status check. After an initial two-second wait, each agent pane gets up to three captures about one second apart, stopping at the first recognised blocking menu. Blocking menus take precedence over a title or live process; a failed capture reports startup as unverified. Attach to resolve a reported prompt; the status check never approves it.

   Recognition covers folder-trust and proceed/run-permission prompts matching the captured fixture layouts. Bypass-permissions acceptance, MCP approval, login/theme, Codex update/model migration, and agy/OMP menus are not recognised and can still report "up". Menus appearing after the bounded check can also be missed; this is not ongoing health monitoring.

5. **Fire immediately** — no confirmation. Exception: "show me first" /
   "dry run" → print the composed prompt(s) plus resolved agent/dir per task
   and wait. After spawning, report:
   - one line per window: name, agent, resolved directory, Remote Control
     on/off (and why, if off), and the script's status (flag any window whose
     agent did not come up);
   - how to get there: `tmux switch-client -t <session>` (inside tmux) or
     `tmux attach -t <session>` (outside); for delegated windows
     `tmux -L delegated attach -t <session>` (from a plain terminal, not
     inside another tmux client);
   - when handing off hub work: a one-line division of labor — each spawned
     session owns its own open questions ("ask and answer there, not here"),
     and note anything that stays owned by this thread.

   The script does not steal focus; the user switches over when ready.

## Optional macOS desktop

After the launch report, use the shared `workspace` skill when a successfully spawned task deserves a separate desktop. Pass the report's `session` as `--tmux-session`; do not infer it from the task name or launch another agent. Follow that skill's reuse and prepare-and-return policy. Multiple tasks in one directory share a tmux session, so a new desktop may show its current window rather than the spawned `target`; report that target without changing other clients' selections. If desktop setup fails, keep the running agent and report the desktop failure separately. On other hosts, retain the tmux-only flow.

## Handoff brief checklist (fresh mode)

A fresh session has none of this conversation's context. Each brief must stand
alone and include:

- **Role framing** — one sentence: what this session is for.
- **The specific task** — what to produce, concretely; include tracker
  references (e.g. Linear issue IDs) when they exist.
- **Context and decisions** from this conversation — the why, constraints,
  prior choices, key facts.
- **File pointers** — absolute paths to read first; if the task is centered
  on one file the user is editing, make the first action `invoke the co-edit skill on <file>`.
- **Guardrails** — operations that need the user's explicit approval in the
  new session.
- **Git end state** — branch, remote, push, history rewrite or not, deploy; carry the
  push authorization this conversation actually has. A brief may allow pushing
  to a private remote the user set up, so CI runs. Every commit there follows
  the commit-review rule (`Reviewed-by:` trailer).
- **Hub ownership** — what related work stays in the originating thread, so
  the child doesn't duplicate it.
- **A clear first action** so the agent starts productively.
- **Verification and risks** — checks already run with results, unresolved
  risks, and, when this brief continues earlier work, the exact old session
  UUID with its resume command (from the main session only; inside a subagent
  the session-ID variables can name the wrong session).
- **Delegated mode only**: name one deliverable, its acceptance check and its
  stop condition, then end the brief with these two paragraphs verbatim:
  "Stop rule: after two failed repair cycles against the same acceptance
  gate, stop and return the evidence and the open decision; continue only
  after stating a concrete new hypothesis and the check that would
  distinguish it. Reuse accepted artifacts; re-review only changed material
  and affected interfaces. Mandatory independent commit reviews still apply."
  and "Work to a decision point without waiting on the user; collect open
  questions into one bundle. When you reach a decision point or are done,
  end with /park."

Keep the brief at most 1k tokens: aim for at most 500 words and 4,000 characters including paths and code, less for dense text; link detailed evidence rather than copying it. Fresh mode uses neither `resume` nor `branch`; an explicit user request for either still wins. Design-to-implementation is a natural point to park and continue fresh; the fresh-start test and provider budget live in `~/.claude/context-coding/ai-tools.md`.

## Manifest format

A JSON array, one object per task. `name` (window name) is the only
unconditional requirement; `prompt` is required unless `agent` is `"none"` or
`resume` is set:

```json
[
  {
    "name": "github-audit",
    "agent": "claude",
    "dir": "/Users/me/Projects/scratchpad/new-project",
    "prompt": "<full standalone handoff brief>"
  },
  {
    "name": "crux-questions",
    "branch": true,
    "model": "opus",
    "prompt": "Now focus on: draft the crux questions for Monday."
  },
  {
    "name": "old-thread",
    "resume": "2aa5c423-68d4-4419-b94f-727438e7167c",
    "dir": "/Users/me/Projects/that-sessions-project"
  },
  {
    "name": "vendor-research",
    "mode": "delegated",
    "prompt": "<full standalone brief ending with the /park instruction>"
  },
  {
    "name": "page-round",
    "agent": "codex",
    "mode": "delegated",
    "approval": "never",
    "prompt": "<full standalone brief; the prompt also identifies the thread for codex-watch>"
  },
  {
    "name": "watch-remotely",
    "remote": true,
    "prompt": "Long-running build; I'll check from my phone."
  }
]
```

The script's compatibility default is `agent: "claude"`, but this skill always
sets `agent` to the resolved current/requested host. Other defaults: `dir`
current working directory, `branch` `false`, `resume`/`model` unset (CLI picks
its default model), `remote` `false`, `mode` `"thinking"`, `permission_mode`
unset (claude: `default`, `acceptEdits`, `plan` or `auto`; agy: `auto`,
`accept-edits` or `plan`; set it only when carrying a known mode over, as
session-teleport does, or for a delegated agy run, which needs `auto`). `approval` and `sandbox` are unset by default (Codex only: `-a never | on-request`, `-s read-only | workspace-write`), except delegated Codex requires an explicit `approval`: `never` for unattended work, or `on-request`, which may wait for approval. Missing, null, empty or invalid delegated-Codex approval exits 2 before any window is created, including when an earlier task in the manifest is valid. Validation does not choose a policy or change the sandbox.

Spawn is for Codex TUI windows. Bounded jobs (staged review, implementation, research, browser acceptance) use `codex-run` with the harness background mechanism; modes, host differences, watching and supervisor-owned steps are in `~/.claude/context-coding/codex-launch.md`. Spawn-specific limits: unattended Codex jobs use `approval: never`, and an acceptance step that needs escalation belongs to the supervisor. The manifest cannot select a config profile: plain `sandbox: read-only` permits broad reads, explicit `sandbox: workspace-write` replaces jason and loses its read boundary and credential denies, and leaving `sandbox` unset gives no write or network access on cairn. Mac interactive write/test waits for the probed jason replacement.

For a TUI, run `codex-watch [-L delegated] SESSION:WINDOW`: it binds the window to its thread through the spawn pane registration (protocol in [README.md](README.md#codex-pane-identity-contract)). Record that ID after startup; pass `--thread ID` for promptless launches or ambiguous matching. If matching is ambiguous, stop and obtain a proven ID; never choose the newest rollout. A window's existence is not thread startup. After in-TUI `/new` or `/resume`, rebind with `codex-watch --thread ID` before sending.

## Remote Control

`"remote": true` adds `--remote-control=<session>/<window-name>` to a claude launch line: the session registers with claude.ai and becomes watchable and steerable, permission prompts included, from the user's phone or claude.ai/code (the session title is the label shown there). It needs a Pro/Max/Team/Enterprise login on api.anthropic.com (not API keys, not Bedrock/Vertex/Foundry). For agy, `remote` adds `--remote-control`; agy then ignores any starting prompt, so the launcher refuses a non-empty prompt with `remote` (and delegated plus remote is impossible), and the user steers the session at antigravity.google.com. The launcher rejects `remote` for Codex and OMP; Codex Remote Control is a machine-wide daemon (`codex remote-control start`), not a per-session flag.

Set `remote` on for every claude spawn (Jason's standing instruction); for agy only when asked. Leave it off only when:

- the user says so for this spawn ("no remote", "local only");
- the task is private or sensitive (therapy notes, private financials, credentials in scope): the transcript, tool output and file paths become reachable from the phone and web (to the authenticated owner only), so leave it off and say so in one line, so the user can turn it on;
- the agent is codex or OMP.

A Remote Control process exits after about 10 minutes of the machine sleeping or losing network; that is no reason to skip it. Say in the summary that it is on (the post-spawn status line notes `· remote control requested`; Remote Control finishes connecting a few seconds later, so the user confirms it on their phone or the pane's footer).

## Notes

- On Linux, a tmux server the script starts gets its own systemd user scope with OOM score 100 (`systemd-run --user --scope -p Delegate=yes -- choom -n 100`), so sessions spawned from inside a service (the concierge on cairn) survive its restarts; it falls back to a plain server without a user systemd. A thinking spawn from any non-default server's pane (delegated, the concierge's own server) goes to the default server.
- Session names `.`/`:` are sanitized to `-`; the name `concierge` is
  reserved (supervised service) and the script refuses it.
- Requires tmux and the selected agent CLI on each host. OMP live fork/resume is untested.
  (the agent pane prepends `~/.local/bin` and `~/bin` to its PATH, and when the
  script creates a session it sets the server's global PATH from a login
  shell, so popups and `run-shell` in a server born from an ssh one-liner
  still find `~/bin` tools; cairn 2026-09-09).
  It never spawns across machines — run it on the machine whose tmux you
  want the windows in. To move the current session to the other host, use
  the `session-teleport` skill (it calls this launcher over there).
- If tmux isn't installed or can't start, relay the script's stderr and give
  the user the composed brief(s) instead, so the handoff isn't lost.
- Don't read the spawned sessions' state by scraping their panes afterwards;
  the child sessions own their work. If the user asks how one is doing,
  `tmux capture-pane -p -t <target> | tail -40` is acceptable for a status
  glance. For what sits in a session's input box (typed text vs Claude's dim
  suggestion, or an open question/permission menu), run
  `agent-input [--host cairn]` instead: plain capture-pane drops the styling
  that tells them apart.
