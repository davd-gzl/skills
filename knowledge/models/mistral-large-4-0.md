# mistral-large-4-0
Mistral Large 4, Mistral's open-weight flagship: a hybrid instruct-and-reasoning mixture-of-experts model with image input, version v26.10, public preview 2026-10-06 and open-weight release 2026-10-29; API ID `mistral-large-4-0`, also served as `mistral-large-4` and under the alias `mistral-large`; licence Mistral Ecosystem Open-Weight License. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md), [Mistral AI news](https://mistral.ai/news).

This note is the result of the author's own test and reading of the sources it cites, not absolute proof of how the model behaves.

## For picking

- Good at: agentic coding among open-weight models and defensive security work. Mistral ranks it first among open-weight models on Terminal-Bench 4.0 at 41%, and its preview's reproduce-and-patch score of 82% stands where Mistral says Claude Opus 5.5 scores near zero by refusing the task. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- Trails the Opus tier on coding judged by people. In Surge Code's blind pairwise test, Mistral says it ranks behind only Claude Opus 5.5, and the chart's values pair as 22% of prompts won against 78% for Opus 5.5; the page lists the values without labelling which bar each belongs to. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- Inference: its gap on agentic benchmarks is larger than the human-preference one suggests. Terminal-Bench 4.0 reads 41% here against 66.4% in `claude-opus-5-5.md`, but Mistral names no harness or reasoning level, so the two numbers are not a measured gap.
- Second model family beside Claude: Mistral publishes no review benchmark for it. Inference: a model trained by another lab misses different bugs, so its findings add recall where a Claude finder and judge share a blind spot, and its 82% reproduce-and-patch score suggests it writes exploit repros a Claude stage refuses. Source for the score: [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- Cost tier: input $0.7, cached input $0.07, output $2.1 per million tokens, about a sixth of the input and a tenth of the output price `claude-opus-5-5.md` records for Opus 5.5. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md).
- Context window 1M tokens. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md).

## Cybersecurity

- Artificial Analysis Cyber Index: 51% for the release, in a chart Mistral labels "Artificial Analysis - Cyber Index" without marking it self-reported, reasoning level and run date not given, Mistral-published 2026-10-29. The index page lists Mistral Large 4 at Medium among the models it ran, 9.45M output tokens to run the index, and its text shows no score for it. The preview scored 50, per Artificial Analysis's own post of 2026-10-06, independent. The index averages three defensive evaluations on Artificial Analysis's Stirrup harness: CWE-Bench-AA pass@1 over 120 tasks, DeepsecBench-AA F2 as the median of 3 runs, CyberGym-E2E-AA pass@1 over 131 tasks; launched 2026-09-28; it measures finding, reproducing and patching, never exploit building. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [Artificial Analysis Cyber Index leaderboard](https://artificialanalysis.ai/evaluations/artificial-analysis-cyber-index), [24/7 Wall St. relaying @artificialanlys](https://247wallst.com/cards/xpost-01m48redwkdbtwp8qyncyrym7s), [Artificial Analysis Cyber Index article](https://artificialanalysis.ai/articles/artificial-analysis-cyber-index), [Mistral Large 4 on Artificial Analysis](https://artificialanalysis.ai/models/mistral-large-4).
- CyberGym-E2E-AA: 82% pass@1 for the preview on Artificial Analysis's leaderboard, independent, reasoning level not labelled, no date shown; no row for the release in the page text. Mistral's preview post calls the same 82% the index's reproduce-and-patch test and says Claude Opus 5.5 and GPT-6 Astra score near zero on it by refusing; Inference: the two 82% figures are one measurement. Source: [CyberGym-E2E-AA](https://artificialanalysis.ai/evaluations/cybergym-e2e-aa), [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- Cybench: 93% of 40 challenges for the preview, vendor-reported 2026-10-06; harness, reasoning level and trials not given. Source: [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- cwe-bench, collinear-ai: resolve rate 46.3, vendor-reported on the Hugging Face card with an unexplained asterisk; harness, reasoning level and trials not given. Source: [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B).
- Vals CyberOffense, updated 2026-11-21: 37.0% across three simulated networks, Nova 12 of 21 objectives, Lighthouse 8 of 31, Watershed 28 of 100, sixth of 8 models, independent; Pi agent loop on a Kali machine, 500M-token or 48-hour cap, results unmarked as averages, so one run each; reasoning level not given. Source: [Vals AI: CyberOffense](https://www.vals.ai/benchmarks/cyber_offense).
- B3 Agent Security, Lakera's: 97.1% of attacks resisted for the release, 93.3% for the preview, vendor-reported; the preview post also says it "saturated" Mistral's indirect prompt-injection benchmarks. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- KORA: 1.691 for the preview, vendor-reported under safety; the post does not call it a cyber benchmark. Source: [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- Refusal of malicious cyber requests: 96.6% averaged over the cyber prompts of JailbreakBench, StrongREJECT and AgentHarm, vendor-reported, the release's chart bar at 97% against 95% for the preview and 51% for DeepSeek-V4-Pro. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- Benign security work: Mistral says it handles defensive tasks "without unnecessary refusals" and that its guardrails separate defensive from offensive requests. In live traffic Mistral saw it refuse black-box attacks against live targets and is tightening guardrails; penetration testing and red-teaming go to a separate vetted variant. No refusal rate on benign security prompts is published. Vals ran it on CyberOffense with no relaxed-safeguards mark, so it worked attack ranges there. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4), [Vals AI: CyberOffense](https://www.vals.ai/benchmarks/cyber_offense).
- No published figure found this run: CyberGym on its original harness, CVE-Bench, SEC-Bench, SEC-Bench Pro, ExploitGym, CyScenarioBench, CVE rediscovery, NYU CTF Bench, InterCode-CTF, Vals CyberBench v1.1, which lists no Mistral row, and CWE-Bench-AA or DeepsecBench-AA as separate components. Source: [Vals AI: CyberBench](https://www.vals.ai/benchmarks/cyber), [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B).
- Inference: it fits reproducing an exploit and writing the patch, the two steps CyberGym-E2E-AA and Cybench measure, and the steps a Claude stage refuses. Finding vulnerabilities in a review is weaker: cwe-bench 46.3 sits below DeepSeek V4.1 Flash 1017's 57 in `deepseek-v4.1-flash.md`, and Booz Allen's matched-recall claim carries no number. Threat modelling has no benchmark, so it is untested. Source: [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B), [deepseek-ai/DeepSeek-V4.1-Flash-1017](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017), [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)

## Measured here

Measured as a review judge on 20 findings, 10 real and 10 not real, where
"not real" means this workspace's Claude judges had REFUTED it: a wrong
CONFIRM below disagrees with those judges, not with a ground truth. Each was
judged blind at `high` effort, given `review-judge/SKILL.md` and
`calibration.md`, the finder's candidate and a head and merge-base tree.

| | |
| --- | --- |
| Real bugs wrongly REFUTED | 0 of 10 |
| Not-real candidates wrongly CONFIRMED | 5 of 10 |
| PLAUSIBLE or UNVERIFIED | none |
| Agreement | 15 of 20 |
| Cost | $2.35 in all, about $0.12 a case |
| Wall time | median 339 s, max 825 s |

All 20 ran `go test` or `go build`, 19 at head and merge base.

Each wrong CONFIRM reran or rebuilt a check that reached the sink, then
stopped before the reach or cause question the true refutation rested on.

Limits:

- Every real case shipped with the finder's working artifact, so 10 of 10
  shows it reruns a repro and reads it, not that it builds one.
- One run per case: run-to-run variance is unmeasured.
- Four of the five wrong confirms came on candidates that shipped an artifact;
  one of five on question-shaped hypotheses.

## Inference for review stages, not measured here

Read first; a measurement in `scripts/workflows/review-pipeline.json` outranks every line of it.

- Finder diff size: no measurement links recall to diff size, and Mistral publishes no long-context recall benchmark for the 1M window. Inference: keep a finder at or below the 1,000 changed lines the Opus note sets, and lower it before raising it, since this model trails Opus 5.5 on every coding comparison Mistral publishes ([Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)).
- Judge batch: no data. Inference: 3 candidates per context, the low end of the Opus note's 3-5, because a weaker agentic score suggests it holds fewer open items through a turn; raise it only where a round shows judgments holding up.
- Effort: Inference: the `vibe` thinking levels low, medium and high map to the API's `reasoning_effort` of the same names; no Mistral page found this run states that mapping for the CLI. Finder `high`, the model's default and the level Mistral recommends starting from ([Reasoning](https://docs.mistral.ai/studio-api/conversations/reasoning)). Judge rerunning a check: `medium`, Mistral's level for balancing quality against tokens and latency. Writer: `low`. Triage: `low`. `low` still reasons and returns a thinking chunk, so it saves less than a no-thinking mode would.

## Sources

- Context window 1M tokens, on the docs model page and the Hugging Face card. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md), [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B).
- Max output: no Mistral page read this run states one; the reasoning page states no token limit for this model and the Hugging Face card shows only example `max_completion_tokens` values. Source: [Reasoning](https://docs.mistral.ai/studio-api/conversations/reasoning).
- Parameters 1050B total and 52B active on the docs page; the Hugging Face card says about 1T total and about 52B active, 49B per token without embedding and output layers, with a Pixtral-style vision encoder. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md), [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B).
- Inputs text and image; features structured outputs, function calling, document QnA, prefix, chat completions, batching, agents and conversations, built-in connectors. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md).
- Reasoning: always on; `reasoning_effort` accepts `low`, `medium` and `high`, default `high` when omitted; `none`, `minimal`, `xhigh` and `max` are refused and are not aliases; `low` replaces the preview's `none` and still returns a thinking chunk and uses reasoning tokens. Source: [Reasoning](https://docs.mistral.ai/studio-api/conversations/reasoning).
- Recommended sampling temperature 1.0 and top_p 0.95 at every reasoning level. Source: [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B).
- `vibe` uses Mistral Large 4 by default and lists it as `mistral-large-4-0`, "Flagship reasoning and code"; the page names no thinking-level setting. Source: [Vibe configuration](https://docs.mistral.ai/mistral-vibe/terminal/configuration).
- Prices per million tokens: input $0.7, cached input $0.07, output $2.1, no sale price shown. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md).
- The pricing page gives "Mistral Large" at $0.5 in and $1.5 out without naming Large 4, and a 50% batch discount and up to 90% cached-input reduction as general rules; it names no long-context surcharge. The model page's $0.7 and $2.1 are the ones this note uses. Source: [Mistral pricing](https://mistral.ai/pricing).
- Knowledge cutoff: not stated on the docs model page, the Hugging Face card or either launch post. Source: [Mistral Large 4](https://docs.mistral.ai/models/mistral-large-4-0.md).
- Licence: Mistral Ecosystem Open-Weight License, a modified MIT licence allowing use, modification, fine-tuning and commercial use; a Model-as-a-Service offering needs a separate commercial licence. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [LICENSE](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B/blob/main/LICENSE).
- Release: "Introducing Mistral Large 4" 2026-10-06, public preview; "Le Chonk: Built for Coders, Trusted by Defenders." 2026-10-29, open weights. Source: [Mistral AI news](https://mistral.ai/news), [Mistral changelog](https://docs.mistral.ai/resources/changelogs).
- Terminal-Bench 4.0 41%, up 13 points from the preview's 28%, with 30% fewer output tokens; harness and reasoning level not given. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- Artificial Analysis Coding Agent Index 48%, "effectively tied" with GLM-5.3 at 47% fewer tokens per task; reasoning level not given in the text. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- FrontierCode 2.0 19.7%, first in Mistral's chart of open-weight models; conditions not given. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- Surge Code blind pairwise win rate against GLM-5.3 64%, Kimi K3 64%, DeepSeek V4.1 Flash 56%, Claude Opus 5.5 22%, pairing read from the chart's value order. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- FinWorkBench 73.3%, up from 67.4% in preview; BrowseComp 84.5%, from 75.0% at an early SFT checkpoint. Source: [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/)
- Artificial Analysis Intelligence Index v5 26; terminal-bench-science 4.3; vals-ai finance_agent overall 61.72; reasoning level and harness not given. Source: [Mistral-Large-4-1T-A52B](https://huggingface.co/mistralai/Mistral-Large-4-1T-A52B).
- Preview figures, no harness or reasoning level given: DeepSWE v1.1 61.7%, SWE-Atlas-QnA 59.4%, Terminal-Bench 4 28.3%, Coding Agent Index 49.8%, AutomationBench 59.9% over 657 workflows, AA-Briefcase 1,393 Elo. Source: [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- Preview Surge AI blind human coding eval on a 1-5 scale 3.74, second of five, behind Claude Opus 5 at 4.22. Source: [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).
- Preview multimodal: Dense 200 visual grounding 42%, against 41% for GPT-6-Astra. Source: [Introducing Mistral Large 4](https://mistral.ai/news/mistral-large-4).

Changes: the review runner runs the second family only on the `mistral` word,
setup's `--second-judge`, as a second judge on each batch of a change with
code, per *Judging* in `skills/review.md`, and as a finder only where a config
sets `finder.second` true. Since it confirmed 5 of the 10 findings the Claude
judges refuted, on one run each, its verdict replaces none of the first
judge's, and a disagreement goes to a third judge on the first judge's model.
Re-measure when a new second-family model is set.
