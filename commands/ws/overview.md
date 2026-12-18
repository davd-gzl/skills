---
description: Explain the current pull request with /ws:overview
argument-hint: "[pull request]"
disable-model-invocation: true
---

Explain the current pull request or the one named in `$ARGUMENTS`. Check its description and diff at the revision being explained. Use existing evidence and name any missing check that changes the conclusion. This command is read-only by default.

- **Overview.** Explain the problem and the fix in plain language, including important behavior changes.
- **Design.** Explain the chosen approach, viable alternatives, and what to check before choosing.
- **Terms.** Explain only unfamiliar terms needed for the change or named by the user. Reuse definitions from the workspace-root `glossary.md` when present. Save reusable definitions there when the user asks.

In a pull request conversation, `overview` gives all three sections. `design` or `terms` gives just that section. `terms <word or phrase>` gives its meaning in this change.
