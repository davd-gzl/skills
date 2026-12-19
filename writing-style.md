---
name: writing-style
description: Use when writing or editing docs, code comments, PR bodies, or review comments, in any project.
---

# Writing style

Canonical style file for all visible prose, and the file every other skill defers to on a style conflict.

The goal is one thing: a reader understands the text on a single pass. Every rule below serves that. Brevity is how clarity is usually reached, never what it is for: a cut that saves a word and costs a second read has failed.

## Measure first

**Read what the author already published on this repo, of the kind being drafted, before the first drafted sentence.** Count, never skim: words, headings, links, images. Where they have published none, take the shape from what the repo has already accepted and say so in the handover. A rule below that contradicts what they show is the rule that is wrong. **The counts settle the shape and are never a target.** Measure once, then stop.

```bash
gh api "repos/<repo>/pulls?state=closed&per_page=100&sort=updated&direction=desc" --jq '.[]|select(.merged_at!=null and .user.login=="<login>" and .body!=null)|.body'
gh api "repos/<repo>/pulls/comments?per_page=100" --jq '[.[]|select(.user.login=="<login>")]|.[0:10][]|.body'
gh api "repos/<repo>/issues?state=all&creator=<login>&per_page=10" --jq '.[]|"\(.title)\n\(.body)"'
```

The counts go into `projects/<repo>/AGENTS.md` in the same turn, per `skills/authoring.md`.

## The rules

- Lead with the conclusion, in the document and in each finding inside it. **An explanation makes it a `TLDR` heading**, two or three lines carrying the whole answer, so a reader who stops there has it. A user-facing doc page's `TL;DR` follows its intro: one code block of every command the page teaches, each under a one-line numbered comment.
- Pitch to the audience. A user-facing doc states what the reader observes, then links the deeper doc; internals stay out. A topic another page covers is linked once, never restated.
- A doc states no value a vote, a deploy or the calendar can change: it names the parameter and the command that reads it.
- Keep it small: the rule, one short example, the why in one sentence. Deeper mechanism goes in code comments or the source, linked.
- Write headings that mean something before the section is read. Define a term before first use.
- Use a precise term over a hedge. Spell out an abbreviation a reader outside the project could not expand.
- Cut any clause the reader can infer from the rest of the sentence. A clause carrying a fact, a number or the reason to care is not filler.
- Two rejections of one sentence or one layout end the guessing. Offer three or four labelled variants, shortest first, and let the reader pick.
- No em-dashes, no parentheticals, no "This page" openers. Short sentences, one idea each. A separator dash a template mandates, `skills/review-comment.md` for one, is structure, not prose.
- Wrap committed docs and comments around 80 columns, no trailing whitespace. Never hard-wrap text destined for a GitHub PR body, issue or comment: one unwrapped line per paragraph, in the draft file too.
- State a verification only when it is a runtime check no CI job covers. When the only proof is the tests, name what they cover in one line.
- **Write the reader's words, not the codebase's, and never a word you invented either.** Say the mouse, not the pointer. Where no plain equivalent exists, define the term in the sentence that first uses it.
- **Define a term by the condition a reader can check, never by where the value sits.** `true if cur is part of the current context`, not `a realm parameter that is not in first position`.
- **A claim carries why it holds, not only the link that proves it**: the ceiling is 0, and 0 turns the check off.
- Use the same term for the same thing throughout. Repeat the noun when a pronoun could refer to more than one thing.
- `but` never stands in for `except`.
- A finding names the scope, never one instance of it: "whatever the browser's language", not "a French browser".
- A connective states a relation that holds. "while" promises a contrast, "so" and "because" promise cause.
- State the problem and stop, a review comment's `**Proposed fix:**` line aside. Keep a fix only when the remedy is non-obvious, and name the outcome, not the steps.
- Show the code, never a description of it, and show a change as before and after.
- **A picture carries a caption, never dropped in bare.** A blockquote, `> `, directly under it says what it shows and what produced it. Crop it to the thing in question, store it under the artifact's `media/` directory and embed it by its `raw.githubusercontent.com` URL.
- **Keep a real person's name out of a fixture, a test and a draft.** `Copyright (c) 2019 The Authors` tests what a real name tests.
- Write a commit sha bare in prose GitHub renders. In a reply, link it.
- Never write a section to say it is empty. Delete the heading.
- **Link every named thing and every fact.** A file, symbol, PR, issue or package takes a link on first appearance; a default, a bound or a call site takes one on the words stating it. Anchor every link on words already in the prose, so no URL is visible text.
- A finding links the problem, never the definition: the defective line, not the `func` line.
- A code comment is at most two lines and a docstring one. Write the one fact the reader cannot get from the lines beside it; longer belongs in the pull request body.
- **A comment states what the code does now, never what it did before.** History goes in the commit message.
- **Name the recorded model and reasoning effort** in a review byline or handover, as in `GPT-6.2 Sol · high effort`, from the record of the run.
- Mark an opinion as an opinion with "I think". Never use it to soften a finding: a defect stays flat.
- A severity is a number out of ten and the word for it, `6/10, medium`.
- In a review, never soften a finding: no "Optional", no "non-blocking".
- Put repeating structure in a table, and keep the reasoning behind a `<details>` block rather than cutting it.

## Pass

Read the finished draft after the task's own checks. On revision, recheck
what changed and any claim it affects.

1. Check the evidence. Read each cited range at the relevant revision, and
   remove unsupported claims.
2. Check the format with `./scripts/prose-check.py` and `./scripts/rules lint`.
3. Read for meaning: can the intended reader tell what happened, why it
   matters and what to do?

**Reader read.** Run `./scripts/cold-read <draft>` on a pull request body,
overview or review comment, fix each stop, and run it again after a rewrite. Follow *Before it goes up* in
`skills/pr-body.md` for bodies. If the tool is unavailable or exits 2, say
why and read as the intended reader yourself.

## Posted comments

A comment posted to a pull request is the most compressed register: the defect or the fix, in the fewest words that still land it.

The settled shape, in order:

1. **The finding, one sentence.** The defect, the measurement, and the one piece of mechanism the reader cannot derive. A review comment's `**Proposed fix:**` line is the one place a fix goes in prose, per *Building each inline comment* in `skills/review-comment.md`. A second sentence usually means two findings; split them.
2. **A collapsed `<details>` repro**, in the harness the repo already uses, paste-and-run, header per *Repros* in `skills/review-comment.md`.
3. **One line above the output** saying what failed.
4. **The output**, pasted from a run of that exact block.
5. **Any further mechanism and sweep table**, still inside the `<details>`.
6. **Inline findings**, each `## <path>:<line> [gh](<url>)`, then the header fold of *Building each inline comment* in `skills/review-comment.md` and plain sentences.

Everything a reader needs to act sits above the fold; everything they need to check sits below it. Count the words the author reads, not the URLs, headers, fenced blocks or anything collapsed. That density is read off the reviewer's own recent comments and is never a budget for the review: cut padding, never a finding.

- When a pull request already carries the user's comment, fold new text into it as an edit, never a second comment.
- **Several findings in one block go as a list, one bullet per problem**, each with its own links.
- **On the user's own pull request, a design left open goes in the comment.** One plain line per design, lettered from A, then a last line naming the option the pull request has now and the one its author would pick. No table.
- No process words: no `Verified`, `measured`, `I ran`, `reproduced`, `on <sha>`. Evidence lives in the collapsed repro; a review comment's header fold and a picture's caption are the exceptions.
- **A check that held is a `<details>`, never a line.** Visible text is for the result that went the other way.
- **A band says how much, never what to type.** A `Suggestion` or a `Nit` opens on the defect. An exact edit ships as a ` ```suggestion ` block, run both ways before it ships.
- **A band naming an action carries it**, on its `**Proposed fix:**` line, or the band comes off.
- A number carries its repro directly under it, collapsed, in the same comment.
- The `## path:line` header says where and the band says how much: repeat neither in the sentence. `Refactor` marks the same behaviour in fewer lines.
- Write sentences, not notation: every line has a subject and a verb, the `**Proposed fix:**` line and the header fold aside.
- **Carry the expectation and the defect in one clause**: "X pulls Y toward the centre rather than holding it in place".
- The user's shorthand names the fact to convey, never the copy to post.
- Repair a draft the user wrote, never rewrite it: keep their words, order and register, and name each change.
