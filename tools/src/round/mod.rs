// NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
//! The deterministic steps of a review round, one subcommand each. Prose in skills/review.md
//! names the step; this binary runs it, so no agent turn does. `links` checks every blob link
//! of a round, `prior` carries the earlier rounds' checks to the head.
mod applied;
mod assemble;
pub mod catalog;
mod check;
mod draft;
mod links;
mod prior;
mod risk;
mod stop;

use std::collections::HashMap;
use std::path::Path;
use std::process::Command;

pub use applied::applied;
pub use assemble::{assemble_cmd, Row as ClaimRow};
pub use check::{check_cmd, Hit};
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

  risk <repo> <base> <head> [--prior <slug dir>] [--keywords <file>] [--critical-paths <list>] [--out <file>] [--json <file>]
      Every changed file ranked hot, warm or cold from what git and the diff carry: a
      guard removed, a catalog keyword added, no test touched, fix commits in its
      history, its size, a finding an earlier round confirmed in it. A code file whose
      path has a segment, a directory or its name without the extension, naming a
      critical domain is hot on its own, as a removed guard is: consensus, crypto, auth,
      keys, signer, bank, wallet, payment and fee, or the comma list --critical-paths
      gives instead. Tests and generated files are cold. Docs are ranked by their keywords. The table to --out, else
      to stdout; JSON to --json.

  assemble <round dir> [--repo <head worktree>] [--sha <sha>] [--base <merge base>] [--risk <risk.json>] [--url <blob url base>] [--own-pr yes]
           [--title <text>] [--shape <text>] [--evidence yes] [--combined yes] [--disclosure-in-review yes]
           [--pr <owner/repo>#<n>]
      With --pr, the pull request's head through gh pr view first: a head other than
      --sha exits 1 naming both and writes nothing; gh failing is a warning.
      claims.md and findings.md from the round's verdicts as data: candidates/*.json, what
      each finder returned, and verdicts/*.json, what each
      verifier returned. claims.md opens on the Findings table, a block per row and the
      rows the finders cleared, then the Record, one row per verdict joined
      to its candidate, its Check the one the judge says it ran, else the candidate's, its
      last column the mechanism slug the judge named, and one per candidate no verifier reached,
      the hit rate per tier and an empty Completeness section; findings.md one
      block per anchor in posting order, two findings on one file:line sharing its block
      row after row, each header closed with the highest band of its rows as
      ' · <Band>', which is what post-review.sh --list and --band read, and SKIP in
      front where every row is held, UNVERIFIED, a candidate no judge reached included, or PLAUSIBLE that two judges split on.
      A block whose line no hunk of git diff <base> <sha> covers sits outside the diff, and
      goes under ## Body as a bullet with no anchor; where that diff yields no hunk, a block
      on a file the --risk table does not list does. A block outside the diff that ships SKIP
      keeps its own ## SKIP section. Exit 1 when a row's file:line is not at the head.
      claims.md opens on a Verdict: line per review-judge/calibration.md. A CONFIRMED Critical
      or Warning outside test code with a proven branch-added consequence yields REQUEST CHANGES.
      Inherited and unresolved serious findings yield COMMENT. A round where no judge ran any
      Critical or Warning reads UNVERIFIED. Optional round-dir bands.json corrects the bands of
      assembled rows using an array of objects with index, band and reason. It preserves the
      evidence and state. Every craft Nit past the third, ranked by
      its state and the how: part of its evidence, ships SKIP with its reason. A verdict with
      a how field has its line composed from its how, where, tried, head, base and fix
      fields, in that order, over any evidence string, as the runner does, before any check
      reads it. A REFUTED verdict with no refuted_by and no head: part reads UNVERIFIED,
      downgraded with its reason. --evidence yes
      reads each verdict's evidence line per review-judge/SKILL.md: a verdict lacking how: or
      where: is rejected, its candidate left unjudged, or, where it joins none, an UNVERIFIED
      row at its own file:line, and the exit is 1; the who: part is
      written from the verdicts on its index; a CONFIRMED Critical or Warning with no base:
      part reads PLAUSIBLE and says why. --combined yes ships every band below Warning SKIP
      with its reason. A candidates/ or verdicts/ file carrying disclosure true anywhere
      writes nothing and exits 3, naming the file, unless --disclosure-in-review yes, where
      the repository is itself the private tree a disclosure goes to and it assembles as any
      other finding. Last, the draft's mechanical lines, from result.json, models.json and the
      verdicts: with no comment_*.md, a skeleton comment_<drafting model>.md; over an unposted
      review draft, its Status: line, its ### Finders and judges section, each finding's fold,
      every judge named by model with its how, and the Nits fold of the sections saying
      'Not posted: in the Nits fold.', every other line kept. --pr reads the Status: line; a draft
      carrying Posted:, one that changed while assemble ran, a source-only round and an
      --own-pr yes round are left alone.

  sections --catalog <file> --diff <repo> <base> <head>
      The catalog sections the diff touches, as JSON on stdout, in the catalog's order:
      each with its changed code and test files and its lines, what breaks there; the
      files only the final ## Excluded section owns under excluded, with no line; and
      every changed code file no section owns under unmapped. A test file
      rides with its code and touches no section alone, and docs, config and
      generated files belong to no section.

  applied <round dir> --repo <git dir> --commit <sha>:<rows> [--commit <sha>:<rows> ...]
      The ## Applied table of <round dir>/claims.md, the one prior --applied parses: one row
      per --commit in the order given, its short sha, the rows it closes, comma-separated, and
      its subject read from the repository. The rows never ride in the commit message, which
      may land on a public repository. The section's first table is replaced and its prose
      kept; a claims.md with no such section gets one at the end. Exit 1, writing nothing,
      when no --commit is given or one names a row claims.md lacks; 2 when a sha is not a
      commit of the repository.

  check <round dir> [--overview <file>] [--out <file>] [--private <file>]
      --private names, one per line, that the draft, claims.md, candidates/ and verdicts/
      must not carry, whole words: each hit is a row and the exit is 1.
      The mechanical checks over the round's comment_*.md and the overview.md
      beside the directory: an em-dash outside a fence, a visible sentence ending in a
      question mark, a finding header without its [gh] link or without its ' · <Band>'
      tag, a phrase that points at the page, a Full review: line, a bullet above the
      first section. On a review draft, whose Event: is APPROVE, REQUEST_CHANGES or
      COMMENT, a line 1 that is not its # title, an Event: heavier than the Verdict:'s
      default and a Body naming an anchored finding's path:line are hits too, and so is a line
      round assemble writes, missing: the Status: line, ### Finders and judges or its
      tables, a finding's fold, a CONFIRMED or PLAUSIBLE model without its (<how>), a Nits
      fold miscounted, and on a security fix a confirmed Nit still posted inline. A round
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
      header, a line is not '<Band> <file:line>' or 'none'.";

/// The exit codes of each subcommand `--help` covers, one line per code.
const EXIT_CODES: [(&str, &str); 6] = [
    (
        "assemble",
        "  0  claims.md and findings.md written, nothing left to act on.
  1  both written, and at least one line to act on:
       anchor miss: <row>   a row's file:line is not at the head; move the anchor
       ungated: <why>       no verdict behind any Critical or Warning candidate
       unsettled: <row>     under --own-pr yes, a row still PLAUSIBLE or UNVERIFIED
       rejected: <verdict>  under --evidence yes, a verdict whose evidence lacks how: or where:
  2  usage: a bad argument, no candidates/*.json and no verdicts/*.json, a file that is not
     JSON, an unreadable --risk, or git diff failing;
     nothing written.
  3  a candidates/ or verdicts/ file carries disclosure true, named on stderr, and no
     --disclosure-in-review yes; nothing written, the finding goes to the user before any draft.",
    ),
    (
        "sections",
        "  0  every changed code file maps to a section or to ## Excluded; the JSON printed.
  1  the JSON printed, and at least one changed code file maps to no section: listed under
     unmapped, and on stderr as unmapped: <file>. Add it to a section or to ## Excluded.
  2  usage: a bad argument, --catalog or --diff missing, an unreadable or malformed catalog,
     each fault named with its line, or git diff failing.",
    ),
    (
        "applied",
        "  0  the ## Applied table written into <round dir>/claims.md.
  1  nothing written: no --commit given, or a --commit names a row claims.md lacks.
  2  usage: a bad argument, no --repo, a --commit not <sha>:<rows>, an unreadable
     claims.md, a sha that is not a commit of the repository; nothing written.",
    ),
    (
        "stop",
        "  0  the loop stops: no Critical or Warning left, or every one sits on the fix's
     changed lines or repeats an earlier round's mechanism.
  1  another pass: a Critical or Warning sits outside the fix or has no file:line anchor.
  2  usage: --repo, --prev or --head missing, an unreadable input, a line of a list that
     is not '<Band> <file:line>' or 'none', a sha that is not a commit, or an unreadable
     --prior.",
    ),
    (
        "links",
        "  0  every link resolves; the table written to links.md or --out.
  1  the table written, and at least one link misses.
  2  usage: a bad argument, an unreadable round directory, or an output that cannot be
     written.",
    ),
    (
        "check",
        "  0  no hit; check.md written.
  1  at least one hit, printed and written to check.md.
  2  usage: a bad argument, or a directory with neither a draft nor a record.",
    ),
];

/// `round <sub> --help`: the subcommand's block of `USAGE`, its arguments and what it does, then
/// its exit codes. None for a subcommand with no exit-code table.
pub fn help(sub: &str) -> Option<String> {
    let codes = EXIT_CODES.iter().find(|(name, _)| *name == sub)?.1;
    let block = USAGE
        .split("\n\n")
        .find(|b| b.trim_start().starts_with(&format!("{sub} ")))?;
    Some(format!("round {}\n\nExit codes:\n{codes}\n", block.trim_start()))
}

pub fn dispatch(args: &[String]) -> i32 {
    if args.get(1).is_some_and(|a| a == "--help") {
        if let Some(text) = help(&args[0]) {
            print!("{text}");
            return 0;
        }
    }
    match args.first().map(String::as_str) {
        Some("links") if args.len() >= 2 => links(&args[1..]),
        Some("prior") if args.len() >= 2 => prior(&args[1..]),
        Some("risk") if args.len() >= 4 => risk(&args[1..]),
        Some("assemble") if args.len() >= 2 => assemble_cmd(&args[1..]),
        Some("applied") if args.len() >= 2 => applied(&args[1..]),
        Some("check") if args.len() >= 2 => check_cmd(&args[1..]),
        Some("stop") if args.len() >= 2 => stop(&args[1..]),
        Some("sections") if args.len() >= 2 => catalog::sections_cmd(&args[1..]),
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
    fn each_help_exits_zero_and_lists_its_arguments_and_exit_codes() {
        for sub in ["assemble", "applied", "stop", "links", "check", "sections"] {
            assert_eq!(dispatch(&args(&[sub, "--help"])), 0, "{sub}");
            let text = help(sub).unwrap();
            assert!(text.starts_with(&format!("round {sub} <")) || text.starts_with(&format!("round {sub} --")), "{text}");
            assert!(text.contains("\n\nExit codes:\n  0  "), "{text}");
            assert!(text.contains("\n  1  ") && text.contains("\n  2  usage"), "{text}");
        }
        let assemble = help("assemble").unwrap();
        for kind in ["anchor miss:", "ungated:", "unsettled:", "rejected:", "\n  3  "] {
            assert!(assemble.contains(kind), "{kind}: {assemble}");
        }
        assert!(assemble.contains("--evidence yes") && !assemble.contains("\n  applied <"), "one block only: {assemble}");
        assert!(help("prior").is_none() && help("nope").is_none());
    }

    #[test]
    fn dispatch_usage() {
        assert_eq!(dispatch(&[]), 2);
        assert_eq!(dispatch(&args(&["nope"])), 2);
        assert_eq!(dispatch(&args(&["links"])), 2);
    }
}
