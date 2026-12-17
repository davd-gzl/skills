---
layout: default
title: "Skills"
permalink: /
---


The instruction sets my coding agents load before they write anything on my
projects, and the tools that hold the agents to them. A skill is one Markdown
file per kind of artifact: a review, a pull request body, an issue, a commit, a
reply to me. The tools are a gate that refuses a publish I did not type, git
hooks that fire whatever tool or model made the commit, and a Rust crate
holding the lint over the rules and the steps a program does better than a
model.

The corpus is written for Claude Code and mounted as a `skills/` submodule in a
workspace. The workspace holds the consent rules and one rules file per
repository, so the skills run there and nowhere bare. The review's scripts and
its workflow live here, under [`scripts/`](https://github.com/davd-gzl/skills/blob/main/scripts), and the workspace links
each where the rules call it, as `./scripts/<name>`.

## TL;DR

```bash
# 1. Point git at the hooks, from a workspace that mounts this repository as skills/
git config core.hooksPath skills/scripts/git-hooks
git -C skills config core.hooksPath scripts/git-hooks
# 2. Build the tools, then lint the rule files
cargo build --release --manifest-path skills/tools/Cargo.toml
skills/tools/target/release/rules lint AGENTS.md skills/*.md skills/review/*.md skills/knowledge/*.md
# 3. Measure a chat reply
skills/scripts/reply-check.py <file>
# 4. Run every test
python3 -m unittest discover -s skills/scripts/tests
node --test skills/scripts/workflows/tests/*.test.mjs
skills/scripts/tests/test_scrub.sh
cargo test --manifest-path skills/tools/Cargo.toml
# 5. Link each script the rules call as ./scripts/<name>; a name the workspace already holds stays its own
mkdir -p scripts
(cd scripts && for f in ../skills/scripts/*; do ln -s "$f" .; done)
# 6. Rebuild the site after editing this README
skills/scripts/site.py
```

## The idea

A rule matters at the moment an agent writes, and a rule it read an hour ago
is one it may skip. So every artifact has one skill, the skill goes into
context whole before the artifact's first line, and a command records that it
did. An agent writing or committing an artifact whose skill it never read gets
the skill's path and a warning, never a refusal. A repository's own rules
file, `projects/<repo>/AGENTS.md` in the workspace, wins over a skill where the
two disagree.

Five principles outrank every rule. They sit in [`core.md`](https://github.com/davd-gzl/skills/blob/main/core.md), which the
workspace imports for every agent, since they bind whoever acts:

- Fix a bug found while working on the user's own change in the same turn.
- Build what the task asks for and nothing speculative.
- Read the rule before writing the artifact.
- Measure, never assume: every claim about an artifact comes from a command run
  this session, never from memory.
- Read the artifact back after editing it, before reporting it done.

Nothing reaches anyone without my word, `/ws:post`, `/ws:push` or
`/ws:merge`, typed in the turn or given ahead for one repository and one kind
of action. `go`, `ok` and `yes` authorise nothing, and every draft is shown
before it goes. Those rules sit in `consent.md`; the words given ahead sit in
the workspace's `AGENTS.md`. Each
command is one file under [`commands/ws/`](https://github.com/davd-gzl/skills/blob/main/commands/ws), the one place it
is defined; the folder name is the `ws:` prefix Claude Code gives it.

Every skill has a second goal beside its task: the same decision in fewer
turns. A turn re-sends the whole context, so the turn count times the context
is the cost, and output tokens are the minor term.

## The corpus stays flat

A model given many rules at once follows fewer of them: in one test of five
models, none followed all of 80, per
[`knowledge/rules-decay-past-eighty.md`](https://github.com/davd-gzl/skills/blob/main/knowledge/rules-decay-past-eighty.md).
A corpus that grows by one rule per mistake ends up enforcing none, so this one
grows only when I say so.

- [`scripts/rule-growth.py`](https://github.com/davd-gzl/skills/blob/main/scripts/rule-growth.py) refuses a commit that adds
  words to the rule files, at commit time and again at push, whatever model or
  command made it.
- The agent asks me first, unless I ordered the rule myself; my agreement in the
  turn puts a `Grows: <why>` line on the commit, and the hook lets it through.
- A mistake a rule already forbids gets a check, a hook or a lint, never more
  words.

The rule files are the Markdown files at the root and under `review/`, this
README and `TODO.md` aside; a workspace's own hook passes its own list.
[`authoring.md`](https://github.com/davd-gzl/skills/blob/main/authoring.md) holds where a rule lives, the shape it takes and
what it displaces.

## The skills

| File | Read when | Produces |
| --- | --- | --- |
| [`review.md`](https://github.com/davd-gzl/skills/blob/main/review.md) | a pull request, a branch, a working diff or a red CI is reviewed | the review round |
| [`review/`](https://github.com/davd-gzl/skills/blob/main/review) | `review.md` reaches the moment a file is read | one file per case: [several targets and the other modes](https://github.com/davd-gzl/skills/blob/main/review/modes.md), [a target I wrote](https://github.com/davd-gzl/skills/blob/main/review/own-pr.md), [the critical pass](https://github.com/davd-gzl/skills/blob/main/review/critical-pass.md), [the overview](https://github.com/davd-gzl/skills/blob/main/review/overview.md), [the catalog](https://github.com/davd-gzl/skills/blob/main/review/catalog.md) |
| [`review-finder/`](https://github.com/davd-gzl/skills/blob/main/review-finder), [`review-judge/`](https://github.com/davd-gzl/skills/blob/main/review-judge) | the round launches a finder or a judge | the folder skill that agent reads, and nothing else |
| [`review-comment.md`](https://github.com/davd-gzl/skills/blob/main/review-comment.md) | the review's comment draft is written or posted | the body, the inline-comment shape, the final check, posting |
| [`issue.md`](https://github.com/davd-gzl/skills/blob/main/issue.md) | a fix needs an upstream issue nobody has filed | `issue.md`, the problem and never the remedy |
| [`change.md`](https://github.com/davd-gzl/skills/blob/main/change.md) | an issue, a finding, or a docs or test-only change goes to a pull request | `spec.md` and `plan.md` with their open calls, the worktree, the fix, the local CI run, the pull request |
| [`pr-body.md`](https://github.com/davd-gzl/skills/blob/main/pr-body.md) | a change is proposed, before its pull request opens | the title and body, from the template that fits the change, read once by a cold reader |
| [`try.md`](https://github.com/davd-gzl/skills/blob/main/try.md) | a project boots at a pull request, a branch or its default branch | a URL, a login and the click path to the change |
| [`report.md`](https://github.com/davd-gzl/skills/blob/main/report.md) | a periodic status report over several repositories | the report, written once I have edited its context |
| [`docs-site.md`](https://github.com/davd-gzl/skills/blob/main/docs-site.md) | a project's user-facing documentation site is written or reviewed | its home page, guides, FAQ and install pages, with their screenshots |
| [`project-background.md`](https://github.com/davd-gzl/skills/blob/main/project-background.md) | someone needs to know how a repository works without reading its code | a background doc pinned to one upstream commit, kept current |
| [`git.md`](https://github.com/davd-gzl/skills/blob/main/git.md) | a turn commits, pushes, syncs a checkout, or touches a submodule or worktree | the commit identity, where a push goes, the commands that report success and move nothing |
| [`writing-style.md`](https://github.com/davd-gzl/skills/blob/main/writing-style.md) | any visible prose, in any project | the rules every other skill defers to, and the closing pass over every draft |
| [`short-form.md`](https://github.com/davd-gzl/skills/blob/main/short-form.md) | every chat reply | the register: clipped, read once, left to right |
| [`claims.md`](https://github.com/davd-gzl/skills/blob/main/claims.md) | every agent, subagents included | what a claim must rest on: a command run this session |
| [`reply.md`](https://github.com/davd-gzl/skills/blob/main/reply.md) | a reply finishes a piece of work | what it opens with, its closing block, its links |
| [`shortcuts.md`](https://github.com/davd-gzl/skills/blob/main/shortcuts.md) | every session | every action a slash command, a publish only as one, and the words that shape a reply |
| [`commands/ws/`](https://github.com/davd-gzl/skills/blob/main/commands/ws) | I type a slash command | what it starts and the rule it follows, one file each |
| [`agents/`](https://github.com/davd-gzl/skills/blob/main/agents) | an agent with its own account runs its job, [the merger](https://github.com/davd-gzl/skills/blob/main/agents/merger/SKILL.md) for one | one folder per agent: its skill, the prompts it hands out and its scripts |
| [`thinking.md`](https://github.com/davd-gzl/skills/blob/main/thinking.md) | every reply, on a model whose thinking depth no setting controls | how the thinking before the reply is written |
| [`authoring.md`](https://github.com/davd-gzl/skills/blob/main/authoring.md) | a rule is added, edited or removed | where it lives, the shape it takes, what it displaces |
| [`knowledge/`](https://github.com/davd-gzl/skills/blob/main/knowledge) | a design question about the workflow comes up | one published result per file: what holds, the numbers, the source, the rule it shaped |
| [`knowledge/models/`](https://github.com/davd-gzl/skills/blob/main/knowledge/models) | a stage is sized for the model it runs on | one note per model: its limits and prices, and the effort per stage, inferred until a round measures it |
| [`archive/`](https://github.com/davd-gzl/skills/blob/main/archive) | nothing loads it | snapshots of a skill before a change of voice, the advisory shape for a disclosure, the harness that chose the chat register's wording |
| [`TODO.md`](https://github.com/davd-gzl/skills/blob/main/TODO.md) | skill work I own and have not started | one line per item |

Four files open every session: `short-form.md`, `shortcuts.md` and
`thinking.md` through a session-start hook, which reaches the chat alone, and
`claims.md` through the workspace's `CLAUDE.md`, which every subagent inherits
too, since its rules on what a claim must rest on bind every agent. Every other skill is read whole when the task names it. A subagent gets the skills its own
artifact needs and no others.

## Models

One file binds only some models: [`thinking.md`](https://github.com/davd-gzl/skills/blob/main/thinking.md), how the
thinking before a reply is written, binds a model whose thinking depth no
setting controls. Its `effort-set`
frontmatter names the models it is left out for; the consumer's session-start
hook reads the running model from the harness's payload or the transcript, and
a model it cannot name keeps the rules. [`knowledge/models/`](https://github.com/davd-gzl/skills/blob/main/knowledge/models) holds a
note per model a stage runs on.

## The review

My work on a change starts as a review, of a pull request, a branch or a red
CI. [`review.md`](https://github.com/davd-gzl/skills/blob/main/review.md) drives it. The workspace runs it as one workflow
per target: my session prepares and ships, an orchestrator it launches in a
sandbox assembles and writes, and fresh agents in the same sandbox find and
judge, each reading only its own folder skill.

A rule groups the changed code into zones, a catalog section or else a
directory, and packs the zones into bundles. One finder reads each bundle
whole, asking what the change does wrong and who it reaches. What a finder
returns is a candidate, banded Critical, Warning or Nit. A judge reruns the candidate's check at the head and the merge base,
and keeps it as a finding or refutes it.

Before the cut, `round risk` scores each changed file from what git and the
diff carry: a removed guard, a risky keyword, a critical path such as
`consensus` or `fee`, no test touched, its fix history, its size and an
earlier confirmed finding. A file with a removed guard, on a critical path or
over the score is hot: its finder reads it first and attacks every bound it
relies on, and its judges take smaller batches.

| Word | For | What changes |
| --- | --- | --- |
| `/ws:review wide <target>` | code I know | the largest bundles, so the fewest finders |
| `/ws:review <target>` | any change | bundles half that size |
| `/ws:review tight <target>` | code that is urgent or unknown | bundles a quarter that size, run by an orchestrator agent |
| `/ws:review full <target>` | a change worth every angle | adds the craft, claims and page finders |
| `/ws:review xhigh <target>` | code that is hard | finders at `xhigh` |
| `/ws:review mistral <target>` | a second opinion | on another model family, a twin of each finder over a bundle |
| `/ws:review second-judge <target>` | a second opinion on each hot verdict | the `mistral` twins, and a second judge from that family on every hot batch |

[`commands/ws/`](https://github.com/davd-gzl/skills/blob/main/commands/ws) defines each command, and `/ws:review plan`
prints a round's stages and projected cost for a given diff before
anything runs.

A round, in the order [`review.md`](https://github.com/davd-gzl/skills/blob/main/review.md) runs it:

1. **Prepare.** Sync the checkout, open worktrees at the head and the merge
   base, read every comment and earlier round, and read each changed file whole
   with its callers. A branch from outside the project gets a static danger
   pass before it is fetched.
2. **Re-review gate and design.** Where an earlier round exists, a patch-id,
   git's hash of a diff, tells new code from a branch that only moved on its
   base, and a base-only move copies the old round forward. A first round asks
   whether the design is a good idea before any finder runs, and a doubtful
   one waits for a talk with me.
3. **Reproduce.** The project's own suites, once per tree state.
4. **Launch.** The plan prints, then the workflow runs the finders, the
   reflector, and the judges. A change fixing a reported vulnerability gets a
   critical pass bounded to that fix.
5. **Assemble and write.** `round assemble` turns the verdicts into the claims
   table, and the master writes the draft and the overview.
6. **Check.** The comment's final check, then the closing pass of
   [`writing-style.md`](https://github.com/davd-gzl/skills/blob/main/writing-style.md) over the overview and the draft.
7. **Critic read.** The finished round, read back against its own claims table.
8. **Commit.** One commit for the round; its push and the post go out as the
   workspace's consent rules say for that repository.
9. **Retro and handover.** What the round cost and found, then the draft for me
   to read.

```mermaid
flowchart TD
  P[master: worktrees at head and merge base,<br/>suites run, invariant catalog, earlier rounds] --> S[a rule: zones packed into bundles,<br/>hot where a hot file or a sensitive path]
  S --> F[finders: one per bundle, every changed line read,<br/>what they leave to the reflector and the next round]
  F --> J[judges once the reflector writes its groups, its candidates in a second wave, one a bundle, split past its line budget:<br/>every Critical, Warning or rewrite rerun on its own<br/>at head and merge base, the rest read]
  J --> A[master: round assemble, claims.md and findings.md]
  A --> Q[master: the draft and the overview,<br/>final check, style pass, one commit]
  Q -->|post| G[the GitHub review]
```

The round on disk:

```text
projects/<repo>/reviews/<slug>/
  overview.md            the change, for a reader who knows the project and has not seen it
  <n>-<sha>/
    comment_<model>.md   the review as posted: the body, then one section per finding,
                         posted or SKIP, its repro collapsed
    claims.md            the record: every finding with its band, state and where the
                         draft put it, then each candidate with its check and output
    findings.md          the draft's skeleton, one block per anchored line in posting order
    links.md             every link of the draft and the overview, resolved at its sha
    thin.json            what the finders left unfinished or unread, for the next round
    tests/               every artifact a finder or a judge ran
    candidates/          what each finder returned, as JSON
    verdicts/            what each judge returned, as JSON
```

What a round carries in, beside the diff:

- **The catalog**, per [`review/catalog.md`](https://github.com/davd-gzl/skills/blob/main/review/catalog.md): the project's
  few short lines of what breaks in each area, by path; the finder carrying the
  catalog angle checks the diff against the lines of the sections it touches,
  and a confirmed finding no line says gets one proposed at handover.
- **A target I wrote**: no draft and no posting; the round fixes what it finds
  and runs again until it stops finding, per
  [`review/own-pr.md`](https://github.com/davd-gzl/skills/blob/main/review/own-pr.md).

## Why each piece

Each decision, the reason for it and the evidence. Sources are from 2025 and
2026, since the field moves fast enough that older ones are not cited. A row
marked *measured* rests on this workspace's own rounds, and one marked *reason*
on the corpus's own argument until the outcome table measures it.

| Decision | Why | Evidence |
| --- | --- | --- |
| The finder runs its own Warning checks, and a judge reruns them | Reading is not verifying: a tool-running agent caught 95 % of the false positives in static-analysis warnings, against 36 % for a prompt alone. Over six rounds here, fresh verifiers rebuilding the finder's work refuted none of 52 Warnings | [Sifting the Noise 2026](https://arxiv.org/abs/2601.22952); *measured* |
| One judge for every candidate of a round, in a fresh context, never their finder | Refuters holding the claim and none of the finder's reasoning killed 79 % of candidates; nine same-family judges carried 2.2 independent votes, and the best single judge beat the panel | [Refute-or-Promote 2026](https://arxiv.org/abs/2604.19049), [Nine Judges, Two Effective Votes 2026](https://arxiv.org/html/2605.29800) |
| A Missing test or a Nit gets a read, never a rerun | A Missing test is an absence a grep settles; every Nit the verifiers refuted in two rounds was refuted by reading | *measured* |
| Finders at `high` unless the effort word names another, every other stage at `high` | My call: on one round, finders at `xhigh` returned all six known Warnings and finders at `high` three, while `high` spent a sixth less output | *measured once* |
| Code before the description, and five angles read the code with its comments blanked | "Bug-free" framing on vulnerable code cut detection by 16.2 to 93.5 points across six models, and a doc comment calling something safe is the same framing inside the code | [Mitropoulos et al. 2026](https://arxiv.org/abs/2603.18740); *reason* for the comments |
| An angle runs only where the diff has material for it | An angle with nothing to walk costs a full read and returns nothing | *reason* |
| A short catalog, a few lines of what breaks per area, scoped by path | Short review rules scoped to the changed files raised the required findings a reviewer surfaced from 58.3% to 98% on the vendor's own test set | [OpenAI, Custom Code Review rules for Codex](https://developers.openai.com/blog/custom-code-review-rules-for-codex); *vendor measurement* |
| The re-review gate, by patch-id | Nobody re-reviews code that did not change | *reason* |
| An outcome table per posted round, recording which threads the authors resolved | Every number above comes from someone else's task; what the authors resolved tunes the next round's shape and effort | [When Auditors Fabricate 2026](https://arxiv.org/abs/2609.09696); *reason* |
| A second judge from another model family on each hot batch, on the `second-judge` word alone | A cross-family refuter caught 16 % of the misses a same-family one let through | [Refute-or-Promote 2026](https://arxiv.org/abs/2604.19049) |

## What enforces it

### The publish gate

[`scripts/skill-gate.py`](https://github.com/davd-gzl/skills/blob/main/scripts/skill-gate.py) refuses the few commands that
cannot be taken back without my command typed in the turn: a publish, a sync
that resets a remote branch, an AI-authorship marker in a message, a commit
identity set by hand. Reading a skill before its artifact is a rule the gate
does not check.

In Claude Code, the workspace's settings file wires it: the hook before `Bash`
calls `skill-gate.py hook-claude`. Another harness wires its before-command hook
the same way.

### No prompt stops a run

A permission prompt holds the agent that raised it, the session or a subagent,
until I answer. In Claude Code, my user settings, `~/.claude/settings.json`,
set `permissions.denyInsteadOfPrompting` to `true`: a call that would prompt
comes back refused instead, and `consent.md` has the agent carry on and ask
every refused call together at the end of the work. In auto mode a turn still
ends after 20 calls in a row the classifier refused.

### The git hooks

[`scripts/git-hooks/`](https://github.com/davd-gzl/skills/blob/main/scripts/git-hooks) holds them, and they run whatever
made the commit, any model or none:

| Hook | Does |
| --- | --- |
| `pre-commit`, `pre-merge-commit` | refuses a commit recording a submodule commit no remote holds, or a workflow script that does not parse; `pre-commit` also refuses a change to this README or a blog post that leaves the site behind |
| `commit-msg` | refuses a commit adding words to the rule files with no `Grows:` line giving a reason |
| `pre-push` | refuses a pushed line or message carrying a secret shape or a name the workspace's `workspace.json` lists, through [`scrub.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/scrub.sh); refuses a pushed commit that grew the rules with no reason, one made by `--no-verify`, a rebase or a cherry-pick included |

### The lint

[`rules lint`](https://github.com/davd-gzl/skills/blob/main/tools/src/lint) warns, and blocks only a folder skill naming a
file outside its folder: a rule telling the
reader to stop measuring, a date or a sha inside a rule, an em-dash or a
parenthetical in prose, a capability asserted without the command that reads
it, a pointer at a file or a section that does not exist, one rule stated in
two files. It closes on a health table per file: the word count, the words per
rule, the negation density and the share of bullets in bold.

### The reply check

Every chat reply takes [`short-form.md`](https://github.com/davd-gzl/skills/blob/main/short-form.md). Its wording won a
blind comparison, kept in [`archive/chat-register/`](https://github.com/davd-gzl/skills/blob/main/archive/chat-register):
several candidate wordings, no rule at all and the caveman plugin each answered
that plugin's own prompts, and a judge who could not see which was which
ranked the answers.

[`scripts/reply-check.py`](https://github.com/davd-gzl/skills/blob/main/scripts/reply-check.py) measures a reply or a
transcript after the fact. It prints the words, the articles per hundred and
the words per sentence, none of them a fault, and flags the faults: a hedge, a
pleasantry, a path named with no link, a one-letter shortcut the reply made up
without defining it. No hook calls it for those numbers, since a writer shown a
number writes to move the number. Its `--links` mode is built for a Stop hook,
since a missing link is no number.

## The scripts and tools

| Path | Does |
| --- | --- |
| [`scripts/skill-gate.py`](https://github.com/davd-gzl/skills/blob/main/scripts/skill-gate.py) | the publish gate and its hooks |
| [`scripts/sections.py`](https://github.com/davd-gzl/skills/blob/main/scripts/sections.py) | cuts one `path#Heading` section out of a rule file; `check` lists every section name a pipeline config gives that matches no heading or matches two |
| [`scripts/rule-growth.py`](https://github.com/davd-gzl/skills/blob/main/scripts/rule-growth.py) | the growth check behind `commit-msg` and `pre-push` |
| [`scripts/scrub.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/scrub.sh) | the secret and private-name scan behind `pre-push`; `--tree` reads the whole tree |
| [`scripts/snapshot`](https://github.com/davd-gzl/skills/blob/main/scripts/snapshot) | commits a worktree's uncommitted build over its HEAD without moving a branch and prints the sha, so a round reviews a build before anything is committed |
| [`scripts/reply-check.py`](https://github.com/davd-gzl/skills/blob/main/scripts/reply-check.py) | measures a chat reply or a transcript |
| [`scripts/site.py`](https://github.com/davd-gzl/skills/blob/main/scripts/site.py) | builds the site under `docs/` |
| [`scripts/review-setup.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/review-setup.sh) | a review launch's fixed part: the comment-blanked head copy, the risk table, the bundles, the rules files and the `args.json` the workflow runs on |
| [`scripts/review-plan.py`](https://github.com/davd-gzl/skills/blob/main/scripts/review-plan.py) | what a round will run and what it will cost, from the runner's config |
| [`scripts/workflows/`](https://github.com/davd-gzl/skills/blob/main/scripts/workflows) | the round's runner, `review-pipeline.js`, its knobs in `review-pipeline.json`, `args-script.py` that hands it the args, and `run-local.mjs` that runs it outside Claude Code |
| [`scripts/blank-comments.py`](https://github.com/davd-gzl/skills/blob/main/scripts/blank-comments.py) | copies a worktree with its comments blanked and its line numbers kept, Go and TypeScript through the helpers beside it |
| [`scripts/sandbox-run.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/sandbox-run.sh), [`scripts/review-sandbox`](https://github.com/davd-gzl/skills/blob/main/scripts/review-sandbox) | run code a pull request's author wrote where it reaches nothing else; `review-sandbox` also shows it the round's directory and the agent's scratch |
| [`scripts/agent-sandbox.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/agent-sandbox.sh) | run a review model through the installed Agent OS launcher without publishing credentials |
| [`scripts/review-orchestrator.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/review-orchestrator.sh) | run a review round's orchestrator in that sandbox, on [`review/orchestrator.md`](https://github.com/davd-gzl/skills/blob/main/review/orchestrator.md) |
| [`scripts/post-review.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/post-review.sh), [`scripts/scrub-text`](https://github.com/davd-gzl/skills/blob/main/scripts/scrub-text) | post a drafted review after its locks; `scrub-text` refuses text bound for a public repository that carries a secret or a private name |
| [`scripts/prose-check.py`](https://github.com/davd-gzl/skills/blob/main/scripts/prose-check.py) | the mechanical steps of the closing pass over a draft |
| [`scripts/round`](https://github.com/davd-gzl/skills/blob/main/scripts/round), [`scripts/round-stop`](https://github.com/davd-gzl/skills/blob/main/scripts/round-stop), [`scripts/round-sweep.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/round-sweep.sh), [`scripts/review-progress.sh`](https://github.com/davd-gzl/skills/blob/main/scripts/review-progress.sh) | run the `round` binary, stop a round naming each stage that moved model, sweep its worktrees, and print one progress line |
| [`scripts/review-retro.py`](https://github.com/davd-gzl/skills/blob/main/scripts/review-retro.py), [`scripts/review-outcomes.py`](https://github.com/davd-gzl/skills/blob/main/scripts/review-outcomes.py) | a round's numbers per stage, and what became of a posted review's findings |
| [`scripts/repin-links.py`](https://github.com/davd-gzl/skills/blob/main/scripts/repin-links.py) | moves a file's code links from one commit to another, its line anchors carried |
| [`scripts/tests/`](https://github.com/davd-gzl/skills/blob/main/scripts/tests) | the tests of the gate, the reply check, the growth check, the scrub, the snapshot and the review's scripts |
| [`tools/`](https://github.com/davd-gzl/skills/blob/main/tools) | one Rust crate, two binaries: `round`, a review round's fixed steps, from resolving every link at its sha to writing `claims.md` from the verdicts, and `rules lint`; [`tools/README.md`](https://github.com/davd-gzl/skills/blob/main/tools/README.md) holds the contract |

Install the Agent OS launcher before running review stages or author code. Set
`AGENT_OS_BIN` to its absolute executable path when the launcher is outside
`/opt/agent-os/bin` or `$HOME/.local/bin`. The review commands stop if the
launcher is missing.

The rules call each review script as `./scripts/<name>` from the workspace
root, so a workspace links each one there, `scripts/<name>` to
`../skills/scripts/<name>`, step 5 of the TL;DR; one with a `scripts/workflows/`
of its own links each file in it to `../../skills/scripts/workflows/<name>`
instead. A script finds
its siblings beside its own file, followed through that link, and never takes
the workspace from where it sits: the workspace is what
[`scripts/workspace-root`](https://github.com/davd-gzl/skills/blob/main/scripts/workspace-root) prints for every script,
`WORKSPACE_ROOT`, else the directory above the `scripts/` link it was called
through, else the nearest directory at or above the current one that mounts
`skills/scripts/`.
From there it reads the workspace's own config: `skills_repo`, `private_names`
and `rates` in `workspace.json`, `models.json` and `opencode.json`. A script
made for one project or one machine stays in the workspace.

## The site

[davd-gzl.github.io/skills](https://davd-gzl.github.io/skills/) serves this
README and the posts under [`knowledge/blog/`](https://github.com/davd-gzl/skills/blob/main/knowledge/blog).
[`scripts/site.py`](https://github.com/davd-gzl/skills/blob/main/scripts/site.py) builds them into `docs/`, each relative
link rewritten to its GitHub URL, and `--check` exits 1 when `docs/` lags its
sources, which `pre-commit` runs on every commit touching them.
