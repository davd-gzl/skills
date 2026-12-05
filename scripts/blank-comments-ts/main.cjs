//
// The comment ranges of JavaScript and TypeScript files, for scripts/blank-comments.py, read by the
// TypeScript compiler.
//
//   printf '%s\0' a.ts b.jsx | node main.cjs <typescript package directory>
//
// Reads NUL-separated paths on stdin and prints one line per path, in order: each comment's UTF-8
// byte range as <start>-<end>, space-separated, end exclusive, or !<error> where the file cannot be
// read. The compiler parses the file, and every token it yields takes the comments in the trivia
// before it and after it: a bare scanner reads a regex literal as a division and the text after a
// template's ${...} as code, which only the parser's context tells apart, so a // inside a string,
// a template, a regex or JSX text is never a comment. A #! line is no comment and stays.
'use strict'
const fs = require('fs')
const ts = require(require('path').join(process.argv[2], 'lib', 'typescript.js'))

const KIND = { '.ts': 'TS', '.mts': 'TS', '.cts': 'TS', '.tsx': 'TSX', '.jsx': 'JSX', '.js': 'JS', '.mjs': 'JS', '.cjs': 'JS' }

function ranges(path, text) {
  const ext = (path.match(/\.[^./]+$/) || [''])[0]
  const sf = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, false, ts.ScriptKind[KIND[ext] || 'JS'])
  // Every token's trivia, from the end of the token before it: the compiler's trailing comments,
  // on that token's line, then its leading ones. JSX text has no trivia: asking for comments where
  // it starts reads the text as one, so those positions, which a list of children starting on the
  // text shares, are left out.
  const starts = new Set(), jsx = new Set()
  const walk = (node) => {
    (node.kind === ts.SyntaxKind.JsxText ? jsx : starts).add(node.pos)
    for (const child of node.getChildren(sf)) walk(child)
  }
  walk(sf)
  const seen = new Map()
  for (const pos of starts) {
    if (jsx.has(pos)) continue
    for (const get of [ts.getTrailingCommentRanges, ts.getLeadingCommentRanges]) {
      for (const r of get(text, pos) || []) seen.set(r.pos, r.end)
    }
  }
  // Positions are UTF-16 offsets; the caller blanks bytes, so each is carried over in order.
  const out = []
  let at = 0, bytes = 0
  const byteAt = (pos) => { bytes += Buffer.byteLength(text.slice(at, pos), 'utf8'); at = pos; return bytes }
  for (const [pos, end] of [...seen].sort((a, b) => a[0] - b[0])) {
    if (pos < at) continue
    out.push(`${byteAt(pos)}-${byteAt(end)}`)
  }
  return out.join(' ')
}

const out = []
for (const p of fs.readFileSync(0, 'utf8').split('\0')) {
  if (!p) continue
  let text
  try { text = fs.readFileSync(p, 'utf8') } catch (e) { out.push('!' + String(e.message).replace(/\n/g, ' ')); continue }
  out.push(ranges(p, text))
}
process.stdout.write(out.length ? out.join('\n') + '\n' : '')
