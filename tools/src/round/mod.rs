// NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
//! The deterministic steps of a review round, one subcommand each. Prose in skills/review.md
//! names the step; this binary runs it, so no agent turn does. `links` checks every blob link
//! of a round, `prior` carries the earlier rounds' checks to the head.
mod assemble;
mod check;
mod dispatch;
mod links;
mod prior;
mod risk;
mod stop;

use std::collections::HashMap;
use std::path::Path;
use std::process::Command;

pub use assemble::{assemble_cmd, Row as ClaimRow};
pub use check::{check_cmd, Hit};
pub use dispatch::{dispatch_cmd, Bundle};
pub use links::{find_links, judge, links, Blob, Link, Verdict};
pub use prior::{
    applied_rows, applied_to_json, checks_to_json, json_string, parse_row, prior, AppliedFix,
    AppliedRow, Hunk, LineMap, PriorCheck, Row,
};
pub use risk::{rank, risk, FileRisk, Kind, Tier};
pub use stop::{blocking_rows, place_rows, stop, touches, Blocking, Place};

pub const USAGE: &str = "round <subcommand> ...

  links <round dir> [--repo <git dir>] [--out <file>]
      Every blob link in the round's comment_*.md and the overview.md beside it: the
      file at the pinned sha, through git show when --repo holds the commit, else gh
      api, and the #L range inside it. One row per link into <round dir>/links.md,
      exit 1 when any link misses; a file the forge could not serve says why.

  prior <slug dir> --repo <git dir> --sha <head sha> [--json <file>] [--applied <file>]
      The Check cell of every candidate row in the slug's earlier claims.md files,
      keyed file:line at the head: a row's line is mapped from its round's sha to the
      head through git diff, and a row whose line the head removed is dropped. A row
      with no file:line anchor is counted and left out. The State and Observed cells
      never leave the file. JSON to --json, else to stdout. --applied writes the other
      half, what an earlier round's ## Applied table says a commit already fixed, keyed
      at the head the same way, so a finder is not sent to re-find it.

  risk <repo> <base> <head> [--prior <slug dir>] [--keywords <file>] [--out <file>] [--json <file>]
      Every changed file ranked hot, warm or cold from what git and the diff carry: a
      guard removed, a catalog keyword added, no test touched, fix commits in its
      history, its size, a finding an earlier round confirmed in it. Docs, tests and
      generated files are cold. The table to --out, else to stdout; JSON to --json.

  dispatch <repo> <base> <head> [--risk <risk.json>] [--catalog 1] [--diff-dir <dir>] [--json <file>] [--out <file>]
      The changed files cut into bundles by category: code and tests by directory, small
      directories merged with a sibling, a bundle over the ceiling split by file, docs and
      config in one bundle, generated files skipped. Each bundle lists the angles it has
      material for and the finders it earns: one per angle, or one carrying every angle
      under the floor. --diff-dir writes each bundle's diff with its enclosing functions
      and a comment-blanked twin. The table to --out, else to stdout; JSON to --json.

  assemble <round dir> [--repo <head worktree>] [--sha <sha>] [--base <merge base>] [--risk <risk.json>] [--url <blob url base>] [--own-pr yes]
           [--title <text>] [--shape <text>]
      claims.md and findings.md from the round's verdicts as data: candidates/*.json, what
      each finder, the reflector and the critic returned, and verdicts/*.json, what each
      verifier returned. claims.md opens on the Findings table, a block per row and the
      rows the finders cleared, then the Record, one row per verdict joined
      to its candidate, its Check the one the judge says it ran, else the candidate's, its
      last column the mechanism slug the judge named, and one per candidate no verifier reached,
      the hit rate per tier and an empty Completeness section; findings.md one
      block per anchor in posting order, two findings on one file:line sharing its block
      row after row, each header closed with the highest band of its rows as
      ' · <Band>', which is what post-review.sh --list and --band read, and SKIP in
      front where every row is a PLAUSIBLE Nit, Suggestion or Missing test or an UNVERIFIED
      row, which no judge ran.
      A block whose line no hunk of git diff <base> <sha> covers sits outside the diff, and
      goes under ## Body as a bullet with no anchor; where that diff yields no hunk, a block
      on a file the --risk table does not list does. A block outside the diff that ships SKIP
      keeps its own ## SKIP section. Exit 1 when a row's file:line is not at the head.

  check <round dir> [--overview <file>] [--out <file>] [--private <file>]
      --private names, one per line, that the draft, claims.md, candidates/ and verdicts/
      must not carry, whole words: each hit is a row and the exit is 1.
      The mechanical half of the text pass over the round's comment_*.md and the overview.md
      beside the directory: an em-dash outside a fence, a visible sentence ending in a
      question mark, a finding header without its [gh] link or without its ' · <Band>'
      tag, a phrase that points at the page, a Full review: line, a bullet above the
      first section. On a review draft, whose Event: is APPROVE, REQUEST_CHANGES or
      COMMENT, a line 1 that is not its # title, an Event: heavier than the Verdict:'s
      default and a Body naming an anchored finding's path:line are hits too. A round
      with no draft, an Own PR round, gets the record checks alone; a directory with
      neither a draft nor a record exits 2. One row per hit into
      <round dir>/check.md; exit 1 on any.

  stop <claims.md or list> --repo <git dir> --prev <sha> --head <sha> [--prior <slug dir>]
      Whether a fix loop stops after this pass or round: every Critical and Warning
      row of a Candidates table no judge refuted, or every '<Band> <file:line>' line
      of a pass's own list, placed against git diff -U0 -M <prev> <head>, the diff the
      pass before wrote, every commit between the shas counted, new work included. A
      row is on the fix when its file:line falls inside a hunk's added lines, or
      beside a pure deletion. With --prior, a Warning is on the fix too when its
      Mechanism cell names the mechanism of an unrefuted Critical or Warning row in a
      round of the slug numbered below the input's, a row the author held included;
      a claims.md with no Mechanism column matches nothing. One line per row, its
      mechanism after it and the earlier round it repeats; exit 0 when no such
      row is left or every one is on the fix, 1 when one sits outside it or has no
      file:line anchor, 2 when a sha is not a commit or, in input with no Candidates
      header, a line is not '<Band> <file:line>' or 'none'. With --prior, exit 3 after
      that verdict's line when a Warning sits on the fix in a file where the round
      just before had a Warning on its own fix, each round's head read off its
      <n>-<sha> directory and rounds at one head read as one: a redesign is measured
      before the next fix. An earlier round with no Candidates table or a head that
      is not a commit skips that check, said on stderr.";

pub fn dispatch(args: &[String]) -> i32 {
    match args.first().map(String::as_str) {
        Some("links") if args.len() >= 2 => links(&args[1..]),
        Some("prior") if args.len() >= 2 => prior(&args[1..]),
        Some("risk") if args.len() >= 4 => risk(&args[1..]),
        Some("dispatch") if args.len() >= 4 => dispatch_cmd(&args[1..]),
        Some("assemble") if args.len() >= 2 => assemble_cmd(&args[1..]),
        Some("check") if args.len() >= 2 => check_cmd(&args[1..]),
        Some("stop") if args.len() >= 2 => stop(&args[1..]),
        _ => {
            eprintln!("{USAGE}");
            2
        }
    }
}

/// The named options after the positional argument: every `--flag value` pair, into a map.
pub fn options(args: &[String]) -> Result<HashMap<String, String>, String> {
    let mut out = HashMap::new();
    let mut i = 1;
    while i < args.len() {
        let flag = args[i].as_str();
        match (flag.strip_prefix("--"), args.get(i + 1)) {
            (Some(name), Some(value)) => {
                out.insert(name.to_string(), value.clone());
                i += 2;
            }
            _ => return Err(format!("unexpected argument {flag}")),
        }
    }
    Ok(out)
}

/// The command's stdout when it succeeds; when it fails or cannot start, its stderr or the
/// spawn error, so the caller can read why.
fn command(cmd: &str, args: &[&str]) -> Result<Vec<u8>, String> {
    let output = Command::new(cmd)
        .args(args)
        .output()
        .map_err(|e| format!("{cmd}: {e}"))?;
    if output.status.success() {
        Ok(output.stdout)
    } else {
        Err(String::from_utf8_lossy(&output.stderr).trim().to_string())
    }
}

/// Lines in a blob, a last line without its newline counted.
pub fn count_lines(bytes: &[u8]) -> usize {
    let newlines = bytes.iter().filter(|&&c| c == b'\n').count();
    let unterminated = bytes.last().map(|&c| c != b'\n').unwrap_or(false);
    if unterminated {
        newlines + 1
    } else {
        newlines
    }
}

fn dir_name(path: &Path) -> String {
    path.file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_default()
}

/// Directories and git repositories the tests build.
#[cfg(test)]
pub(crate) mod testutil {
    use std::fs;
    use std::path::{Path, PathBuf};
    use std::process::Command;

    pub fn tmp(name: &str) -> PathBuf {
        let dir = std::env::temp_dir()
            .join(format!("skills-tools-round-{}", std::process::id()))
            .join(name);
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).unwrap();
        dir
    }

    pub fn git(dir: &Path, args: &[&str]) -> String {
        let output = Command::new("git")
            .arg("-C")
            .arg(dir)
            .args(args)
            .env("GIT_AUTHOR_NAME", "t")
            .env("GIT_AUTHOR_EMAIL", "t@x")
            .env("GIT_COMMITTER_NAME", "t")
            .env("GIT_COMMITTER_EMAIL", "t@x")
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "git {:?}: {}",
            args,
            String::from_utf8_lossy(&output.stderr)
        );
        String::from_utf8_lossy(&output.stdout).trim().to_string()
    }

    /// A repository with f.go at two commits: lines x, y inserted at the top, d deleted, g
    /// appended. Returns the directory and the two short shas.
    pub fn shifted_repo(name: &str) -> (PathBuf, String, String) {
        let dir = tmp(name);
        git(&dir, &["init", "-q"]);
        fs::write(dir.join("f.go"), "a\nb\nc\nd\ne\nf\n").unwrap();
        git(&dir, &["add", "."]);
        git(&dir, &["commit", "-qm", "one"]);
        let first = git(&dir, &["rev-parse", "--short=9", "HEAD"]);
        fs::write(dir.join("f.go"), "x\ny\na\nb\nc\ne\nf\ng\n").unwrap();
        git(&dir, &["add", "."]);
        git(&dir, &["commit", "-qm", "two"]);
        let second = git(&dir, &["rev-parse", "--short=9", "HEAD"]);
        (dir, first, second)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn args(list: &[&str]) -> Vec<String> {
        list.iter().map(|s| s.to_string()).collect()
    }

    #[test]
    fn options_pairs_and_errors() {
        let opts = options(&args(&["x", "--repo", "r", "--out", "o"])).unwrap();
        assert_eq!(opts["repo"], "r");
        assert_eq!(opts["out"], "o");
        assert!(options(&args(&["x", "--repo"])).is_err());
        assert!(options(&args(&["x", "stray"])).is_err());
    }

    #[test]
    fn count_lines_with_and_without_a_final_newline() {
        assert_eq!(count_lines(b""), 0);
        assert_eq!(count_lines(b"a"), 1);
        assert_eq!(count_lines(b"a\n"), 1);
        assert_eq!(count_lines(b"a\nb"), 2);
    }

    #[test]
    fn dispatch_usage() {
        assert_eq!(dispatch(&[]), 2);
        assert_eq!(dispatch(&args(&["nope"])), 2);
        assert_eq!(dispatch(&args(&["links"])), 2);
    }
}
