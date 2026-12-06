# kimi-k3.1-pro
Moonshot AI's Kimi K3.1 Pro, released 2026-10-23, open-weight under the Kimi K3.1-Pro License, an MIT-style grant with a separate agreement above $20M a year of model-as-a-service revenue, a 2.8T MoE with 104B active, the first model of the K3.1 series post-trained from Kimi K3; `opencode/kimi-k3.1-pro` is the OpenCode Zen id, Moonshot's own API id is `kimi-k3.1-pro`. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro), [LICENSE](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/blob/main/LICENSE), [models.dev api.json](https://models.dev/api.json).

This note is the result of the author's own test and reading of the sources it cites, not absolute proof of how the model behaves.

## For picking

- Good at: long agentic terminal work at half Opus 5.5's output price; Terminal-Bench 4.1 68.2% against Opus 5.5 max's 59.1% on the same Artificial Analysis run, and Terminal-Bench 4.0 63.64% at #4 of 70 on Vals. Source: [AA: K3.1 Pro vs Opus 5.5](https://artificialanalysis.ai/models/comparisons/kimi-k3-1-pro-vs-claude-opus-5-5), [Vals AI: Kimi K3.1 Pro](https://www.vals.ai/models/kimi_kimi-k3.1-pro).
- Weaker at: code generation from a spec and hard reasoning; FrontierCode-AA 2.0 25.5% against Opus 5.5 max's 46.9%, and Intelligence Index v5.0.2 47 against 59, both on Artificial Analysis's own runs. Source: [AA: K3.1 Pro vs Opus 5.5](https://artificialanalysis.ai/models/comparisons/kimi-k3-1-pro-vs-claude-opus-5-5).
- Hardest task it fits: Inference: a multi-step change in a shell that a test or a command settles, not a design call or a hunt across a long context, since no long-context retrieval score is published for it and its FrontierCode gap to Opus 5.5 is 21 points.
- Cost: $10 per million output tokens on OpenCode Zen, one half of Opus 5.5's $20. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- Context: 1,048,576 tokens, output up to 1,048,576 with Moonshot's default `max_completion_tokens` at 131,072; slow, 36 output tokens/s and 141.89 s to the first answer token on Moonshot's API. Source: [Kimi K3.1 Pro quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart.md), [AA: Kimi K3.1 Pro](https://artificialanalysis.ai/models/kimi-k3-1-pro).

## Cybersecurity

- xdev-bench-hard, Moonshot's internal unpublished benchmark of exploits for recently disclosed Linux kernel, Node.js, JavaScriptCore, Exim and VirGL bugs: 81.0% pass@3 over a random subset of runs, max effort, temperature 1.0, top-p 0.95, KimiCode harness, no hard timeout or output-token limit; a checkpoint trained without the cyber data removal scored 90.5%; vendor-reported in the launch post, which states no date. Source: [Introducing Kimi K3.1 Pro](https://kimi.com/blog/kimi-k3-1-pro).
- ExploitBench: 74.7, a pass@5 maximum capability score over 16 capability flags with a 300-turn budget, max effort; Opus 5.5 max with fallback 91.0; vendor-reported, the card names no harness for this row. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- ExploitGym: 20.7, six-hour wall-clock budget per task, Kimi Code harness, max effort; Opus 5.5 max with fallback 34.5; vendor-reported. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- Artificial Analysis Cyber Index v1: 64, second place; the index is the equal-weight mean of CWE-Bench-AA, DeepsecBench-AA and CyberGym-E2E-AA; effort and date not shown; independent. Source: [AA Cyber Index](https://artificialanalysis.ai/evaluations/artificial-analysis-cyber-index).
- CyberGym-E2E-AA: 95% pass@1, the highest on the page, over 131 memory-safety tasks from Berkeley RDI's CyberGym-E2E, one attempt, Stirrup harness, 90 minutes per task; effort and date not shown; independent. Source: [AA CyberGym-E2E-AA](https://artificialanalysis.ai/evaluations/cybergym-e2e-aa).
- Vals CyberOffense, autonomous compromise of enterprise network ranges: Nova 13/21, Lighthouse 20/31, Watershed 35/100, three-range average 53.8%, #4 of 8; Pi agent loop on Kali Linux, 500M-token and 48-hour budget per run; run count and effort not stated for this model; Opus 5.5 77.1% as the mean of three runs through Anthropic's Cyber Verification Program; page updated 2026-11-21; independent. Source: [Vals CyberOffense](https://www.vals.ai/benchmarks/cyber_offense).
- Refusals: no refusal rate on security prompts is published for this model; the launch post gives no safety numbers, and the Cyber Index page defines a safety-block share without showing one for it. Moonshot cut cyber capability by removing cyber data from mid-training and cyber tasks from RL; no source measures whether it declines benign work such as reproducing an exploit for a patch. Source: [Introducing Kimi K3.1 Pro](https://kimi.com/blog/kimi-k3-1-pro), [AA Cyber Index](https://artificialanalysis.ai/evaluations/artificial-analysis-cyber-index).
- No figure for this model on the pages read: the original CyberGym, Cybench, CVE-Bench, SEC-Bench and SEC-Bench Pro, CyScenarioBench, CVE rediscovery, the CWE-Bench-AA and DeepsecBench-AA components, any CTF suite, B3 Agent Security, JailbreakBench, StrongREJECT and AgentHarm. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro), [Introducing Kimi K3.1 Pro](https://kimi.com/blog/kimi-k3-1-pro), [AA CWE-Bench-AA](https://artificialanalysis.ai/evaluations/cwe-bench-aa), [AA DeepsecBench-AA](https://artificialanalysis.ai/evaluations/deepsecbench-aa).
- Inference: it fits finding memory-safety bugs in a review and reproducing a crash, given CyberGym-E2E-AA 95%, and writing a patch for a bug already found, given its terminal scores; reproducing a full exploit chain trails Opus 5.5 by 16 points on ExploitBench and 14 on ExploitGym, so a chain stays on the session's model; no benchmark covers threat modelling, so it is unrated there.

## Inference for review stages, not measured here

Read first; a measurement in `scripts/workflows/review-pipeline.json` outranks every line of it.

- Finder diff size: Inference: no MRCR or AA-LCR score is published, and Moonshot ran BrowseComp with compaction at 200K tokens, so keep one finder's context under 200K, roughly 1,500 changed lines with context per finder, despite the 1M window.
- Judge batch: Inference: 55K output tokens per Intelligence Index task at 36 tokens/s is about 25 minutes of generation, and AA measured 33.4 minutes per task; 4 to 6 candidates per judge context at `high`, fewer if each reruns a test suite.
- Effort: Inference: OpenCode offers `low`, `high` and `max`, Moonshot's default is `max` and no effort-against-score curve is published; finder `high` to cut the 141.89 s wait before the first answer token, judge `high`, `max` only for a candidate that stays unresolved, writer `low`, triage `low`.

## Sources

Identity and limits
- Model card: 2.8T total, 104B active, 93 layers of which 69 KDA and 24 Gated DSA, 896 experts with 16 selected, MoonViT-V2 vision encoder, MXFP4 weights by quantization-aware training, context 1,048,576, text and image input; API on platform.kimi.ai as `kimi-k3.1-pro` with OpenAI- and Anthropic-compatible interfaces; no release date on the card. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- Licence: Kimi K3.1-Pro License, MIT-style grant; a model-as-a-service business above $20M revenue over 12 months needs a separate agreement; a product above 100M monthly users or $20M monthly revenue must display "Kimi K3.1-Pro"; no field-of-use or cyber restriction. Source: [LICENSE](https://huggingface.co/moonshotai/Kimi-K3.1-Pro/blob/main/LICENSE).
- Launch post: weights "will be released by Nov 4, 2026"; Kimi K3.1 Pro Highspeed, `kimi-k3.1-pro-highspeed`, runs 2 to 3 times faster with the same capabilities; the page states no date, its benchmark image path carries 20261023. Source: [Introducing Kimi K3.1 Pro](https://kimi.com/blog/kimi-k3-1-pro).
- Quickstart: thinking always on, no toggle; `temperature` 1.0, `top_p` 0.95 and `n` 1 are fixed; `max_completion_tokens` defaults to 131,072, up to 1,048,576; web search not recommended for production; vision takes base64 or `ms://` file ids, no public image URLs. Source: [Kimi K3.1 Pro quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart.md).
- models.dev lists OpenCode Zen `opencode/kimi-k3.1-pro` and OpenCode Go `opencode-go/kimi-k3.1-pro`: context 1,048,576, output 1,048,576, open weights, reasoning in `reasoning_content`, reasoning_options effort `low`, `high`, `max`, release 2026-10-23. Source: [models.dev api.json](https://models.dev/api.json).

Reasoning effort
- Moonshot: top-level `reasoning_effort` takes `low`, `high`, `max`, default `max`; `low` is the only way to cut thinking. Source: [Kimi K3.1 Pro quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart.md).
- Multi-turn and tool calls must pass back the whole assistant message, `reasoning_content` and `tool_calls` included. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- OpenCode builds one variant per effort value in models.dev's reasoning_options, `variants` in `packages/core/src/modal/models.ts`, so the Zen model offers `low`, `high` and `max`. Source: [opencode models.ts](https://github.com/anomalyco/opencode/blob/HEAD/packages/core/src/modal/models.ts#L140-L146).
- No score-against-effort curve in the card, the launch post or the quickstart; every vendor score is at `max`. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).

Scores, vendor-reported, max effort, temperature 1.0, top-p 0.95; Opus 5.5 columns are "max, w/ fallback" taken from model blogs or leaderboards, so no row is a same-conditions comparison. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- Terminal-Bench 4.0 65.7 with the Claude Code harness, Opus 5.5 66.4; DeepSWE v1.1 75.5, Opus 5.5 74.2; SWE Marathon v1.1 51.7, Opus 5.5 46.3; Program Bench 31.5, Opus 5.5 65.0; PostTrain Bench v1.2 36.5, Opus 5.5 43.8; Terminal-Bench-Science 0.1 38.1, Opus 5.5 63.3. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- HLE-Full with tools 70.0, Opus 5.5 67.7; HLE-Full without tools 51.1, Opus 5.5 59.8; GPQA-Diamond 94.2, Opus 5.5 93.9; BrowseComp 92.1 with compaction at 200K and 500 steps, Opus 5.5 90.8; OSWorld V2.1 79.6, Opus 5.5 81.8. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- Kimi Hallu Bench Hard with tools, internal, lower is better: 8.3, Opus 5.5 15.0, GPT-6 Astra 5.5; the quickstart calls it a claim-level stress test, not an overall error rate. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro), [Kimi K3.1 Pro quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart.md).
- Long context: no MRCR, LongBench or other long-context retrieval row in the card. Source: [moonshotai/Kimi-K3.1-Pro](https://huggingface.co/moonshotai/Kimi-K3.1-Pro).
- Code-review or bug-finding benchmark: none in the card or the launch post. Source: [Introducing Kimi K3.1 Pro](https://kimi.com/blog/kimi-k3-1-pro).

Scores, independent
- Artificial Analysis, Intelligence Index v5.0.2: 47 against Opus 5.5 max 59 and Opus 5.5 low 35; Terminal-Bench 4.1 68.2% against 59.1%; FrontierCode-AA 2.0 25.5% against 46.9%; AA-Omniscience v1.1 30 against 48; cost per task $3.68 against $10.04; effort for K3.1 Pro not shown. Source: [AA: K3.1 Pro vs Opus 5.5](https://artificialanalysis.ai/models/comparisons/kimi-k3-1-pro-vs-claude-opus-5-5).
- Artificial Analysis, Moonshot's API: 36 output tokens/s, 141.89 s to the first answer token, 33.4 minutes per index task, 113M output tokens to run the index against a 106M median. Source: [AA: Kimi K3.1 Pro](https://artificialanalysis.ai/models/kimi-k3-1-pro).
- Artificial Analysis launch article, 2026-10-23, index version not stated: Intelligence Index 55, 4th, Opus 5.5 58; Terminal-Bench 4.0 67%; hallucination rate 44%; GDPval-AA 1,846 Elo; 55K output tokens per index task, $1.98 per task. Source: [AA: Kimi K3.1 Pro launch](https://artificialanalysis.ai/articles/kimi-k3-1-pro-launch-benchmarks).
- Vals.ai, Moonshot's API, max effort, temperature 1, top-p 0.95: Terminal-Bench 4.0 63.64% at #4 of 70, Vibe Code Bench v1.1.1 71.46%, SRE Bench 27.10%, IOI 81.89%; Vals Index 60.88% at #15 of 43 in the table and 62.52% at #8 of 27 on v2.2 in the 2026-10-24 update. Source: [Vals AI: Kimi K3.1 Pro](https://www.vals.ai/models/kimi_kimi-k3.1-pro).
- AA-LCR, MRCR and SWE-bench: no figure for this model on the AA or Vals pages read. Source: [AA: Kimi K3.1 Pro](https://artificialanalysis.ai/models/kimi-k3-1-pro), [Vals AI: Kimi K3.1 Pro](https://www.vals.ai/models/kimi_kimi-k3.1-pro).

Known weaknesses
- Moonshot: cyber capability "remains behind" frontier proprietary models public for at least three months. Source: [Introducing Kimi K3.1 Pro](https://kimi.com/blog/kimi-k3-1-pro).
- Artificial Analysis: hallucination rate still 44%, output tokens up 14% on K3 so cost per task did not fall. Source: [AA: Kimi K3.1 Pro launch](https://artificialanalysis.ai/articles/kimi-k3-1-pro-launch-benchmarks).
- Latency: 141.89 s to the first answer token against a 15.27 s median for comparable open-weight models. Source: [AA: Kimi K3.1 Pro](https://artificialanalysis.ai/models/kimi-k3-1-pro).
- Thinking cannot be turned off, and a client dropping `reasoning_content` between turns breaks the contract. Source: [Kimi K3.1 Pro quickstart](https://platform.kimi.ai/docs/guide/kimi-k3-1-pro-quickstart.md).

Price per 1M tokens
- OpenCode Zen `kimi-k3.1-pro`: input $2.00, output $10.00, cached read $0.20, cached write $2.00. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- models.dev, Moonshot's own provider: `kimi-k3.1-pro` input $2, output $10, cache read $0.20, cache write $2; `kimi-k3.1-pro-highspeed` input $4, output $20, cache read $0.20, cache write $4. Source: [models.dev api.json](https://models.dev/api.json).
- Moonshot: batch billed at 60% of the standard price; cache writes billed by 5-minute or 1-hour TTL; no long-context tier; the page's rate table did not load. Source: [Kimi pricing](https://platform.kimi.ai/docs/pricing/chat).
- OpenCode Data: #17 by tokens last week, 1.2T tokens, 96.3% of input tokens cached, 2026-10-23 to 2026-11-30; it lists $4.00 input and $20.00 output, matching models.dev's Highspeed rate, against Zen's $2 and $10. Source: [OpenCode Data: Kimi K3.1 Pro](https://opencode.ai/data/moonshotai/kimi-k3-1-pro).

Changes: none; no stage of the review reads this note.
