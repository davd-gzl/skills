# Write skills for the loader

A skill reaches the model through the harness's loader: its description sits in the system prompt every session unless its model invocation is disabled, its body loads on demand, and a compaction keeps at most its start.

- Skill authoring best practices, Anthropic's maintained documentation: the description says both what the skill does and when to use it, and is always written in third person, since it is injected into the system prompt, its examples warning against "I can help you" and "You can use this"; one term is chosen and used throughout; evaluations come before extensive documentation; a deterministic operation is a script; the body stays short, each paragraph weighed against its token cost.
- Claude Code's skills page, the maintained documentation: when the conversation is summarized, Claude Code re-attaches the most recent invocation of each skill, keeping the first 5,000 tokens of each, within a combined 25,000-token budget, and older skills can be dropped entirely, so the tail of a longer skill is gone until it is read again.

Conditions: the documentation pages as read the day of this file's first commit, each statement checked against the page text; the figures are the harness's own, for Claude Code, and change with its releases. None of the rules it shaped was measured on this corpus yet.

Source: [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices), [Claude Code skills](https://code.claude.com/docs/en/skills).

Changes: *A skill file* in `skills/authoring.md` asks for a description with no `I` or `you`, opens a loaded skill on the steps its task needs on every turn, and keeps one term per thing.
