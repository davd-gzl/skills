# One root cause, many reports

Reports of one defect cluster, a few causes account for most reports, and grouping them by cause before anyone debugs sends one investigation where many would have gone.

- Debugging in the (Very) Large, Windows Error Reporting, SOSP 2009: error reports follow a Pareto distribution, a small number of bugs accounting for most of them; the top 500 buckets held 65 percent of Vista's reports and 58 percent of SP1's; debugging starts from the largest bucket, and errors in the same function often share a root cause. Bucketing is heuristic, with no perfect algorithm, and the paper measures no triage time saved.
- GPTrace, 2025 preprint: crash deduplication by model embeddings over more than 300,000 crashing inputs from 14 fuzz targets, against 50 ground-truth labels, beat hand-crafted stack-trace comparison; the abstract gives no figure.
- Inferred, measured by none of these: candidates a review's finders return are reports of the same kind, several angles raising one mechanism from different lines, so one judge's run settles the group. No source measures the saving on review findings.

Source: [Debugging in the (Very) Large](https://cs.uwaterloo.ca/~m2nagapp/courses/CS846/1171/papers/glerum_sosp09.pdf), [GPTrace](https://arxiv.org/abs/2512.01609).

Changes: the *Reflector* in `skills/review/stages.md` groups candidates sharing a root cause, and the *Verifiers* run each group's check once with a verdict per member.
