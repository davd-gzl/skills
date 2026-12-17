---
name: script-review
description: Fact-check and review a script written for an audience, a video, a talk, a podcast or an article draft, never code. Produces one paste-ready review with severity levels and a source on every factual finding. Use when the user shares such a script, pasted, as a file or as a link, and asks for a review, a fact-check, what is right or wrong in it, or a check from several kinds of reader.
---

# Script review

This file is the whole recipe for a script: read it alone, and leave the
code-review files unread.

The review, filled, written in the script's language:

```md
## Review : « L'histoire de Python »
Script solide, une erreur, le reste vérifié sur sources.

### 🔴 Erreur factuelle
- Nommé d'après le serpent : c'est d'après les Monty Python → « nommé d'après les Monty Python » ([docs.python.org · FAQ](<https://docs.python.org/3/faq/general.html>))

### 🟠 À préciser
- « Créé en 1991 » : commencé à Noël 1989, publié en février 1991 → « publié en 1991 » ([docs.python.org · FAQ](<https://docs.python.org/3/faq/general.html>))

### 🟡 Détail
- « Guido » puis « van Rossum » : garder un seul nom

### 🔵 Suggestion
- Nommer Python dès la première phrase

### ⚪ À vérifier
La citation de l'interview de 2003, introuvable en ligne
```

## Steps

1. List every claim a source can settle: a date, a number, a name, an
   attribution, a quote, a cause.
2. Check each against a primary source: the organisation's own page, the
   paper, the official report, the person's own CV. Download a PDF and grep it
   rather than trust a summary of it. Keep the URL and the sentence that
   settles the claim.
3. Launch one judge for the whole script, never one per claim or per theme: an
   ordinary subagent on the `judge` task of the consumer's `models.json`, its
   first profile in `try` at the task's `effort`, a profile marked `ask`
   waiting for the user's word. Hand it the script, every claim checked in
   step 2 with its verdict, the ones found correct included, and the persona
   list below. It tries to disprove each from sources, lists the errors the
   first pass missed, and reads the script as each persona.
4. Re-check every source behind a verdict the judge changed or a finding it
   added, then write the review.

## Personas

The judge reads the script once as each of these and notes where each would
stop, doubt or object:

- a viewer with no background in the subject;
- a practitioner of the field;
- an insider of the subject, an employee or a maintainer;
- a sceptical fact-checker;
- an editor watching the hook, the pacing and the retention.

## The review

- Write it in the script's language, natively, never translated from notes;
  talk to the user about the work in the user's own language.
- Open on a heading naming the script, then one line of verdict giving the
  count of errors.
- One bullet per finding: what the script says, what the source says,
  `→ « … »` where a rewording helps, then the source as a masked link whose
  text opens on the site, `([site.org · name](<url>))`, so the reader sees
  where it comes from without clicking. The angle brackets stop Discord from
  embedding a preview.
- Every factual finding carries its source. A note on wording or pacing needs
  none, and ⚪ lists what no source settled, so it carries none either.
- File each finding under one level, its label in the script's language:
  - 🔴 Erreur factuelle: a source contradicts the script.
  - 🟠 À préciser: true, but overstated, outdated, or missing what an expert
    would raise.
  - 🟡 Détail: wording, an internal contradiction, a flourish with no source.
  - 🔵 Suggestion: clarity, pacing, what a persona stumbled on.
  - ⚪ À vérifier: one line listing what no source settled this session.
- Keep each message under the limit of the chat it goes to, Discord's 2,000
  characters where the user names none, counting with `wc -m` the text inside
  the fence. Where the sources push it over, split it between two bullets into
  numbered messages, each in its own fenced `md` block.
- Asked afterwards to fix the user's own text, fix the errors and keep their
  words, their order and their register.
