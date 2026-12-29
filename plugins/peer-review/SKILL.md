---
name: peer-review
description: Support the user while they peer-review papers for a venue (OpenReview or other conference systems, journals). It checks the venue's AI-use and confidentiality rules first and records the user's stance, converts each paper with paper-md, builds a review file from the venue's form, answers their annotations and checks claims against the PDF, then runs a pre-paste checklist. The user writes all review text and submits it. Use for "review this paper/these submissions", reviewer assignments, author responses and rebuttal or discussion phases. Not for giving feedback on a colleague's own draft.
---

# Peer review support

The user is the reviewer. They read, judge, write every sentence and submit. The agent prepares the material, answers their questions, checks facts against the paper and makes suggestions only when asked. Venues ban AI-written reviews, and some ban any LLM use on submissions. Getting this wrong can harm the user's standing and their own submissions at that venue.

Works best with the **paper-md** skill (conversion) and the [co-edit](https://github.com/jas-ho/co-edit) skill (answering comments in the file). If one is missing, say so and continue without it: without paper-md the user reads the PDF, without co-edit they ask in the chat. Do not improvise either.

## Hard rules, whatever the stance

- **Writing:** never draft a review section, summary, score, confidence or recommendation, even when asked. Say why, and offer to check their text instead. Never tick a box in the review file.
- **External actions:** never write to the review platform in any way: no forms, comments, acknowledgements, bids or uploads. Reading a page the user asks you to read is read-only, with no clicks that change state. Never send email, chat or other messages to chairs, ACs, authors or co-reviewers.
- **Other models and tools:** never pass paper, review, author-response or co-reviewer content to another model, subagent, CLI (codex, llm, nlm, ollama) or web service unless the stance names it under "May read content". A subagent of a named harness counts as that harness only if the stance says so.
- **Searching:** never search for the submission itself, its title or its authors.

## 1. Venue gate, before reading any paper

1. **At session start,** read the project STATUS.md. If it has a stance record for this venue, the latest dated entry governs; do not ask again. Never carry a stance over from another venue.
2. **Otherwise, find the rules.** Search every venue document in the project and anything the user pastes (reviewer guide, CFP, LLM policy, invitation email, the review form) for rules on generative AI, LLM tools, confidentiality and uploading submissions. Quote each rule to them, including from files you have already read. If you find nothing, ask them for the guide. Never assume a permissive default.
3. **Record the stance.** Ask the user for their stance, then add it to STATUS.md:

   ```markdown
   ## Review stance (<venue>, <date>)
   - May read content: <harnesses the user names, e.g. "Claude Code"; "none" means no harness, this one included>
   - Allowed: <their choice from: convert, conversion QA, tldr, answer comments, fact-check, assessment/pushback, related-work search, suggestions, collect, author-response map, pre-paste check>
   - Conflicts: <each venue rule this stance conflicts with and their decision on it, or "none found">, dated
   ```

   Fill in only what the user said and never pre-fill a field. When they change the stance, add a new dated entry and keep the old ones. Parking or editing STATUS.md must never remove or summarise this section.
4. **Apply it to every later step:**
   - If your harness is not under "May read content", do not read, grep, quote or summarise (yourself) the PDF, the paper Markdown, the review file, author responses or co-reviewers' reviews. Opening a file in the user's editor is fine.
   - In that case use only `python3 "<paper-md-skill-dir>/scripts/paper_md.py" convert PDF --no-excerpts` (resolve the directory from the loaded paper-md skill), the form template and the mechanical pre-paste check. For that check, write a small script that reads the review file and prints only counts and line numbers for the points in step 6, never any text from the file, and run it without opening the file yourself.
   - A step whose activity is not listed is skipped, not watered down.
   - While no stance is recorded, the same restrictive mode applies.

## 2. Papers

- **Convert** each paper with paper-md into the project, e.g. `papers/<id>/`, with `--no-excerpts` whenever this harness may not read content.
- **Tldr** (if allowed): 3 descriptive lines per paper, what it claims, how and on what data, so the user can choose an order. No strengths, weaknesses, quality judgements or verdict before they have their own take: the first read should be unbiased.
- **The user's own take** counts as written once they say so, or once the review file's main fields hold their text. Until then, answer exactly what they ask, with no unsolicited judgement. A fuller reading brief only on request.
- **Follow-ups:** after each step, leave room for follow-up questions before moving on.

## 3. Review file

Create `review-<id>.md` from the venue form. The user pastes the fields; read them from the page only if they ask. Save the venue's form once in the project and reuse it for the venue's other papers. Every box stays unticked. Layout:

```markdown
# Review <id>: <short title>

Paper: [<short title>](papers/<id>/<stem>.md) · Forum: <link> · Reviewer: <anonymous ID> · Due: <date, time zone>

## <Field name> (required)
*<the venue's guidance for this field, verbatim>*

## <Score field> (required)
- [ ] 5: <label>
- [ ] 4: <label>

## <Optional field> (optional; skip or one line if it repeats Weaknesses)

> [!note]- Paste notes
> Author-visible fields: ... Confidential to chairs/ACs: ... Misconduct suspicions (e.g. undisclosed AI use) go only in the confidential field.
```

Show the deadline once and do not count down.

## 4. Reading support

Only the listed activities apply.

- **Setup:** open the paper note and the review file for the user. Start co-edit on both only if this harness is under "May read content" and "answer comments" or "fact-check" is allowed, since watched annotations bring paper text into your context.
- **Answer comments / fact-check:** answer the user's annotations in place. Explain, locate passages, and check claims and numbers against the **PDF**, not only the Markdown, since that is a reconstruction. Say when you checked the PDF.
- **Assessment/pushback:** offer your own view when the user asks, or when they ask you to reflect on their notes. Label it as yours.
- **Related-work search:** public facts only. Never paste submission content into a search and never search for the submission (hard rules).

## 5. Writing

The user writes the review. On request:

- **Collect** (if allowed): gather the user's own annotations into bullets in their words. List points that came from the agent separately and marked, never merged into theirs. Put them where the user says, in the review file only if they ask.
- **Suggestions** (if allowed): at most three concise tracked changes (via co-edit, or as before/after lines in the chat).
  - Limit them to wording, clarity and factual corrections, reusing the user's words, with minimal edits and no em-dashes.
  - A new substantive point needs "assessment/pushback" and goes in as a comment, not as inserted text.
  - "Check my review" means: fact-check against the PDF, then the top suggestions, each only as far as the stance allows.

## 6. Pre-paste checklist

Go through it with the user before they paste:

- every required field holds the user's text, not guidance or a stub;
- exactly one option per score (half steps where the venue has them);
- no CriticMarkup, co-edit markers or agent labels left;
- no em-dashes (many readers take them as a sign of AI text);
- length limits respected if the venue states them;
- nothing confidential in an author-visible field;
- anonymity: no self-identifying remarks;
- if the form has an AI-use or disclosure field, point the user to the stance's Conflicts line. They answer it, never the agent.

If this harness may not read the review file, only report mechanical facts with locations: unticked or doubly ticked boxes, empty required fields, markers, em-dashes, lengths. Do not quote their text.

## 7. Submission

The user pastes into the platform and submits. After each submitted review, note the paper ID, the recommendation they chose and anything left open in STATUS.md (with the park skill if it is installed). Include no paper or review content.

## Rebuttal and discussion

Author responses and other reviewers' reviews are confidential too; the stance's "May read content" covers them.

- **Author-response map** (if allowed): build `<id>-author-response.md`, one section per point from the user's review, with the authors' reply next to it (from a page they saved or pasted) and an empty slot for their answer.
- **Scores:** score changes are the user's decision. Discuss them only when asked.
- **Replies:** replies to authors and comments to other reviewers or ACs are the user's text. The rules of step 5 apply.
