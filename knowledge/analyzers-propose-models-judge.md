# Analyzers propose, models judge

A static analyzer finds candidates in seconds and a model triages them better than either finds alone, and an analyzer run against a baseline shows only what the change added.

- IRIS, ICLR 2025: CodeQL specifications inferred by GPT-4 over CWE-Bench-Java, 120 known vulnerabilities; CodeQL alone detected 27, IRIS 55, with the false discovery rate about 5 points better on average, and four previously unknown vulnerabilities found.
- The Hitchhiker's Guide to Program Analysis, LLift: a model triaged nearly a thousand use-before-initialization candidates the UBITect analyzer reported in the Linux kernel, at 50 percent precision with no missed bug the authors could find, and 13 new bugs.
- Reducing False Positives in Static Bug Detection with LLMs, an industrial study at Tencent: 433 alarms of three bug types, 328 false and 105 true; the hybrid of analyzer and model removed 94 to 98 percent of the false positives while keeping recall high, the abstract giving no recall figure and naming no model.
- Tricorder, Google, ICSE 2015: analyzers shown in code review keep an effective false-positive rate under 10 percent, and most analyses show results on changed lines alone by default.
- golangci-lint's `--new-from-merge-base` and `--new-from-rev`, and Semgrep's `--baseline-commit`, report only the issues not present at the named revision, per each tool's CLI reference.

Source: [IRIS](https://arxiv.org/abs/2405.17238), [LLift](https://arxiv.org/abs/2308.00245v3), [Reducing False Positives](https://arxiv.org/abs/2601.18844), [Tricorder](https://www.cs.umd.edu/class/spring2019/cmsc414/papers/tricorder-building-a-program-analysis-ecosystem.pdf), [golangci-lint CLI](https://golangci-lint.run/docs/configuration/cli/), [Semgrep CLI](https://docs.semgrep.dev/cli-reference).

Changes: *Reproduce the failure* in `skills/review/target.md` runs the project's analyzers at the head against the merge base before the finders, and each finding new at the head reaches the judges as a candidate.
