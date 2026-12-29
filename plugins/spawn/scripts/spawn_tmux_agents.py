#!/usr/bin/env python3
"""Spawn fresh AI-agent sessions into tmux windows.

Reads a JSON manifest of tasks; for each task it writes the handoff prompt to a
temp file, then creates a tmux window (in a session keyed to the task's
directory) whose initial command launches the agent with that prompt as argv.
No send-keys, no keystroke races: the pane command is
`bash -c 'prompt="$(cat FILE)"; if claude -- "$prompt"; then trash FILE; else ...fi'`
(on failure the window is held open and the brief kept for recovery).

Placement:
  session name = sanitized basename of the task directory;
  session exists  -> new window appended (without stealing focus),
  session missing -> new detached session created.

Usage:
    spawn_tmux_agents.py <manifest.json>
    spawn_tmux_agents.py -              # read manifest from stdin

Manifest: a JSON array of task objects, each:
    {
      "name":   "short-name",         # required; tmux window name
      "prompt": "...",                # required unless agent is "none" or resume is set
      "agent":  "claude" | "codex" | "omp" | "agy" | "none",   # default "claude"
      "dir":    "/abs/path",          # default: current working directory
      "branch": false,                # fork a session (shared history)
      "resume": "<session-id>",       # reopen this specific old session
      "model":  "<model>",            # optional override (claude --model / codex -m / agy --model)
      "remote": false,                # claude/agy only: enable Remote Control (phone/web)
      "permission_mode": "auto",      # claude: default | acceptEdits | plan | auto; agy: auto | accept-edits | plan
      "approval": "never",            # codex only: never | on-request; required when delegated
      "sandbox": "workspace-write",   # codex only: codex -s (read-only | workspace-write)
      "mode":   "thinking" | "delegated"  # default "thinking"; see below
    }

Naming: a claude fresh/branch launch gets `-n "<session>/<name>"`, so the Claude
title is `<folder-slug>/<task>` and `claude --resume <slug>` finds it. A plain
resume keeps the old session's title.

Mode: "thinking" windows go to the default tmux server. "delegated" windows go
to a separate server (`tmux -L delegated`) that none of the default-server
tooling lists; attach deliberately with `tmux -L delegated attach -t <session>`.

Launch line per (agent x branch x resume):
    claude, fresh          : claude -- "$prompt"
    claude, branch         : claude --resume $CLAUDE_CODE_SESSION_ID --fork-session -- "$prompt"
    claude, resume         : claude --resume <id> [-- "$prompt"]
    claude, resume+branch  : claude --resume <id> --fork-session [-- "$prompt"]
    codex,  fresh          : codex -- "$prompt"
    codex,  branch         : codex fork $CODEX_THREAD_ID -- "$prompt"  (required exact ID)
    codex,  resume         : codex resume -c tui.resume_cwd="current" <id> [-- "$prompt"]
    codex,  resume+branch  : codex fork <id> [-- "$prompt"]
    omp,    fresh          : omp [--model <model>] -- "$prompt"
    omp,    resume         : omp --resume <exact-id-or-path> [-- "$prompt"]
    omp,    resume+branch  : omp --fork <exact-id-or-path> [-- "$prompt"]
    agy,    fresh          : agy [--model <m>] [--mode <m>] --prompt-interactive="$prompt"
    agy,    resume         : agy --conversation <uuid> [--prompt-interactive="$prompt"]
    agy,    branch         : rejected (agy has no fork; pass a handoff brief instead)
    none                   : plain shell in the directory (no agent launched)

agy: before launch the task dir (realpath) is appended to trustedWorkspaces in
~/.gemini/antigravity-cli/settings.json; otherwise agy stops at its "Do you
trust the contents of this project?" prompt (trusting a parent such as $HOME
does not cover subfolders; agy 1.5.16, verified 2026-11-25). Delegated agy
requires permission_mode "auto": in accept-edits agy prompts for every shell
command and a hidden window would hang.

Remote Control (claude only): with "remote": true, the launch line gains
`--remote-control=<session>/<name>` (the =name form binds the value so the flag's
optional name slot can't swallow the positional prompt; the name becomes the
label in the claude.ai session list). Requires a Pro/Max/Team/
Enterprise login on api.anthropic.com; the session becomes reachable (transcript,
tool output, file paths) from the phone/web, and its process exits after ~10 min
of desktop sleep/outage. codex Remote Control is a machine-level daemon
(`codex remote-control start`), not a per-session flag, so "remote" is rejected
for codex and omp — see SKILL.md. agy has both: the machine daemon (`agy
remote-control start`) and a per-session `--remote-control` flag, which
"remote": true adds; sessions show up at antigravity.google.com.

Output: a JSON report on stdout — one entry per task with the tmux target and
a post-spawn status check. Warnings/errors go to stderr. Exit codes:
0 = all spawned, 1 = tmux failure mid-spawn, 2 = manifest validation error.

Stdlib only. Requires tmux >= 3.4 (tested; argv-form pane commands).
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

# Session names owned by a supervised service; never spawn into them.
# Edit this set for your own setup.
RESERVED_SESSIONS = {"concierge"}

SHELL_COMMANDS = {"bash", "zsh", "sh", "fish", "dash"}

VALID_AGENTS = ("claude", "codex", "omp", "agy", "none")

# mode -> tmux socket name (-L); None is the default server.
MODES = {"thinking": None, "delegated": "delegated"}

UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.IGNORECASE
)

# Modes a launch may request; bypassPermissions is deliberately not launchable here.
PERMISSION_MODES = ("default", "acceptEdits", "plan", "auto")
# agy --mode values; --dangerously-skip-permissions stays a deliberate manual launch.
AGY_MODES = ("auto", "accept-edits", "plan")
AGY_SETTINGS = Path.home() / ".gemini" / "antigravity-cli" / "settings.json"
# codex -a / -s values this launcher passes; danger-full-access stays a deliberate manual launch.
CODEX_APPROVALS = ("never", "on-request")
CODEX_SANDBOXES = ("read-only", "workspace-write")

# Model ids/aliases: letters, digits, then dots/underscores/slashes/colons/dashes.
MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/:-]*$")


def sanitize_session_name(name: str) -> str:
    """tmux session names may not contain '.' or ':'; be conservative and
    collapse anything outside [A-Za-z0-9_-] (tmux target parsing is subtle)."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-")
    return cleaned or "spawn"


def tmux(
    *args: str, server: str | None = None, prefix: list[str] | None = None
) -> subprocess.CompletedProcess:
    sock = ["-L", server] if server else []
    return subprocess.run(
        [*(prefix or []), "tmux", *sock, *args],
        capture_output=True,
        text=True,
        check=False,
    )


def server_scope_prefix() -> list[str]:
    """Launch prefix that gives a new tmux server its own systemd scope (Linux).

    A server started from inside a systemd service otherwise
    lives in that service's cgroup and dies on every restart of it, taking all
    spawned sessions along; choom resets the service's negative OOM score the
    server would inherit. Empty where
    systemd-run or choom is missing (macOS), so the server starts as before.
    """
    if not sys.platform.startswith("linux"):
        return []
    if not (shutil.which("systemd-run") and shutil.which("choom")):
        return []
    return [
        "systemd-run",
        "--user",
        "--scope",
        "--quiet",
        "-p",
        "Delegate=yes",
        "--",
        "choom",
        "-n",
        "100",
        "--",
    ]


def login_shell_path_into_server(server: str | None = None) -> None:
    """Give the tmux server a login shell's PATH.

    A server created from a non-login command (an ssh one-liner, cron, systemd)
    keeps that command's PATH as its global environment, and every popup and
    run-shell in it inherits the gap (seen 2026-09-09: ~/.local/bin and ~/bin
    missing, so the session pickers found nothing). Interactive panes are login
    shells and never noticed. Best effort: a failure leaves the server as it was.
    """
    shell = os.environ.get("SHELL") or "/bin/sh"
    marker = "SPAWN_LOGIN_PATH="
    try:
        out = subprocess.run(
            [shell, "-lc", f'printf "{marker}%s\\n" "$PATH"'],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return
    # Delimited, not "the last line": login profiles and .zlogout print whatever they like.
    lines = [
        ln[len(marker) :] for ln in out.stdout.splitlines() if ln.startswith(marker)
    ]
    path = lines[-1].strip() if lines else ""
    if out.returncode == 0 and "/" in path:
        tmux("set-environment", "-g", "PATH", path, server=server)


def caller_server() -> str:
    """Socket name of the tmux server this process runs in ('' outside tmux)."""
    return os.path.basename(os.environ.get("TMUX", "").split(",")[0])


def session_exists(session: str, server: str | None = None) -> bool:
    # '=' prefix forces exact match (plain -t does prefix matching).
    return tmux("has-session", "-t", f"={session}", server=server).returncode == 0


def validate(tasks: list) -> list[str]:
    """Return a list of human-readable errors; empty means the manifest is good."""
    errors: list[str] = []
    if not isinstance(tasks, list) or not tasks:
        return ["the manifest has to be a JSON list with at least one task"]
    for i, task in enumerate(tasks):
        where = f"task {i + 1}"
        if not isinstance(task, dict):
            errors.append(f"{where}: not an object")
            continue
        name = task.get("name")
        if not name or not str(name).strip():
            errors.append(f"{where}: missing 'name' (window name)")
        agent = (task.get("agent") or "claude").lower()
        if agent not in VALID_AGENTS:
            errors.append(
                f"{where}: unknown agent {agent!r} (expected one of {VALID_AGENTS})"
            )
        resume = task.get("resume")
        if resume is not None and (not isinstance(resume, str) or not resume.strip()):
            errors.append(f"{where}: 'resume' must be a non-empty session-id string")
        elif resume:
            rid = resume.strip()
            # shlex.quote stops shell injection but not option injection
            # (e.g. resume: "--last" would silently pick another session).
            # Full UUIDs identify sessions; OMP also accepts absolute transcript paths.
            if rid.startswith("-") or re.search(r"[\x00-\x1f]", rid):
                errors.append(
                    f"{where}: 'resume' looks like an option or contains "
                    f"control characters: {rid!r}"
                )
            elif agent in ("claude", "codex", "agy") and not UUID_RE.fullmatch(rid):
                errors.append(
                    f"{where}: {agent} 'resume' must be a full canonical UUID, "
                    f"got {rid!r}"
                )
            elif agent == "omp" and not (
                UUID_RE.fullmatch(rid)
                or (os.path.isabs(rid) and rid.endswith(".jsonl"))
            ):
                errors.append(
                    f"{where}: omp resume requires a full UUID or absolute transcript .jsonl path"
                )
        if resume and agent == "none":
            errors.append(f"{where}: resume is meaningless with agent 'none'")
        model = task.get("model")
        if model is not None and (
            not isinstance(model, str) or not MODEL_RE.match(model.strip())
        ):
            errors.append(f"{where}: 'model' must be a plain model name, got {model!r}")
        if model and agent == "none":
            errors.append(f"{where}: model is meaningless with agent 'none'")
        remote = task.get("remote")
        # key presence, not get(): distinguishes an absent field from an
        # explicit `"remote": null` (both make .get() return None).
        if "remote" in task and not isinstance(task["remote"], bool):
            errors.append(
                f"{where}: 'remote' must be true or false, got {task['remote']!r}"
            )
        if remote:
            if agent == "none":
                errors.append(f"{where}: remote is meaningless with agent 'none'")
            elif agent in ("codex", "omp"):
                errors.append(
                    f"{where}: remote is for claude and agy; this launcher has no per-session remote flag for {agent}"
                )
            elif agent == "agy" and str(task.get("prompt") or "").strip():
                # agy 1.5.16 runs /remote-control as the first input and drops
                # --prompt-interactive (verified 2026-11-25).
                errors.append(
                    f"{where}: agy drops the prompt when --remote-control is set; "
                    "launch without remote and type /remote-control in the session, "
                    "or use remote with no prompt"
                )
        mode = task.get("permission_mode")
        allowed_modes = {"claude": PERMISSION_MODES, "agy": AGY_MODES}.get(agent)
        if mode is not None and (allowed_modes is None or mode not in allowed_modes):
            errors.append(
                f"{where}: 'permission_mode' is for claude {PERMISSION_MODES} "
                f"or agy {AGY_MODES}, got {mode!r} for {agent}"
            )
        if agent == "agy" and task.get("mode") == "delegated" and mode != "auto":
            errors.append(
                f"{where}: delegated agy needs permission_mode 'auto' "
                "(other modes prompt for every shell command and a hidden window hangs)"
            )
        if agent == "agy" and task.get("branch"):
            errors.append(
                f"{where}: agy has no fork; start fresh with a handoff brief instead"
            )
        for key, allowed in (
            ("approval", CODEX_APPROVALS),
            ("sandbox", CODEX_SANDBOXES),
        ):
            value = task.get(key)
            if value is not None and (agent != "codex" or value not in allowed):
                errors.append(
                    f"{where}: {key!r} is codex-only and one of {allowed}, got {value!r}"
                )
        run_mode = task.get("mode", "thinking")
        if not isinstance(run_mode, str) or run_mode not in MODES:
            errors.append(
                f"{where}: 'mode' must be one of {tuple(MODES)}, got {run_mode!r}"
            )
        if (
            agent == "codex"
            and run_mode == "delegated"
            and task.get("approval") in (None, "")
        ):
            errors.append(
                f"{where}: delegated codex requires an explicit 'approval' policy "
                "('never' for unattended work; 'on-request' may wait for approval)"
            )
        prompt = task.get("prompt")
        # agy remote must start promptless (see above); the user types the task
        # remotely. A hidden delegated window would have nothing to do.
        agy_remote = agent == "agy" and task.get("remote") and run_mode != "delegated"
        if (
            agent != "none"
            and not resume
            and not agy_remote
            and (not prompt or not str(prompt).strip())
        ):
            errors.append(
                f"{where}: missing non-empty 'prompt' (required unless agent is 'none', "
                "'resume' is set, or an attended agy session has remote)"
            )
        directory = task.get("dir") or os.getcwd()
        if not os.path.isabs(directory):
            errors.append(f"{where}: dir must be an absolute path, got {directory!r}")
        elif not os.path.isdir(directory):
            errors.append(f"{where}: dir does not exist: {directory}")
        session = sanitize_session_name(os.path.basename(os.path.normpath(directory)))
        if session in RESERVED_SESSIONS:
            errors.append(
                f"{where}: session {session!r} is reserved (supervised service); "
                "use a different directory"
            )
        if task.get("branch") and agent == "none":
            errors.append(f"{where}: branch is meaningless with agent 'none'")
        if "branch" in task and not isinstance(task["branch"], bool):
            errors.append(f"{where}: 'branch' must be true or false")
        if task.get("branch") and not resume and agent in ("claude", "codex", "omp"):
            branch_key = {
                "claude": "CLAUDE_CODE_SESSION_ID",
                "codex": "CODEX_THREAD_ID",
            }.get(agent)
            sid = os.environ.get(branch_key, "").strip() if branch_key else ""
            if not UUID_RE.fullmatch(sid):
                errors.append(
                    f"{where}: branch needs an exact owning session UUID; provide resume explicitly or use fresh mode"
                )
    return errors


def codex_registration(
    branch: bool, resume: str | None, prompt: str
) -> tuple[dict, str]:
    """Versioned contract with ~/bin/codex-watch; no promptless fork turn."""
    identity = (
        resume or (os.environ.get("CODEX_THREAD_ID", "") if branch else "")
    ).strip()
    seed: dict = {
        "version": 1,
        "launch_id": uuid.uuid4().hex,
        "mode": "fork" if branch else "resume" if resume else "fresh",
    }
    if identity:
        seed["parent_id" if branch else "resume_id"] = identity
    if prompt.strip() and seed["mode"] != "resume":
        seed["marker"] = f"[codex-spawn:{seed['launch_id']}]"
        prompt = prompt.rstrip() + "\n\n" + seed["marker"]
    return seed, prompt


def register_codex(seed: dict) -> int:
    """Run inside the pane before Codex; tmux state only, no Codex config writes."""
    try:
        pane = os.environ["TMUX_PANE"]
        root = tmux("display", "-p", "-t", pane, "#{pane_pid}")
        if root.returncode or not root.stdout.strip().isdigit():
            raise RuntimeError("cannot read tmux pane PID")
        record = dict(
            seed,
            pane_pid=int(root.stdout.strip()),
            started_at=time.time(),
            cwd=os.path.realpath(os.getcwd()),
            codex_home=os.path.realpath(
                os.environ.get("CODEX_HOME", str(Path.home() / ".codex"))
            ),
        )
        result = tmux(
            "set-option", "-p", "-t", pane, "@codex-spawn", json.dumps(record)
        )
        if result.returncode:
            raise RuntimeError(result.stderr.strip())
    except (KeyError, OSError, RuntimeError) as exc:
        print(
            f"spawn: Codex identity registration unavailable: {exc}; use --thread",
            file=sys.stderr,
        )
        return 1
    return 0


def build_command(
    agent: str,
    branch: bool,
    resume: str | None,
    model: str | None,
    promptfile: str | None,
    remote_name: str | None = None,
    permission_mode: str | None = None,
    title: str | None = None,
    approval: str | None = None,
    sandbox: str | None = None,
    codex_record: dict | None = None,
) -> str:
    """The bash command string the new pane runs."""
    if agent not in ("claude", "codex", "omp", "agy"):
        raise ValueError(f"unsupported agent: {agent}")
    if remote_name and agent not in ("claude", "agy"):
        raise ValueError("remote is supported only for Claude and agy")
    if branch and agent == "agy":
        raise ValueError("agy has no fork")
    for value, allowed, label in (
        (approval, CODEX_APPROVALS, "approval policy"),
        (sandbox, CODEX_SANDBOXES, "sandbox"),
    ):
        if value is not None and (agent != "codex" or value not in allowed):
            raise ValueError(f"unsupported {label} for {agent}: {value!r}")
    if resume:
        if (
            not isinstance(resume, str)
            or re.search(r"[\x00-\x1f]", resume)
            or resume.startswith("-")
        ):
            raise ValueError("resume requires a safe exact session identity")
        exact = bool(UUID_RE.fullmatch(resume))
        if agent == "omp":
            exact = exact or (os.path.isabs(resume) and resume.endswith(".jsonl"))
        if not exact:
            raise ValueError(
                "resume requires a full UUID or, for OMP, an absolute transcript path"
            )
    elif branch:
        key = {"claude": "CLAUDE_CODE_SESSION_ID", "codex": "CODEX_THREAD_ID"}.get(
            agent
        )
        resume = os.environ.get(key, "").strip() if key else ""
        if not UUID_RE.fullmatch(resume):
            raise ValueError(
                "branch requires an exact owning session UUID; no latest-session fallback"
            )
    arg = ' -- "$prompt"' if promptfile else ""
    if agent == "claude":
        opt = f" --model {shlex.quote(model)}" if model else ""
        # A plain resume keeps its old title; fresh and forked sessions are new.
        if title and not (resume and not branch):
            opt += f" -n {shlex.quote(title)}"
        # Remote Control: use the `--remote-control=<name>` form. The name slot
        # is OPTIONAL, so the space form `--remote-control <name>` is ambiguous
        # when the name is absent (swallows the positional prompt) or looks like
        # an option (dropped, then the prompt is swallowed); `=` binds the value
        # unambiguously in every case. The name is also the label shown in the
        # claude.ai session list. Both forms verified live against the CLI.
        if remote_name:
            opt += f" --remote-control={shlex.quote(remote_name)}"
        if permission_mode:
            if permission_mode not in PERMISSION_MODES:
                raise ValueError(f"unsupported permission mode: {permission_mode}")
            opt += f" --permission-mode {shlex.quote(permission_mode)}"
        if resume:
            fork = " --fork-session" if branch else ""
            launch = f"claude{opt} --resume {shlex.quote(resume)}{fork}{arg}"
        else:
            launch = f"claude{opt}{arg}"
    elif agent == "codex":
        opt = f" -m {shlex.quote(model)}" if model else ""
        if approval:
            opt += f" -a {approval}"
        if sandbox:
            opt += f" -s {sandbox}"
        if resume:
            verb = "fork" if branch else "resume"
            # The task's dir is authoritative: without this, resuming a thread whose
            # recorded cwd differs stops at a "Choose working directory" prompt
            # (codex-cli 0.155.1, verified on Linux 2026-09-30).
            if not branch:
                opt += " -c " + shlex.quote('tui.resume_cwd="current"')
            launch = f"codex {verb}{opt} {shlex.quote(resume)}{arg}"
        else:
            launch = f"codex{opt}{arg}"
    elif (
        agent == "omp"
    ):  # installed CLI flag-tables.ts and main.ts createSessionManager
        opt = f" --model {shlex.quote(model)}" if model else ""
        if resume:
            flag = "--fork" if branch else "--resume"
            launch = f"omp{opt} {flag} {shlex.quote(resume)}{arg}"
        else:
            launch = f"omp{opt}{arg}"
    else:  # agy 1.5.16 `agy --help`
        opt = f" --model {shlex.quote(model)}" if model else ""
        if permission_mode:
            if permission_mode not in AGY_MODES:
                raise ValueError(f"unsupported agy mode: {permission_mode}")
            opt += f" --mode {permission_mode}"
        if remote_name:
            opt += " --remote-control"
        if resume:
            opt += f" --conversation {shlex.quote(resume)}"
        # `=` binds the value, so a flag-shaped prompt cannot become an option.
        prompt_arg = ' --prompt-interactive="$prompt"' if promptfile else ""
        launch = f"agy{opt}{prompt_arg}"
    # ~/.local/bin may be missing from the tmux server's PATH (e.g. a server
    # started by cron/systemd on a headless host). On success the pane cleans
    # up its own prompt file; on failure the file is kept for recovery and the
    # window is held open ("exited with status" is the marker check_status
    # looks for — keep them in sync).
    if promptfile:
        pf = shlex.quote(promptfile)
        read_prompt = f'prompt="$(cat {pf})"\n'
        on_success = (
            f"if command -v trash >/dev/null 2>&1; then trash {pf}; "
            f"elif command -v gio >/dev/null 2>&1; then gio trash {pf}; "
            f"else printf 'Handoff brief retained at %s\\n' {pf}; fi"
        )
        preserve = f"printf 'Handoff brief preserved at %s\\n' {pf}; "
    else:
        read_prompt, on_success, preserve = "", ":", ""
    registration = ""
    if agent == "codex" and codex_record is not None:
        helper = shlex.join(
            [
                sys.executable,
                str(Path(__file__).resolve()),
                "--register-codex",
                json.dumps(codex_record),
            ]
        )
        registration = f"{helper} || printf '%s\\n' 'spawn: identity unavailable; pass --thread to watch/send' >&2\n"
    return (
        'export PATH="$HOME/.local/bin:$HOME/bin:$PATH"\n'
        f"{read_prompt}"
        f"{registration}"
        f"if {launch}; then {on_success}; else st=$?; echo; "
        f'echo "{agent} exited with status $st."; '
        f"{preserve}"
        'echo "Press any key to close this window."; read -r -n1; fi'
    )


def trust_agy_workspace(directory: str, settings: Path = AGY_SETTINGS) -> bool:
    """Append the exact dir to agy's trustedWorkspaces; keep every other key.

    Approved by Jason 2026-11-25 instead of skipping permissions. The
    read-modify-replace runs under a sidecar flock (concurrent spawns); agy's
    own writes cannot be locked. A malformed settings file is left alone and
    False is returned: a visible window then shows agy's trust prompt, a
    delegated launch is refused by the caller.
    """
    path = os.path.realpath(directory)
    try:
        settings.parent.mkdir(parents=True, exist_ok=True)
        with open(settings.parent / ".spawn-trust.lock", "w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            data = json.loads(settings.read_text()) if settings.exists() else {}
            if not isinstance(data, dict):
                raise ValueError("settings is not a JSON object")
            trusted = data.setdefault("trustedWorkspaces", [])
            if not isinstance(trusted, list):
                raise ValueError("trustedWorkspaces is not a list")
            if path in trusted:
                return True
            trusted.append(path)
            fd, tmp = tempfile.mkstemp(dir=settings.parent, prefix=".settings.")
            with os.fdopen(fd, "w") as fh:
                json.dump(data, fh, indent=2)
                fh.write("\n")
            os.replace(tmp, settings)
        return True
    except (OSError, ValueError) as exc:
        print(f"spawn: could not trust {path} for agy: {exc}", file=sys.stderr)
        return False


def spawn(task: dict) -> dict:
    name = str(task["name"]).strip()
    agent = (task.get("agent") or "claude").lower()
    branch = bool(task.get("branch"))
    directory = task.get("dir") or os.getcwd()
    session = sanitize_session_name(os.path.basename(os.path.normpath(directory)))

    resume = (task.get("resume") or "").strip() or None
    model = (task.get("model") or "").strip() or None
    remote = bool(task.get("remote"))
    mode = task.get("mode", "thinking")
    server = MODES[mode]
    # Plain tmux follows $TMUX; a thinking spawn from inside another server's
    # pane (delegated, or a service's own server) must still land
    # on the default server, not stay hidden or die with that server.
    if server is None and caller_server() not in ("", "default"):
        server = "default"
    title = f"{session}/{name}"
    cmd_args: list[str] = []
    promptfile = None
    if agent != "none":
        prompt = str(task.get("prompt") or "")
        codex_record = None
        if agent == "codex":
            codex_record, prompt = codex_registration(branch, resume, prompt)
        if prompt.strip():
            fd, promptfile = tempfile.mkstemp(prefix="spawn-prompt.")
            with os.fdopen(fd, "w") as fh:
                fh.write(prompt)
        remote_name = title if remote else None
        if (
            agent == "agy"
            and not trust_agy_workspace(directory)
            and mode == "delegated"
        ):
            raise RuntimeError(
                f"agy trust update failed for {directory}; a hidden window would hang at the trust prompt"
            )
        cmd_args = [
            "bash",
            "-c",
            build_command(
                agent,
                branch,
                resume,
                model,
                promptfile,
                remote_name,
                task.get("permission_mode"),
                title=title,
                approval=task.get("approval"),
                sandbox=task.get("sandbox"),
                codex_record=codex_record,
            ),
        ]

    fmt = "#{session_name}:#{window_index}|#{pane_id}"
    if session_exists(session, server):
        # -d: append without switching focus (the user may be attached here).
        result = tmux(
            "new-window",
            "-d",
            "-t",
            f"={session}:",
            "-n",
            name,
            "-c",
            directory,
            "-P",
            "-F",
            fmt,
            *cmd_args,
            server=server,
        )
    else:
        # Only a server this call brings into being gets its PATH set: an existing
        # server's global environment may be deliberate, whatever created it. The
        # check is best effort (a server created by someone else between the two
        # tmux calls would be treated as ours).
        server_was_running = tmux("list-sessions", server=server).returncode == 0
        prefix = [] if server_was_running else server_scope_prefix()
        new_session = [
            "new-session",
            "-d",
            "-s",
            session,
            "-n",
            name,
            "-c",
            directory,
            "-P",
            "-F",
            fmt,
            *cmd_args,
        ]
        result = tmux(*new_session, server=server, prefix=prefix)
        if prefix and result.returncode != 0:
            # No user systemd instance (e.g. a bare ssh shell): an unscoped
            # server beats no session at all.
            print(
                f"spawn: scoped tmux server failed ({result.stderr.strip()}); "
                "starting it unscoped",
                file=sys.stderr,
            )
            result = tmux(*new_session, server=server)
        if result.returncode == 0 and not server_was_running:
            login_shell_path_into_server(server)
    if result.returncode != 0:
        if promptfile:
            print(f"Handoff brief retained at {promptfile}", file=sys.stderr)
        raise RuntimeError(f"tmux failed for {name!r}: {result.stderr.strip()}")

    target, pane_id = result.stdout.strip().split("|")
    # Pin the window name: @custom-name is defended by the window-renamed hook
    # (if configured); automatic-rename off stops tmux's own renaming and
    # allow-rename off blocks the agent's terminal-title escape sequences.
    pin_results = [
        # Tag only the spawned pane: split panes in the same window may run
        # unrelated commands and must not inherit the agent classification.
        tmux("set-option", "-p", "-t", pane_id, "@spawn-agent", agent, server=server),
        tmux("set-option", "-w", "-t", target, "@custom-name", name, server=server),
        tmux(
            "set-option", "-w", "-t", target, "automatic-rename", "off", server=server
        ),
        tmux("set-option", "-w", "-t", target, "allow-rename", "off", server=server),
        # Re-assert the name: a fast-starting agent could have retitled the
        # window in the gap between window creation and the option calls.
        tmux("rename-window", "-t", target, name, server=server),
    ]
    if any(r.returncode != 0 for r in pin_results):
        print(
            f"spawn: warning: could not pin window name for {name!r} "
            "(agent may rename it)",
            file=sys.stderr,
        )

    return {
        "name": name,
        "agent": agent,
        "branch": branch,
        "resume": resume,
        "model": model,
        "remote": remote,
        "mode": mode,
        "server": server,
        "title": title if agent == "claude" else None,
        "dir": directory,
        "session": session,
        "target": target,
        "pane_id": pane_id,
    }


def pane_child_command(pane_pid: str) -> str | None:
    """Name of a child process of the pane's shell, if any."""
    pgrep = subprocess.run(
        ["pgrep", "-P", pane_pid], capture_output=True, text=True, check=False
    )
    pids = pgrep.stdout.split()
    if not pids:
        return None
    ps = subprocess.run(
        ["ps", "-o", "comm=", "-p", pids[0]],
        capture_output=True,
        text=True,
        check=False,
    )
    return ps.stdout.strip() or "unknown"


def blocking_prompt(text: str) -> str | None:
    """Recognize visible trust/permission menus, not mentions in ordinary output."""
    # capture-pane normally omits ANSI; also accept styled fixture captures.
    text = re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]", "", text).casefold()
    flat = " ".join(text.split())
    # Choices need a cursor or number; ordinary "Yes"/"No" prose is not a menu.
    choices = re.search(
        r"(?m)^[^\S\r\n]*(?:[❯›>][^\S\r\n]*(?:\d+[.)][^\S\r\n]+)?|"
        r"\d+[.)][^\S\r\n]+)(?:yes|no|trust and continue)\b",
        text,
    )
    # Match complete key instructions together on one line, not substrings
    # such as "description" or "entered" elsewhere in the pane.
    footer = any(
        re.search(
            r"\b(?:enter (?:to confirm|continue)\b.*\besc (?:to cancel|back)|"
            r"esc to cancel\b.*\btab to amend)\b",
            " ".join(line.split()),
        )
        for line in text.splitlines()
    )
    if not choices or not footer:
        return None
    if any(
        phrase in flat
        for phrase in (
            "trust this folder",
            "do you trust the contents of this directory",
            "trust and continue",
        )
    ):
        return "folder-trust"
    if (
        "do you want to proceed?" in flat
        or "would you like to run the following command" in flat
    ):
        return "permission"
    return None


def check_status(entry: dict) -> str:
    result = tmux(
        "display-message",
        "-p",
        "-t",
        entry["pane_id"],
        "-F",
        "#{pane_current_command}|#{pane_title}|#{pane_pid}",
        server=entry["server"],
    )
    if result.returncode != 0:
        return "window closed — agent crashed at startup"
    command, title, pane_pid = result.stdout.strip().split("|", 2)
    if entry["agent"] == "none":
        return f"shell ready ({command})"
    # A loading frame may precede a menu. Observe at most three times before
    # accepting liveness; never advance a blocking menu automatically.
    for attempt in range(3):
        if attempt:
            time.sleep(1)
        capture = tmux(
            "capture-pane", "-p", "-t", entry["pane_id"], server=entry["server"]
        )
        if capture.returncode != 0:
            return "startup unverified (pane capture failed); attach to inspect"
        text = capture.stdout
        # A stale Claude title can outlive an exited process.
        if "exited with status" in text:  # failure marker from build_command
            return "agent failed at launch — window held open with the error, attach to inspect"
        prompt = blocking_prompt(text)
        if prompt:
            return f"waiting at {prompt} prompt; attach and resolve before work can continue"
    # Remote Control may connect after this bounded startup check,
    # so don't try to detect it here (a fixed-time scrape mostly reports "not
    # yet" even on success). Just note it was requested; the user confirms on
    # their phone / the pane's footer.
    rc = (
        " · remote control requested (verify on phone or pane)"
        if entry.get("remote")
        else ""
    )
    if "Claude Code" in title:
        return f"up (Claude Code){rc}"
    # The pane runs a bash wrapper, so pane_current_command shows the shell
    # even when the agent is alive underneath — look for a child process
    # (best-effort: confirms something launched, not that it is healthy).
    child = command if command not in SHELL_COMMANDS else pane_child_command(pane_pid)
    if child:
        return f"up ({child}){rc}"
    return f"agent not detected (pane running {command}) — attach to inspect"


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--register-codex":
        return register_codex(json.loads(sys.argv[2]))
    if len(sys.argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    try:
        if sys.argv[1] == "-":
            raw = sys.stdin.read()
        else:
            with open(sys.argv[1]) as fh:
                raw = fh.read()
    except OSError as exc:
        print(f"spawn: cannot read manifest: {exc}", file=sys.stderr)
        return 2
    try:
        tasks = json.loads(raw)
    except json.JSONDecodeError as exc:
        print(f"spawn: invalid manifest JSON: {exc}", file=sys.stderr)
        return 2

    errors = validate(tasks)
    if errors:
        for err in errors:
            print(f"spawn: {err}", file=sys.stderr)
        return 2
    if not shutil.which("tmux"):
        print("spawn: tmux not found on PATH; nothing launched", file=sys.stderr)
        return 1

    spawned: list[dict] = []
    for task in tasks:
        try:
            spawned.append(spawn(task))
        except RuntimeError as exc:
            print(f"spawn: {exc}", file=sys.stderr)
            # Report what did spawn before failing.
            print(
                json.dumps(
                    {"spawned": spawned, "inside_tmux": bool(os.environ.get("TMUX"))}
                )
            )
            return 1

    time.sleep(2)
    for entry in spawned:
        entry["status"] = check_status(entry)

    print(
        json.dumps(
            {"spawned": spawned, "inside_tmux": bool(os.environ.get("TMUX"))}, indent=2
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
