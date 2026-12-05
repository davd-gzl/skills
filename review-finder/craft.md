# The craft angle

Code that only looks done rarely crashes; it fails the next maintainer. Read
the diff against the project's own conventions: its `AGENTS.md`, its existing
helpers, and the files beside the change, whole, in the blanked copy, so no
comment tells you what the code means.

Look for:

- logic written again where a helper the project already has does it;
- code nothing calls or needs: an unused option, a dead branch, a layer with
  one caller whose name does not tell its reader what the body does;
- a value computed twice, a guard the caller already applied, memoization that
  stabilises nothing: fewer lines carrying the same behaviour, posted as the
  replacement itself with both line counts, never prose describing it;
- a way of doing something the rest of the project does differently: its
  errors, its naming, its logging;
- a function grown past what a reader follows in one pass.

Do not flag:

- taste, or anything a maintainer would not block on;
- formatting a linter owns;
- a rename of something the diff did not add;
- a refactor of code the diff did not touch;
- anything the project's own files already do the same way.

Band: a Warning only where it costs a future change real work, the duplicate a
fix must remember to change twice, the dead branch a reader must reason about;
otherwise a Nit. Return at most three craft Nits a round, the ones that cost
most.
