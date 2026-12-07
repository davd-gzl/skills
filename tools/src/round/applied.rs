//! `round applied`: the `## Applied` table of a round's `claims.md`, written from the fix
//! commits the loop names, `--commit <sha>:<rows>` each, so no agent retypes a sha or a subject.
//! The rows ride on the command line and never in the commit message: a fix commit lands on the
//! pull request's head repository, which may be public, and a row number there names a private
//! round. The table is the shape `prior::applied_rows` parses, one row per commit,
//! `| <sha> | <rows> | <subject> |`.
use super::{command, parse_row, USAGE};
use std::collections::HashSet;
use std::fs;
use std::path::Path;

/// One fix commit: its short sha, the rows it closes, its subject.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Fix {
    sha: String,
    rows: Vec<usize>,
    subject: String,
}

/// A `--commit` value: the sha as given and the rows it closes.
type Named = (String, Vec<usize>);

/// The arguments after the round directory: `--repo` once, `--commit` any number of times.
fn parse(args: &[String]) -> Result<(String, Vec<Named>), String> {
    let mut repo = None;
    let mut commits = Vec::new();
    let mut i = 1;
    while i < args.len() {
        let value = args.get(i + 1).ok_or_else(|| format!("applied: {} takes a value", args[i]))?;
        match args[i].as_str() {
            "--repo" => repo = Some(value.clone()),
            "--commit" => {
                let (sha, rows) = value
                    .split_once(':')
                    .ok_or_else(|| format!("applied: --commit {value} is not <sha>:<rows>"))?;
                let rows: Vec<usize> = rows
                    .split(',')
                    .map(|n| n.trim().parse::<usize>())
                    .collect::<Result<_, _>>()
                    .map_err(|_| format!("applied: --commit {value}: the rows are not a comma-separated list of numbers"))?;
                commits.push((sha.to_string(), rows));
            }
            other => return Err(format!("unexpected argument {other}")),
        }
        i += 2;
    }
    Ok((repo.ok_or("applied: --repo is required")?, commits))
}

/// Each named commit with its short sha and subject, read from the repository.
fn fixes(repo: &str, commits: &[(String, Vec<usize>)]) -> Result<Vec<Fix>, String> {
    let mut out = Vec::new();
    for (sha, rows) in commits {
        let shown = command("git", &["-C", repo, "log", "-1", "--abbrev=9", "--format=%h%x1f%s", sha, "--"])
            .map_err(|why| format!("applied: {sha} is not a commit of {repo}: {why}"))?;
        let shown = String::from_utf8_lossy(&shown);
        let (short, subject) = shown.trim_end().split_once('\x1f').unwrap_or((sha, ""));
        out.push(Fix { sha: short.to_string(), rows: rows.clone(), subject: subject.to_string() });
    }
    Ok(out)
}

/// The table, the shape `prior::applied_rows` reads. A `|` in a subject becomes `/`: that regex
/// ends the What cell at any pipe, an escaped one included.
fn table(fixes: &[Fix]) -> String {
    let mut out = String::from("| Commit | Findings | What changed |\n| --- | --- | --- |\n");
    for f in fixes {
        let rows: Vec<String> = f.rows.iter().map(usize::to_string).collect();
        out.push_str(&format!("| {} | {} | {} |\n", f.sha, rows.join(", "), f.subject.replace('|', "/")));
    }
    out
}

/// `claims.md` with its `## Applied` section opening on `table`: the section's first table
/// replaced and the prose around it kept, or a new section at the end.
fn with_table(claims: &str, table: &str) -> String {
    let lines: Vec<&str> = claims.split_inclusive('\n').collect();
    let heading = lines.iter().position(|l| {
        l.strip_prefix("## ").is_some_and(|rest| rest.trim().eq_ignore_ascii_case("applied"))
    });
    let Some(at) = heading else {
        let sep = if claims.is_empty() || claims.ends_with("\n\n") {
            ""
        } else if claims.ends_with('\n') {
            "\n"
        } else {
            "\n\n"
        };
        return format!("{claims}{sep}## Applied\n\n{table}");
    };
    let end = lines[at + 1..]
        .iter()
        .position(|l| l.starts_with("## "))
        .map_or(lines.len(), |i| at + 1 + i);
    let body = &lines[at + 1..end];
    let first = body.iter().position(|l| l.starts_with('|'));
    let mut out: String = lines[..=at].concat();
    match first {
        Some(start) => {
            let stop = body[start..].iter().position(|l| !l.starts_with('|')).map_or(body.len(), |i| start + i);
            out.push_str(&body[..start].concat());
            out.push_str(table);
            out.push_str(&body[stop..].concat());
        }
        None => {
            out.push('\n');
            out.push_str(table);
            let rest = body.concat();
            if !rest.trim().is_empty() && !rest.starts_with('\n') {
                out.push('\n');
            }
            out.push_str(&rest);
        }
    }
    out.push_str(&lines[end..].concat());
    out
}

/// The command: `round applied <round dir> --repo <git dir> --commit <sha>:<rows> ...`. Writes the
/// table into `<round dir>/claims.md`, one row per `--commit` in the order given; exits 1 writing
/// nothing when no `--commit` is given or one names a row `claims.md` lacks.
pub fn applied(args: &[String]) -> i32 {
    match run(args) {
        Ok(line) => {
            println!("{line}");
            0
        }
        Err((code, why)) => {
            if code == 2 {
                eprintln!("{why}\n\n{USAGE}");
            } else {
                eprintln!("{why}");
            }
            code
        }
    }
}

fn run(args: &[String]) -> Result<String, (i32, String)> {
    let usage = |why: String| (2, why);
    let round = Path::new(&args[0]);
    let (repo, commits) = parse(args).map_err(usage)?;
    let path = round.join("claims.md");
    let claims = fs::read_to_string(&path).map_err(|e| usage(format!("{}: {e}", path.display())))?;
    if commits.is_empty() {
        return Err((1, "applied: no --commit <sha>:<rows> given; nothing written".to_string()));
    }
    let known: HashSet<usize> = claims.lines().filter_map(parse_row).filter_map(|r| r.index).collect();
    let unknown: Vec<String> = commits
        .iter()
        .flat_map(|(sha, rows)| rows.iter().filter(|n| !known.contains(n)).map(move |n| format!("{sha} names row {n}")))
        .collect();
    if !unknown.is_empty() {
        return Err((1, format!("applied: {} has no such row: {}; nothing written", path.display(), unknown.join(", "))));
    }
    let fixes = fixes(&repo, &commits).map_err(usage)?;
    fs::write(&path, with_table(&claims, &table(&fixes))).map_err(|e| (2, format!("{}: {e}", path.display())))?;
    Ok(format!(
        "applied: {} commits close {} rows; the ## Applied table of {} written",
        fixes.len(),
        fixes.iter().map(|f| f.rows.len()).sum::<usize>(),
        path.display()
    ))
}

#[cfg(test)]
mod tests {
    use super::super::applied_rows;
    use super::super::testutil::{git, tmp};
    use super::*;

    const RECORD: &str = "# Claims\n\n## Record\n\n| # | State | Band | file:line | Check | Tier | Mechanism |\n| --- | --- | --- | --- | --- | --- | --- |\n| 1 | CONFIRMED | Warning | f.go:2 | go test | | |\n| 2 | CONFIRMED | Nit | f.go:4 | grep | | |\n| 3 | CONFIRMED | Nit | f.go:6 | grep | | |\n";

    /// A repository with a base commit and two fix commits after it; returns the directory and
    /// the two fixes' full shas, oldest first.
    fn fixed_repo(name: &str) -> (std::path::PathBuf, String, String) {
        let dir = tmp(name);
        git(&dir, &["init", "-q"]);
        fs::write(dir.join("f.go"), "a\n").unwrap();
        git(&dir, &["add", "."]);
        git(&dir, &["commit", "-qm", "base"]);
        let mut shas = Vec::new();
        for subject in ["fix: clamp the TTL | at the setter", "style: rename the shadowing binding"] {
            fs::write(dir.join("f.go"), format!("{subject}\n")).unwrap();
            git(&dir, &["commit", "-qam", subject]);
            shas.push(git(&dir, &["rev-parse", "HEAD"]));
        }
        (dir, shas[0].clone(), shas[1].clone())
    }

    fn run_in(round: &Path, repo: &Path, commits: &[String]) -> i32 {
        let mut args = vec![round.display().to_string(), "--repo".into(), repo.display().to_string()];
        for c in commits {
            args.extend(["--commit".to_string(), c.clone()]);
        }
        applied(&args)
    }

    #[test]
    fn the_table_comes_from_the_named_commits_and_round_prior_reads_it() {
        let (repo, first, last) = fixed_repo("applied-repo");
        let round = tmp("applied-round");
        fs::write(round.join("claims.md"), format!("{RECORD}\n## Retro\n\nkept\n")).unwrap();
        assert_eq!(run_in(&round, &repo, &[format!("{first}:1,3"), format!("{last}:2")]), 0);
        let claims = fs::read_to_string(round.join("claims.md")).unwrap();
        let (a, z) = (&first[..9], &last[..9]);
        assert!(
            claims.ends_with(&format!(
                "## Retro\n\nkept\n\n## Applied\n\n| Commit | Findings | What changed |\n| --- | --- | --- |\n| {a} | 1, 3 | fix: clamp the TTL / at the setter |\n| {z} | 2 | style: rename the shadowing binding |\n"
            )),
            "{claims}"
        );
        let rows = applied_rows(&claims);
        assert_eq!(rows.len(), 2, "{claims}");
        assert_eq!(rows[0].findings, vec![1, 3]);
        assert_eq!(rows[0].what, "fix: clamp the TTL / at the setter", "the What cell reads whole");
        assert_eq!(rows[1].commit, z);
        assert_eq!(rows[1].what, "style: rename the shadowing binding");
        let message = git(&repo, &["log", "-1", "--format=%B", &first]);
        assert!(!message.contains('1') && !message.contains("Review"), "the rows stay off the commit: {message}");
    }

    #[test]
    fn a_rerun_replaces_the_table_and_keeps_the_prose() {
        let (repo, first, last) = fixed_repo("applied-rerun-repo");
        let round = tmp("applied-rerun");
        fs::write(
            round.join("claims.md"),
            format!("{RECORD}\n## Applied\n\n| Commit | Findings | What changed |\n| --- | --- | --- |\n| deadbeef1 | 9 | stale |\n\nRow 4 waits on the author.\n\n## Retro\n\nkept\n"),
        )
        .unwrap();
        assert_eq!(run_in(&round, &repo, &[format!("{first}:1, 3"), format!("{last}:2")]), 0);
        let claims = fs::read_to_string(round.join("claims.md")).unwrap();
        assert!(!claims.contains("deadbeef1"), "{claims}");
        assert_eq!(claims.matches("## Applied").count(), 1, "{claims}");
        assert!(claims.contains(" | 2 | style: rename the shadowing binding |\n\nRow 4 waits on the author.\n\n## Retro\n\nkept\n"), "{claims}");
        assert_eq!(applied_rows(&claims).len(), 2);
    }

    #[test]
    fn a_section_with_prose_alone_opens_on_the_table() {
        let out = with_table("## Applied\nRow 4 waits.\n", "| T |\n");
        assert_eq!(out, "## Applied\n\n| T |\n\nRow 4 waits.\n");
    }

    #[test]
    fn a_row_claims_md_lacks_or_no_commit_writes_nothing_and_exits_one() {
        let (repo, first, _) = fixed_repo("applied-unknown-repo");
        let round = tmp("applied-unknown");
        fs::write(round.join("claims.md"), RECORD).unwrap();
        assert_eq!(run_in(&round, &repo, &[format!("{first}:1,4")]), 1);
        assert_eq!(run_in(&round, &repo, &[]), 1, "no --commit");
        assert_eq!(fs::read_to_string(round.join("claims.md")).unwrap(), RECORD);
        assert_eq!(run_in(&round, &repo, &[format!("{first}:one")]), 2, "rows are numbers");
        assert_eq!(run_in(&round, &repo, &["0000000000:1".to_string()]), 2, "a sha the repository lacks");
        assert_eq!(applied(&[round.display().to_string()]), 2, "--repo is required");
    }
}
