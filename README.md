# jason-agent-skills

Skills I use with Claude Code and Codex. A skill is a folder with a `SKILL.md` that tells the agent how to do one task, sometimes with a script.

## Install in Claude Code

The easiest way is to let Claude Code do it. Paste this:

```text
Read https://github.com/jas-ho/jason-agent-skills and help me pick from the skills listed under "Skills you can install". Ask how I work and what I would use them for, check which of the tools they need I already have, and install only the ones I choose. Show me any change to my settings before you make it, and finish with a small, harmless test of each one: use a scratch repo for skills that change files or commit, and do not publish anything.
```

Or install by hand:

```text
/plugin marketplace add jas-ho/jason-agent-skills
/plugin install weather@jason-agent-skills
```

Replace `weather` with any skill from the tables. For other agents, copy the skill's folder from `plugins/` into the agent's skills folder.

## Skills you can install

### Working with agents

| Skill | What it does | Needs |
| --- | --- | --- |
| [park](plugins/park) | Write a dated note on where the work stands to the project's `STATUS.md`, so you can close the session and pick it up later. | [Claude Code](https://code.claude.com/) or another agent; jq (optional) |
| [codex-pair](plugins/codex-pair) | Let Claude Code and Codex check each other's plans and code. One writes, the other reviews. | [Claude Code](https://code.claude.com/) and the [Codex CLI](https://github.com/openai/codex), both logged in; GNU `timeout` (on a Mac: `brew install coreutils`) |
| [spawn](plugins/spawn) | Open side tasks as their own agent sessions in tmux windows, each with a written brief. | [tmux](https://github.com/tmux/tmux), Python 3, an agent CLI; park for background tasks |
| [voice-brainstorm](plugins/voice-brainstorm) | Think out loud with Claude from your phone, for example on a walk, and get a written note at the end. | [Claude Code](https://code.claude.com/) with a claude.ai login, the Claude app; spawn and park (optional) |
| [handoff](plugins/handoff) | Write a short brief so that a new session can continue the current work. | nothing |

To practise an interview out loud on your Mac, see [voice-prep-partner](https://github.com/jas-ho/voice-prep-partner).

### Research and writing

| Skill | What it does | Needs |
| --- | --- | --- |
| [transcribe](plugins/transcribe) | Turn audio or video, from a link or a file, into a text transcript on your own machine. No API keys. | Mac with Apple Silicon, [uv](https://github.com/astral-sh/uv), [ffmpeg](https://ffmpeg.org/). The first run downloads a model of about 2.5 GB. |
| [paper-md](plugins/paper-md) | Turn a paper PDF into clean Markdown on your own machine, with a list of what to check against the PDF. | [marker](https://github.com/datalab-to/marker), [poppler](https://poppler.freedesktop.org/); about 1 GB of models on the first run |
| [peer-review](plugins/peer-review) | Support while you peer-review a paper: checks the venue's AI rules first, prepares the files, checks facts. You write the review. | paper-md and [co-edit](https://github.com/jas-ho/co-edit) (both recommended) |
| [post-draft](plugins/post-draft) | Sharpen your own draft of a public post: notes in the text, fact checks, confidentiality check. | nothing |

Not mine, but I use it too: Jane Street's [socratic-tutor](https://github.com/janestreet/agent_skills/tree/main/socratic-tutor), which teaches you a topic by asking questions.

### Code

| Skill | What it does | Needs |
| --- | --- | --- |
| [publish-code](plugins/publish-code) | Guide a repo from private to public - license, portability audit, GitHub visibility. | [gh](https://cli.github.com/), [gitleaks](https://github.com/gitleaks/gitleaks), [typos](https://github.com/crate-ci/typos), [lychee](https://lychee.cli.rs/), [markdownlint](https://github.com/DavidAnson/markdownlint) |
| [safe-commit](plugins/safe-commit) | Code quality validation with auto-fixes before git commits. | [ruff](https://github.com/astral-sh/ruff), [mypy](https://mypy-lang.org/), [shellcheck](https://www.shellcheck.net/), [markdownlint](https://github.com/DavidAnson/markdownlint) (all optional) |
| [archive-analysis](plugins/archive-analysis) | Archive temporary analysis files to git history while keeping working tree clean. | [uv](https://github.com/astral-sh/uv) |

### Everyday

| Skill | What it does | Needs |
| --- | --- | --- |
| [flights](plugins/flights) | Real flight prices and schedules from Google Flights and Ryanair. No API keys. | [flight-goat](plugins/flights/SKILL.md) CLI (install steps in the skill), [Node.js](https://nodejs.org/) to install it |
| [spotlight-search](plugins/spotlight-search) | macOS Spotlight search (mdfind) for fast file discovery across PDFs, Office docs, plain text. | macOS, [pdftotext](https://formulae.brew.sh/formula/poppler) (optional) |
| [weather](plugins/weather) | Weather forecasts with cloud cover, wind, precipitation. Auto-selects best model (ICON-D2 for Alps, global elsewhere). | [jq](https://jqlang.org/), [curl](https://curl.se/) |
| [skitour](plugins/skitour) | Ski touring conditions for Austrian Alps - avalanche danger, snow depth, and weather combined. | [Bash 4.0+](https://www.gnu.org/software/bash/), [jq](https://jqlang.org/), [curl](https://curl.se/), [uv](https://github.com/astral-sh/uv) |

## The other skills

The other folders in `plugins/` are skills for my own setup. They aren't in the install list because they rely on my folders and accounts, but feel free to borrow ideas.

## License

MIT
