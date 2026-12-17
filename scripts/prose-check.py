#!/usr/bin/env python3
#
# Steps 8 and 9 of the Pass in skills/writing-style.md, over a comment draft.
#
#   ./scripts/prose-check.py projects/<repo>/reviews/<slug>/<n>-<sha>/comment_<model>.md [<draft.md> ...]
#
# Every hit is a rewrite, never a reread. -h or --help prints this text and exits 0.
#
# Exit codes: 0, no hit in any draft; 1, at least one hit printed, a file that cannot be read, or no draft named.

import os
import re
import sys
import urllib.request

IMPERATIVE = r'(drop|export|add|keep|move|rename|replace|use|make|split|inline|pin|guard|return)'
VERBS = (r'(can|could|would|will|is|are|was|were|has|have|needs?|requires?|gates?|carries|comes|'
         r'retries|leaves?|makes?|reads?|records?|writes?|holds?|stops?|keeps?|types?|promises?|applies|'
         r'sets?|gets?|sends?|fires?|runs?|calls?|returns?|throws?|renders?|updates?|'
         r'answers?|reports?|fails?|passes|skips?|takes?|gives?|shows?|lands?|ships?|loses?|'
         + IMPERATIVE + ')')
BAND = r'^(Critical|Warning|Nit|Suggestion|Refactor|Missing test|Test|Not posted|Skipped):\s*'
FIX_LABELS = ('**Proposed fix:**', '**Fix:**')  # the second, on drafts written before the rename
# Process words: the evidence lives in the collapsed repro or the review file,
# never in the visible line, and a posted body says nothing about its own
# posting: who read it, why now.
PROCESS = re.compile(r'\b(verified|measured|I ran|reproduced|not yet read|read by me|posting because|'
                     r'going out now|timing is urgent|unverified by a human)\b', re.I)
SENTENCE_WORDS = 30      # a visible sentence past this is two findings or a walkthrough
SECTION_SENTENCES = 2    # one is the rule, two only when the second carries a fact
SENTENCE_SPANS = 3       # code names past this in one visible sentence read as a walkthrough
VERDICT_SENTENCES = 2    # the verdict word, then one sentence: the line the user reads first
ANCHOR = re.compile(r'^(SKIP )?\S+:\d')          # ## <path>:<line>, SKIP or not


def unfold(raw):
    """Folds hold evidence and repros, never read as prose; a security fix's Nits fold is Body prose, so only its tags go."""
    raw = re.sub(r'<details><summary>Nits \(\d+\)</summary>(.*?)</details>', r'\1', raw, flags=re.S)
    return re.sub(r'<details>.*?</details>', '', raw, flags=re.S)


def is_verb(words, i):
    """A verb the list knows, or a third-person verb after a sentence opening on a code span,
    `CELERY_ENABLED` defaults. A span later in the sentence sits in a clause, not the subject."""
    w = words[i].strip(',.').lower()
    return bool(re.fullmatch(VERBS, w)) or (
        i == 1 and re.fullmatch(r'`[^`]+`', words[0]) is not None
        and re.fullmatch(r'[a-z]{2,}[a-rt-z]s', w) is not None)


def words_before_verb(sentence):
    """Words between the first word and the main verb. Five is the ceiling.

    A verb found past the window is more likely a list this checker does not
    know than a real subject that long, so it reports clean: silence beats a
    false positive in a check the author runs on every draft.
    """
    words = re.sub(BAND, '', sentence).split()
    for i in range(len(words)):
        if is_verb(words, i):
            return max(i - 1, 0) if i <= 10 else 0
    return 0


def finite_clause_in_subject(sentence):
    """Two verbs before the first comma, the first of them arriving late.

    A relative clause after an early main verb is ordinary, "the trigger is a
    change nobody has made"; one before it is the garden path.
    """
    head = re.split(',', re.sub(BAND, '', sentence), maxsplit=1)[0].split()
    at = [i for i, w in enumerate(head) if re.fullmatch(VERBS, w.strip(',.').lower())]
    return len(at) > 1 and at[0] >= 3


CHECKS = [
    ('subject over five words', lambda s: words_before_verb(s) > 5),
    ('finite clause inside the subject', finite_clause_in_subject),
    ('two subordinate clauses after the verb',
     lambda s: len(re.findall(r'\b(until|since|because|which|whose|meaning|while|though)\b', s)) > 1),
    ('"but" where "except" is meant', lambda s: bool(re.search(r'\bbut an?\s+\w+\s+one\b', s))),
    # A band says how much, never what to type: an edit ships as a ```suggestion
    # block, which this checker strips before reading, so prose naming one is
    # an edit the author has to retype. The band sits in the comment's header
    # fold, so any finding sentence opening on an imperative and its object is
    # one, and a noun opener, `Use of`, `Return values`, `Keep-alive`, is not; a
    # draft written before the fold still carries the band in front of it.
    ('an edit named in prose, not in a ```suggestion block',
     lambda s: bool(re.match(r'^(Suggestion|Nit): ' + IMPERATIVE + r'\b', s)
                    or re.match(r'^(?i:' + IMPERATIVE + r')\s+'
                                r'(?:(?:the|a|an|this|that|these|those|its|it|them|every|each)\b|`)', s))),
    # A separator dash a template mandates is structure, not prose: the review
    # file's verdict line and every finding bullet carry one after a code span or
    # a bold close. Anywhere else in a sentence it is the banned dash.
    ('em-dash', lambda s: bool(re.search(r'(?<!`)(?<!\*\*) — |—(?! )|^—', s))),
]


MECHANICAL = {'em-dash', 'parenthesis'}


def findings(path):
    """The finding sentences of a comment draft: the text a section introduces.

    Rule prose is imperative and dense, and the counts above read an imperative
    main verb as a late one, so anything else reports nothing but false hits.
    """
    try:
        raw = open(path).read()
    except OSError as e:
        sys.exit(f'{path}: {e.strerror}')

    raw = re.sub(r'```.*?```', '', raw, flags=re.S)
    raw = re.sub(r'<!--.*?-->', '', raw, flags=re.S)
    raw = unfold(raw)

    lines, sections, per_section = [], 0, []
    for section in raw.split('\n## ')[1:]:
        body = section.split('\n')
        if not ANCHOR.match(body[0]):
            continue
        sections += 1
        # A SKIP section's closing `Not posted:` line is the note to the user, never text that
        # reaches the forge; the rest is checked as it would post once the marker comes off. The
        # `**Proposed fix:**` line takes the mechanical checks and stays out of the finding's sentence counts.
        visible = [l.strip() for l in body[1:]
                   if l.strip() and not l.strip().startswith(('!', '<', '|', '```'))
                   and not (body[0].startswith('SKIP ') and l.startswith('Not posted:'))]
        lines += visible
        per_section.append((body[0], [l for l in visible if not l.startswith(FIX_LABELS)]))

    if not sections:
        # Not a comment draft. The counts are a Posted comments rule and read as
        # noise on an advisory or a review file, but the mechanical bans hold for
        # every visible line, so return the prose and let main() narrow the set.
        lines = [l.strip() for l in raw.split('\n')
                 if l.strip() and not l.strip().startswith(('!', '<', '|', '#', '```'))]
        return lines, False, []
    return lines, True, per_section


def sentences_of(line):
    r"""The sentences of a visible line, link text kept and URLs dropped.

    The link text may itself hold a `]`, which a Go slice type does: a citation
    reading [`data := make([]byte, n)`](url) stops a non-greedy [^\]]* at the
    first bracket and leaves the whole URL in the sentence, so the line counts
    at twice its length and a clean draft gets rewritten to clear a count it
    never broke. Match the brackets by depth, then drop any URL left over.
    """
    out, i, n = [], 0, len(line)
    while i < n:
        if line[i] == '[':
            depth, j = 1, i + 1
            while j < n and depth:
                if line[j] == '[':
                    depth += 1
                elif line[j] == ']':
                    depth -= 1
                j += 1
            if depth == 0 and j < n and line[j] == '(':
                k, paren = j + 1, 1
                while k < n and paren:
                    if line[k] == '(':
                        paren += 1
                    elif line[k] == ')':
                        paren -= 1
                    k += 1
                if paren == 0:
                    out.append(line[i + 1:j - 1])
                    i = k
                    continue
        out.append(line[i])
        i += 1
    prose = re.sub(r'https?://\S+', '', ''.join(out))
    return [s for s in re.split(r'(?<=[.!?])\s+', prose) if re.search(r'[A-Za-z]', s)]


def counts(per_section, raw):
    """Final check item 5, counted: sentences per section, words per sentence, the Body's paragraphs."""
    out = []
    for header, visible in per_section:
        for line in visible:
            for s in sentences_of(line):
                if len(re.findall(r'`[^`]+`', s)) > SENTENCE_SPANS:
                    out.append(f'more than {SENTENCE_SPANS} code names in one sentence: say it in plain words\n'
                               f'    ## {header.split(" [gh]")[0][:70]}: {s[:88]}')

    for header, visible in per_section:
        sents = [s for l in visible for s in sentences_of(l)]
        if len(sents) > SECTION_SENTENCES:
            out.append(f'{len(sents)} visible sentences in one section, one is the rule\n    ## {header[:88]}')
        for s in sents:
            n = len(re.findall(r"[A-Za-z][A-Za-z'’-]*", s))
            if n > SENTENCE_WORDS:
                out.append(f'a visible sentence of {n} words\n    {s[:110]}')
    body = raw.split('\n## Body\n')
    if len(body) > 1:
        paras = [l.strip() for l in body[1].split('\n## ')[0].split('\n')
                 if l.strip() and not l.strip().startswith(('-', '*', '>', '!', '<', '|', '```', 'Full review'))]
        if len(paras) > 1:
            out.append(f'the Body carries {len(paras)} paragraphs, its summary alone\n    {paras[1][:88]}')
        # The opening summary is a paragraph: a dash in front reads as the first item of a broken list.
        first = next((l.strip() for l in body[1].split('\n## ')[0].split('\n')
                      if l.strip() and not l.strip().startswith('>')), '')
        if first.startswith(('- ', '* ')) or re.match(r'\d+[.)] ', first):
            out.append(f"the Body's opening summary is a list item, write it as a paragraph\n    {first[:88]}")
        # A Body bullet posts like a section: one sentence, under the same ceiling.
        for l in body[1].split('\n## ')[0].split('\n'):
            if not l.strip() or l.strip().startswith(('>', '!', '<', '|')):
                continue
            for s in sentences_of(l.strip().lstrip('-* ')):
                n = len(re.findall(r"[A-Za-z][A-Za-z'’-]*", s))
                if n > SENTENCE_WORDS:
                    out.append(f'a visible Body sentence of {n} words\n    {s[:110]}')
    return out


WRAP_WIDTH = 90

# The claim and not the noun: `workflow` names a GitHub Actions file in one register and this
# review pipeline in another, so the check keys on a job name, a status or a green-build assertion.
CI_WORDS = re.compile(r'\b(CI|check run|check-changelog|(?:lint|test|build|check)-[\w-]+ (?:job|check|run|workflow|status)|'
                      r'(?:build|tests?|checks?|pipeline|jobs?|workflow runs?) (?:pass(?:es|ed)?|fails?|failed|is green|are green|is red|are red|went green|went red)|'
                      r'green build|red build|job (?:fails|failed|passes|passed))\b', re.I)


def hard_wrapped(text):
    """Paragraphs broken across lines. GitHub renders every newline, so a body
    written this way arrives with the breaks the author never types."""
    out, run, fenced, hidden = [], [], False, False
    for line in text.split('\n') + ['']:
        if line.strip().startswith('```'):
            fenced, run = not fenced, []
            continue
        if hidden or '<!--' in line:
            hidden = '-->' not in line.split('<!--')[-1]
            run = []
            continue
        if fenced:
            continue
        st = line.strip()
        # A header line, Target: or Event:, is one of a block of them.
        if not st or st.startswith(('#', '-', '*', '>', '|', '<')) or \
                re.match(r'\d+[.)] ', st) or re.match(r'[A-Z][A-Za-z ]{,20}: ', st):
            if len(run) > 1 and all(len(x) <= WRAP_WIDTH for x in run[:-1]):
                out.append(run[0])
            run = []
            continue
        run.append(st)
    return out


def structure(path):
    """Final check items a command can settle: anchors, the Body, the media."""
    raw = open(path).read()
    out = []

    # Only Title and Body reach GitHub, per skills/pr-body.md, and Visual
    # evidence is the note about the body rather than the body.
    posted = raw.split('\n## Body\n')
    posted = posted[1].split('\n## Visual evidence')[0] if len(posted) > 1 else (
        raw if os.path.basename(path).startswith('comment_') else '')
    for first in hard_wrapped(posted):
        out.append('the posted text is hard-wrapped, GitHub renders every '
                   f'newline\n    {first[:88]}')

    # An explanatory report opens on its answer, per *The rules* in skills/writing-style.md: a reader
    # who stops at the TLDR has it, and provenance above it is what they read instead.
    name = os.path.basename(path)
    if name == 'overview.md' or (name.startswith('design') and name.endswith('.md')):
        if not any(re.match(r'#+\s*TL;?DR\b', l, re.I) for l in raw.split('\n')[:10]):
            out.append('an explanatory report with no TLDR heading in its first 10 lines')

    for section in raw.split('\n## ')[1:]:
        header = section.split('\n')[0]
        if ANCHOR.match(header) and '[gh](' not in header:
            out.append(f'anchor header carries no [gh] link\n    ## {header[:88]}')

    body = raw.split('\n## Body\n')
    if len(body) > 1:
        for line in body[1].split('\n## ')[0].split('\n'):
            if line.strip() and CI_WORDS.search(line) and not line.startswith('<!--'):
                out.append(f'the Body talks about CI\n    {line.strip()[:88]}')

    # In a draft that posts to another repo, a link into the worktree or any relative
    # path is dead on GitHub and names the private layout; every reference is a blob
    # link at the reviewed sha. A file that stays in this tree resolves its relative
    # links where it sits, on GitHub as much as on disk, so it is not read.
    # The header above the first section never posts: post-review.sh reads it for metadata.
    # A [↗](...) link is the worktree link a project's delta puts beside [gh] on every anchor,
    # and its post script strips it, so it never reaches GitHub.
    posts = name.startswith('comment_') or name in ('pr-body.md', 'issue.md')
    sections = (raw.split('\n## ', 1)[-1] if '\n## ' in raw else raw) if posts else ''
    for m in re.finditer(r'\[([^\]]*)\]\(((?:\.\./|\./)[^)]*|[^)]*\.worktrees/[^)]*)\)', sections):
        if m.group(1) == '↗': continue
        out.append(f'link into a local path, dead on GitHub\n    {m.group(2)[:88]}')

    # A number in a posted finding carries the command that produced it, collapsed
    # in the same section; a count with no fence under it is a claim from memory.
    # The header fold's judge lines are left out: each says what a judge's run
    # showed, and that run is in the round's claims.md.
    if os.path.basename(path).startswith('comment_'):
        for section in raw.split('\n## ')[1:]:
            header, _, rest = section.partition('\n')
            if header.startswith('SKIP'):
                continue
            rest = re.sub(r'^>\s*<details>.*?^>\s*</details>', '', rest, flags=re.S | re.M)
            bare = re.sub(r'`[^`]*`|\[[^\]]*\]\([^)]*\)|https?://\S+', '', rest)
            if re.search(r'(?<![\w#/.-])\d{2,}(?![\w/.%-])', bare) and '```' not in rest:
                out.append(f'a number in a posted finding with no command under it\n    ## {header[:88]}')

    media = os.path.join(os.path.dirname(os.path.abspath(path)), 'media')
    for url in re.findall(r'!\[[^\]]*\]\((https?://[^)]+)\)', raw):
        local = os.path.join(media, url.rsplit('/', 1)[-1])
        if not os.path.exists(local):
            out.append(f'embedded image has no file in media/\n    {url[:88]}')
            continue
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                served = len(r.read())
        except Exception as e:                        # network, not the draft
            out.append(f'embedded image unchecked, {e}\n    {url[:88]}')
            continue
        disk = os.path.getsize(local)
        if served != disk:
            out.append(f'embedded image is stale, host serves {served} bytes, '
                       f'disk has {disk}\n    {url[:88]}')
    return out


def main():
    if sys.argv[1:2] in (['-h'], ['--help']):
        print('\n'.join(re.sub(r'^# ?', '', l) for l in open(__file__).read().split('\n')[1:10]))
        return 0
    if len(sys.argv) < 2:
        sys.exit(f'usage: {sys.argv[0]} <draft.md>...')
    total = 0
    for path in sys.argv[1:]:
        if len(sys.argv) > 2:
            print(f'== {path}')
        total += check_one(path)
    return 1 if total else 0


def check_one(path):
    # A row the draft acknowledges, a '<!-- prose-check: <row's last line> -->' line above its first ## section,
    # is counted apart and not printed, as post-review.sh reads it: one inside a section would post with it.
    with open(path) as f:
        head = re.split(r'^## ', f.read(), maxsplit=1, flags=re.M)[0]
    acks = {m[1].strip() for m in re.finditer(r'^\s*<!--\s*prose-check:\s*(.*?)\s*-->\s*$', head, re.M)}
    hits = acked = 0

    def row(text):
        nonlocal hits, acked
        if text.strip().split('\n')[-1].strip() in acks:
            acked += 1
            return
        hits += 1
        print(f'  {text}\n')

    for problem in structure(path):
        row(problem)

    if os.path.basename(path).startswith('comment_'):
        m = re.search(r'^Verdict:(.*)$', open(path).read(), re.M)
        if m and len(sentences_of(m.group(1))) > VERDICT_SENTENCES:
            row(f'Verdict: line runs past {VERDICT_SENTENCES} sentences: the user reads it first\n'
                f'    {m.group(1).strip()[:88]}')

    lines, is_comment, per_section = findings(path)
    checks = CHECKS if is_comment else [c for c in CHECKS if c[0] in MECHANICAL]
    if is_comment:
        raw = re.sub(r'```.*?```', '', open(path).read(), flags=re.S)
        raw = unfold(raw)
        for problem in counts(per_section, raw):
            row(problem)
        for line in [l for l in raw.split('\n') if l.strip() and not l.startswith(('#', '<', '```', '>'))]:
            m = PROCESS.search(line)
            if m:
                row(f'process words in visible text, "{m.group(0)}"\n    {line.strip()[:88]}')
    mechanical = [c for c in CHECKS if c[0] in MECHANICAL]
    for line in lines:
        # A markdown link's text is prose; its URL is not, and it skews every count.
        prose = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', line)
        # The `**Proposed fix:**` line is imperative, which the clause checks read as a late main verb.
        line_checks = mechanical if line.startswith(FIX_LABELS) else checks
        for sentence in re.split(r'(?<=[.!?])\s+', prose):
            failed = [name for name, check in line_checks if check(sentence)]
            if failed:
                row(f"{', '.join(failed)}\n    {sentence[:110]}")

    if acked:
        print(f'{acked} acknowledged in the draft')
    print(f'{hits} to fix' if hits else 'clean')
    return hits


if __name__ == '__main__':
    sys.exit(main())
