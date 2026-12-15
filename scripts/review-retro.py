#!/usr/bin/env python3
"""Review effort and outcomes from workflow transcripts or a runner's round records.

    ./scripts/review-retro.py <workflow-dir or round-dir> [--model <id>] [--served] [--tools] [--ranks]

Per stage: agents, the model each ran on, turns, output tokens, cache read and cache
write from each message's usage, counted once per message id, the context a turn
carried on average, what the first and the last turn carried, and the share of the
stage's cache read that its opening context accounts for: every turn re-reads the
system prompt, the imports and the rules the agent opened on, so that share is what
a shorter opening or a shorter run saves. Then what came back: candidates per finder,
verdicts by state. --tools adds what each tool's results contributed to a stage's
context: calls, characters, the largest result, and how many came back as a stub
naming a file. --ranks joins each finder's candidates by rank to the verdict a verifier
gave them, the confirm rate per rank being what sizes the finder cap. The retro
paragraph in claims.md names what failed and what worked from these tables, never from
memory. --served prints, per agent, the models and efforts its turns ran on, which is what a
draft's Model: line states. Exit 1 when any agent ran a turn on a model other than --model, or
on two models, or had a reply stopped as a refusal: a safety classifier stops a reply and the
harness finishes the agent on another model, and nothing else in the round records it. Exit 1 too
when the directory holds neither agent transcripts nor runner records.

A round directory uses models.json, result.json and any saved planning or drafting metrics. It shows the recorded
model, effort, elapsed time, provider usage and status per call. Replay rows carry no new use.
Usage and cost on a retried stage describe its final attempt. Whole-round wall time cannot be
calculated by adding elapsed times of concurrent calls. --model, --served, --tools and --ranks
still require transcripts.

-h or --help prints this text and exits 0. Exit codes: 0, the tables printed and every agent on
--model; 1, an agent off --model, on two models or stopped as a refusal, no agent transcript, or no
workflow directory named, which prints this text.
"""
import collections, glob, json, math, os, re, subprocess, sys


def label_of(text):
    """The stage an agent's prompt names: the folder skill a finder or a judge reads, else the rules file setup cut for
    the planner, rules-planner.md."""
    m = re.search(r'Your skill is skills/review-(finder|judge)/SKILL\.md|rules-(planner)\.md', text)
    if not m: return None
    return 'verifier' if m.group(1) == 'judge' else m.group(1) or m.group(2)


def size(block):
    c = block.get('content')
    if isinstance(c, str): return len(c)
    if isinstance(c, list): return sum(len(x.get('text', '')) for x in c if isinstance(x, dict))
    return 0


def agent_stats(path):
    """One agent's transcript: its stage, its usage per API call, its tool results by tool."""
    label = None; prompt = ''; names = {}; usage = {}; order = []; models = set()
    served = collections.Counter(); served_ids = set(); efforts = set(); refusals = 0; fallbacks = []; mid_model = {}
    tools = collections.defaultdict(lambda: [0, 0, 0, 0])  # calls, chars, largest, stubs
    for line in open(path):
        try: e = json.loads(line)
        except ValueError: continue
        m = e.get('message') if isinstance(e, dict) else None
        if not isinstance(m, dict): continue
        c = m.get('content')
        if e.get('type') == 'assistant':
            if m.get('stop_reason') == 'refusal': refusals += 1
            if e.get('effort'): efforts.add(e['effort'])
            for b in c if isinstance(c, list) else []:
                if isinstance(b, dict) and b.get('type') == 'fallback':
                    fallbacks.append(f"{b.get('from', {}).get('model')} -> {b.get('to', {}).get('model')}")
        if m.get('role') == 'user':
            texts = [c] if isinstance(c, str) else [b.get('text', '') for b in c if isinstance(b, dict) and b.get('type') == 'text'] if isinstance(c, list) else []
            for t in texts:
                if label is None and label_of(t): label, prompt = label_of(t), t
            for b in c if isinstance(c, list) else []:
                if isinstance(b, dict) and b.get('type') == 'tool_result':
                    t = tools[names.get(b.get('tool_use_id'), '?')]; n = size(b)
                    t[0] += 1; t[1] += n; t[2] = max(t[2], n); t[3] += 'persisted-output' in str(b.get('content'))[:400]
            continue
        if m.get('role') != 'assistant': continue
        for b in c if isinstance(c, list) else []:
            if isinstance(b, dict) and b.get('type') == 'tool_use': names[b.get('id')] = b.get('name')
        # One message spans several transcript lines, one per content block, each carrying the
        # same usage: counted once per message id, on the last line seen.
        u = m.get('usage') if isinstance(m.get('usage'), dict) else None
        mid = m.get('id') or e.get('requestId') or e.get('uuid')
        if u:
            if mid not in usage: order.append(mid)
            usage[mid] = u
        if m.get('model') and m['model'] != '<synthetic>':
            models.add(m['model'])
            if mid not in served_ids: served_ids.add(mid); served[m['model']] += 1
            mid_model[mid] = m['model']
    meta = path[:-len('.jsonl')] + '.meta.json'
    try: name = json.load(open(meta)).get('description') or os.path.basename(path)
    except (OSError, ValueError): name = os.path.basename(path)
    by_model = collections.defaultdict(collections.Counter)
    for i in order:
        u = usage[i]; t = by_model[mid_model.get(i, '?')]
        t['in'] += u.get('input_tokens', 0); t['out'] += u.get('output_tokens', 0)
        t['read'] += u.get('cache_read_input_tokens', 0); t['write'] += u.get('cache_creation_input_tokens', 0)
    turns = [usage[i] for i in order]
    ctx = [u.get('input_tokens', 0) + u.get('cache_read_input_tokens', 0) + u.get('cache_creation_input_tokens', 0) for u in turns]
    return dict(label=label or '?', prompt=prompt, models=models, tools=tools, name=name, served=served, by_model=by_model,
                efforts=efforts, refusals=refusals, fallbacks=fallbacks, turns=len(turns), ctx=ctx,
                out=sum(u.get('output_tokens', 0) for u in turns), cr=sum(u.get('cache_read_input_tokens', 0) for u in turns),
                cw=sum(u.get('cache_creation_input_tokens', 0) for u in turns), inp=sum(u.get('input_tokens', 0) for u in turns))


def shipped(results, agents):
    """The verdict each candidate ships, keyed by (file, line), read as the workflow and round assemble read a critical
    row's judges: the first judge's, unless the second judge reads CONFIRMED or REFUTED against it, which ships the
    settle judge's CONFIRMED or REFUTED, else PLAUSIBLE. Each judge is named by the verdicts file its prompt writes. A
    REFUTED quoting neither a disproving line nor a head output reads UNVERIFIED, as the runner's judgeOnce and round
    assemble's read_state read it, before the judges are compared."""
    bare = lambda v: {**v, 'state': 'UNVERIFIED'} if v.get('state') == 'REFUTED' and not str(v.get('refuted_by') or '').strip() \
        and not str(v.get('head') or '').strip() else v
    by = collections.defaultdict(dict)
    for aid, r in results.items():
        a = agents.get(aid)
        if not a or a['label'] != 'verifier': continue
        pairs = re.findall(r'Candidate #(\d+): (\S+?):(\d+) ', a['prompt'])
        m = re.search(r'/verdicts/([^/\s]+)\.json', a['prompt'])
        role = 'second' if m and m.group(1).startswith('second-') else 'settle' if m and m.group(1).startswith('settle-') else 'first'
        if 'verdicts' in r:
            byi = {v.get('index'): v for v in r['verdicts']}
            for i, f, l in pairs:
                if int(i) in byi: by[(f, int(l))][role] = bare(byi[int(i)])
        elif 'state' in r and pairs:
            by[(pairs[0][1], int(pairs[0][2]))][role] = bare(r)
    out, decided = {}, ('CONFIRMED', 'REFUTED')
    for key, v in by.items():
        first, second, settle = v.get('first'), v.get('second'), v.get('settle')
        state = lambda x: (x or {}).get('state')
        if not first: out[key] = second or settle
        elif not second or state(second) == state(first) or state(second) not in decided: out[key] = first
        elif state(settle) in decided: out[key] = settle
        else: out[key] = {**first, 'state': 'PLAUSIBLE'}
    return out


def workspace_root():
    """The consumer's root, as ./scripts/workspace-root beside this file prints it; None with none."""
    r = subprocess.run([os.path.join(os.path.dirname(os.path.realpath(__file__)), 'workspace-root'), __file__],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def cost_line(agents, session_model):
    """The round's measured cost in dollars, each turn priced at the model that served it, at the rates the
    consumer's workspace.json carries; a model with no row there is priced at the session model's and named."""
    root = workspace_root()
    if root is None:
        return ('Measured cost: none, since no workspace was found to read rates from: WORKSPACE_ROOT is unset, this file '
                'was not called through a workspace\'s scripts/ link, and no directory above the current one mounts this '
                'skills checkout; set WORKSPACE_ROOT to the workspace')
    try:
        with open(os.path.join(root, 'workspace.json'), encoding='utf-8') as f:
            r = json.load(f)['rates']
        rates = r['per_million']
    except (OSError, ValueError, KeyError):
        return f'Measured cost: none, since {os.path.join(root, "workspace.json")} holds no rates.per_million table'
    tokens = collections.defaultdict(collections.Counter)
    for a in agents.values():
        for model, t in a['by_model'].items(): tokens[model].update(t)
    fallback = session_model if session_model in rates else max(tokens, key=lambda m: tokens[m]['out'], default=None)
    unpriced = sorted(m for m in tokens if m not in rates)
    # A turn priced at nothing reads as a cheap round: with no row for its model and none for the fallback, say so.
    if fallback not in rates and unpriced:
        return (f'Measured cost: none, since workspace.json has no rates row for {", ".join(unpriced)}'
                f' and --model names {"no model" if not session_model else session_model + ", which has none either"}')
    total = 0.0
    for model, t in tokens.items():
        m = rates.get(model) or rates.get(fallback)
        if not m: continue
        total += (t['in'] * m['in'] + t['out'] * m['out'] + t['read'] * m['read'] + t['write'] * m['write_1h']) / 1e6
    note = f"; {', '.join(unpriced)} has no row, priced at {fallback}" if unpriced else ''
    return f"Measured cost: about ${total:,.2f} at the rates read {r.get('read', 'undated')}, cache writes at the 1-hour rate{note}"


def runner_usage(record):
    """Return uncached input, cache read, cache write and output from one provider's counters."""
    usage = record.get('usage')
    if not isinstance(usage, dict):
        return (None,) * 4

    def counter(name):
        value = usage.get(name)
        return value if type(value) is int and value >= 0 else None

    total = counter('input_tokens')
    if record['harness'] == 'codex':
        read = counter('cached_input_tokens')
        write = counter('cache_write_input_tokens')
        uncached = total - read if total is not None and read is not None and read <= total else None
    else:
        read = counter('cache_read_input_tokens')
        write = counter('cache_creation_input_tokens')
        uncached = total
    return uncached, read, write, counter('output_tokens')


def runner_records(directory):
    """Return the chronological stage groups available beside a review result."""
    def read(name):
        path = os.path.join(directory, name)
        try:
            with open(path, encoding='utf-8') as f:
                value = json.load(f)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            sys.exit(f'review-retro: {path}: {e}')
        if not isinstance(value, dict):
            sys.exit(f'review-retro: {path} must hold a JSON object')
        return value

    models = {}
    if plan := read('plan.metrics.json'):
        models['planning'] = plan
    models.update(read('models.json'))
    if draft := read('draft.metrics.json'):
        models['drafting'] = draft
    if not models or not all(isinstance(row, dict) and row.get('model') and row.get('harness') for row in models.values()):
        sys.exit(f'review-retro: no agent-*.jsonl or valid stage records in {directory}')
    return models


def runner_retro(directory, flags):
    """Read an isolated run's structured records without needing its temporary transcripts."""
    models = runner_records(directory)
    needs_transcripts = {'--model', '--served', '--tools', '--ranks'}.intersection(flags)
    if needs_transcripts:
        sys.exit(f"review-retro: {', '.join(sorted(needs_transcripts))} requires agent transcripts")

    print('| Call | Harness | Recorded model | Effort | Seconds | Attempts | Uncached input | Cache read | Cache write | Output | Status |')
    print('| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |')
    costs = []
    live = 0
    for label, row in models.items():
        replay = row.get('cached') is True
        elapsed = row.get('elapsed_ms')
        attempts = row.get('attempts')
        model_effort = row.get('effective_effort') or row.get('effort') or row.get('variant')
        if replay:
            status = 'replayed'
            elapsed = None
            attempts = 0
            usage = (None,) * 4
        else:
            live += 1
            status = 'failed' if row.get('status') == 'failed' or row.get('code', 0) != 0 else 'recorded'
            usage = runner_usage(row)
            cost = row.get('cost')
            if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0:
                costs.append(cost)
        elapsed = f'{elapsed / 1000:.2f}' if type(elapsed) is int and elapsed >= 0 else '—'
        cells = [label, row['harness'], row['model'], model_effort, elapsed, attempts, *usage, status]
        print('| ' + ' | '.join('—' if x is None else str(x).replace('|', '&#124;').replace('\n', ' ') for x in cells) + ' |')
    if costs:
        print(f"Provider-reported cost: ${sum(costs):,.2f} across {len(costs)} of {live} live calls.")
    else:
        print('Provider-reported cost: unavailable.')

    try:
        with open(os.path.join(directory, 'result.json'), encoding='utf-8') as f:
            result = json.load(f)
    except FileNotFoundError:
        print('Round outcome: result.json unavailable.')
        return
    except (OSError, ValueError) as e:
        sys.exit(f'review-retro: could not read round result: {e}')
    if not isinstance(result, dict):
        sys.exit('review-retro: result.json does not hold a round result')
    verdicts = [f'{key} {result[key]}' for key in ('candidates', 'confirmed', 'plausible', 'refuted', 'unverified')
                if type(result.get(key)) is int]
    if verdicts:
        print('Round outcome: ' + ', '.join(verdicts) + '.')
    if result.get('stopped'):
        print(f"Round stopped: {result['stopped']}.")


def main():
    args = sys.argv[1:]
    if args[:1] in (['-h'], ['--help']): print(__doc__.strip()); return
    if not args or args[0].startswith('-'): sys.exit(__doc__)
    d = args[0]
    agents = {os.path.basename(f)[6:-6]: agent_stats(f) for f in sorted(glob.glob(os.path.join(d, 'agent-*.jsonl')))}
    if not agents:
        return runner_retro(d, args[1:])
    stage = collections.OrderedDict()
    for a in agents.values():
        s = stage.setdefault(a['label'], dict(n=0, turns=0, out=0, cr=0, cw=0, inp=0, ctx=0, fixed=0, opens=[], closes=[], models=set(), tools=collections.defaultdict(lambda: [0, 0, 0, 0])))
        for k in ('turns', 'out', 'cr', 'cw', 'inp'): s[k] += a[k]
        s['n'] += 1; s['ctx'] += sum(a['ctx']); s['models'] |= a['models']
        if a['ctx']: s['opens'].append(a['ctx'][0]); s['closes'].append(a['ctx'][-1]); s['fixed'] += a['ctx'][0] * a['turns']
        for k, v in a['tools'].items():
            t = s['tools'][k]; t[0] += v[0]; t[1] += v[1]; t[2] = max(t[2], v[2]); t[3] += v[3]
    print('| Stage | Agents | Model | Turns | Output | Cache read | Cache write | Context/turn | Open | Close | Opening share |')
    print('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |')
    tot = collections.Counter()
    for k, s in stage.items():
        med = lambda xs: sorted(xs)[len(xs) // 2] if xs else 0
        print(f"| {k} | {s['n']} | {'/'.join(sorted(s['models'])) or '?'} | {s['turns']} | {s['out'] // 1000}k | {s['cr'] / 1e6:.1f}M | {s['cw'] / 1e6:.2f}M | "
              f"{s['ctx'] // max(1, s['turns']) // 1000}k | {med(s['opens']) // 1000}k | {med(s['closes']) // 1000}k | {s['fixed'] / max(1, s['ctx']):.0%} |")
        for key in ('n', 'turns', 'out', 'cr', 'cw', 'ctx', 'fixed'): tot[key] += s[key]
    print(f"| all | {tot['n']} | | {tot['turns']} | {tot['out'] // 1000}k | {tot['cr'] / 1e6:.1f}M | {tot['cw'] / 1e6:.2f}M | {tot['ctx'] // max(1, tot['turns']) // 1000}k | | | {tot['fixed'] / max(1, tot['ctx']):.0%} |")
    print('Open and Close are medians; Opening share is the first turn\'s context times the turns, over every turn\'s context.')
    print(cost_line(agents, args[args.index('--model') + 1] if '--model' in args and args.index('--model') + 1 < len(args) else None))
    j = os.path.join(d, 'journal.jsonl')
    results = {}
    if os.path.exists(j):
        for line in open(j):
            try: e = json.loads(line)
            except ValueError: continue
            if e.get('type') == 'result' and isinstance(e.get('result'), dict): results[e.get('agentId')] = e['result']
    cands = [len(r['candidates']) for r in results.values() if 'candidates' in r]
    # A critical row has two or three judges: it counts once, in the state it ships.
    states = collections.Counter(); bands = collections.Counter()
    for v in shipped(results, agents).values(): states[v.get('state', '?')] += 1; bands[v.get('band') or '?'] += 1
    for aid, r in results.items():
        if agents.get(aid, {}).get('label') == 'verifier': continue
        if 'state' in r: states[r['state']] += 1; bands[r.get('band') or '?'] += 1
        for v in r.get('verdicts', []): states[v.get('state', '?')] += 1; bands[v.get('band') or '?'] += 1
    if cands: print(f'\nCandidates per finder: {cands}, total {sum(cands)}')
    if states: print(f'Verdicts: {dict(states)}; bands: {dict(bands)}')
    if '--tools' in args:
        print('\n| Stage | Tool | Calls | Chars | Largest | Stubs |')
        print('| --- | --- | --- | --- | --- | --- |')
        for k, s in stage.items():
            for name, t in sorted(s['tools'].items(), key=lambda kv: -kv[1][1]):
                if t[1]: print(f"| {k} | {name} | {t[0]} | {t[1] // 1000}k | {t[2] // 1000}k | {t[3]} |")
    if '--ranks' in args:
        ranks = collections.defaultdict(list)
        for aid, r in results.items():
            if 'candidates' in r and agents.get(aid, {}).get('label') == 'finder':
                for i, c in enumerate(r['candidates'], 1): ranks[(c.get('file'), c.get('line'))].append(i)
        verdict = {k: v.get('state', '?') for k, v in shipped(results, agents).items()}
        table = collections.defaultdict(collections.Counter)
        for key, rs in ranks.items():
            for r in rs: table[r][verdict.get(key, 'unverified')] += 1
        print('\n| Rank | Candidates | CONFIRMED | PLAUSIBLE | REFUTED | Unverified | Confirmed share |')
        print('| --- | --- | --- | --- | --- | --- | --- |')
        for r in sorted(table):
            c = table[r]; n = sum(c.values()); ver = n - c['unverified']
            print(f"| {r} | {n} | {c['CONFIRMED']} | {c['PLAUSIBLE']} | {c['REFUTED']} | {c['unverified']} | {c['CONFIRMED'] / ver if ver else 0:.0%} |")
        print('A line two finders returned counts under each rank it got; a critical row counts the state its first, second and settle judges ship.')
    want = args[args.index('--model') + 1] if '--model' in args and args.index('--model') + 1 < len(args) else None
    if '--served' in args:
        print('\n| Agent | Stage | Turns per model | Effort | Refusals | Fallbacks |')
        print('| --- | --- | --- | --- | --- | --- |')
        for a in agents.values():
            print(f"| {a['name']} | {a['label']} | {', '.join(f'{k} {v}' for k, v in a['served'].most_common())} | {'/'.join(sorted(a['efforts'])) or '?'} | {a['refusals']} | {'; '.join(a['fallbacks'])} |")
    bad = [a for a in agents.values() if a['refusals'] or a['fallbacks'] or len(a['served']) > 1 or (want and set(a['served']) - {want})]
    for a in bad:
        refused = f", {a['refusals']} refused" if a['refusals'] else ''
        print(f"review-retro: {a['name']} ran {', '.join(f'{v} turns on {k}' for k, v in a['served'].most_common())}"
              f"{refused}{', fallback ' + '; '.join(a['fallbacks']) if a['fallbacks'] else ''}", file=sys.stderr)
    if bad: sys.exit(1)


if __name__ == '__main__':
    main()
