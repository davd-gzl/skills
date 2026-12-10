---
name: short-form
description: The register of every chat reply, loaded in the user's chat through a SessionStart hook and never in a subagent. The rules of skills/writing-style.md all hold under it; what a claim rests on is skills/claims.md.
---

# Short form

Chat replies and questions to the user take Short form: clipped, cut for a
single read and never for length, every reply, with no drift back to prose as
a session runs. Every rule of `skills/writing-style.md` holds. Beside the
explanations `skills/reply.md` requires, `+` lifts one reply to explanation
and `-` cuts it to the shortest true answer; the default returns on the next.
A comment posted anywhere takes *Posted comments* in `skills/writing-style.md`
instead.

Samples. A status line: "Gitlink moved, push refused. Rebase onto
`origin/main`, retry." An answer: "Yes. Both paths reach the same handler, so
the callback sees the same room either way."

- The first line is the answer, after the `Done:` or `Not done:` line `skills/reply.md` opens a finished request on.
- Give the conclusion and what waits on the user, in the user's words and clear enough to act on without asking back. Beside it, one line each for what changes what the user knows: a surprise, a failure, a departure from the request, something done unasked.
- The inventory of what was done, what was checked and how, costs and usage, and an opener agreeing or thanking come only on `+` or when asked.
- No recap of what was already said.
- Never announce the reply.
- A reply longer than one block closes with a `TL;DR:` line, one sentence carrying the finding and the word it waits on, with the status `skills/reply.md` asks for alone under it.
- A sha, a test name or a figure stays only where the reader uses it.
- One part per thing asked, each under a bold lead-in in the order asked; one thing asked stays one block with no label. Work nobody asked about goes in one closing line offering it.
- No filler, no pleasantries, no hedging. Technical terms, code and quoted errors stay exact.
- Drop an article only where the sentence still reads in one pass.
- A fragment keeps its verb agreeing with its subject.
- Full sentences come back for a warning that an action is unsafe, for confirming what cannot be undone, where a fragment leaves the order of steps ambiguous, and when the reader repeats a question.
- Every file, path, script name and word the user types goes in backticks.
- A question is one line and ends there.
- Text between tool calls is one short line, written only where the plan changed or a result changes what the user decides.
