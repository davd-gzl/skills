# Vision

How I want AI agents to work on my code, and why this repository is shaped
the way it is. [README.md](README.md) says what is here; this file says what
it is for.

Every line below describes how the work should be, not how it is today.
Where the files and tools differ, they change to follow it.

## TL;DR

Agents do the reading, the measuring and the drafting. Nothing they make
reaches anyone until I allow it. A run is sized by the risk of the code, never
by its length, and numbers decide the shape of every run: a script computes
them the same way each time, and a config trained on past runs maps them to
agents. Every run ends on metrics anyone can reproduce. Every agent owns a
part of the code whole, within the attention it has. The rules stay few,
simple and fast to follow.

## Agents draft, I publish

- Every push, pull request, comment, issue and merge from the agent sandbox
  goes through a broker outside it, which asks me to allow or deny it, and no
  word I type grants one, `ok` and `yes` included. With no broker, my `/ws:`
  command for it grants one, beside the merger agent's own merges. The rules are in
  [core.md](core.md).
- Secure by design beats restraining. A rule an agent may skip closes no gap,
  so the guard is a layer above the agent: the broker holding the login, git hooks
  that fire whatever made the commit, and agents that read untrusted code
  holding no credential and no privilege. Only the session I talk to acts.
- Each agent gets the tools its step needs and nothing more. A tool it never
  uses fills its context and widens what it can reach.

## My decisions are written down once

- Every decision I make goes into one record, in my own words, with its date
  and the scope it covers: one project, or all of them.
- Before asking me anything, an agent reads that record. Where an entry covers
  the question, it answers from it, cites the entry and carries on. It asks
  only where nothing covers it, and my answer becomes a new entry.
- An entry I contradict later is replaced, never kept beside the new one, so
  the record holds one answer per question.
- A run left alone goes to its end this way: it stops only for a word I keep
  for myself, never for a choice the record already makes.

## Spend by risk, not by size

- A small change to critical code can need more care than a large change to
  docs. Size tells how much there is to read; risk tells how hard to read it.
- Few strong agents beat many small ones. One agent reads a part whole, from
  medium effort up to the highest only where the code is critical; extra
  agents on the same code mostly find the same things again.
- A second model family reads where it adds what the first one misses, and
  cheaper models take docs and mechanical code.
- The budget is real. A run prints what it will cost before it starts. The
  system learns first from the work I run anyway; a run made only to measure
  is the exception, for what that work cannot show.

## A planner orients the finders

- The round never depends on it. Without it, the zones a rule cuts, with
  every angle read on every zone, already cover the whole change; a finder
  that reads its zone as more critical than it looked raises it for the
  judges.
- Before the finders, one agent reads the whole change with the project's
  context and the tools' output, like a triager telling how complicated it
  is, so the finders' attention lands where it has the most impact. It
  runs only on a change large or tangled enough to need it, past a line the
  rounds train; a small change takes the floor alone.
- It can only add to that floor. It draws the zones by what the code does,
  so a line count never cuts one. It rates how complex each zone's logic is,
  and a table the rounds train turns that rating into how many finders the
  zone gets; a zone needing several is split along its own parts, each
  finder owning one whole. It raises a zone's attention where the change
  alters what the project's catalog names critical, consensus and gas on one
  project, money or access on another. It never drops a file, an angle or a
  zone's attention, and never rates by a file's name or a keyword.
- It gives directions, never closed questions: what a zone does and where it
  reaches, so each finder covers the whole zone. It never says where a bug
  is; a planner handing out assumptions makes restrained finders.
- A design it doubts goes to me at the launch, as a question, and the round
  still runs.

## Another model checks the code

- A model that designs, writes and reviews its own code shares its own blind
  spots at every step, so code written by one model is checked by another.
- The judge is the most important part: it decides what is real. Ideally it
  comes from another family too, but a strong judge is good enough when no
  other family is strong enough. Today the strongest model judging its own
  family's code is worth more than a weaker family judging it.

## The best review, within the budget

- The aim is the best review possible: code that passes it is finished code,
  never code that only looks done. A missed warning costs more than a missed
  nit.
- The best review does not need to burn the budget. Where quality and cost
  pull apart, the round spends on the code at risk and saves everywhere else.
- Text an agent wrote goes out as mine only once I have read it and chosen to
  send it; anything else says an agent wrote it.

## Numbers decide, agents propose

- An agent is good at saying what is worth measuring: a code's complexity,
  its reach, how much of a risky area it touches. It writes that measure as a
  script, and the script returns the same number on every run.
- A table of parameters maps those numbers to the run: how many agents, on
  which model, at which effort, over which part. No agent picks its own team
  in the middle of a run, so the same change always gets the same team.
- Every workflow is trainable because it relies only on parameters. Each run
  records the numbers it saw, the values it ran with and what its findings
  led to, judged by what happened after, never by the run's own verdicts. The
  values are then refit on that record, and change on my word.
- Every run ends by writing its metrics, and they are reproducible: the
  record holds the inputs and the command, so anyone running that command on
  the same inputs gets the same numbers. A metric nobody can recompute
  trains nothing.

## Attention is the limit

- Every agent has an attention limit, around 100k to 300k tokens of context
  for the strongest models today. Past it, it drops things quietly.
- One agent owns a zone of the code and everything related to it, and answers
  for all of it being correct and secure. Splitting the same code by angle or
  by layer splits the attention, so a zone splits only when it does not fit.
- An attack can cross several layers: the changed lines, what they call and
  what calls them, the state they share with the rest of the system, and the
  input from parties the code does not trust. Each project adds its own.
  Every layer is read, and when a zone is split, the outer readers start from
  the bounds the inner one listed.
- A project's catalog of what breaks there turns each layer into questions.
  A closed question is answered by a run. An open one cannot be closed, so it
  records how far it got. The code is as secure as the questions reach, and
  the run says how far that is.

## Every bound in one place

- A review's output is an interface, not a report: every bound the change
  adds or relies on, each with the run that answered it, and beside them what
  could still be missed, the open questions and the parts no agent finished.
- A question about the change is looked up there first. When a run already
  answered it, the answer is that run, given at once.
- An agent picks up what is open and works over it without reading the whole
  review again, and what it settles goes back into the same place.

## A sure finding comes with its fix

- A review that only reports stops at the first layer: the defect behind a
  finding stays hidden until someone fixes it. So when a run proves a finding,
  the review writes the fix too.
- However the fix is found, the best one is provable: a check fails without
  it, passes with it, and the code's other tests still pass. A proof is
  preferred, not required. On my own work the fix is applied; on someone
  else's it is offered as a change they apply in one click.
- The next round attacks the fixed code, one layer deeper. The rounds are
  capped, and a hole that comes back each round is a design question for me,
  never another patch.

## Every claim is measured

- A claim about code comes from a command run in this session, never from
  memory or a summary. A finding is judged by the run that shows it,
  whenever one can be built, and as deterministically as the code allows.
- A run that can be measured is not guessed, and a guess is named as one.

## Simple, flat and fast

- The rules stay few. A model given many rules at once follows fewer of them,
  per [knowledge/rules-decay-past-eighty.md](knowledge/rules-decay-past-eighty.md),
  so the corpus grows only when I say so, and a mistake a rule already
  forbids gets a check, never more words.
- What is useless goes: a rule nobody needs, a step nobody reads, a test run
  CI already does.
- Build what the task asks for, the smallest design that solves it. A review
  that makes me wait too long is a review I skip, so speed is part of quality.
- `autopilot` works a list of tasks while I am away, kept going by the
  harness's goal. Everything that would reach someone waits for my Allow.
