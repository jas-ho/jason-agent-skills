# jason-agent-skills

Skills I use with Claude Code and Codex. A skill is a folder with a `SKILL.md` that tells the agent how to do one task, sometimes with a script.

## Install in Claude Code

```text
/plugin marketplace add jas-ho/jason-agent-skills
/plugin install weather@jason-agent-skills
```

Replace `weather` with any skill from the table. For other agents, copy the skill's folder from `plugins/` into the agent's skills folder.

## Skills you can install

| Skill | What it does | Needs |
| --- | --- | --- |
| [weather](plugins/weather) | Weather forecasts with cloud cover, wind, precipitation. Auto-selects best model (ICON-D2 for Alps, global elsewhere). | [jq](https://jqlang.org/), [curl](https://curl.se/) |
| [skitour](plugins/skitour) | Ski touring conditions for Austrian Alps - avalanche danger, snow depth, and weather combined. | [Bash 4.0+](https://www.gnu.org/software/bash/), [jq](https://jqlang.org/), [curl](https://curl.se/), [uv](https://github.com/astral-sh/uv) |
| [flights](plugins/flights) | Real flight prices and schedules from Google Flights and Ryanair. No API keys. | [flight-goat](plugins/flights/SKILL.md) CLI (install steps in the skill), [Node.js](https://nodejs.org/) to install it |
| [safe-commit](plugins/safe-commit) | Code quality validation with auto-fixes before git commits. | [ruff](https://github.com/astral-sh/ruff), [mypy](https://mypy-lang.org/), [shellcheck](https://www.shellcheck.net/), [markdownlint](https://github.com/DavidAnson/markdownlint) (all optional) |
| [archive-analysis](plugins/archive-analysis) | Archive temporary analysis files to git history while keeping working tree clean. | [uv](https://github.com/astral-sh/uv) |
| [spotlight-search](plugins/spotlight-search) | macOS Spotlight search (mdfind) for fast file discovery across PDFs, Office docs, plain text. | macOS, [pdftotext](https://formulae.brew.sh/formula/poppler) (optional) |
| [publish-code](plugins/publish-code) | Guide a repo from private to public - license, portability audit, GitHub visibility. | [gh](https://cli.github.com/), [gitleaks](https://github.com/gitleaks/gitleaks), [typos](https://github.com/crate-ci/typos), [lychee](https://lychee.cli.rs/), [markdownlint](https://github.com/DavidAnson/markdownlint) |

## The other skills

The rest of `plugins/` is my own setup. Many of those skills expect my folders, machines and accounts, so read them as examples rather than installing them as they are.

## License

MIT
