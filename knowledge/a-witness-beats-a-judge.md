# A witness beats a judge

A model judging code correctness by reading errs in both directions, while some defect classes have a tool that prints the failing input or the conflicting accesses and settles the question without a reading.

- On the Effectiveness of LLM-as-a-judge for Code Generation and Summarization, IEEE TSE: eight models judging 1,405 Java and 1,281 Python functions; even the best model often misjudged code correctness, the abstract giving no accuracy figure.
- Don't Judge Code by Its Cover, 2025 preprint: six kinds of superficial change across five languages; every model judge tested moved with them, toward pass and toward fail, and stayed vulnerable when prompted to write tests first.
- Go Fuzzing, the Go documentation: a failing input is written to `testdata/fuzz/<FuzzName>/<hash>`, `go test` then runs it as a regression test, and `go test -run=<FuzzName>/<hash>` reruns it alone; a run that finds nothing goes on indefinitely unless `-fuzztime` bounds it.
- Data Race Detector, the Go documentation: a report carries the stacks of both conflicting accesses and of the goroutines involved; it finds only the races a run executes, at 5 to 10 times the memory and 2 to 20 times the time.
- The cbmc manual page, `doc/man/cbmc.1` in its repository: `--signed-overflow-check` enables the signed arithmetic over- and underflow checks, `--trace` gives a counterexample trace for each failed property, and the CBMC tutorial says that trace gives the values the inputs must have for the bug to occur. Neither page prints an overflow's trace, and the man page's header names cbmc 5.59.0 while its text describes 6.0.
- Inferred, measured by none of these: a fuzzer or a race detector that prints nothing within its bound shows the class absent from that run, never from the code, so a candidate with no witness still goes to a judge.

Source: [LLM-as-a-judge for code](https://arxiv.org/abs/2507.16587), [Don't Judge Code by Its Cover](https://arxiv.org/abs/2505.16222), [Go Fuzzing](https://go.dev/doc/security/fuzz/), [Data Race Detector](https://go.dev/doc/articles/race_detector), [cbmc manual page](https://github.com/diffblue/cbmc/blob/develop/doc/man/cbmc.1), [CBMC tutorial](https://github.com/diffblue/cbmc/blob/develop/doc/cprover-manual/cbmc-tutorial.md).

Changes: *Verifiers* in `skills/review/stages.md` runs the witness tool of a Critical's or a Warning's class at the head before any read, and at the merge base where the entry point exists.
