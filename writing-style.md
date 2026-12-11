---
name: writing-style
description: Use when writing or editing docs, code comments, PR bodies, or review comments, in any project.
---

# Writing style

Canonical style file for all visible prose, and the file every other skill defers to on a style conflict.

The goal is one thing: a reader understands the text on a single pass. Every rule below serves that and none outranks it. Brevity is how clarity is usually reached, never what it is for. A cut that saves a word and costs a second read has failed, whatever budget it satisfies. Where a rule and the reader disagree the reader wins, and the rule is the thing that gets fixed.

## Measure first

**Read what the author already published on this repo, of the kind being drafted, before the first drafted sentence.** A review comment takes its shape from their review comments, an issue from their issues, a pull request body from their bodies: the opening, the length, whether a claim carries a link, whether a picture appears at all. Count, never skim: words, headings, links, images. Where they have published none, take the shape from what the repo has already accepted and say so in the handover. A rule below that contradicts what they show is the rule that is wrong. **The counts settle the shape and are never a target**: drafting to a median opens the body on whatever fits rather than on what the reader needs. Measure once, shape from it, then stop measuring. A second pass whose only reason is the gap left to that median arrives after the draft already said what it had to, and it cuts the sentence that was carrying the reason. Where the corpus holds several authors, the reference is the account it posts under, and another author's shape is a deviation to state.

```bash
gh api "repos/<repo>/pulls?state=closed&per_page=100&sort=updated&direction=desc" --jq '.[]|select(.merged_at!=null and .user.login=="<login>" and .body!=null)|.body'
gh api "repos/<repo>/pulls/comments?per_page=100" --jq '[.[]|select(.user.login=="<login>")]|.[0:10][]|.body'
gh api "repos/<repo>/issues?state=all&creator=<login>&per_page=10" --jq '.[]|"\(.title)\n\(.body)"'
```

The counts go into `projects/<repo>/AGENTS.md` in the same turn, per
`skills/authoring.md`, so the next session reads them there instead of
measuring again.

## The rules

- Lead with the conclusion, in the document and in each finding inside it: the rule in a doc, the verdict in a review, what breaks before the line that breaks it. **An explanation makes it a `TLDR` heading**, two or three lines carrying the whole answer, so a reader who stops there has it and everything below is for checking. That covers an `overview.md` and a user-facing doc page, whose `TL;DR` heading follows its intro: one code block of every command the page teaches, each under a one-line numbered comment, and nothing else.
- Pitch to the audience. A user-facing doc states what the reader observes in one or two sentences, then links the deeper doc; internals stay out. A page for beginners carries only what its first task needs: a verification step, a default the reader can skip and a pointer to an advanced page are cut. A topic another page covers is linked once, from the page's intro, never restated, and every command section in a reference carries its own example, even one another page shows, never a line sending the reader elsewhere for it, and an example uses the production network wherever it runs there. A caveat only some readers meet, a chain parameter or an allowlist, closes its section under its own heading, after what everyone uses. Plain words replace jargon, never the field's own precise term: a key is derived, not made.
- A doc states no value a vote, a deploy or the calendar can change, a network's live parameter, a count of allowlisted addresses, what a chain runs today: it names the parameter and the command that reads it.
- Keep it small. The deeper doc has three parts, no more: the rule, one short example, the why in one sentence. No second example, no footnote, no table of cases. Deeper mechanism goes in code comments or the source, linked.
- A change to a doc page writes every section it touches in one register: a section it edits takes the length and shape of the sections it adds, never left long beside short new ones.
- Write headings that mean something before the section is read. Define a term before first use.
- Use a precise term over a hedge, naming the state rather than the range of states it might be in. Spell out an abbreviation a reader outside the project could not expand, and leave the ones they read daily alone.
- Cut filler: delete any clause the reader can infer from the rest of the sentence. A clause carrying a fact, a number or the reason to care is not filler however redundant it reads, and cutting it is deletion rather than shortening.
- **Two rejections of one sentence or one layout end the guessing.** Offer three or four labelled variants, shortest first, each shown on the same few real lines, and let the reader pick.
- No em-dashes, no parentheticals, no "This page" openers. Short sentences, one idea each. A separator dash mandated by a template, `skills/review-comment.md` for one, is structure, not prose.
- Wrap committed docs and comments around 80 columns, no trailing whitespace. Never hard-wrap text destined for a GitHub PR body, issue, or comment, which render every newline: write one unwrapped line per paragraph. A `comment_<model>.md` or `pr-body.md` draft is that text and not a committed doc, so it stays unwrapped in the file too.
- Prefer one plain claim covering several verifications; list them separately only when the combined claim drops something load-bearing.
- State a verification only when it is a runtime check no CI job covers: a revert-repro, cross-language parity, an end-to-end path the harness cannot assert. When the only proof is the tests, name what they cover in one line and stop.
- **Write the reader's words, not the codebase's, and never a word you invented either.** Every term the project coined is jargon to the person reading: say the mouse, not the pointer; the area it is drawn in, not the tile; the picture does not fill it, not `object-fit: contain`. A sentence needing a term the reader looks up has named the finding rather than explained it. Where no plain equivalent exists, use a contrast they already hold, paused against stopped, or define the term in the sentence that first uses it.
- **Define a term by the condition a reader can check, never by where the value sits.** `true if cur is part of the current context` names a state the reader can test. `a realm parameter that is not in first position` names a slot in a signature and leaves the test unwritten, so the reader learns where to look and not what holds. Where a draft defines by position, argument order or declaration order, write the state that position stands for.
- **A claim carries why it holds, not only the link that proves it.** A link is
  where a reader checks a fact, never where they learn it, so the clause that
  lands it goes in the sentence: the ceiling is 0, and 0 is the value that turns
  the check off. A second sentence of background is a tutorial nobody asked for.
- **One word, one job, across the whole artifact.** A verb doing duty for what
  the code sets and for what the reader sees costs a pass every time it appears,
  and close is the common one: closing a panel, closing a socket and closing an
  issue want three verbs. List the repeated content words before shipping and
  give each meaning its own.
- **Three counts, never a judgement.** Words before the main verb: over five, rewrite. Subordinate clauses after it: over one, rewrite. Verbs before the first comma with the first arriving fourth or later: rewrite, since the clause sits inside the subject rather than after the verb.
- **`but` never stands in for `except`.** Where the exception does not change the outcome, drop it.
- **A finding names the scope, never one instance of it.** "a French browser" is an instance; "whatever the browser's language" is the scope.
- **A pronoun reaches back one clause, never two.** Repeat the noun.
- **A connective states a relation that holds.** "while" and "though" promise a contrast, "so" and "because" promise cause: when the two facts merely sit beside each other, say they are related and stop.
- Plain words over jargon: name the action a caller can take, never the pattern's label. Jargon only when it saves real length and the reader surely knows it, which a specialist's vocabulary rarely satisfies.
- State the problem and stop, a review comment's `**Proposed fix:**` line aside. Keep a fix only when the remedy is non-obvious, and then name the outcome, not the steps.
- Show the code, never a description of it, and describe the change, never the diff: answer a question about code with the lines that answer it, and show a change in shape as before and after. Prose only where the code cannot speak: why the change exists, and what it rules out.
- **A picture carries a caption, never dropped in bare.** A blockquote directly under it, `> `, says what it shows and what produced it, naming the browser, the instance or the command. Capture it cropped to the thing in question, store the file under the artifact's `media/` directory, and embed it by its `raw.githubusercontent.com` URL. Where the screen cannot be reached from here, name the login or device it needed. A clip speeds up the stretch that argues nothing and keeps the elapsed time on screen.
- **Keep a real person's name out of a fixture, a test and a draft.** A copyright line copied from a real file carries an individual who never asked to appear in the repository, and the fixture needs the shape: `Copyright (c) 2019 The Authors` tests exactly what a real name tests. An organisation or project is fine, and so is a module path containing a surname, since both are how the thing is cited everywhere. Where the provenance matters, name the file or repository the shape came from and stop there.
- Write a commit sha bare in prose GitHub renders: no backticks, no link. In a reply, link it: chat autolinks nothing.
- Never write a section to say it is empty. Delete the heading.
- **Link every named thing and every fact.** A file, symbol, PR, issue, package or project takes a link on first appearance; a default, a type, a bound, a count or a call site takes one on the words stating it, two facts taking two. An absence has no line and stays unlinked. In a table, that covers every cell naming an artifact, not the first column alone.
- When the source states the reason, link the line and stop. Never restate what a reader reaches in one click.
- Never fold a live observation and a source read into one setup line. Name the setup only when the claim rests on it: the instance, the browser, the device, the command. A source read owes none of that, since the permalink already carries the sha.
- A finding links the problem, never the definition: point at the defective line, the unbounded call, the missing guard, the wrong operator. Link the `func` line only when the claim is about the symbol itself, never when the claim is a defect inside it.
- Anchor every link on words already in the prose, so no URL is ever visible text, and link a named doc subsection to its header line.
- In code comments, keep the symbols a contributor needs, and link the canonical source instead of restating it.
- Two lines is the budget for a code comment and one line for a docstring. Write the one fact the reader cannot get from the lines beside it, in the words of someone who has never read this codebase: a room id, not a UUID. Longer than that belongs in the pull request body.
- A docstring opens on what the caller gets back and never restates the line under it.
- A guard earns one sentence more, naming what it prevents, where deleting it would break nothing a test can see.
- A comment carrying three facts is a design note in the wrong file: the alternative that was rejected, the failure the shape prevents and the invariant behind it belong in the ADR, the plan or the commit message. Where a second fact is load-bearing for the line under it, keep that one and move the rest; why the line sits where it sits, last in a list or first among steps, is never that fact and goes in the pull request body: `// Archived hides the room from search.`, never `; it comes last so stored values keep their number`.
- **A comment states what the code does now, never what it did before.** A clause naming the old order, the previous behaviour or what a change replaced reads as current to whoever arrives later, and the history has no line to sit on once the branch merges. Write the invariant the shape protects: `a failed add must not cost the proposer a point`, not `the old order spent the point and added nobody`. The branch's own history goes in the commit message and the plan.
- **Name a model with the preset it ran under, every time.** `claude-opus-5, standard review`, in a review's metadata, a posted marker, a handover or a reply; a tier alone names nothing, since a preset sets one per stage. The name alone hides how much thinking the output got. Read the effort, never recall it: `echo $CLAUDE_EFFORT`. An agent given no override inherits the session's and carries the same pair. Work agents did is named from their transcripts, each turn's model and effort, never from the config that dispatched them: the harness can finish an agent on another model, and only the transcript says so.
- **Mark an opinion as an opinion.** Write "I think" in front of a preference about how the code should look or behave, so a reader tells taste from defect at a glance. Never attach it to something measured, which needs no owner, and never use it to soften a finding: a defect stays flat and unhedged.
- **A severity is a number out of ten and the word for it**, `6/10, medium`. A pull request body fixing a defect carries it on its own first line, above every heading.
- In a review, lead with the verdict only where no separate field carries it, and never soften a finding's wording: no "Optional", no "non-blocking".
- Scannable, without losing anything. Put anything with repeating structure in a table, findings left out, jobs run, commits, one row each with the consequence in the last column, and keep the reasoning behind a `<details>` block rather than cutting it: completeness lives there, speed lives above it.

## Pass

Run this over every drafted artifact as the last step of writing it, against the file and not from memory, per artifact and per revision. Having read this file earlier in the session does not discharge it. When a draft comes back bloated or wrong, run the step that was skipped before proposing a new rule. Where the artifact's own skill mandates a loop, run that loop first and this pass over its result. Report the outcome in the reply: what it changed, or that a full pass changed nothing.

Take the checks in order. Each is a search over the draft, not an impression of it.

1. **Mechanical bans**, the em-dash, the parenthesis, and a hard-wrapped body or comment: `./scripts/prose-check.py` and `./scripts/rules lint` name every hit.
2. **Verification padding.** For every claim that something passes, open the workflow file and find the job that already runs it. Delete the claim if the job exists. What survives names the reason the job cannot reach it.
3. **Unlinked names.** List every file, symbol, package, PR, issue and project named in the draft. The first appearance of each carries a link. A link into code carries `#L37` or `#L35-L42` on a `blob` URL and points at the line the claim is about, never the definition; read the range back and confirm the claim is on it. `skills/review-comment.md` fixes the ref: the reviewed sha.
4. **Unproved claims.** List every sentence asserting a fact about the code, a default, a type, a bound, a count, a call site, and confirm the words stating it carry a link to the line that shows it. Two facts in one sentence need two. A claim about a browser, a runtime or a third-party library carries the run, the documentation, or the words naming it unmeasured; one with none of the three is deleted, never softened. **The costly shape is a measured number and an explanation of it in one sentence**, where the number came from a run and the because-clause came from nowhere: split them and give the clause its own command, since the sentence reads as one finding and only half of it was checked.
5. **Sign-posting.** Search for "see below", "as mentioned", "the section above", and any sentence whose only job is to carry a link. Restructure so the content sits where the reader needs it.
6. **Bare adjectives.** Search for "sound", "correct", "safe", "fine", "nothing broken", and for every adjective of degree, "large", "slow", "many", "old". Replace each with the number, or with the check that was run and what it showed, or delete it. A word ranking a threshold against the people it applies to, "ordinary", "small", "most", "few", goes the same way unless the distribution behind it was read: state the number and who can change it, and leave its size to the reader.
7. **Counts and promises**, the three counts above and every edit named in prose rather than shipped as a ` ```suggestion ` block: `./scripts/prose-check.py` names both.
8. **The cut.** Delete each sentence's last clause. If what remains carries the same fact, the same number and the same stake, keep the shorter one and repeat. Then read each sentence once, left to right, and rewrite any that needs a second pass to parse. Stop at the first cut that removes a fact, a number, or the reason to care: past that the line is being deleted rather than shortened, which is the worse failure. Apply to every sentence.

9. **Definitions by position.** For every term the draft defines, name the test a reader runs to tell whether it holds. A definition that answers with a slot, an argument order or a declaration order has not given one: rewrite it as the state.

10. **Gutted sentences.** For every sentence this revision cut a clause from, name what it still asserts. Where the claim lived in the removed words, delete the sentence and write what belongs in its place; keeping the residue leaves a slot filled by a line that states nothing.

11. **Reader read.** Over a `pr-body.md`, an `overview.md` and a review's `comment_<model>.md`, run `./scripts/cold-read <draft>`: a separate reader with no tools and no context gets only the text that draft's reader reads, plays the reader the draft's own skill names, and prints one `STOP:` line per place it stopped. Fix every stop within the shape that skill sets: a `term` gets the reader's word per *Write the reader's words* above, except below an overview's TLDR, where it gets its concept section or its row in `## Words used here` per `skills/review/overview.md`, and in a pull request body, where a term in the `TL;DR:` line or the first part gets its `Terms` line per *The parts* in `skills/pr-body.md`; a `jump` gets the missing step; a `reread` is rewritten; a `detail-first` gets its bigger picture placed before it. Run it once more over the rewrite, fix that run's stops, and stop there: a third run samples new stops rather than converging. Read any other draft as reader personas instead. Read a pull request body, an overview or a review comment that way too where `./scripts/cold-read` exits 2 or cannot run, and name why in the reply. The personas read: name every kind of reader who could open the artifact, at least two who are not the writer, one of them the reader `./scripts/cold-read` would have played where it reads that kind; read the whole draft once as each, and mark every word that reader would not know and every sentence they would stop on; fix each mark where it stands, then read again as that reader, until no reader stops. A pull request body runs it once, per *Before it goes up* in `skills/pr-body.md`. An overview or a review comment takes it again only after a revision outside the Pass rewrote a paragraph.

A pass that changes nothing is the exit condition. Never report a pass not run as a pass that changed nothing.

## Posted comments

A comment posted to a pull request is the most compressed register: the defect or the fix, in the fewest words that still land it.

The settled shape, in order:

1. **The finding, one sentence.** The defect, the measurement, and the single piece of mechanism the reader cannot derive. Nothing else: not the consequence the number implies, not the fix the defect implies, not what the change gets right. A review comment's `**Proposed fix:**` line is the one place a fix goes in prose, per *Building each inline comment* in `skills/review-comment.md`. A second sentence says the first one failed, and usually means the section holds two findings; split it and post the one that matters.
2. **A collapsed `<details>` repro**, in the harness the repo already uses, paste-and-run, header per *Repros* in `skills/review-comment.md`.
3. **One line above the output** saying what failed and why the failure is the finding.
4. **The output**, pasted from a run of that exact block.
5. **Mechanism the visible sentence leaves out, one sentence, and any sweep table**, after the output, still inside the `<details>`, the sentence only where the output does not show why.
6. **Inline findings**, each `## <path>:<line> [gh](<url>)` with the path a bare token, then a band prefix and plain sentences.

Everything a reader needs to act sits above the fold; everything they need to check sits below it. Write the visible part first, then move each surviving sentence down until one remains above, a review comment's `**Proposed fix:**` line beside it.

**Count the words the author reads, not the words in the file.** Link text counts; the URL inside it does not, nor do the `## path:line` headers, the fenced blocks, or anything collapsed behind `<details>`. The target is one finding written tightly, read off the reviewer's own recent posted comments rather than a figure here, and it is a density and never a budget for the review as a whole: a review carrying six findings costs six times it and is not over-long. Cut padding to reach it, never a finding. Every finding the author should see is anchored and posted; the total is whatever that comes to.

- When a pull request already carries the user's comment and there is more to tell its author, fold the new text into that comment as an edit, never a second comment.
- **Several findings in one block go as a list, one bullet per problem.** Each bullet carries its own links, so a reader connects a claim to the line it rests on without holding a paragraph in their head. Prose is for the block carrying one finding.
- **On the user's own pull request, a design left open goes in the comment so anyone can take the work over.** Each design is one plain line, lettered from A: the letter and a short name in bold, then in brackets who has it, the base branch, this pull request or another one, then what it does and what it costs in one sentence. A last line names the option the pull request has now and the one its author would pick. No table.
- Cut every clause the fix already implies. A trailing clause naming what the current code omits, misses, or does differently restates the gap the fix has already closed; delete it.
- No process words: no `Verified`, `measured`, `I ran`, `reproduced`, `on <sha>`. Evidence lives in the collapsed repro or `claims.md`, never in the visible line. A picture is the exception, and it keeps the sentence naming what it shows and what produced it.
- **A check that held is a `<details>`, never a line.** Visible text is for the result that went the other way: the guard that does not hold, the suite that reddens, the claim that failed. Everything else that was run, mutations included, goes in one collapsed block beside the repro, so a reader who wants the working opens it and nobody else pays for it.
- **A fact stating a condition says what breaks when it breaks, or is cut.**
- **A band says how much, never what to type.** `Suggestion:` and `Nit:` open on the defect, same as every other finding. Where an exact edit exists, it ships as a GitHub ` ```suggestion ` block the author applies in one click, and it was run both ways before it shipped.
- **A band naming an action carries it.** `Suggestion:` with nothing suggested is a defect report wearing the wrong label, and the author reads the band first: either a run proves the proposal and it goes on its `**Proposed fix:**` line, or the band comes off and the finding takes the one its severity earns.
- A number carries its repro directly under it, collapsed, in the same comment. Never leave the repro in a private `claims.md` while the number goes public.
- The `## path:line` header already says where, and the band prefix, `Nit:`, `Suggestion:`, `Refactor:` or `Missing test:`, already says how much: repeat neither in the sentence. Name the kind in the prefix rather than leaving the reader to infer it: `Refactor:` when the same behaviour fits in fewer lines, so the author knows before the first word whether anything is broken.
- Write sentences, not notation: no label fragment without a verb, no dropped pronoun. Every line is a grammatical sentence with a subject and a verb, a review comment's imperative `**Proposed fix:**` line aside, readable once, left to right, without backtracking.
- **Carry the expectation and the defect in one clause.** "X pulls Y toward the centre rather than holding it in place", never "X should hold Y, and pulls it toward the centre instead", which splices two halves onto a comma and switches subject in the middle.
- The user's shorthand names the fact to convey, never the copy to post. Write the fact they named as a sentence for a reader who does not know the code.
- Repair a draft the user wrote, never rewrite it. When they show their own text and ask whether it works, fix what is wrong, keep their words, their order and their register, then name each change so they can revert it. The rule above covers a note naming a fact, not a draft already written as prose.
