# The review catalog

What breaks in each area of a project, a few short lines per area, in the file
its project notes name. `round sections` maps a diff to the sections it
touches; the planner reads their lines as context, and the code finder carrying
the catalog angle checks the diff against each one. A finder's own knowledge
covers the rest.

```markdown
## <Section name>
Paths: `glob`, `glob`
- <what breaks here, in one line>

## Excluded
Paths: `glob`, `glob`
Reason: …
```

- Sections are ordered highest stakes first, each on one subsystem, covering the files its `Paths` match.
- A line names the outcome that breaks, in the reader's words: "a peer makes a read grow without bound", never a function name a rename would stale, and only as many lines as the area has distinct ways to break.
- The final `## Excluded` section names the files no finder reads, and why.
- **A project with no catalog, or one `round sections` refuses as malformed, an older format included, gets one proposed before its next round**, built from its bug history and its past reviews; the round waits for the user's word on the draft. Under `review ai` the draft runs the round and the handover names it.

How it grows:

- At handover, a confirmed Critical or Warning that no line of its section says gets a line proposed, added on the user's word.
- An escaped bug, a later fix touching lines a review passed, or a defect a human reviewer raises on a head a round passed, adds a line the same way.
- A line that keeps raising candidates the judges refute is narrowed or cut.

An audit of the whole tree, the follow-up a round's handover offers, always
walks the files the risk table ranks hot first, then every section of this
file, and reads each pull request round's `thin.json` as cells still to dig.
