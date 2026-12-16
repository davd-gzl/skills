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
    confirmed = {row['index']: row for row in result.get('confirmed_by', [])}
    lines = [
        f'# Review: [#{number}](https://github.com/{repo}/pull/{number})',
        'Event: COMMENT',
        'Status: local draft, source evidence',
        f'Commit: {head}',
        '',
        '## Body',
        '',
    ]
    posted = set()
    for row in rows:
        checked = confirmed.get(row['index'])
        if row['state'] == 'CONFIRMED' and checked and checked.get('file') == row['file'] and checked.get('line') == row['line']:
            summary = ' '.join(checked['tldr'].split())
            if summary:
                # A disclosure posts only CONFIRMED, as a Related Body bullet, where round assemble let it through.
                opener = ('Related critical: ' if row['band'] == 'Critical' else 'Related: ') if row.get('disclosure') else ''
                lines.append(f"- {opener}`{row['file']}:{row['line']}` — {summary}")
                posted.add(row['index'])
    if lines[-1] == '':
        lines.append('Source coverage is still open.' if result.get('thin') else 'The source review has no confirmed comment to carry forward.')
    # Every other disclosure stays out of the Body until a judge verifies it.
    unverified = [row for row in rows if row.get('disclosure') and row['index'] not in posted]
    pending = [row for row in rows if row['needs_reproduction'] and not row.get('disclosure')]
    if unverified or pending or result.get('thin'):
        lines.extend(['', '## Decisions needed', ''])
        for row in unverified:
            lines.append(f"- **Disclosure to verify** · {row['state']} · `{row['file']}:{row['line']}`")
        for row in pending:
            lines.append(f"- **Needs reproduction** · {row['state']} · `{row['file']}:{row['line']}`")
        if result.get('thin'):
            lines.append(f"- {len(result['thin'])} coverage items remain open. See [thin.json](thin.json).")
    lines.extend(['', '[Evidence and checks](findings.md) · [Review record](claims.md) · [Models and effort](models.json)', ''])
    (round_dir / 'comment.md').write_text('\n'.join(lines), encoding='utf-8')


if __name__ == '__main__':
    main()
