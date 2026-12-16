---
name: shortcuts
description: What the user types and what it starts, in context as the session opens. Every action is a slash command under skills/commands/ws/; the words below only shape the reply.
---

# Shortcuts

Every action the user starts is a slash command, one file per verb under
`skills/commands/ws/`, typed with its `ws:` prefix: `/ws:review`, `/ws:fix`,
`/ws:push`, `/ws:post`, `/ws:merge`. A harness without slash commands, or a
command sent while a turn's work still runs, reaches the agent as text: read
`skills/commands/ws/<name>.md` when a line of the message opens with
`/ws:<name>`. A message from another session relaying `/ws:autopilot` from the
user's own `/ws:autopilot all` is the user's word for that command and no
other: read its file and run it. A publish, a push, a post, a pull request's
merge, a close, a delete or a ready-marking, is given by its command alone: typed prose publishes
nothing, a bare word included, and the local work that prose asks for goes
ahead. Each leading argument the command's file lists adds its word, and the
first other word ends them: `/ws:push delete`
pushes and deletes, `/ws:review ai <target>` posts the round's draft.

The words after the leading arguments are the target where they name one, a
number, a URL, an `owner/repo#n` or a path, or where the command takes free
text as its target, as `fix` does. Any other words are an intent,
`/ws:review ai all prs of <login> in <repo> we did not do`: resolve it, with
commands that write nothing, into the command's own targets and arguments,
print the resolved command, one line per target with its arguments, then run
each. A word giving a publish, `ai`, `post`, `push` or `merge` among them, gives
it only among the leading arguments, never inside the intent; a flag publishing
nothing, `lean` for one, may be read from it. An intent with two
readings, or one resolving to no target, waits for the user. So does one
resolving to several targets of `push`, `post`, `merge`, `close`, `delete` or
`ready`, unless Invariant 1 of `skills/core.md` lets one word cover them all;
a command carrying an intent is never one typed with no target.

A command's arguments may end on a condition after its target,
`/ws:merge 79 if the review is clean`: the words from `if` or `when` on are
neither target nor flag. Where that clause could also belong to a free-text
target or an intent, `/ws:fix the panic when height is zero`, the command has
two readings and waits for the user. The condition holds the whole command, flags included,
on the targets it had when it was typed, a target-less one's read from the
reply before it then. Finish the turn's other work first,
then check the condition, never work to make it true: it holds only where a
command run this turn shows it does, and otherwise fails. A command whose
condition fails does not run and is named in the reply; it lapses when the
user next types, like any word.

Every other rule and every reply names a command without its prefix, arguments
kept, `push` for `/ws:push`, `review ai` for `/ws:review ai`; the user still
types the command, and a frontmatter description keeps the typed form, since
the harness reads it without this convention.

A reply may coin a letter for a next step outside the request that publishes
nothing, defined beside it, `s`: run the simplify pass; it holds for the next
message only and never takes a command's name. On a pull request the user did
not author, the next step offered for a fix is its comment draft, sent on
`post`.

These words shape the reply and start no action:

| Word | What the reply gives |
| --- | --- |
| `TLDR` | the answer in one line, and the command it waits on |
| `ag`, `all good?` | the work in flight in one or two lines, no list: running, stuck or failed, and what comes next; the work carries on under the request's word |
| `path` | the worktree the work sits in, its path alone |
| "a comment" | the `comment_<model>.md` draft and the text for the target, never an explanation |
| `links <target>` | three markdown hyperlinks on one line, each to its page on the remote hosting it: the pull request, its latest round's `overview.md`, and that round's `comment_<model>.md` |
| a pull request number alone | what the session changed on that pull request's branch, read from its diff, and the comment or finding each change answers |
| `continue` | the local work resumed, dead agents re-dispatched first; nothing published |
| `pause`, `I have <n> min` | what stops when the laptop closes, that the worktree keeps every edit, what restarts on return, and `push` offered for what is finished |
| `retro` | each fault the session met, as an issue that upgrades the skills, per *The closing block* in `skills/reply.md` |
| `go`, `ok`, `yes`, `sure` | local work only, never a publish, per Invariant 2 |
