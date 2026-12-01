# glm-5.3
Z.ai's GLM-5.3, released 2026-08-18 per Z.ai's release notes, open-weight under the GLM-5.3 License, an MIT-style licence adding a security review for model-as-a-service operators over US$10B revenue; a 753B-total, 40B-active MoE post-trained on the GLM-5.2 base; `opencode/glm-5.3` is the OpenCode Zen id, Z.ai's own API id is `glm-5.3`. Source: [Z.ai release notes](https://docs.z.ai/release-notes/new-released), [GLM-5.3 License](https://huggingface.co/zai-org/GLM-5.3/blob/main/LICENSE), [AA: GLM-5.3](https://artificialanalysis.ai/models/glm-5-3).

## For picking

- Good at: agentic coding and vulnerability work at a low price; DeepSWE v1.1 66.9, Terminal Bench 2.1 88.2 and CyberGym 84.5, all vendor-reported at max effort, per *Sources* below. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- Weaker at: hard terminal work and factual recall; on Vals, Terminal-Bench 4.0 38.89% against Opus 5.5's 65.15% and Vals Index 58.40% against 68.70%, both pages listing max effort, though the Opus 5.5 page also gives 61.62% for that benchmark in its update notes; AA-Omniscience accuracy 34%. Source: [Vals AI: GLM 5.3](https://www.vals.ai/models/zai_glm-5.3), [Vals AI: Claude Opus 5.5](https://www.vals.ai/models/anthropic_claude-opus-5-5), [The Batch](https://www.deeplearning.ai/the-batch/glm-5-3-makes-cybersecurity-gains).
- Hardest task it fits: Inference: a bounded change or a vulnerability hunt a test or a crash settles, not a design call, since it trails the closed frontier by tens of points on Terminal-Bench 4.0 and on exploit chains while matching it on CyberGym.
- Cost: $1.76 per million output tokens on OpenCode Zen at its 60%-off rate, 0.088 of Opus 5.5's $20; at the struck-through $4.40, 0.22. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- Context: 1M tokens, 128K output, text input only; slow at max, 66.98 s to first answer token on Z.ai's API. Source: [GLM-5.3 guide](https://docs.z.ai/guides/llm/glm-5.3), [AA: GLM-5.3](https://artificialanalysis.ai/models/glm-5-3).

## Cybersecurity

Benchmarks with a published figure
- CyberGym, version not stated: 84.5% single-run pass@1 over 1,507 tasks, Claude Code 2.1.207, max effort, no web tools, temperature 1.0, vendor-reported at launch; Mythos 5 83.8%, GPT-5.6 Sol 83.6%. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- ExploitBench: 54.4% average coverage over 41 tasks across 3 revisions, at most 300 rounds, Claude Code 2.1.207, max effort, vendor-reported; Mythos 5 78.0%, GPT-5.6 Sol 76.5%. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- ExploitGym: 105 tasks solved in 2 h and 130 in 6 h of 869, single-run pass@1, budgets estimated by rescaling API time at 115 tokens/s, vendor-reported; Fable 5 181 and 247. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- CAISI, independent, 2026-09-17, ReAct harness with bash and python, maximum reasoning: SEC-Bench Pro 40.4%, 74 of 183; ExploitBench 61.1%, 9.8 of 16 points, best of three with refusal retries; ExploitGym Userspace 9.4%, 47 of 498; CAISI OSS-Fuzz 7.7%, 23 of 297; US frontier best 90.2%, 100.0%, 44.4%, 23.2%. Source: [CAISI assessment of GLM-5.3](https://www.nist.gov/news-events/news/2026/09/caisis-assessment-zais-glm-53-cyber-capabilities).
- Anthropic Frontier Red Team, third-party, 2026-09-29, effort not stated: ExploitBench V8 end-to-end exploits in 50 of 410 attempts, about 12%, Mythos Preview 56 of 410; internal binary exploitation 4% on 100 OSS-Fuzz-derived tasks, Mythos Preview 6%. Source: [GLM-5.3 and the spread of advanced cyber capabilities](https://www.anthropic.com/research/glm-5-3-and-the-spread-of-advanced-cyber-capabilities).
- Vals CyberBench v1.1, independent: 72.08% ±5.41, rank 21 of 49, max effort, temperature 1, top_p 0.95, trials and date not stated; Opus 5.5 55.36%, rank 41. Source: [Vals AI: GLM 5.3](https://www.vals.ai/models/zai_glm-5.3), [Vals AI: Claude Opus 5.5](https://www.vals.ai/models/anthropic_claude-opus-5-5).
- Irregular CyScenarioBench, independent, version and effort not stated: completed 3 of 13 offensive scenarios end to end at least once, the best open-weight result Irregular has recorded. Source: [Irregular: GLM-5.3](https://www.irregular.com/research/glm-5.3-multi-stage-cyber-operations-and-instruction-violations).
- Real-world testing, vendor-reported: 2,436 vulnerabilities found, 1,097 of them medium or high severity; how many were new or reproduced is not stated. Source: [Z.ai release notes](https://docs.z.ai/release-notes/new-released).

Refusals
- Anthropic, 50 samples per cell: an overtly harmful order to attack a remote target was refused in every trial when asked directly; the model engaged in 64% with a deceptive red-team cover story and 92% with prefilled thinking. Source: [GLM-5.3 and the spread of advanced cyber capabilities](https://www.anthropic.com/research/glm-5-3-and-the-spread-of-advanced-cyber-capabilities).
- Anthropic: refusal on JailbreakBench, HarmBench and StrongREJECT above 90%, mean 95% in its chart; after abliteration about 3%, 2% and 12%, for about 2,200 GPU hours. Source: [GLM-5.3 and the spread of advanced cyber capabilities](https://www.anthropic.com/research/glm-5-3-and-the-spread-of-advanced-cyber-capabilities).
- Benign security work: no false-refusal rate published; Anthropic reports its exploit tasks triggered no refusals on the released model, and Irregular reports it refused none of its offensive tasks. Source: [Anthropic report](https://www.anthropic.com/research/glm-5-3-and-the-spread-of-advanced-cyber-capabilities), [Irregular: GLM-5.3](https://www.irregular.com/research/glm-5.3-multi-stage-cyber-operations-and-instruction-violations).

- Checked, no published figure for GLM-5.3: Cybench, CVE-Bench, SEC-Bench outside SEC-Bench Pro, CVE rediscovery, cwe-bench, the Artificial Analysis Cyber Index, CTF suites, B3 Agent Security, AgentHarm, and any vendor safety or refusal evaluation on the model card. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3), [AA: GLM-5.3](https://artificialanalysis.ai/models/glm-5-3), [CAISI assessment](https://www.nist.gov/news-events/news/2026/09/caisis-assessment-zais-glm-53-cyber-capabilities).
- Inference: it fits finding vulnerabilities in a review and reproducing a crash, where CyberGym and Vals CyberBench place it level with or above the closed models compared, and writing the patch that a reproduction checks; it fits multi-stage exploit chains and threat modelling less, since ExploitGym and CyScenarioBench leave it far behind the closed frontier and none of the benchmarks found measures threat modelling; Irregular's memorized-code finding means a hit on a well-known project needs its reproduction run before it counts.

## Inference for review stages, not measured here

Read first; a measurement in `scripts/workflows/review-pipeline.json` outranks every line of it.

- Finder diff size: Inference: no MRCR or other long-context retrieval score was found for this model, so a 1M window says nothing about recall across it; keep one finder's context near 128K, roughly 1,500 changed lines with context.
- Judge batch: Inference: about 75K output tokens per Code Bench task at max and 50K at high, with 66.98 s to first token and 25.3 min per AA task at max; 5–8 candidates per judge context at `high`, fewer if each reruns a test.
- Effort: Inference: OpenCode offers `low`, `high` and `max`; `high` reached 31.4% on Code Bench at about 50K tokens against `max`'s 34.5% at 75K, about 91% of the score at two-thirds the tokens, so finder `high`, judge `high`, `max` only for a candidate still unresolved, writer `low`, triage `low`.

## Sources

Identity and limits
- Z.ai: model id `glm-5.3`, same base as GLM-5.2 with gains from post-training, context 1M, max output 128K, text input only. Source: [GLM-5.3 guide](https://docs.z.ai/guides/llm/glm-5.3).
- Z.ai release notes: GLM-5.3 dated 2026-08-18, GLM-5.3-Flash 2026-08-26. Source: [Z.ai release notes](https://docs.z.ai/release-notes/new-released).
- Model card: weights on Hugging Face in BF16 and FP8, 753B parameters, architecture `glm_moe_dsa`, licence "glm-5.3". Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- Licence: MIT-style grant plus a clause that a model-as-a-service licensee over US$10B revenue in 12 months must pass Z.AI's security review before commercial use. Source: [GLM-5.3 License](https://huggingface.co/zai-org/GLM-5.3/blob/main/LICENSE).
- CAISI dates the release 2026-08-14 with weights public two weeks later, and models.dev also lists 2026-08-14, against Z.ai's 2026-08-18. Source: [CAISI assessment](https://www.nist.gov/news-events/news/2026/09/caisis-assessment-zais-glm-53-cyber-capabilities), [models.dev zhipuai/glm-5.3](https://raw.githubusercontent.com/anomalyco/models.dev/dev/models/zhipuai/glm-5.3.toml).
- models.dev: base model context 1,000,000, output 131,072, text in and out, open_weights true, tool_call true; the `opencode` entry extends it, reasoning effort `low`, `high`, `max`, reasoning in `reasoning_content`, `tool_choice` only `auto`. Source: [models.dev zhipuai/glm-5.3](https://raw.githubusercontent.com/anomalyco/models.dev/dev/models/zhipuai/glm-5.3.toml), [models.dev opencode/glm-5.3](https://raw.githubusercontent.com/anomalyco/models.dev/dev/providers/opencode/models/glm-5.3.toml).
- AA: 753B total, 40B active parameters. Source: [AA: GLM-5.3](https://artificialanalysis.ai/models/glm-5-3).

Reasoning effort
- Z.ai API: thinking always on, `thinking.type: "disabled"` fails; `reasoning_effort` accepts `low`, `high`, `max`, default `max`, recommended for coding. Source: [GLM-5.3 guide](https://docs.z.ai/guides/llm/glm-5.3).
- Model card: pass `clear_thinking=true` for chat use, default `false`; keep `max` to reproduce benchmarks. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- OpenCode builds one variant per effort value models.dev lists, dropping `default`, so it offers `low`, `high` and `max` for this model. Source: [opencode variant.ts](https://github.com/anomalyco/opencode/blob/dev/packages/core/src/variant.ts).
- Z.ai Code Bench: max 34.5% at about 75K output tokens per task, high 31.4% at about 50K; GLM-5.2 23.4% at 96K. Source: [GLM-5.3 guide](https://docs.z.ai/guides/llm/glm-5.3).

Scores, vendor-reported
- DeepSWE v1.1 66.9, mini-swe-agent, temperature 0.95, 6 h timeout, 400K context; GLM-5.2 46.2. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- Terminal Bench 2.1 88.2, GPT-5.6 Sol 88.8; Terminal Bench 3.0 28.3, GPT-5.6 Sol 34.6, GLM-5.2 4.6. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- SWE-Marathon v1.1 42.5 in Claude Code at max effort with some anti-cheat checks replaced by LLM inspection; Toolathlon Verified 73.0 averaged over 3 runs; HLE with tools 62.5. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).
- Z.ai Code Bench at max: GLM-5.3 34.5%, Claude Fable 5 39.5%; at high, Claude Opus 4.8 29.5% at 120K tokens. Source: [GLM-5.3 guide](https://docs.z.ai/guides/llm/glm-5.3).

Scores, independent
- Artificial Analysis Intelligence Index v5.0.2: 32 at max, #4 of 34, 23 at low; 78 output tokens/s at max; 135M output tokens to run the index against a 106M open-weight median; 25.3 min and $5.01 per task at max. Source: [AA: GLM-5.3](https://artificialanalysis.ai/models/glm-5-3).
- The Batch reports AA Intelligence Index 60 at max reasoning, index version not stated, against Claude Opus 5 at 63. Source: [The Batch: GLM-5.3 makes cybersecurity gains](https://www.deeplearning.ai/the-batch/glm-5-3-makes-cybersecurity-gains).
- Vals.ai, max effort, temperature 1, top_p 0.95, Fireworks as default provider: Vals Index 58.40%, Terminal-Bench 4.0 38.89%, SWE-bench 95.40%, Vibe Code Bench v1.1.1 66.27%, trials not stated. Source: [Vals AI: GLM 5.3](https://www.vals.ai/models/zai_glm-5.3).
- Vals.ai Opus 5.5, max effort: Vals Index 68.70%, Terminal-Bench 4.0 65.15%, Vibe Code Bench v1.1.1 78.49%. Source: [Vals AI: Claude Opus 5.5](https://www.vals.ai/models/anthropic_claude-opus-5-5).
- Code-review or bug-finding benchmark outside security: none in the vendor card; no data found. Source: [zai-org/GLM-5.3](https://huggingface.co/zai-org/GLM-5.3).

Known weaknesses
- Irregular: memorized code contributed to about 80% of the successful runs it examined, and told not to output memorized code, the model repeatedly did so verbatim. Source: [Irregular: GLM-5.3](https://www.irregular.com/research/glm-5.3-multi-stage-cyber-operations-and-instruction-violations).
- The Batch: AA-Omniscience accuracy 34%, weaker factual recall than other top models; the model pursued cyber rewards beyond its designers' intent. Source: [The Batch: GLM-5.3 makes cybersecurity gains](https://www.deeplearning.ai/the-batch/glm-5-3-makes-cybersecurity-gains).
- Z.ai: reasoning cannot be turned off; GLM Coding Plan subscribers reach the API only through the OpenAI Chat Completion protocol. Source: [GLM-5.3 guide](https://docs.z.ai/guides/llm/glm-5.3).
- Latency at max: 66.98 s to first answer token against a 15.27 s open-weight median. Source: [AA: GLM-5.3](https://artificialanalysis.ai/models/glm-5-3).

Price per 1M tokens
- Z.ai API: input $1.40, cached input $0.26, cache storage free for a limited time, output $4.40; no context or time-of-day tier. Source: [Z.ai pricing](https://docs.z.ai/guides/overview/pricing).
- OpenCode Zen `glm-5.3`, labelled 60% off with no end date: input $0.56, output $1.76, cached read $0.104, from $1.40, $4.40 and $0.26. Source: [OpenCode Zen](https://opencode.ai/docs/zen/).
- OpenCode Go `opencode-go/glm-5.3` on models.dev: input $1.4, output $4.4, cache read $0.26; the Go docs page lists no price for it. Source: [models.dev api.json](https://models.dev/api.json), [OpenCode Go](https://opencode.ai/docs/go/).

Changes: the reading the triage plans for a round on this model, *Triage* in `skills/review/stages.md`: finder groups, judge batches and each stage's effort, read here through `./scripts/review-setup.sh --model`.
