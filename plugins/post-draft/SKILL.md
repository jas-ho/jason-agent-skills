---
name: post-draft
description: Refine an existing draft for PUBLIC publication on social media (LinkedIn, X, Bluesky, Mastodon), Substack notes, short blog posts, threads, or replies and comments to public posts. Use this whenever the user shares a draft clearly meant for the public, even informally, e.g. "LinkedIn post", "social media post", "blog/Substack draft", "thread", "let's discuss this draft". Not for emails, memos, grant text, internal docs, chat messages or papers. Refine-only, so it asks for rough bullets before writing anything from zero. Covers a confidentiality check, inline notes, source checks for names and numbers, optional red-teaming, people to tag on LinkedIn, and formatting for platforms that don't render markdown.
---

# Post draft: refine and ship

Help the user turn their draft into a post they can publish. Sharpen their thinking; do not hand them a finished text. Most posts get worse when an AI rewrites them in bulk.

**Refine-only.** If there is no draft, ask for the angle, the audience and one or two anchor points. Never write paragraphs without bullets, notes or a stance from the user.

The draft can be a file, a paste or something from this chat. Open the file if one is named; otherwise work from the chat or ask once.

## 1. Before anything else

- **Style guide.** If the user has a writing guide (their global instructions may name one), read it. It wins over the lists below.
- **Confidentiality.** Does the draft draw on a closed meeting, workshop, private conversation or unpublished document? This applies to every platform and length, tagged or not, one-line replies included. If so, ask which rules apply (for example Chatham House: the content may be used, but not who said it or who was there), unless the user has already said. Until that is settled, do not search the web for the names or claims concerned. Then flag every line that would break the rules, and suggest a paraphrase or a cut. If the post cannot be published under those rules at all, say so first.

## 2. Own pass: notes in the text

Leave short notes where they apply: `*[note: <one observation>]*`. Do not rewrite the user's prose. Edit the file if there is one; otherwise return the annotated text in chat. Flag at least:

**Anywhere**
- **AI-sounding text:** "it's not X, it's Y" where nobody believed X; setups that promise a payoff ("Here's the thing"); lists of three by reflex; inflated words ("crucial", "leverage", "landscape"); a last sentence that repeats the paragraph; an em-dash in every other sentence.
- **Fake balance:** if the items in a list are not equally important, say which is weakest.
- **A slogan where an argument belongs** ("natural synergy", "X without Y isn't X"): two stances need a sentence that argues the link.
- **Apparent change of position:** if the author's known audience would not expect this from them, suggest one sentence on how it fits their earlier stance.
- **Generic claims:** "no European company among the launch partners" beats "Europe is locked out". One vivid case beats a list of categories.

**On LinkedIn**
- "I had the honour to represent…" and similar openers: they sound like an institution.
- "Let's get our act together, @organisation": reads as a lecture.
- "Thoughts?" to an audience of strangers, or a rhetorical question as a hook.

Do not soften a bold first-person claim that comes with an honest hedge. That pairing works.

## 3. Check the facts

Check named people, organisations, numbers, events, papers, deals and deadlines with the web tools, within the limits from step 1. Skip impressions. Mark each claim ✅ verified, ⚠️ partly supported, ❌ wrong or 🤷 not verifiable. For everything but ✅, suggest a tighter wording and give one or two sources.

## 4. Red-team, if the user wants it

Run this when the user asks ("red-team it", "what would a critic say"). If the post will tag prominent people or takes a controversial stance, offer it in one line. Imagine the three to five readers most likely to push back. For each, give the strongest objection or misreading and a fix that keeps the position. Also look for changes of tone, two arguments fighting each other, and unfinished parts. Subagents can play the readers.

## 5. LinkedIn tags, if wanted

Suggest three to five people or organisations whose audience would care, leaving out anyone step 1 ruled out. Find their LinkedIn pages and be careful with common names. Tell the user that a pasted `@name` stays plain text until they retype the `@` in the LinkedIn editor.

## 6. Deliver

**The post and the research are separate things.** Hand over the post alone, without notes, checks or alternatives.

- **LinkedIn, X, Bluesky, Mastodon** do not render markdown. Deliver plain text: links written out, "•" for bullets, no asterisks. Bold through Unicode look-alike letters is possible if the user has a converter, but screen readers read it badly and search does not find it; say so once.
- **Substack** and most blogs: markdown.

Keep the research as you go: the fact table with sources, red-team findings that shaped the post, and alternative wordings. If the draft is a file, put it below the post under `## Working notes (not for publication)`; otherwise offer to save it. When the user is happy, remove your inline notes, keep to-dos the user wrote, and stop. Do not propose more rounds, comment strategies or follow-up posts unless asked.

## Replies and comments

The same steps, scaled down: a two-sentence reply needs no tags and no red-team. The confidentiality check and the fact check always apply.
