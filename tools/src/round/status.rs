//! `round status`: where a round stands between the run and `round assemble`, read from the
//! files it wrote, so a stopped or running round is counted without hand-written queries over
//! `candidates/` and `verdicts/`, whose shapes differ.

use std::collections::HashMap;
use std::fs;
use std::path::Path;

use serde_json::Value;

use super::assemble::{build, listed, text, Built};
use super::{dir_name, USAGE};

/// The verdict states in the order a count lists them.
const STATES: [&str; 4] = ["CONFIRMED", "PLAUSIBLE", "REFUTED", "UNVERIFIED"];

/// The command: prints what `status` found and exits per its `EXIT_CODES` entry in `mod.rs`.
pub fn status_cmd(args: &[String]) -> i32 {
    if args.len() != 1 {
        eprintln!("{USAGE}");
        return 2;
    }
    match status(Path::new(&args[0])) {
        Ok((lines, code)) => {
            for line in lines {
                println!("{line}");
            }
            code
        }
        Err(why) => {
            eprintln!("{why}\n\n{USAGE}");
            2
        }
    }
}

/// The lines the command prints and its exit code, from the rows assemble would write: the runner
/// always passes `--evidence yes`.
fn status(round: &Path) -> Result<(Vec<String>, i32), String> {
    let stopped = stopped_by(round)?;
    let opts = HashMap::from([("evidence".to_string(), "yes".to_string())]);
    let built = match build(round, &opts) {
        Ok(b) => b,
        // A runner that stopped before any stage wrote a file still has its reason to give.
        Err(_) if matches!(&stopped, Some(Some(_))) => {
            return Ok((vec![format!("stopped: {}", stopped.flatten().unwrap_or_default())], 1));
        }
        Err(why) => return Err(why),
    };
    if !built.disclosed.is_empty() {
        let line = format!("stopped: disclosure in {}; per Disclosures and older defects in review.md", built.disclosed.join(", "));
        return Ok((vec![line], 3));
    }
    let (lines, stopped) = report(&built, &stopped);
    Ok((lines, i32::from(stopped)))
}

/// The `stopped` the run returned, where `result.json` holds it: `Some(None)` for a run that
/// returned with nothing stopping it, `None` where no result is on disk, an error where the file
/// is not JSON.
fn stopped_by(round: &Path) -> Result<Option<Option<String>>, String> {
    let path = round.join("result.json");
    let Ok(text) = fs::read_to_string(&path) else {
        return Ok(None);
    };
    let value: Value = serde_json::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))?;
    Ok(Some(value.get("stopped").and_then(Value::as_str).map(str::to_string)))
}

/// The lines `status` prints, and whether a stop reason holds: the run's own `stopped`, or,
/// with no result on disk, a row no judge reached.
fn report(b: &Built, stopped: &Option<Option<String>>) -> (Vec<String>, bool) {
    let unjudged = b.rows.iter().filter(|r| r.unrun).count();
    let mut out = vec![format!(
        "status: {} rows, {} judged, {} no judge reached; {} candidate files, {} verdict files",
        b.rows.len(),
        b.rows.len() - unjudged,
        unjudged,
        b.cand_files.len(),
        b.verdict_files.len()
    )];
    for (path, value) in &b.verdict_files {
        let list = listed(value, "verdicts");
        if value.get("verdicts").is_none() && !value.is_array() {
            continue;
        }
        let counts: Vec<String> = STATES
            .iter()
            .map(|s| (s, list.iter().filter(|v| text(v, "state") == *s).count()))
            .filter(|(_, n)| *n > 0)
            .map(|(s, n)| format!("{n} {s}"))
            .collect();
        let name = dir_name(Path::new(path));
        out.push(format!("verdicts/{name}: {} verdicts{}", list.len(), counts.iter().map(|c| format!(", {c}")).collect::<String>()));
    }
    for r in b.rows.iter().filter(|r| r.state == "PLAUSIBLE") {
        let why = if !r.downgraded.is_empty() {
            r.downgraded.as_str()
        } else if r.unrun {
            "no judge reached it"
        } else {
            "its judge read PLAUSIBLE"
        };
        out.push(format!("plausible: #{} {} {}:{}: {why}", r.index, r.band, r.file, r.line));
    }
    for r in &b.rejected {
        out.push(format!("rejected: {r}"));
    }
    let reason = match stopped {
        Some(s) => s.clone(),
        None if unjudged > 0 => Some(format!(
            "no result.json, so the run has not returned or did not finish, and {unjudged} rows no judge reached"
        )),
        None => None,
    };
    out.push(format!("stopped: {}", reason.as_deref().unwrap_or("none")));
    (out, reason.is_some())
}

#[cfg(test)]
mod tests {
    use super::super::testutil::tmp;
    use super::*;

    /// A round with two candidates on two lines and one verdict, CONFIRMED with no base: part.
    fn round(name: &str) -> std::path::PathBuf {
        let round = tmp(&format!("status-{name}"));
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(
            round.join("candidates/find-1.json"),
            r#"{"candidates": [
                {"file": "a.go", "line": 3, "angle": "A", "summary": "s", "verify_by": "go test", "band": "Warning"},
                {"file": "b.go", "line": 9, "angle": "B", "summary": "t", "verify_by": "go test", "band": "Warning"}
              ]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/judge-g1.json"),
            r#"{"verdicts": [{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "a.go", "line": 3, "tldr": "x",
                "how": "unit test", "where": "head and merge base", "head": "FAIL", "tried": "the merge base has no such file"}]}"#,
        )
        .unwrap();
        round
    }

    fn lines(round: &Path) -> (Vec<String>, bool) {
        let (out, code) = status(round).unwrap();
        (out, code == 1)
    }

    #[test]
    fn counts_each_judge_names_each_plausible_row_and_stops_on_a_row_no_judge_reached() {
        let r = round("unfinished");
        let (out, stopped) = lines(&r);
        assert_eq!(out[0], "status: 2 rows, 1 judged, 1 no judge reached; 1 candidate files, 1 verdict files");
        assert_eq!(out[1], "verdicts/judge-g1.json: 1 verdicts, 1 CONFIRMED");
        assert!(out[2].starts_with("plausible: #1 Warning a.go:3: its judge read CONFIRMED, but the evidence carries no base: part"), "{out:?}");
        assert_eq!(out[3], "plausible: #2 Warning b.go:9: no judge reached it");
        assert!(out[4].starts_with("stopped: no result.json") && stopped, "{out:?}");
    }

    #[test]
    fn the_run_s_own_stop_wins_and_a_returned_run_stops_nothing() {
        let r = round("returned");
        fs::write(r.join("result.json"), r#"{"stopped": "disk under 1024 MB: disk: 200 MB free"}"#).unwrap();
        let (out, stopped) = lines(&r);
        assert_eq!((out.last().unwrap().as_str(), stopped), ("stopped: disk under 1024 MB: disk: 200 MB free", true));
        fs::write(r.join("result.json"), r#"{"stopped": null}"#).unwrap();
        let (out, stopped) = lines(&r);
        assert_eq!((out.last().unwrap().as_str(), stopped), ("stopped: none", false));
    }

    #[test]
    fn a_disclosure_exits_three_and_a_bad_call_two() {
        let r = round("disclosed");
        fs::write(r.join("verdicts/judge-g2.json"), r#"{"verdicts": [{"file": "a.go", "line": 3, "disclosure": true}]}"#).unwrap();
        assert_eq!(status_cmd(&[r.display().to_string()]), 3);
        assert_eq!(status_cmd(&[]), 2);
        let empty = tmp("status-empty");
        assert_eq!(status_cmd(&[empty.display().to_string()]), 2);
        fs::write(empty.join("result.json"), "{\"stopped\": \"runner stopped: bo").unwrap();
        assert_eq!(status_cmd(&[empty.display().to_string()]), 2, "a result.json that is not JSON is a bad input");
    }

    #[test]
    fn a_runner_that_stopped_before_any_stage_wrote_still_gives_its_reason() {
        let empty = tmp("status-early");
        fs::write(empty.join("result.json"), r#"{"stopped": "runner stopped: boom"}"#).unwrap();
        assert_eq!(status(&empty).unwrap(), (vec!["stopped: runner stopped: boom".to_string()], 1));
    }
}
