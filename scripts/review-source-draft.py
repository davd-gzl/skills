"""Write the local comment draft for a source-only round from its assembled evidence."""

import json
from pathlib import Path
import sys


def main():
    directory, repo, number, head = sys.argv[1:]
    round_dir = Path(directory)
    result = json.loads((round_dir / 'result.json').read_text())
    if result.get('source_only') is not True or result.get('sha') != head:
        raise SystemExit('source draft requires a source-only result for the pinned head')
    rows = json.loads((round_dir / 'rows.json').read_text())
    # A judge's summary, where its confirmed_by entry names the row's own file and line.
    summaries = {(row.get('index'), row.get('file'), row.get('line')): ' '.join(str(row.get('tldr', '')).split())
                 for row in result.get('confirmed_by', [])}
    lines = [
        f'# Review: [#{number}](https://github.com/{repo}/pull/{number})',
        'Event: COMMENT',
        'Status: local draft, source evidence',
        f'Commit: {head}',
        '',
        '## Body',
        '',
        # A source-only round builds and runs nothing, so no finding posts until a reproduction outside it confirms it.
        'Nothing is posted from this round: it read the source without building or running it, and every finding waits '
        'for a reproduction.',
    ]
    # Every disclosure and every row assemble tagged, refuted or not, since no judge ran a check here; then every other
    # finding not refuted but a Nit, a Suggestion or a missing test, a band spelled any way or none counting. Disclosures first.
    small = ('nit', 'suggestion', 'missing test')
    open_rows = [row for row in rows if row.get('disclosure') or row.get('needs_reproduction') or (
        row.get('state') != 'REFUTED' and str(row.get('band') or '').strip().lower() not in small)]
    open_rows.sort(key=lambda row: not row.get('disclosure'))
    if open_rows or result.get('thin'):
        lines.extend(['', '## Decisions needed', ''])
        for row in open_rows:
            kind = 'Disclosure to verify' if row.get('disclosure') else 'Needs reproduction'
            summary = summaries.get((row['index'], row['file'], row['line']), '')
            lines.append(f"- **{kind}** · {row.get('state') or 'no state'} on source · {row.get('band') or 'no band'} · `{row['file']}:{row['line']}`"
                         + (f' — {summary}' if summary else ''))
        if result.get('thin'):
            lines.append(f"- {len(result['thin'])} coverage items remain open. See [thin.json](thin.json).")
    lines.extend(['', '[Evidence and checks](findings.md) · [Review record](claims.md) · [Models and effort](models.json)', ''])
    (round_dir / 'comment.md').write_text('\n'.join(lines), encoding='utf-8')


if __name__ == '__main__':
    main()
