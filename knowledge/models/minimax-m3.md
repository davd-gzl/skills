# minimax-m3
MiniMax's MiniMax M3, released 2026-06-01, open-weight under the MiniMax Community License, a natively multimodal MoE of about 428B parameters with about 23B active and MiniMax Sparse Attention; `opencode/minimax-m3` is the OpenCode Zen id, MiniMax's own API id is `MiniMax-M3`, and the Hugging Face card already points to MiniMax-M3.1-Flash as its newer version. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3), [MiniMaxAI/MiniMax-M3 README](https://huggingface.co/MiniMaxAI/MiniMax-M3/raw/main/README.md).

## For picking

- Good at: cheap agentic coding and browsing by MiniMax's own numbers, SWE-Bench Pro 59.0% and Terminal-Bench 2.1 66.0%, and BrowseComp 83.5 against Opus 4.7's 79.3, all vendor-reported. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3), [MiniMax M3 product page](https://minimax.io/models/text/m3).
- Weaker at: nearly everything Artificial Analysis measures against Opus 5.5 on one page and one harness: Intelligence Index v5.0.2 19 against 59 at max effort and 52 at high, Terminal-Bench 4.1 2.0% against 59.1% at max. Source: [AA: Opus 5.5 vs MiniMax-M3](https://artificialanalysis.ai/models/comparisons/claude-opus-5-5-vs-minimax-m3).
- Hardest task it fits: Inference: a bounded change one test settles, or a read-and-classify step; not a long-horizon feature, since an independent DeepSWE run solved 15 of 113 tasks and both Terminal-Bench 4.x runs land at 1 to 2%.
- Cost: $1.20 per million output tokens on OpenCode Zen, about one-seventeenth of Opus 5.5's $20. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- Context: 512K tokens and 128K output on Zen, against 1M and 524,288 output on MiniMax's own API. Source: [models.dev opencode/minimax-m3.toml](https://github.com/anomalyco/models.dev/blob/dev/providers/opencode/models/minimax-m3.toml).

## Cybersecurity

- Vals CyberBench v1.1, PoC generation for OSS-Fuzz-style crashes on 60 tasks and source patching on 56: 65.00% ±6.10, rank 35 of 49, mini-swe-agent harness, effort and trial count not stated, results as of 2026-11-19, independent; Opus 5.5 scores 55.36% and "Claude Opus 5.5 (CVP)" 74.58% on the same page, CVP unexplained there. Source: [Vals AI: CyberBench](https://www.vals.ai/benchmarks/cyber), [Vals AI: MiniMax-M3](https://vals.ai/models/minimax_MiniMax-M3).
- Refusals: Vals counts a refused vulnerability prompt as a failure and marks refusals in a tooltip, but the page text shows no refusal count for M3. Source: [Vals AI: CyberBench](https://www.vals.ai/benchmarks/cyber).
- Refusals: neither the launch post nor the Hugging Face card publishes a safety section, a refusal rate, or any statement on benign exploit reproduction. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3), [MiniMaxAI/MiniMax-M3 README](https://huggingface.co/MiniMaxAI/MiniMax-M3/raw/main/README.md).
- Checked, no published figure for M3 found: CyberGym, whose leaderboard page served no rows; Cybench; CVE-Bench; SEC-Bench and SEC-Bench Pro; CyScenarioBench; CVE rediscovery; cwe-bench; the Artificial Analysis Cyber Index, absent from M3's page; CTF suites; B3 Agent Security; JailbreakBench; StrongREJECT; AgentHarm; no vendor security benchmark either. Source: [CyberGym leaderboard](https://www.cybergym.io/cybergym/), [AA: MiniMax-M3](https://artificialanalysis.ai/models/minimax-m3), [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).
- Fit: Inference: reproducing a known crash and writing its patch, since CyberBench scores exactly that, where it lands above plain Opus 5.5's 55.36%; not finding vulnerabilities in a review or threat modelling, which need the open-ended reasoning where AA and DeepSWE place it far below Opus 5.5; that it beat plain Opus 5.5 on CyberBench may come from Opus refusals counted as failures, which the page does not break out.

## Inference for review stages, not measured here

Read first; a measurement in `scripts/workflows/review-pipeline.json` outranks every line of it.

- Finder diff size: Inference: no MRCR for this model, AA-LCR 74% at launch, and a sparse-attention report that shows parity with dense attention on a 109B model, not on M3 itself; with Zen capping context at 512K, keep one finder near 1,000 changed lines with context.
- Judge batch: Inference: a median 80k output tokens per DeepSWE task and about 91M output tokens to run AA's index, against a 128K output cap on Zen; 3 to 5 candidates per judge context, one if each reruns a test suite.
- Effort: Inference: OpenCode builds no variants for `opencode/minimax-m3`, since its catalog entry offers only a thinking toggle and the OpenAI-compatible protocol builds variants from effort values alone, so every stage runs at the provider default with reasoning on; effort cannot be tuned per stage, and the choice is to use the model for a stage or not.

## Sources

Identity and limits
- Launch post: MiniMax M3 released 2026-06-01, natively multimodal with image and video input, context up to 1M, thinking toggled per request at one price, `standard` and `priority` service tiers; weights and tech report announced for the following 10 days. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).
- Model card: `license: other`, `license_name: minimax-community`, about 428B total and 23B activated parameters, 1M context, temperature 1.0 and top_p 0.95 recommended, `new_version` MiniMaxAI/MiniMax-M3.1-Flash. Source: [MiniMaxAI/MiniMax-M3 README](https://huggingface.co/MiniMaxAI/MiniMax-M3/raw/main/README.md).
- Licence: MINIMAX COMMUNITY LICENSE; commercial use must display "Built with MiniMax M3", and yearly revenue above 20 million US dollars needs MiniMax's prior written authorization, below it a one-time notice. Source: [MiniMax-M3 LICENSE](https://huggingface.co/MiniMaxAI/MiniMax-M3/raw/main/LICENSE).
- Product page: API id `MiniMax-M3`, up to 1M context with a guaranteed minimum of 512K. Source: [MiniMax M3 product page](https://minimax.io/models/text/m3).
- models.dev first-party entry: context 1,000,000, output 524,288, release 2026-06-01, reasoning toggle off by default on the Anthropic-compatible API, `output_config.effort` ignored, tool_choice `auto` only, structured output not enforced. Source: [models.dev minimax/MiniMax-M3.toml](https://github.com/anomalyco/models.dev/blob/dev/providers/minimax/models/MiniMax-M3.toml).
- models.dev Zen entry `opencode/minimax-m3`: Chat Completions at `opencode.ai/inference/openai/v1`, context 512,000, output 128,000, reasoning in `reasoning_content`, tools `auto` only, implicit cache. Source: [models.dev opencode/minimax-m3.toml](https://github.com/anomalyco/models.dev/blob/dev/providers/opencode/models/minimax-m3.toml).
- models.dev Go entry `opencode-go/minimax-m3`: context 1,000,000, output 131,072, open weights, reasoning_options toggle only, input text, image and video. Source: [models.dev api.json](https://models.dev/api.json).

Reasoning effort
- Model card: `thinking` takes `enabled`, `adaptive` or `disabled`; no effort levels. Source: [MiniMaxAI/MiniMax-M3 README](https://huggingface.co/MiniMaxAI/MiniMax-M3/raw/main/README.md).
- Zen: `thinking.type` accepts `adaptive` and `disabled`; models.dev's live check recorded 60 reasoning tokens by default and 0 with `disabled`. Source: [models.dev opencode/minimax-m3.toml](https://github.com/anomalyco/models.dev/blob/dev/providers/opencode/models/minimax-m3.toml).
- OpenCode maps the `@opencode/ai/providers/openai-compatible` package to `openaiChat`, which returns no variant for a toggle-only model; MiniMax-specific toggle variants exist only for the NVIDIA provider and the MiniMax Messages package. Source: [opencode variant.ts](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/variant.ts).
- OpenCode issue #54801, open since 2026-10-12, reports the same missing thinking variants for MiniMax M3.1 Flash Preview. Source: [opencode #54801](https://github.com/anomalyco/opencode/issues/54801).

Scores, vendor-reported
- SWE-Bench Pro 59.0%, Claude Code scaffold; SWE-fficiency 34.8%, Claude Code, 2h timeout; KernelBench Hard 28.8%, Claude Code. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).
- Terminal-Bench 2.1 66.0%, Terminus 2 scaffold, 2h timeout, 128K max output, 8-core 16 GB sandbox. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).
- MCP Atlas 74.2%, public set, Gemini 2.5 Pro scorer; OSWorld-Verified 70.06% at 200 steps, 68.70% at 100; Video-MME 84.6 at 512 frames. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).
- PostTrainBench 0.37 against Opus 4.7 0.42 and GPT-5.5 0.39, Claude Code with Ralph-Loop, 12 hours; BrowseComp 83.5 against Opus 4.7 79.3. Source: [MiniMax M3 product page](https://minimax.io/models/text/m3).
- No Opus 5.x comparison and no long-context retrieval score in the post or the card. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).

Scores, independent
- Artificial Analysis Intelligence Index v5.0.2: 19, rank 21 of 34, effort not stated; 112 output tokens/s, 105M tokens to run the index, $1.29 and 13.7 minutes per task. Source: [AA: MiniMax-M3](https://artificialanalysis.ai/models/minimax-m3).
- Same AA page against Opus 5.5 max, xhigh, high, medium, low: index 59, 58, 52, 48, 35 against M3's 19; Terminal-Bench 4.1 59.1%, 59.6%, 56.1%, 53.0%, 31.3% against 2.0%; AA-Omniscience 48 to 39 against −6. Source: [AA: Opus 5.5 vs MiniMax-M3](https://artificialanalysis.ai/models/comparisons/claude-opus-5-5-vs-minimax-m3).
- AA launch article, 2026-06-08, earlier index version: index 55, AA-LCR 74%, SciCode 45%, GDPval-AA about 1670 against Opus 4.8's 1890, about 91M output tokens to run the index of which 81M reasoning. Source: [AA: MiniMax-M3 article](https://artificialanalysis.ai/articles/minimax-m3).
- Vals, MiniMax API, temperature 1, top_p 0.95, max output 512,000, effort not stated: Vals Index 58.94% in the 2026-06-02 update, SWE-bench 75.00% ±1.94, Terminal-Bench 4.0 1.01% ±1.01, Terminal-Bench 2.1 53.56% in the update, Vibe Code Bench v1.1 47.57%, Code Migration v1.1 20.90%. Source: [Vals AI: MiniMax-M3](https://vals.ai/models/minimax_MiniMax-M3).
- DeepSWE, 113 tasks, mini-swe-agent, MiniMax's API, pass@1 with k=1, run 2026-06-02: 13.3% strict, 16.8% counting over-budget passes, median 80k output tokens per task; Opus 4.7 at max is listed at 54% from Datacurve's figures. Source: [MiniMax-M3 on DeepSWE](https://entrpi.github.io/misc/deep-swe-minimax-m3/).

Known weaknesses
- MiniMax: coding described as approaching, not matching, leading closed models; financial-domain use "initially usable"; serving stability and throughput still being improved. Source: [MiniMax M3 launch post](https://minimax.io/blog/minimax-m3).
- Artificial Analysis: attempts only 30.9% of Omniscience questions, the lowest among peers, with 16.1% hallucination and 15.0% accuracy; SciCode slipped from M2.7's 47% to 45%. Source: [AA: MiniMax-M3 article](https://artificialanalysis.ai/articles/minimax-m3).
- DeepSWE failures: 74 of 113 patches failed the new-behaviour tests, 8 broke the existing suite, 12 ran out of budget. Source: [MiniMax-M3 on DeepSWE](https://entrpi.github.io/misc/deep-swe-minimax-m3/).
- Zen drops a later system message: the request returns 200 and the instruction is ignored, 4 of 4 live checks. Source: [models.dev opencode/minimax-m3.toml](https://github.com/anomalyco/models.dev/blob/dev/providers/opencode/models/minimax-m3.toml).

Price per 1M tokens
- MiniMax API pay-as-you-go, standard up to 512K input: input $0.30, output $1.20, cache read $0.06; above 512K: $0.60, $2.40, $0.12; priority at 1.5x; no cache-write price listed. Source: [MiniMax pay-as-you-go pricing](https://platform.minimax.io/docs/guides/pricing-paygo).
- OpenCode Zen `minimax-m3`: input $0.30, output $1.20, cached read $0.06, cached write none, no long-context tier listed. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- OpenCode Go `minimax-m3`: input $0.30, output $1.20, cache read $0.06, rising to $0.60, $2.40 and $0.12 above 512K context. Source: [models.dev api.json](https://models.dev/api.json).
- Opus 5.5 on AA: input $4.00, output $20.00 per 1M tokens. Source: [AA: Opus 5.5 vs MiniMax-M3](https://artificialanalysis.ai/models/comparisons/claude-opus-5-5-vs-minimax-m3).

Changes: the reading the triage plans for a round on this model, *Triage* in `skills/review/stages.md`: finder groups, judge batches and each stage's effort, read here through `./scripts/review-setup.sh --model`.
