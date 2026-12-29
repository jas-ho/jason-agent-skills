---
name: spawn
description: Opens new agent sessions (Claude Code, Codex, OMP or agy) in tmux windows, each with its own brief, while this conversation carries on. Use when the user asks for a new window or session for a task, says "fork this conversation", "delegate this" or "run this in the background", wants several tasks split into their own sessions, or wants to reopen an old session. Do not use for small one-shot jobs whose answer should return to this conversation; use built-in subagents for those.
---

# spawn

If `~/.claude/context-coding/skill-notes/spawn.md` exists, read it first; where it differs from this file, it wins. Only "no such file" means there are no notes. If it cannot be read, say so and continue; never stop to ask.

Use this skill when this conversation should carry on while other work gets interactive sessions of its own: side tasks, a reopened session, or an unattended background job.

You write a JSON manifest with one entry per window, run the script once, then report. Launch without asking for confirmation. Exception: if the user wants a preview or dry run, show each prompt with its agent and folder, launch nothing, and wait.

Requirements: macOS or Linux, tmux, Python 3, bash and the chosen agent CLI. Run the script on the machine that should hold the windows.

## 1. Decide

**Tasks.** Open one window per task. Numbers refer to the latest list shown in the conversation. If there is no such list, ask which tasks are meant. Without numbers, what the user wrote is the task.

**Agent.** Use the CLI you are running in, unless the user asks for another. Write `agent` in every entry, because the script defaults to `claude` whoever calls it.
- `agy` is the Antigravity CLI, Google's Gemini agent. Use it only when the user asks for agy or Gemini.
- `none` opens a plain shell for users who want to work by hand.

**Model.** Set `model` only if the user named one. For agy names, run `agy models`. Never switch agent or model on your own initiative or delay a launch to weigh models. You may briefly mention a better option afterwards.

**Folder.** Use the current folder without searching. If the user names a project or path, resolve that one. Never make up a path.

**Mode.**
- `thinking` (default): the user will steer the session live.
- `delegated`: the user asks for delegation or background work, or the job (research, admin, implementation) can run without steering until a decision is needed. These windows go to a separate tmux server named `delegated`, which does not show in the default server's session lists or status bar.

**Start type.** Use a fresh start unless the user explicitly wants a fork or an old session. The point where design is finished and building begins is a good moment for one.

| Start | Set | Prompt |
|---|---|---|
| Fresh | neither `branch` nor `resume` | full brief |
| Fork this conversation | `"branch": true` | required; short next instruction, no recap |
| Reopen an old session | `resume` | only if the user has an instruction for it |
| Fork an old session | `branch` and `resume` | optional; the original stays untouched |

Rules for forks:
- Only the main session may branch. In a subagent, the ID variables may belong to another conversation.
- Claude needs a full UUID in `CLAUDE_CODE_SESSION_ID`, Codex in `CODEX_THREAD_ID`. The script has no fallback.
- OMP has no such variable. Pass the current session through `resume` as well.
- agy cannot fork. Use a fresh start with a brief.
- If the ID is unavailable or doubtful, use a fresh start with a complete brief.

Rules for resuming:
- Never guess an ID or settle for the most recent session. Get the exact one or ask.
- If the user names a session by topic, search transcripts by content or look up the thread name to find its UUID. If it is still ambiguous, ask.
- Do not resume a session that something else is still running.
- For Claude, `dir` must be the project folder the session belongs to. The script does not check this.
- OMP resume and fork have never been tested against a live OMP session. Tell the user if you use them.

**Remote Control.** This lets the user follow and steer a session, including its permission questions, from a phone or the web. It works for Claude and agy only.
- Turn it on if the user wants it. Keep it off if they want the session local.
- Keep it off for private or sensitive work, such as health or therapy notes, finances, or credentials within reach. Web and phone could then open everything in the session, though only for the logged-in account owner. Say in one line that it is off, so the user can choose otherwise.
- Claude needs a Pro, Max, Team or Enterprise login. API keys, Bedrock, Vertex and Foundry do not work.
- The process ends after about 10 minutes of machine sleep or lost network. This is no reason to avoid it.
- For Codex, point the user to its machine-wide daemon: `codex remote-control start`.

## 2. Write the brief

A fresh session knows nothing of this conversation, so the brief must be enough by itself. Aim for up to 500 words and 4,000 characters, including paths and code, and never exceed 1,000 tokens. Go shorter for dense text. Link to evidence instead of pasting it.

Cover what applies:
- **Purpose:** one sentence on what the session is for.
- **Task:** the concrete output wanted, with any issue-tracker IDs.
- **Background:** reasons, constraints, choices already made, facts that matter.
- **Files:** what to read before starting, as absolute paths.
- **Checks and risks:** what was tested, the outcome, and what is still risky.
- **Git:** branch, remote, and whether to push, rewrite history or deploy. Pass on only the push permission the user really gave in this conversation. That may include pushing to their own private remote, for example to trigger CI.
- **Approvals:** actions that need the user's explicit OK.
- **Ownership:** related work that stays with this session, to prevent duplicates.
- **Earlier work, if continued:** the exact UUID of the earlier session and the command to resume it. Take the ID only from the main session.
- **Opening move:** what to do first.

A delegated brief also names exactly one deliverable, how it will be accepted, and when to stop. End every delegated brief with these two paragraphs, in this order, word for word:

```text
Stop rule: after two failed repair cycles against the same acceptance gate, stop and return the evidence and the open decision; continue only after stating a concrete new hypothesis and the check that would distinguish it. Reuse accepted artifacts; re-review only changed material and affected interfaces. Mandatory independent commit reviews still apply.

Work to a decision point without waiting on the user; collect open questions into one bundle. When you reach a decision point or are done, end with /park.
```

The second paragraph needs the `park` skill from the same repository. Without it, the new session has no `/park`.

## 3. Write the manifest

The manifest is a JSON array with at least one object. Unknown keys are silently ignored, so check your spelling. Quotes, `$` and backticks in prompts are safe from the shell.

In this example, replace everything in angle brackets:

```json
[
  {
    "name": "csv-export",
    "agent": "claude",
    "dir": "<absolute path of the project folder>",
    "prompt": "<full brief>"
  },
  {
    "name": "flaky-tests",
    "agent": "codex",
    "dir": "<absolute path of the project folder>",
    "mode": "delegated",
    "approval": "never",
    "prompt": "<full brief, ending with the two closing paragraphs>"
  },
  {
    "name": "reopen-auth",
    "agent": "claude",
    "dir": "<absolute path of that session's project folder>",
    "resume": "<full session UUID>"
  }
]
```

| Field | Values and rules |
|---|---|
| `name` | Required window name. Use a short kebab-case task name, 20 characters at most. |
| `agent` | `"claude"`, `"codex"`, `"omp"`, `"agy"`, `"none"`. |
| `prompt` | Non-empty, except with `resume` or agent `none`. Must be empty for agy with `remote`. |
| `dir` | Absolute, existing path. `~` is not expanded. Default: current folder. |
| `mode` | `"thinking"` (default) or `"delegated"`. |
| `branch` | `true` or `false` (default). |
| `resume` | Full UUID. OMP also accepts an absolute path to a `.jsonl` transcript. No short IDs or names. |
| `model` | Model name or alias. Omitted: the CLI's default. |
| `remote` | `true` or `false` (default). Claude and agy only. |
| `approval` | Codex only: `"never"` or `"on-request"`. Required when delegated. |
| `sandbox` | Codex only: `"read-only"` or `"workspace-write"`. Omitted: Codex's own configuration, including any profile with its own file protections. Set it only if the user wants that replaced. |
| `permission_mode` | Claude: `"default"`, `"acceptEdits"`, `"plan"`, `"auto"`. agy: `"auto"`, `"accept-edits"`, `"plan"`. Leave out, except for delegated agy or to carry over a mode you already know. |

Do not use `null` for `mode`, `branch` or `remote`; it is an error.

Combinations to get right:
- **Delegated Codex:** set `approval` explicitly, or nothing opens for any entry. Use `never` for unattended work; `on-request` can sit waiting for a human.
- **Delegated agy:** set `"permission_mode": "auto"`. Other modes hang on questions nobody sees.
- **agy with `remote`:** a fresh session works only in thinking mode without a prompt. The user then types the task at antigravity.google.com. Delegated works only with `resume`, no prompt, and `auto`.
- **Agent `none`:** cannot be combined with `resume`, `model`, `remote` or `branch`. Any prompt is ignored.
- **Not available:** skipping permissions altogether, full sandbox access, or choosing a Codex config profile.

Each window joins the tmux session named after its folder's last path component, or creates it. Entries sharing a folder share a session. A folder that would give the session name `concierge` is refused, unless the user edits `RESERVED_SESSIONS` in the script.

## 4. Run

```bash
python3 <skill-base-dir>/scripts/spawn_tmux_agents.py <manifest.json>
```

Use `-` in place of the path to read the manifest from stdin.

| Exit | Meaning | Do |
|---|---|---|
| `0` | Every window was created | Read each `status`; an agent may still have failed. |
| `1` | A launch failed; later entries were not attempted | The JSON lists windows already opened. Fix and rerun only the rest, or you duplicate those. Without tmux there is no JSON, only an error, and nothing was launched. |
| `2` | Bad usage, file, JSON or manifest; nothing launched | Fix the error and rerun. |

If tmux is missing or will not start, show the error and put the finished brief in the chat for the user to use by hand.

## 5. Read the result

Stdout is `{"spawned": [...], "inside_tmux": true|false}`. Warnings and errors go to stderr. Entries include `name`, `agent`, `dir`, `server`, `session`, `target` and `status`. Take `session` from here; do not work it out yourself.

| `status` begins with | Meaning |
|---|---|
| `up (` | The process is running, not necessarily healthy |
| `waiting at folder-trust prompt` or `waiting at permission prompt` | The user must attach and decide |
| `agent failed at launch` | The error is visible in the window |
| `window closed` | It died at startup |
| `agent not detected` | Attach and look |
| `startup unverified` | The pane could not be read |
| `shell ready (` | Agent `none` is ready |

This is a one-off startup check, not monitoring. It never answers questions. `up` can hide a waiting menu: any agy or OMP menu, Codex migration or update screens, and Claude or Codex login, theme, MCP approval or permission-bypass screens. Menus that appear later are missed too.

## 6. Report to the user

Give one line per window: agent, folder, name, Remote Control state (with the reason if off) and status. Make failures obvious. Then add what applies:

- **How to reach the windows.** The user's current view never changes; they move over when they like.
  - Inside tmux: `tmux switch-client -t <session>`
  - Outside tmux: `tmux attach -t <session>`
  - Delegated: `tmux -L delegated attach -t <session>`, from an ordinary terminal, not nested in tmux
- **Who does what,** when you split up a larger session. In one line, say that questions about a task are raised and answered in its own window, and name what stays here.
- **Remote Control.** The status only confirms the request. Connecting takes some seconds more, so the user should verify on the phone or in the pane. Claude sessions appear at claude.ai/code as `<session>/<name>`.
- **agy.** The script adds the task folder to `trustedWorkspaces` in `~/.gemini/antigravity-cli/settings.json`.
- **Finding a session later.** Fresh and forked Claude sessions are titled `<session>/<name>`. Run `claude --resume <session>` in that folder. Titles can repeat; only the UUID is exact.
- **Window closing.** A window closes when its agent exits cleanly. After a failure it stays open until a key is pressed and shows the path of the kept prompt file.

Each new session is responsible for its own task. Do not follow it by reading panes. If the user asks for a quick look, run `tmux capture-pane -p -t <target> | tail -40`. For delegated windows, use `tmux -L delegated capture-pane -p -t <target> | tail -40`.
