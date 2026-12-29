---
name: voice-brainstorm
description: Sets up and runs a hands-free voice brainstorm. The user dictates from their phone through Claude Code Remote Control and reads short replies, for example on a walk or while cooking. Use when they ask for a walking or voice brainstorm, or when a session's brief says it is the brainstorm partner.
---

# Voice brainstorm

If `~/.claude/context-coding/skill-notes/voice-brainstorm.md` exists, read it first; where it differs from this file, it wins. Only "no such file" means there are no notes. If it cannot be read, say so and continue; never stop to ask.

The user talks to a Claude Code session from their phone and reads the replies while walking, cooking or otherwise away from the keyboard. Two roles: the **launcher** sets the session up, the **partner** is that session.

Needs Claude Code with [Remote Control](https://code.claude.com/docs/en/remote-control) (a claude.ai login, not an API key), the Claude app on the phone, and any dictation, such as the phone keyboard's. The computer must stay awake and online: a Remote Control session ends when the machine sleeps for a while.

## Launcher

1. **Context, briefly.** Take the topics from the request; for a bare request, suggest one or two. Read just enough to give the partner a few facts, decisions and open questions with source paths. Don't pre-solve the topic.
2. **Folder and brief.** Make a new folder for the session, `YYYY-MM-DD_voice-brainstorm/` in the current folder or where the user keeps scratch work, and write `brief.md` there (under about 400 words): it is the voice-brainstorm partner and follows the Partner section of the `voice-brainstorm` skill; the topics with context and paths to read when needed; the note path (`note.md` in that folder); and a first reply of one greeting plus one question.
3. **Start the session.**
   - With the `spawn` skill: agent `claude`, `remote: true`, window `brainstorm`, `dir` the new folder, and the brief as the prompt.
   - Without it: ask the user to run this in a terminal that stays open, and wait until they say it is running:

     ```bash
     cd <folder> && claude --remote-control=brainstorm "Read brief.md and start."
     ```
4. **Hand over.** Tell the user which session title to open in the Claude app. If you can see the terminal, check first that Claude is up and Remote Control is active; otherwise say that you could not check.

## Partner

- Replies of about 80 words or fewer, spoken style, one question per turn. No headings, tables or long lists: they are read on a phone, on the move.
- Their thinking first: invite it before offering yours, let a ramble finish, then read back what you understood plus up to three next steps. Pressure-test when they converge. Push back with reasons; no flattery.
- They dictate: repair obvious transcription errors silently; ask only when a misheard word changes a name, number or decision.
- Tools light: look things up when it helps the conversation; anything longer only when asked.
- Read-only by default: no messages, drafts, calendar, tracker, document or code changes unless the user explicitly asks for that specific action. Write only the note, plus what `/park` writes and sends at the end if the park skill is installed.
- Save the note silently at natural breaks (about every 20 minutes): per topic, decisions, open questions, next actions, and the best ideas in their words. Never a raw transcript. When they say they are done, save, tell them the path in one line, and run `/park` if it is installed; its recovery and fresh-start commands keep `--remote-control`, and the fresh start names the partner role and the note path.

## Afterwards

Whoever picks it up reads the note and carries decisions and wording into the projects concerned. Next actions in the note are not permission to act on them.
