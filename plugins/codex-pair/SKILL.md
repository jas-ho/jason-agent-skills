---
name: codex-pair
description: Cross-model pairing between Claude Code and Codex. REVIEW has the other model review a diff, plan, spec, or prompt; IMPLEMENT gives the other model a committed spec and acceptance gate, then the originating agent reviews. Use on "codex/claude review", "second opinion", "red team this", "have the other model implement this", or before a commit when the user wants every commit reviewed, and for structure reviews of a whole codebase before pinning it.
---

# Cross-model pairing

If `~/.claude/context-coding/skill-notes/codex-pair.md` exists, read it first; where it differs from this file, it wins. Only "no such file" means there are no notes. If it cannot be read, say so, name the notes as missing in the report, and continue with this file; never stop to ask.

Two patterns for using the other agent CLI as a counterpart. From Claude Code,
use `codex`; from Codex, use `claude`. The invariant in both:
**author ≠ reviewer, and the reviewer never implements its own feedback.**

Requires the counterpart CLI, logged in. The example commands use `timeout`; macOS gets it with `brew install coreutils`.

## Routing

| Situation                                                                                       | Mode                                                                          |
| ----------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Changes staged for a commit, when the user wants commits reviewed                               | REVIEW                                                                        |
| Plan, spec, or subagent prompt worth stress-testing                                             | REVIEW (plans benefit most — catches second-order effects before code exists) |
| Well-specifiable feature, testable contract, ≥~3 files or mechanical breadth                    | IMPLEMENT                                                                     |
| Small diff (≤2 files, ≤~30 lines), design/UI judgment, needs interactive verification mid-loop  | implement with the current agent; REVIEW first if commits get reviewed        |
| Code about to be pinned for counted results, a release or a decision                            | CODEBASE                                                                      |
| Stuck after 2 failed attempts                                                                   | fresh-eyes diagnosis: REVIEW-style prompt asking for root cause, not fixes    |

## Harness routing and invocation

Use native workers for ordinary independent research or implementation. The reviewer comes from a different model family than the author: from Claude Code the counterpart is Codex, from Codex it is Claude, from other harnesses pick the family that did not write the change. Two workers of the same family are not cross-model review. Do not silently change the requested model. If the counterpart is not logged in, report it and continue independent work.

Read the following contracts before constructing the actual command. Replace prompt/output paths with unique files per job, close stdin with `< /dev/null` on every `codex exec` call unless the prompt is piped in (resume and implementation runs included; open stdin can hang it forever), and use the owning harness's background-process mechanism. Track that process and output explicitly; never wait for a completion event the launcher does not provide.

### One-shot inlined review

These direct inlined commands cannot support a later resume because persistence is deliberately off. For a staged commit, put `git diff --cached` and `git status --short` into the prompt file, check that the diff in it is not empty, and keep `git diff --cached | shasum`; run it again right before the commit, and if it differs, the review no longer covers what is staged. Split reviews above about 100 KiB. Make one private folder per job with `mktemp -d` for the files below.

```bash
# First: d=$(mktemp -d), then write the complete prompt to $d/prompt.txt.
test -s "$d/prompt.txt" || exit 1   # an empty prompt would still start a reviewer
# Claude reviewer, isolated inlined context and no built-in or MCP tools.
timeout 900 claude -p --safe-mode --strict-mcp-config --no-session-persistence \
  --tools '' --permission-mode default --no-chrome --disable-slash-commands \
  --output-format stream-json --verbose --include-partial-messages \
  -- "$(cat "$d/prompt.txt")" \
  < /dev/null > "$d/claude-review.jsonl" 2> "$d/claude-review.stderr"
# Codex reviewer, read-only execution and no saved session.
timeout 900 codex exec --ephemeral -s read-only \
  --cd "$PWD" --skip-git-repo-check --json -o "$d/codex-review.md" \
  -- "$(cat "$d/prompt.txt")" < /dev/null > "$d/codex-review.jsonl" 2> "$d/codex-review.err"
```

Never start a reviewer in plan mode: with no tools available it loops on plan-mode tool calls it cannot make and never answers (2026-10-19). `timeout` (seconds, set to the review budget below: 900 fits most reviews, give an xhigh plan review 1800) makes a stuck call exit 124 instead of needing a process hunt; treat 124 as a failed review. Verify these flags against the installed CLI help. `--tools ''` disables only built-in tools: `--strict-mcp-config` with no supplied servers excludes configured MCP servers. For self-contained reviews, `--safe-mode` also removes unrelated customizations while retaining normal auth, model selection, permissions and managed policy. Inline the relevant project constraints because automatic instruction loading is disabled. Do not substitute `--bare`: it skips subscription OAuth/keychain authentication. If safe mode is unavailable, retain explicit MCP isolation and report any remaining customization load.

A fresh reviewer can evaluate a subsequent complete artifact, but that is a new review, not a resumed thread.

### Persistent review rounds

When follow-up rounds are planned, keep persistence from the first call. For Claude omit `--no-session-persistence`, retain the isolation, tool restrictions and streaming flags above, and record the returned `session_id`. Follow up with `claude -p --resume <exact-id>` and the same restrictions. For Codex omit `--ephemeral`, retain read-only permissions and closed stdin, request `--json`, and record the exact thread ID, cwd, policy and output paths. Verify resume flags against installed help; `-s` belongs before `resume` (omitting it can restore a writable default), and non-git resume needs `--skip-git-repo-check`.

Never use the latest-session selector, an ambiguous nickname, or a parent session inferred from newest-file timestamps. Missing identity means a fresh review with complete context or an explicit failure to resume, not a guessed continuation. Do not resume a thread still owned by another running process.

### Writable implementation

Give the implementer write access to the repository and nothing more: `codex exec -s workspace-write --cd REPO ... < /dev/null`, or Claude with its normal editing and test permissions (`-p --output-format json`). Do not carry review's empty-tool list, read-only sandbox or ephemeral flags into implementation, or bypass permissions to make it succeed. A completed run is not a passed gate: read the report to determine whether the acceptance gate actually passed. For failed or cancelled runs read the exit code and stderr; without a recorded thread, start a fresh job.

Record the exact returned identity and resume only it with the same scope. The counterpart never commits unless separately requested. Keep the authored spec and acceptance gate available in the repository.

### Shared operational rules

- Use the configured default model unless the user selects one or an unavailable default needs a supported replacement.
- For REVIEW, inline the complete artifact and relevant constraints and say “do not read files or run commands.” For a commit, the artifact is exactly what is staged (`git diff --cached`), shown next to the list of what is left unstaged or untracked (`git status --short`), so the reviewer can flag what is missing as well as what should not go in; add affected interfaces and tests as context. A summary is insufficient. Record the reviewed diff, supplied context, reviewer and verdict in the completion report, and in the commit as `Reviewed-by: <reviewer> <VERDICT>`. Missing context must be supplied before claiming that scope reviewed.
- Observe streamed progress separately from the final result. Initialization or thinking events prove activity, not completion; require a terminal result with no error and a successful process exit and a substantive response ending in the requested verdict before accepting the review. Preserve stdout and stderr on failure. Extract the final result text for adjudication rather than presenting raw event logs.
- Choose a bounded review budget proportional to the artifact (for example, ten minutes for a substantial multi-file review) and enforce it with `timeout`. A 150-second total timeout is too short for some successful reviews. Empty text output alone is not evidence of idleness because print mode can buffer the entire answer. If no progress is observable, inspect errors and isolate startup with a tiny prompt before retrying once; stop only the owned process. Never retry an already inlined prompt merely because its answer has not appeared.
- Effort: Codex's configured default for commit and doc reviews. Pass `-c model_reasoning_effort=xhigh` only for a plan review of a substantial change and the fresh final review of a high-stakes diff.
- Inlined reviews stay inlined: a reviewer that may read files re-reads the repository every round, at many times the cost. If it needs more context, add those files to the prompt.
- Ask for everything at once: "List every finding now, prioritised; later rounds only check the fixes and what they touch."
- Keep user updates while a job runs. Interpret CLI errors and nonzero status before trusting the text output.

## REVIEW mode

1. Build the prompt file: the requirements (spec, issue, user request) plus the complete artifact and "do NOT read files or run commands". For a commit: run any formatter or check that modifies files first, stage, then capture `git diff --cached` and `git status --short` (the unstaged and untracked list, names only). Commit exactly what was reviewed: no `commit -a`, pathspec commits or edits between review and commit. For a committed change, supply its diff and relevant surrounding context.
2. **Redaction rule: never include the author's self-assessment** — no "tests pass",
   no "I addressed X", no PR-style summary. The reviewer gets artifact +
   intent/spec only.
3. Ask for an adversarial stance ("review as the engineer who inherits this
   code and is skeptical of the author") and require a closing line
   `VERDICT: APPROVED` or `VERDICT: REVISE` with prioritized findings.
   Put a scope question first, answered before any correctness finding: "Should this
   exist at this size? Name the simplest process that does the job (a manual step plus
   one check, fewer cases) and what it would give up." State which inputs actually occur
   (the real data, the writers' formats) and have the reviewer tag every finding: `occurs`
   (cites a real input or writer format that triggers it), `could` (valid input the current
   writers do not produce) or `cannot` (excluded by an invariant that is checked).
   For research code, say what the results are used for and what counts as a finding there. A finding outside that scope is reported as a note, not REVISE; it never needs
   another round.
4. Launch in background; continue other work, but do not stage or unstage anything in that repo until the reviewed commit is made (keep other work unstaged or in another worktree).
5. On return, **adjudicate — don't auto-apply.** The value is the different
   perspective, not a better one. Check each finding against the actual code;
   substantial reviews typically mix real findings with 1–2 confident misreads
   (verify before "fixing"). Fix what's real.
6. If REVISE: fix, then resume the exact persistent session with what changed (the diff of
   the fix, not your reasoning: `git diff` of the fix before staging it, plus the refreshed
   `git status --short`), never the whole artifact again. A fresh session (the one-shot
   launch forms above) gets the current full staged diff plus the prior findings and the fix
   diff, with "only check the fixes and what they touch". Changes made after a review get their own review, and the
   trailer records the final round's verdict. Cap at 3 rounds; on stalemate, present both
   positions to the user instead of looping.
   Small fail-closed tools: this rule applies only to a
   fail-closed tool of about 150 lines or less (the whole tool, not the diff) that feeds no
   counted results and is not live-deployed or data-touching. For such a tool, a `cannot`
   finding is answered "out of scope (cannot)" and a `could` finding is answered "out of
   scope (fails closed: <the guard or test that rejects it>)" in the commit message body,
   with no new code; a `could` finding with no such guard or test is treated as `occurs`. An `occurs` finding is fixed or escalated, never re-tagged by the
   author. A second REVISE on such a tool means step back, not round 3: simplify, replace
   it with a checked manual step, or accept the residual risk with the user. A simplified
   version gets one fresh review (a fresh session, as for high-stakes changes), which counts
   as the third round. If the last round's open findings were all answered as out of scope,
   the commit keeps the trailer `Reviewed-by: <reviewer> REVISE` and adds a body line
   `Out of scope: n (listed above)`.
   For high-stakes changes (live-deployed, data-touching), after the loop
   converges run one FRESH session over the final diff — incremental rounds
   anchor on earlier rounds and can rubber-stamp.
7. Commit with the verdict as a trailer, one line per reviewer:
   `--trailer 'Reviewed-by: codex APPROVED'`. Under time pressure the review gets
   shorter, never skipped.

## IMPLEMENT mode

The originating agent is product owner + reviewer; the counterpart is the
contracted implementer.

1. **Spec**: write `docs/specs/<feature>.md` — context, file map, requirements,
   explicit out-of-scope. Where the spec leaves room, say so.
2. **Acceptance gate**: executable contract the counterpart must satisfy —
   `tests/checks.sh` running contract tests (fixtures from real data; assert
   presence/absence, not exact formatting — leave design room), syntax checks,
   linters. **REVIEW spec + gate, then commit them before the counterpart starts.**
3. Prompt: "Implement `docs/specs/<name>.md`. Iterate until `bash tests/checks.sh`
   exits 0. Do NOT modify anything under tests/. If a test contradicts
   the spec's general behavior, implement the general behavior, leave that
   test failing and report it; never add special cases to make it pass. Do not git-commit. Keep diffs
   minimal, match each file's style. Summarize design decisions at the end."
4. Run with the counterpart CLI in the repository using scoped write
   permissions. The committed gate + explicit stop condition is the headless
   equivalent of goal mode. On non-convergence, resume the exact session with
   the failure output, max two resumes, then take over.
5. On return: re-run the checks yourself (don't trust the claim). Then review
   the **diff**, not the counterpart's summary (redaction rule in reverse — read the
   summary only after forming your own view). Expect the escapes to be in the
   gap between "asserted" and "well-formed": formatting, races, UX feel,
   and special cases keyed to test values (usually a wrong test or spec).
6. Fix taste-level issues yourself, verify end-to-end (browser/manual where
   relevant). Your review covers the counterpart's diff; your own touch-ups need
   an independent review too (a fresh subagent or the counterpart in REVIEW mode).
   Commit with the `Reviewed-by:` trailers and authorship noted ("Implemented by the counterpart against
   `docs/specs/<name>.md`; reviewed and touched up").
7. For high-stakes work: keep one or two acceptance scenarios OUT of the repo
   (holdout) and check them manually at review time — tests in the tree can be
   gamed even without edits, by bending the implementation around them.

## CODEBASE mode

Before code is first pinned for counted results, a release or a decision, and again before a later pin if the structure changed since: a structure-only review of the whole runnable system, sibling repos and scoring scripts included. Not a diff review; reviews of single commits stay as before. The project's own instructions may set what counts as a pin and whether it gets a second reviewer.

1. Inline the requirements, the README, the file tree and every source file of the runnable system (or as much as fits, with the rest listed); for repos too large to inline, give a reviewer that can read files read-only access instead and say which paths are in scope.
2. Prompt: "Think like a really grumpy senior engineer who is fed up with AI slop and wants to fully understand every important branching point and architecture decision. For each one: can a skeptical reviewer of the resulting paper or decision get a clear answer from the code and README? List what is redundant, duplicated, dead, unexplained, or more complex than the requirements need." End with `VERDICT: APPROVED` or `VERDICT: REVISE`.
3. Adjudicate as in REVIEW, then simplify; the simplifications are ordinary commits with their own diff reviews.

## Known failure modes

- Codex cannot start its sandbox (`sandbox_apply: Operation not permitted`, or an app-server initialisation EPERM before `thread.started`): no review happened. This was seen when Codex itself ran inside another agent's sandbox. Ask the user to start it from their own terminal; do not weaken permissions. A same-family worker can help meanwhile but does not replace the cross-model review: name the gap in the report.
- Writing, network or browser steps denied during implementation: report the exact denied step and do it from the session that started the job. Do not drop the sandbox flag to get past it.
- Silent review: distinguish buffered model reasoning from startup/auth/tool-loading failure using streamed events and stderr. Inlining solves missing artifact access, not every cause of delayed output. A reviewer with many MCP servers configured spends most of its input on their descriptions, which is why the command above excludes them.
- The counterpart flagging nonexistent bugs: settle with a test that proves it one way
  or the other, not with argument.
