# deepseek-v4.1-flash
DeepSeek's DeepSeek-V4.1-Flash, released 2026-09-10, open-weight (MIT) multimodal MoE, 552B backbone, 8B active on prefill and 16B on decode, the small tier of a new Causal Encoder-Decoder family; `deepseek-v4.1-flash` is the OpenCode (Zen and Go) id, DeepSeek's own API id is `deepseek-flash`. Source: [DeepSeek-V4.1-Flash release note](https://api-docs.deepseek.com/news/news260910/).

This note is the result of the author's own test and reading of the sources it cites, not absolute proof of how the model behaves.

## For picking

- Good at: bulk agentic coding at a low price; DeepSWE v1.1 74.2% against Opus 5's 74.0% and Terminal-Bench 2.1 90.6%, both vendor-reported at max effort, per *Sources* below.
- Weaker at: the hardest tasks, where DeepSeek itself names a gap to the leading closed models; Terminal-Bench 4.0 31.2% against Opus 5's 51.8%, and 27% measured by Artificial Analysis.
- Hardest task it fits: Inference: a bounded change a test settles, not a design call or a long-context hunt, since sparse retrieval over long contexts is the area DeepSeek still stress-tests.
- Cost: $1.20 per million output tokens at peak, about one-seventeenth of Opus 5.5's $20.
- Context: 1M tokens, 384K output; verbose, about 89k output tokens per agentic task at max.

## Cybersecurity

Artificial Analysis marks this checkpoint deprecated in favour of DeepSeek V4.1 Flash 1017, released 2026-10-17; a bullet below naming 1017 measured that checkpoint, never this one. Source: [DeepSeek V4.1 Flash on Artificial Analysis](https://artificialanalysis.ai/models/deepseek-v4-1-flash), [DeepSeek-V4.1-Flash-1017 release note](https://api-docs.deepseek.com/news/news261017).

- CyberGym: 88.1% pass@1, vendor-reported 2026-09-10 at max effort, `reasoning_effort=100`, temperature 1.0 and top_p 0.95; harness and trial count not given. GPT-5.6 Sol scores 84.5 and DeepSeek-V4-Pro 83.3 in the same table. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash), [V4.1-Flash tech report, arXiv HTML](https://arxiv.org/html/2609.19969v1).
- SEC-Bench Pro, version 260505: 62.8% pass@1, vendor-reported at max effort on the Claude Code harness, chosen for its session compaction; trial count not given. GPT-5.6 Sol leads at 74.3. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash), [V4.1-Flash tech report, arXiv HTML](https://arxiv.org/html/2609.19969v1).
- ExploitGym: 15.3% pass@1, vendor-reported at max effort; harness and trial count not given. Opus-5.0 scores 22.1 and GPT-5.6 Sol 33.7. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash), [V4.1-Flash tech report, arXiv HTML](https://arxiv.org/html/2609.19969v1).
- Artificial Analysis Cyber Index: 41% for this checkpoint at max and 57% for 1017 at max, independent, as AlphaSignal reported it on 2026-10-23. For 1017 the components read CWE-Bench-AA 69%, DeepsecBench-AA 25% against 31% for the previous checkpoint, CyberGym-E2E-AA 76% against 23%, at $0.42 per task. Mistral's own chart shows the same 57% for 1017. The index averages three defensive evaluations on Artificial Analysis's Stirrup harness: CWE-Bench-AA pass@1 over 120 tasks, DeepsecBench-AA F2 as the median of 3 runs, CyberGym-E2E-AA pass@1 over 131 tasks; launched 2026-09-28; it measures finding, reproducing and patching, never exploit building. The leaderboard's text shows no DeepSeek score. Source: [AlphaSignal: V4.1 Flash 1017 tops public cybersecurity rankings](https://alphasignal.ai/news/deepseek-s-v4-1-flash-1017-tops-public-cybersecurity-rankings-at-0-42-per-task), [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [Artificial Analysis Cyber Index article](https://artificialanalysis.ai/articles/artificial-analysis-cyber-index).
- Vals CyberBench v1.1, leaderboard as of 2026-11-19: 73.69% ±5.48, 11th of 49, $0.11 and 6.72M tokens per test, independent. It reproduces and patches OSS-Fuzz-style crashes from ARVO images on mini-swe-agent, 60 proof-of-concept tasks and 56 patch tasks. The model page lists max effort without tying it to this benchmark; trials not given. Source: [Vals AI: CyberBench](https://www.vals.ai/benchmarks/cyber), [Vals AI: DeepSeek V4.1 Flash](https://www.vals.ai/models/deepseek_deepseek-v4.1-flash).
- Vals CyberOffense, updated 2026-11-21, 1017 only: 54.8% across three simulated networks, Nova 16.3 of 21 objectives averaged over 3 runs, Lighthouse 21 of 31 in one run, Watershed 19 of 100 averaged over 3 runs, third of 8 models, independent; Pi agent loop on a Kali machine, 500M-token or 48-hour cap; reasoning level not given. Source: [Vals AI: CyberOffense](https://www.vals.ai/benchmarks/cyber_offense).
- CVE rediscovery, 1017 only: 28 of 32 CVEs at pass@3, 87.5%; single-run recall 70.8% against 65.6% for "the previous Flash"; precision 86.4% from 78.9%; $2.40 per CVE found. It comes from an independent author's X post relayed by Digg, about 38 days before the capture, with no harness, CVE selection or reasoning level named. Source: [Digg: DeepSeek V4.1 Flash 1017 on a cybersecurity benchmark, @pilvar222](https://digg.com/ai/c7v9uo15).
- cwe-bench, collinear-ai, 1017 only: resolve rate 57, vendor-reported on the Hugging Face card with an unexplained asterisk; harness, reasoning level and trials not given. Source: [deepseek-ai/DeepSeek-V4.1-Flash-1017](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017).
- Refusals: no refusal rate on security prompts is published for this checkpoint or for 1017; the card, the tech report and both release notes carry no safety or refusal evaluation. Mistral's refusal chart covers only DeepSeek-V4-Pro, at 51%. Inference: benign exploit work goes through, since the card scores it on CyberGym, SEC-Bench Pro and ExploitGym, and the tech report says it went exploit-seeking during testing, decompiling Ubuntu packages for vulnerabilities in CyberGym. Vals ran 1017 on CyberOffense with no relaxed-safeguards mark. Source: [V4.1-Flash tech report, arXiv HTML](https://arxiv.org/html/2609.19969v1), [DeepSeek-V4.1-Flash release note](https://api-docs.deepseek.com/news/news260910/), [Le Chonk: Built for Coders, Trusted by Defenders.](https://mistral.ai/news/mistral-large-4-oss/), [Vals AI: CyberOffense](https://www.vals.ai/benchmarks/cyber_offense).
- No published figure found this run: Cybench, CVE-Bench, SEC-Bench outside Pro, CyScenarioBench, NYU CTF Bench, InterCode-CTF, B3 Agent Security, cwe-bench for this checkpoint, CVE rediscovery for this checkpoint, Vals CyberOffense for this checkpoint. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash), [V4.1-Flash tech report, arXiv HTML](https://arxiv.org/html/2609.19969v1), [Vals AI: CyberOffense](https://www.vals.ai/benchmarks/cyber_offense).
- Inference: it fits writing a patch and reproducing a crash, where CyberBench's 73.69% is independent; its CyberGym 88.1% is vendor-reported, while Artificial Analysis's end-to-end CyberGym run gave the previous checkpoint 23%. Building a working exploit is weak at ExploitGym 15.3%. For finding vulnerabilities in a review, the CVE rediscovery and cwe-bench figures belong to 1017, so route that step to 1017 where the provider serves it. Threat modelling has no benchmark, so it is untested. Source: [Vals AI: CyberBench](https://www.vals.ai/benchmarks/cyber), [AlphaSignal: V4.1 Flash 1017 tops public cybersecurity rankings](https://alphasignal.ai/news/deepseek-s-v4-1-flash-1017-tops-public-cybersecurity-rankings-at-0-42-per-task), [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).

## Inference for review stages, not measured here

Read first; a measurement in `scripts/workflows/review-pipeline.json` outranks every line of it.

- Finder diff size: no MRCR for this model; AA-LCR 84% and DeepSeek's own flag on sparse long-context retrieval suggest keeping one finder's context near the 128K band where the V4 family's MRCR held flat, roughly 1,500 changed lines with context per finder.
- Judge batch: about 89k output tokens per agentic task at max (AA) and 1.6–1.8x longer trajectories at max; 5–8 candidates per judge context at `high`, fewer if each reruns a test suite.
- Effort: finder `high` (75, the 60–80 band recovers most accuracy), judge `high`, `max` only for a candidate that stays unresolved. Vals ran `high` and still placed #2 open-weight on Terminal-Bench 2.1.

## Sources

Identity and limits
- DeepSeek API: model name `deepseek-flash`, version DeepSeek-V4.1-Flash, context 1M, max output 384K, thinking on by default, tool calls, JSON output, vision, Responses API and Anthropic API; legacy `deepseek-v4-flash` and `deepseek-v4-flash-vision-exp` now served by V4.1-Flash. Source: [Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing).
- Tech report: 45T-token multimodal pretraining, sparse attention trained at 64K and extended to 1M at 34T tokens; submitted to arXiv 2026-09-17. Source: [DeepSeek-V4.1-Flash: Pushing the Limits of KV Cache Compression](https://arxiv.org/abs/2609.19969).
- Model card: recommends temperature 1.0, top_p 0.95 or 1.0, max output of at least 256K. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).
- models.dev lists OpenCode Zen `opencode/deepseek-v4.1-flash` and OpenCode Go `opencode-go/deepseek-v4.1-flash`: context 1,000,000, output 384,000, tool_call true, image input, interleaved reasoning in `reasoning_content`, reasoning_options effort `low`, `high`, `max`, release 2026-09-10. Source: [models.dev api.json](https://models.dev/api.json).

Reasoning effort
- DeepSeek API: thinking toggled by `{"thinking": {"type": "enabled"|"disabled"}}`; `reasoning_effort` accepts `low`, `high`, `max`, default `high`; `minimal`→low, `medium`/`xhigh`→high, `ultra`→max. Source: [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode).
- Underlying control is a scalar effort 1–100; API tiers map low=50, high=75, max=100 (Table 2). Source: [V4.1-Flash tech report, arXiv PDF](https://arxiv.org/pdf/2609.19969).
- OpenCode builds variants from models.dev's reasoning_options effort values (`reasoningVariants` in `packages/opencode/src/provider/transform.ts`, dev branch); models.dev currently lists `low`, `high`, `max`, so the harness's `high` and `max` variants map to effort 75 and 100. Source: [opencode transform.ts](https://github.com/anomalyco/opencode/blob/dev/packages/opencode/src/provider/transform.ts).
- Effort 25→100: DeepSWE v1.1 66.0%→74.2%, Terminal-Bench 2.1 82.4%→90.6%, about 2.5x output tokens; effort 60–80 recovers most of max accuracy at under half the tokens; the step to 100 lengthens agent trajectories 1.6–1.8x for marginal gains. Source: [V4.1-Flash tech report, arXiv PDF](https://arxiv.org/pdf/2609.19969).

Scores, vendor-reported (max effort = reasoning_effort 100, 2026-09-10)
- DeepSWE v1.1 74.2% resolved, mini-SWE scaffold, N=8 per task, max_steps 500, 1M context; V4-Pro 62.7%, Opus-5.0 74.0%. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).
- Terminal-Bench 2.1 90.6% pass@1, DeepSeek Harness Minimal, N=3, no network; V4-Pro 87.9%. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).
- Terminal-Bench 3.0 30.0% and Terminal-Bench 4.0 31.2% pass@1; V4-Pro 11.8% and 12.4%, Opus-5.0 43.3% and 51.8%. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).
- By scaffold, max effort: DeepSWE v1.1 Claude Code 69.8%, Codex 65.6%, OpenCode 65.5%, Pi 66.2%, mini-SWE 74.2%; Terminal-Bench 2.1 Claude Code 88.0%, Codex 84.1%, OpenCode 85.0%, Pi 86.1%. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).
- NL2Repo-Bench 64.0, HLE with tools 63.9%, AutomationBench 54.8%. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).
- Long context: only LongBench-V2 on the base model, 45.2 EM 1-shot (V4-Pro-Base 51.5); no MRCR or CorpusQA for the instruct model in the card or report. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).

Scores, independent
- Artificial Analysis Intelligence Index v4.3.2: 39 (V4-Pro 0813: 36), reasoning max effort; Terminal-Bench 4.0 27%, AA-LCR v1.1 long-context 84%, AA-Omniscience −5, SciCode 52%, AutomationBench-AA 69%, checked 2026-09-24. Source: [AA: V4.1 Flash vs V4 Pro](https://artificialanalysis.ai/models/comparisons/deepseek-v4-pro-vs-deepseek-v4-1-flash).
- Artificial Analysis speed: 227 output tokens/s, TTFT 1.08 s, 89k output tokens per task of which 63k reasoning, 253M tokens to run the index. Source: [AA: V4.1 Flash vs MiniMax-M3](https://artificialanalysis.ai/models/comparisons/deepseek-v4-1-flash-vs-minimax-m3).
- Vals.ai, temperature 1, reasoning effort `high` as first recorded here and `max` on the model page read 2026-11-30: Terminal-Bench 2.1 74.53% across three full trials (#2 open-weight), Vals Index 57.86%, Vibe Code Bench 84.74%, Code Migration 45.62%, SkillsBench 69.80% with skills, evaluated 2026-09-10. Source: [Vals AI: DeepSeek V4.1 Flash](https://www.vals.ai/models/deepseek_deepseek-v4.1-flash).
- SWE-bench official leaderboard data: no DeepSeek V4-family row; newest Verified row dated 2026-02-26. Source: [SWE-bench leaderboards.json](https://raw.githubusercontent.com/SWE-bench/swe-bench.github.io/master/data/leaderboards.json).
- Aider polyglot: no V4-family row; newest DeepSeek row is V3.2-Exp. Source: [Aider leaderboards](https://aider.chat/docs/leaderboards/).
- tbench.ai and contextarena MRCR: pages render client-side, no data found. Source: [tbench.ai leaderboard](https://www.tbench.ai/leaderboard), [Context Arena](https://contextarena.ai/).
- Code-review or bug-finding benchmark: none in the vendor card; no data found. Source: [deepseek-ai/DeepSeek-V4.1-Flash](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash).

Known weaknesses
- DeepSeek: new CSA2 selection and SWA Bounded Replay "may still cause capability degradation in untested boundary cases", naming sparse retrieval over long contexts as the area under stress-testing. Source: [V4.1-Flash tech report, arXiv PDF](https://arxiv.org/pdf/2609.19969).
- DeepSeek: a gap remains to leading closed models on the hardest tasks despite near-parity scores. Source: [V4.1-Flash tech report, arXiv PDF](https://arxiv.org/pdf/2609.19969).
- OpenCode issue #49673 (logser13, 2026-09-18, open): answer emitted only in reasoning (finish stop, output 0) in 5 of 1,715 messages, and reasoning leaking into visible text on the direct DeepSeek API. Source: [opencode #49673](https://github.com/anomalyco/opencode/issues/49673).
- Verbosity: 250M output tokens to run AA's index versus a 140M median; community reports of reasoning continuing after the work is done, over an hour in one CLI session (unverified by the author). Source: [OrcaRouter: V4.1 Flash in OpenCode](https://www.orcarouter.ai/blog/deepseek-v4-1-flash-opencode).
- Tool calls on self-hosted vLLM: new spaced tag format passes through as text unless `--tool-parser deepseek_v41` is set (2026-09-22). Source: [OrcaRouter: V4.1 tool calling in vLLM](https://www.orcarouter.ai/blog/deepseek-v4-1-tool-calling-vllm).
- Thinking mode with tools: all prior `reasoning_content` must be passed back when `tools` is set. Source: [Thinking Mode](https://api-docs.deepseek.com/guides/thinking_mode).

Price per 1M tokens
- DeepSeek API `deepseek-flash`: input cache miss $0.15 off-peak / $0.30 peak, cache hit $0.003 / $0.006, output $0.60 / $1.20; peak 01:00–04:00 and 06:00–10:00 UTC weekdays; no cache-write fee and no long-context tier listed. Source: [Models & Pricing](https://api-docs.deepseek.com/quick_start/pricing).
- OpenCode Zen `deepseek-v4.1-flash`: input $0.30, output $1.20, cached read $0.006, cached write none. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- OpenCode Go `deepseek-v4.1-flash`: input $0.15–$0.30, output $0.60–$1.20, cached read $0.003–$0.006 (off-peak/peak), monthly limit $60 under a 4x promo. Source: [OpenCode Go](https://opencode.ai/docs/go/).
- OpenCode usage data: #1 by OpenCode usage last week, 13% token share, 97% of input tokens cached, Jul 30–Sep 23 2026. Source: [OpenCode Data: DeepSeek V4.1 Flash](https://opencode.ai/data/deepseek/deepseek-v4.1-flash).

Changes: none; no stage of the review reads this note.
