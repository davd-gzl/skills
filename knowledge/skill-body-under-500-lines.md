# A skill body stays under 500 lines

A skill file past a few hundred lines is read in part, and a long one loses most of itself when the context is compacted.

- Extend Claude Code with skills, the maintained documentation page, read 2026-11-29: keep `SKILL.md` under 500 lines and move detailed reference material to separate files. At compaction the most recent invocation of each skill is re-attached, keeping the first 5,000 tokens of each, inside a 25,000-token budget the skills share, filled from the most recently invoked; an older skill can drop out entirely.
- Skill authoring best practices, Anthropic's platform documentation: keep the body under 500 lines for optimal performance, and keep references one level deep from the skill file, since a file reached through another may be previewed with its first hundred lines alone; a reference file past a hundred lines opens with a table of contents.

Source: [Extend Claude Code with skills](https://code.claude.com/docs/en/skills), [Skill authoring best practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices).

Changes: `skills/review.md` holds the table of contents and every step of a round in its first 5,000 tokens, and its other sections live in files under `skills/review/`, each linked from it.
