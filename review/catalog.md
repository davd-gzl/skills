# The review catalog

What breaks in each area of a project, a few short lines per area, in the file
its project notes name. `round sections` maps a diff to the sections it
touches; one finder a bundle asks each of their lines of the changed code as a
question, the finder checking the bounds on a critical bundle and the first finder elsewhere, and the reflector asks each line no candidate
covers. A finder's own knowledge covers the rest.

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
- **A project with no catalog, or one `round sections` refuses as malformed, an older format included, gets one proposed before its next round**, built from its bug history and its past reviews. Setup prints `:: sections: no catalog` or `:: sections: round sections failed` and carries on with no sections, so the master holds the round on that line until the user's word on the draft. Under `review ai` the draft runs the round and the handover names it.

**Every line has an entry in the sources file beside it, `<catalog stem>.sources.json`**: the findings it was written
from under `from`, and what it led to under `led_to`. `./scripts/catalog-sources.py` names the shape.

- **A test round on a target the catalog learned from reads a held-out copy**, `./scripts/catalog-sources.py holdout <catalog> <target>... > <copy>`, which leaves out each line that target helped source; its refusal on a line with no sources holds the round until the entry is written.
- At handover, `./scripts/catalog-sources.py record` adds the round's hits to `led_to`, per *Handover* in `skills/review.md`.

How it grows, each change shown to the user and made on their word:

- A confirmed Critical or Warning that no line of its section says first rewords the line closest to it, its finding added to that line's `from` and the entry moved to the new wording; it adds a line only where it breaks the area in a way no line names.
- An escaped bug, a later fix touching lines a review passed, or a defect a human reviewer raises on a head a round passed, goes the same way.
- A line added to a section comes with that section reread whole, and lines naming one outcome merged into one, each `from` kept.
- A line `record` prints as refuted only is narrowed or cut.

An audit of the whole tree, the follow-up a round's handover offers, always
walks the files the risk table ranks hot first, then every section of this
file, and reads each pull request round's `thin.json` as cells still to dig.
