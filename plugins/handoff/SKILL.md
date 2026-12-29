---
name: handoff
description: "Generate a short context brief for continuing this work in a new thread."
---

# Handoff

Generate a context brief for continuing this work in a new thread. This only writes the brief; it does not start or move a session. Treat arguments as plain text, never as shell code.

## Format

```
## Handoff: [Task]
**Context**: [1-2 sentences - what and why]
**Next**: [concrete first action]
```

Add **Files**, **Blockers**, **Time box**, **Tried** only if relevant.

## Principles

- Brief (< 10 lines)
- Actionable (next step is concrete, not vague)
- Self-contained (new thread can start without searching)

Adapt naturally to situation. If stuck, note what was tried; if pausing, note where we left off.

## Usage

`/handoff`: auto-detect task from conversation
`/handoff "task name"`: specify focus explicitly

OMP has a built-in `/handoff`, so there this skill needs another name, such as `/session-handoff`.

If a `spawn` skill is installed and the user wants the continuation started right away, use that instead.
