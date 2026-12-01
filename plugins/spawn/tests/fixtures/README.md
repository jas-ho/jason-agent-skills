# Pane fixture provenance

These six text fixtures are copied unchanged from `~/Projects/ops/agent-machinery-review/patches/01-spawn-startup-checks.patch`.

`claude-reader-trust.txt` is the actual `capture-pane` result retained in `~/.claude/projects/-Users-jason-Projects-ops-dailies/d7cd194e-97f5-4193-88e5-045780f85b38.jsonl:4752`, 2026-10-08. The launch report at line 4514 is cited by `~/Projects/ops/agent-machinery-review/delegated-sessions-2026-10.md`, example 2 and ranked fix 1.

The other text fixtures came from `~/bin/specs/agent-input/fixtures/`, captured and sanitized for the agent-input tests on 2026-10-18. Their text is also retained in `~/.claude/projects/-Users-jason-Projects-ops/fc6eb531-288f-4d45-b967-9f8182c279ed.jsonl:619`. Paths were already replaced with `~/project` by that fixture collection. The patch's synthetic Codex permission menu is not imported; menu fixtures here contain captured text only. Case, wrapping and missing-menu-component tests derive from the captured Claude trust pane.

On 2026-12-01, the spawn tests and `~/bin/specs/` contained no captured agy menus. agy and OMP menus are not recognised and can still report "up". Replaying Claude/Codex captures with `agent="agy"` tests status-check ordering only. No agy menu text was invented and no live agent was launched to collect it. Negative tests use ordinary model-output examples; the numbered-choice test removes the cursor from the captured Claude permission pane.

Run `python3 -m unittest discover -s plugins/spawn/tests -v` from the repository root. Startup tests mock tmux, process lookup and sleeps; constructor tests use fake harness functions. No test starts agent sessions or approves menus. After the initial two-second wait, startup takes up to three captures per agent pane about one second apart and stops at the first recognised blocking menu. It is not ongoing health monitoring.
