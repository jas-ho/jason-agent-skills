# codex-pair

Lets Claude Code and Codex check each other's work. One writes, the other reviews, and the reviewer never fixes its own findings. It has three modes:

- **REVIEW**: the other model reviews a diff, plan, spec or prompt and ends with `VERDICT: APPROVED` or `VERDICT: REVISE`. Your agent then checks each finding against the code before changing anything.
- **IMPLEMENT**: the other model builds from a written spec and a test script; your agent reviews the diff.
- **CODEBASE**: a review of the structure of a whole codebase before you rely on it.

## Requirements

- [Claude Code](https://code.claude.com/) and the [Codex CLI](https://github.com/openai/codex), both logged in. Subscriptions are enough.
- `timeout`, on macOS from `brew install coreutils`.

## What to expect

- A review of a large diff takes several minutes and shows no text until it is done. That is not a hang.
- Reviews use up your Codex or Claude limits. The skill puts the full diff into the prompt and forbids reading files, which keeps them cheap.
- Reviewers mix real findings with confident mistakes, so the skill makes your agent verify each one.
- REVIEW has been in daily use since June 2026. IMPLEMENT has been used much less.
- Both CLIs change often. The commands were last checked in December 2026; if one fails, compare its flags with `--help`.

## Your own rules

Put your own routing, wrappers or house rules in `~/.claude/context-coding/skill-notes/codex-pair.md`. The skill reads that file first, and it wins over the skill.
