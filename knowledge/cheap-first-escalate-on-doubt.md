# Cheap first, escalate on doubt

A cheaper model takes the bulk of the calls and a stronger one the decisions, and an answer the cheaper one leaves unsettled moves up a tier rather than standing.

- FrugalGPT, 2023 preprint: a cascade that queries cheaper models first and escalates when a scorer doubts the answer matched GPT-4's accuracy at up to 98 percent lower cost on the authors' benchmarks, or gained 4 points of accuracy at the same cost.
- How we built our multi-agent research system, Anthropic engineering: a Claude Opus 4 lead planning and delegating to Claude Sonnet 4 subagents outperformed a single Claude Opus 4 agent by 90.2 percent on Anthropic's internal research evaluation, at about 15 times the tokens of a chat; token use alone explained 80 percent of the variance on BrowseComp.
- Claude Code subagents, the maintained documentation page: a subagent's `model` field takes `sonnet`, `opus`, `haiku`, a full model ID or `inherit`, the default being the parent's model, and the page names routing tasks to a lower-cost model as the way to control cost.
- LLM Evaluators Recognize and Favor Their Own Generations, 2024 preprint: GPT-4 and Llama 2 recognise their own outputs better than chance, and after fine-tuning, self-recognition rises linearly with self-preference.
- None of these measures a cheaper model writing code or judging review findings: FrugalGPT's tasks are question answering and classification with a scorer on every answer, and Anthropic's figure is a research task.
- Inferred, measured by none of these: a step whose outcome a test decides, code looped until a named test turns green, depends on the model less than a step whose outcome is a judgment, the shape of a fix or a verdict, so the test-decided steps are the ones to move down a tier.

Source: [FrugalGPT](https://arxiv.org/abs/2305.05176), [multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system), [Claude Code subagents](https://code.claude.com/docs/en/sub-agents), [LLM Evaluators Favor Their Own](https://arxiv.org/abs/2404.13076).

Changes: *Fix* in `skills/change.md` plans and judges on the session's model and builds on a cheaper one, and *Verifiers* in `skills/review/stages.md` reads the low bands on the cheaper tier where the user set one, escalating a PLAUSIBLE to the session's model.
