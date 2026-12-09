---
name: start
description: Route new work to the right project folder in ~/Projects/. Creates project folders with README.md frontmatter, searches for existing projects, and opens tmux sessions. Use when the user says /start, describes new work, or needs to find where a topic belongs.
---

# Start: Route New Work to Project Folders

Route new work to the right project folder in `~/Projects/`. Search for existing projects, create new ones with proper scaffolding, write inception context, and open tmux sessions.

## Workflow

### Step 1: Parse Description

Extract from the user's input:

- **Topic**: what the work is about
- **Deadline/venue**: any mentioned dates, conferences, venues
- **Collaborators**: any mentioned people
- **Implied category**: research, work, life, ops, reading

If the user's description is too vague to route, ask one clarifying question using the host's user-input mechanism.

### Step 2: Search for an Existing Project

Search `~/Projects` for an existing match before suggesting anything new, with several keywords from the topic (`fd`, `rg` over README.md files, `zoxide`; see `~/Projects/CLAUDE.md`). On a match, offer to reuse it or create a subfolder there instead of a new project; ask once if unclear.

### Step 3: Suggest Category + Name

Route per the category CLAUDE.md files (`~/Projects/*/CLAUDE.md`) and name per `~/Projects/CLAUDE.md`. If two categories fit, present both through the host's user-input mechanism, with reasoning for each.

### Step 4: Confirm

Use the host's native user-input mechanism for the unresolved location choice; honor any category/name already explicitly approved in this conversation:

- Category: `research/`
- Name: `multi-agent-eval`
- Time-bounded: yes/no (affects naming)

Create the folder once its location is authorized. Do not repeat a confirmation that the user has already supplied.

### Step 5: Create Folder + Scaffold

Create the project directory and populate it:

```bash
mkdir -p ~/Projects/<category>/<project-name>
zoxide add ~/Projects/<category>/<project-name>
```

**README.md** with YAML frontmatter:

```markdown
---
title: <title from user description>
status: active
category: <research | work | life | ops | reading>
created: <YYYY-MM-DD>
tags: [<lowercase-kebab-case tags>]
repo: ~/Code/<repo-name> # if applicable, omit if not
collaborators: [<Name (role)>] # if applicable, omit if not
venue: <venue name> # research papers only, omit if not
deadline: <YYYY-MM-DD> # if time-bounded, omit if not
---

# <Title>

<User's description of the project, cleaned up into a paragraph or two.>
```

**Additional scaffolding:**

- For `research/` projects: also create `literature/` subfolder
- For projects with a repo reference: include the `repo:` field in frontmatter

### Step 6: Write Inception Context

Append a timestamped entry to `START.md` in the project folder:

```markdown
## [YYYY-MM-DD HH:MM] - Started

**User's request:** <Full description the user provided>

**Context gathered:**

- <Search results, related projects found, decisions made>

**Suggested next steps:**

- <e.g., "Check ~/Projects/research/related-project/ for related work">

---
```

If START.md already exists, append the new entry at the end; never overwrite it.

### Step 7: Prepare the Working Context

On the Mac, use the shared `workspace` skill when this is a substantial, clearly separate task. Let it decide desktop reuse/creation. Before creating a desktop, prepare the project session below and pass its exact name as `--tmux-session`; this keeps the same session convention as `spawn`. Let the skill handle prepare-and-return behavior. If desktop setup is unavailable before submitting a create, use the tmux-only flow. Once submitted, preserve partial work and report failures rather than starting a second setup path.

Use the project folder's kebab-case name as the tmux session name. When creating a desktop, or when a tmux server already exists, reuse that exact session (`tmux has-session -t "=<project-name>"`) or create it detached with `tmux new-session -d -s "<project-name>" -c "<project-path>"`. Otherwise report the project path without starting a server. In the tmux-only flow, switch the current client only when the user wants to move there; otherwise report the session.

### Step 8: Print Confirmation

Print a summary:

- Project path (absolute)
- Desktop name/ID and tmux session when prepared, or any setup limitation
- "START.md written for the next session"

## Rules

- Create a project folder only after the user confirms its location.
- Append to START.md; never overwrite it.
