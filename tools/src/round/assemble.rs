//! `round assemble`: `claims.md` and the draft's skeleton, written from the round's verdicts
//! as data, so the writer composes the text and never retypes a row.
//!
//! Inputs, under the round directory: `candidates/*.json`, what each finder returned,
//! `{"candidates": [...], "dropped": [...]}`; `verdicts/*.json`, what each
//! verifier returned, `{"verdicts": [...]}` or the bare list. Outputs: `claims.md`, the Findings table and one
//! block per finding, the rows the finders cleared, the Record the round tools parse, the hit rate
//! per tier and an empty Completeness section; and
//! `findings.md`, one block per anchor in posting order with everything the writer needs.

use std::collections::{HashMap, HashSet};
use regex::Regex;
use std::fs;
use std::sync::LazyLock;
use std::path::{Path, PathBuf};

use serde_json::Value;

use super::draft::{self, Judgement};
use super::{count_lines, options, USAGE};

/// A verdict's line may sit this far from the candidate's and still be the same finding.
pub(super) const NEAR: usize = 5;

/// The bands in the order the draft posts them, `skills/review-comment.md`.
const BAND_ORDER: [&str; 6] = ["Critical", "Warning", "Missing test", "Nit", "Suggestion", "Refactor"];

/// One candidate a finder returned, merged with any other at the same line.
#[derive(Debug, Clone)]
struct Candidate {
    /// The number the runner gave it in the judge's list, which the judge echoes on its verdict.
    index: Option<usize>,
    file: String,
    line: usize,
    angle: String,
    summary: String,
    verify_by: String,
    band: String,
    /// The model of the finder that raised it, from its file's `share`; a merged line's joined.
    found_by: String,
    /// Whether it, a candidate merged into it, or anything nested in either carries `"disclosure": true`.
    disclosure: bool,
}

/// One row a finder settled without a judge.
#[derive(Debug, Clone)]
struct Dropped {
    angle: String,
    file: String,
    line: usize,
    summary: String,
    settled_by: String,
}

/// One verifier's verdict, as returned.
#[derive(Debug, Clone)]
struct Verdict {
    index: Option<usize>,
    state: String,
    band: String,
    file: String,
    line: usize,
    tldr: String,
    details: String,
    evidence: String,
    repro_path: String,
    refuted_by: String,
    /// The head run's key output, the judge's `head` field: the runner reads a bare REFUTED from
    /// it, never from the `evidence` line, so `read_state` does too.
    head: String,
    angle: String,
    verify_by: String,
    /// The defect class the judge named for a Critical or Warning, a short slug, so `round stop`
    /// can tell a later round's Warning on the same mechanism from a new one.
    mechanism: String,
    /// Whether the judge saw the merge base behave as the head does, when it said.
    base: Option<bool>,
    /// The file the verdict came from, which a rejection names.
    source: String,
    /// How many verdicts on its index share its state, and how many there were, its own counted.
    judges: (usize, usize),
    /// Whether it, anything nested in it, or another verdict or candidate on its index discloses.
    disclosure: bool,
    /// Whether it is the PLAUSIBLE two judges' unsettled split ships, a state no judge wrote.
    split: bool,
    /// Whether no judge read it: the runner wrote it unrun, or its judge stopped on a full disk.
    unrun: bool,
}

/// One row of the Candidates table, a verdict joined to its candidate or a candidate no
/// verifier reached.
#[derive(Debug, Clone)]
pub struct Row {
    pub index: usize,
    pub state: String,
    pub band: String,
    pub file: String,
    pub line: usize,
    pub check: String,
    pub observed: String,
    pub artifact: String,
    pub tier: String,
    pub angle: String,
    pub tldr: String,
    pub details: String,
    pub unrun: bool,
    pub mechanism: String,
    pub base: Option<bool>,
    /// Why the row ships SKIP whatever its state, empty where nothing holds it back: the craft Nit
    /// cap or a combined pull request.
    pub held: String,
    /// Why a judge's CONFIRMED reads PLAUSIBLE, or its REFUTED UNVERIFIED, here; empty where it was
    /// not downgraded.
    pub downgraded: String,
    /// The model of each finder that raised the finding, empty where none recorded one.
    pub found_by: String,
    /// Whether a verdict or a candidate the row joins carries `"disclosure": true`, which the draft
    /// posts only once CONFIRMED.
    pub disclosure: bool,
}

/// Every `.json` file of a directory, by name, so a run is deterministic; an absent
/// directory is an empty list.
pub(super) fn read_json_dir(dir: &Path) -> Result<Vec<(String, Value)>, String> {
    let Ok(entries) = fs::read_dir(dir) else {
        return Ok(Vec::new());
    };
    let mut files: Vec<PathBuf> = entries
        .flatten()
        .map(|e| e.path())
        .filter(|p| p.extension().map(|x| x == "json").unwrap_or(false))
        .collect();
    files.sort();
    let mut out = Vec::new();
    for path in files {
        let text = fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
        let value: Value =
            serde_json::from_str(&text).map_err(|e| format!("{}: {e}", path.display()))?;
        out.push((path.display().to_string(), value));
    }
    Ok(out)
}

/// A string field, empty when absent or not a string.
pub(super) fn text(v: &Value, key: &str) -> String {
    v.get(key)
        .and_then(Value::as_str)
        .unwrap_or("")
        .trim()
        .to_string()
}

/// An integer field, zero when absent; a number written as a string still counts.
fn number(v: &Value, key: &str) -> usize {
    match v.get(key) {
        Some(Value::Number(n)) => n.as_u64().unwrap_or(0) as usize,
        Some(Value::String(s)) => s.trim().parse().unwrap_or(0),
        _ => 0,
    }
}

/// The objects under an array field, none when absent.
fn items<'a>(v: &'a Value, key: &str) -> Vec<&'a Value> {
    v.get(key)
        .and_then(Value::as_array)
        .map(|a| a.iter().filter(|x| x.is_object()).collect())
        .unwrap_or_default()
}

/// A file's main list: the array under its field, or the file itself where a stage saved the
/// list bare, `[...]` for `{"verdicts": [...]}`.
fn listed<'a>(v: &'a Value, key: &str) -> Vec<&'a Value> {
    match v.as_array() {
        Some(a) => a.iter().filter(|x| x.is_object()).collect(),
        None => items(v, key),
    }
}

/// The candidates of every file and every dropped row. A numbered candidate, one the runner
/// put in a judge's list, is its own row, merged only with a copy of the same number. An
/// unnumbered one, a finder's own return, merges by file:line the way the runner merges them,
/// and where a numbered candidate holds its line it is that one's, never a second row or a
/// second check beside it.
fn candidates(files: &[(String, Value)]) -> (Vec<Candidate>, Vec<Dropped>) {
    let mut merged: Vec<Candidate> = Vec::new();
    let mut loose: Vec<Candidate> = Vec::new();
    let mut dropped = Vec::new();
    for (_, value) in files {
        let model = value.get("share").map(finder_of).unwrap_or_default();
        for c in listed(value, "candidates") {
            let cand = Candidate {
                index: c.get("index").and_then(Value::as_u64).map(|n| n as usize),
                file: text(c, "file"),
                line: number(c, "line"),
                angle: text(c, "angle"),
                summary: text(c, "summary"),
                verify_by: text(c, "verify_by"),
                band: text(c, "band"),
                found_by: model.clone(),
                disclosure: discloses(c),
            };
            if cand.file.is_empty() {
                continue;
            }
            if cand.index.is_none() {
                loose.push(cand);
                continue;
            }
            match merged.iter_mut().find(|m| m.index == cand.index) {
                Some(prev) => merge_into(prev, &cand),
                None => merged.push(cand),
            }
        }
        for d in items(value, "dropped") {
            dropped.push(Dropped {
                angle: text(d, "angle"),
                file: text(d, "file"),
                line: number(d, "line"),
                summary: text(d, "summary"),
                settled_by: text(d, "settled_by"),
            });
        }
    }
    for cand in loose {
        let same_line = |m: &Candidate| m.file == cand.file && m.line == cand.line;
        if let Some(numbered) = merged.iter_mut().find(|m| m.index.is_some() && same_line(m)) {
            numbered.disclosure |= cand.disclosure;
            continue;
        }
        match merged.iter_mut().find(|m| m.index.is_none() && same_line(m)) {
            Some(prev) => merge_into(prev, &cand),
            None => merged.push(cand),
        }
    }
    (merged, dropped)
}

/// A second candidate at the same line joins the first: angles, summaries and checks side by
/// side, the higher band kept.
fn merge_into(prev: &mut Candidate, next: &Candidate) {
    if !next.angle.is_empty() && !prev.angle.contains(next.angle.as_str()) {
        prev.angle = format!("{} + {}", prev.angle, next.angle);
    }
    if !next.summary.is_empty() && !prev.summary.split(" | ").any(|x| x == next.summary) {
        prev.summary = format!("{} | {}", prev.summary, next.summary);
    }
    if !next.verify_by.is_empty() && !prev.verify_by.split(" | ").any(|x| x == next.verify_by) {
        prev.verify_by = format!("{} | {}", prev.verify_by, next.verify_by);
    }
    if band_rank(&next.band) < band_rank(&prev.band) {
        prev.band = next.band.clone();
    }
    prev.found_by = join_models(&prev.found_by, &next.found_by);
    prev.disclosure |= next.disclosure;
}

/// A finder as its share records it: the model, then its effort and the skills commit where the share carries them,
/// `model-a at high on skills 2c8b107`. No ", " inside, since `join_models` splits on it.
fn finder_of(share: &Value) -> String {
    let mut out = text(share, "model");
    if out.is_empty() {
        return out;
    }
    let effort = text(share, "effort");
    if !effort.is_empty() {
        out.push_str(&format!(" at {effort}"));
    }
    let skills = text(share, "skills");
    if !skills.is_empty() {
        out.push_str(&format!(" on skills {skills}"));
    }
    out
}

/// Two `found_by` lists as one, each model once, in the order first seen.
fn join_models(a: &str, b: &str) -> String {
    let mut out: Vec<&str> = Vec::new();
    for m in a.split(", ").chain(b.split(", ")) {
        if !m.is_empty() && !out.contains(&m) {
            out.push(m);
        }
    }
    out.join(", ")
}

/// A band's place in the posting order; an unknown band posts last.
fn band_rank(band: &str) -> usize {
    BAND_ORDER
        .iter()
        .position(|b| *b == band)
        .unwrap_or(BAND_ORDER.len())
}

/// The reflector's groups of candidates naming one defect, each a list of `file:line`, from any
/// verdicts file carrying `groups`, groups sharing a member joined as the runner joins them: the
/// runner judges a group once, so its other members join the judged row.
fn groups(files: &[(String, Value)]) -> Vec<Vec<(String, usize)>> {
    let mut out: Vec<Vec<(String, usize)>> = Vec::new();
    let listed = files
        .iter()
        .flat_map(|(_, v)| v.get("groups").and_then(Value::as_array).cloned().unwrap_or_default());
    for g in listed {
        let Some(g) = g.as_array() else { continue };
        let mut merged: Vec<(String, usize)> = g.iter().map(|m| (text(m, "file"), number(m, "line"))).collect();
        out.retain(|o| {
            let touches = o.iter().any(|m| merged.contains(m));
            if touches {
                merged.extend(o.iter().cloned());
            }
            !touches
        });
        merged.sort();
        merged.dedup();
        out.push(merged);
    }
    out
}

/// The verdicts of every file, a later one on an index replacing the earlier.
#[cfg(test)]
fn verdicts(files: &[(String, Value)]) -> Vec<Verdict> {
    latest(raw_verdicts(files))
}

/// The parts a judge may write as fields of their own instead of one `evidence` string, in the
/// order the line carries them.
const EVIDENCE_FIELDS: [&str; 6] = ["how", "where", "tried", "head", "base", "fix"];

/// A verdict's evidence line, as the runner's `evidenceOf` reads it: where it carries a `how`
/// field, the line composed from its `how`, `where`, `tried`, `head`, `base` and `fix` fields, the
/// present ones in that order, a `;` inside a value turned into `,` so no value splits into a false
/// part, so a judge's own wording in `evidence` never fails the parse its fields pass; else its
/// `evidence` string, else the fields it has.
fn evidence_of(v: &Value) -> String {
    let composed = EVIDENCE_FIELDS
        .iter()
        .filter_map(|key| {
            let value = text(v, key);
            (!value.is_empty()).then(|| format!("{key}: {}", value.replace(';', ",")))
        })
        .collect::<Vec<_>>()
        .join("; ");
    let given = text(v, "evidence");
    if text(v, "how").is_empty() && !given.is_empty() {
        given
    } else {
        composed
    }
}

/// Every verdict of every file, in file order, none replaced.
fn raw_verdicts(files: &[(String, Value)]) -> Vec<Verdict> {
    let mut out = Vec::new();
    for (path, value) in files {
        for v in listed(value, "verdicts") {
            // An index written as a string, `"1"`, is the same index.
            let index = match v.get("index") {
                Some(Value::String(s)) => s.trim().parse().ok(),
                other => other.and_then(Value::as_u64).map(|n| n as usize),
            };
            // No judge read a runner's unrun row or a disk stop, the runner's diskLow: a round run
            // before PLAUSIBLE posted wrote either PLAUSIBLE, which reads UNVERIFIED here.
            let disk = |s: &str| s.get(..5).is_some_and(|p| p.eq_ignore_ascii_case("disk:"));
            let evidence = text(v, "evidence");
            let unrun = v.get("unrun").and_then(Value::as_bool) == Some(true)
                || disk(&text(v, "tried"))
                || disk(&evidence)
                || disk(part(&evidence, "tried"));
            let state = text(v, "state");
            let verdict = Verdict {
                index,
                state: if state == "PLAUSIBLE" && unrun { "UNVERIFIED".to_string() } else { state },
                band: text(v, "band"),
                file: text(v, "file"),
                line: number(v, "line"),
                tldr: text(v, "tldr"),
                details: text(v, "details"),
                evidence: evidence_of(v),
                repro_path: text(v, "repro_path"),
                refuted_by: text(v, "refuted_by"),
                head: text(v, "head"),
                angle: text(v, "angle"),
                verify_by: text(v, "verify_by"),
                mechanism: text(v, "mechanism"),
                base: v.get("base_behaves_the_same").and_then(Value::as_bool),
                source: path.clone(),
                judges: (1, 1),
                disclosure: discloses(v),
                split: false,
                unrun,
            };
            if verdict.file.is_empty() {
                eprintln!("warning: {path}: a verdict names no file, so it is skipped");
                continue;
            }
            if index.is_none() && v.get("index").is_some_and(|i| !i.is_null()) {
                eprintln!("warning: {path}: index {} is no integer, so the verdict replaces none", v["index"]);
            }
            out.push(verdict);
        }
    }
    out
}

/// Whether a verdict came from a file whose name opens on `prefix`: `second-` for the
/// second-family judge of a critical batch, `settle-` for the fresh judge the runner hands
/// both verdicts where the two disagree, `zz-master-` for the master's own settlement.
fn from_file(v: &Verdict, prefix: &str) -> bool {
    Path::new(&v.source)
        .file_name()
        .is_some_and(|n| n.to_string_lossy().starts_with(prefix))
}

/// The batch a judge's verdict file belongs to, as the runner names its files: `g3` for
/// `judge-g3`, its continuation `judge-g3-more2`, `second-judge-g3` and `settle-g3-7`.
fn batch_of(v: &Verdict) -> Option<String> {
    let stem = Path::new(&v.source).file_stem()?.to_string_lossy().into_owned();
    if let Some(rest) = stem.strip_prefix("settle-") {
        return rest.rsplit_once('-').map(|(tag, _)| tag.to_string());
    }
    let rest = stem.strip_prefix("second-judge-").or_else(|| stem.strip_prefix("judge-"))?;
    let tag = match rest.rfind("-more") {
        Some(i) if rest[i + 5..].chars().all(|c| c.is_ascii_digit()) => &rest[..i],
        _ => rest,
    };
    Some(tag.to_string())
}

/// The verdicts with a later one on an index replacing the earlier, each carrying how many
/// verdicts on its index share its state and how many there were. A second-family judge's
/// verdict replaces none: it stands only on an index no other judge settled, and where it
/// disagrees with the first judge's the row ships PLAUSIBLE naming both, unless a settlement
/// came after: the runner's `settle-` judge's CONFIRMED or REFUTED, or the master's own
/// `zz-master-` verdict.
fn latest(raw: Vec<Verdict>) -> Vec<Verdict> {
    let mut out: Vec<Verdict> = Vec::new();
    for verdict in raw.iter().filter(|v| !from_file(v, "second-")) {
        match out.iter().position(|o| o.index.is_some() && o.index == verdict.index) {
            Some(at) => out[at] = verdict.clone(),
            None => out.push(verdict.clone()),
        }
    }
    // A second verdict naming no index has no row to stand beside, so it makes none.
    for second in raw.iter().filter(|v| from_file(v, "second-") && v.index.is_some()) {
        if !out.iter().any(|o| o.index == second.index) {
            out.push(second.clone());
        }
    }
    for v in out
        .iter_mut()
        .filter(|v| v.index.is_some() && !from_file(v, "second-") && !from_file(v, "zz-master-"))
    {
        let on_index = || raw.iter().filter(|r| r.index == v.index);
        // Only a second verdict of the row's own batch counts, paired by index as the runner pairs it: one on an
        // index outside its batch is no reading of this candidate, and the runner drops it too. The judges' own
        // `file` strings never decide it, since two judges may spell one file two ways.
        let Some(second) = on_index()
            .filter(|r| from_file(r, "second-") && batch_of(r).is_some() && batch_of(r) == batch_of(v))
            .last()
        else {
            continue;
        };
        let Some(first) = on_index()
            .filter(|r| !["second-", "settle-", "zz-master-"].iter().any(|p| from_file(r, p)))
            .last()
            .cloned()
        else {
            continue;
        };
        // A second judge that could not build the check demotes nothing, as in the runner.
        if read_state(second) == read_state(&first)
            || !["CONFIRMED", "REFUTED"].contains(&read_state(second))
        {
            // A settle verdict settles a split: where the two judges agree there is none, and the first stands.
            if from_file(v, "settle-") {
                *v = first;
            }
            continue;
        }
        // The batch's settle verdict settles the split wherever its file sits in the read order: the runner
        // writes it after both judges, and a first judge's file touched later reads no new split.
        let settled = on_index()
            .filter(|r| from_file(r, "settle-") && batch_of(r).is_some() && batch_of(r) == batch_of(v))
            .last()
            .filter(|s| ["CONFIRMED", "REFUTED"].contains(&read_state(s)))
            .cloned();
        if let Some(settle) = settled {
            *v = settle;
            continue;
        }
        *v = Verdict {
            details: format!(
                "{} The two judges disagree: the first reads {}, the second-family judge {}: {}",
                first.details,
                read_state(&first),
                read_state(second),
                second.tldr
            )
            .trim_start()
            .to_string(),
            state: "PLAUSIBLE".to_string(),
            split: true,
            ..first
        };
    }
    for v in out.iter_mut().filter(|v| v.index.is_some()) {
        let on_index: Vec<&Verdict> = raw.iter().filter(|r| r.index == v.index).collect();
        // A row the two judges split ships PLAUSIBLE with the first judge's evidence, a state no
        // judge wrote: count the judges who share the state its evidence's own judge wrote.
        let own = on_index.iter().rev().find(|r| r.source == v.source).map_or(v.state.as_str(), |r| r.state.as_str());
        let agree = on_index.iter().filter(|r| r.state == own).count();
        v.judges = (agree, on_index.len());
    }
    out
}

/// A verdict's state as the runner reads it: a REFUTED quoting neither a disproving line nor a
/// run's head output in its `head` field is UNVERIFIED, so the two judges' states compare as the
/// runner's `judgeOnce` compared them, whatever its `evidence` line says.
fn read_state(v: &Verdict) -> &str {
    if v.state == "REFUTED" && v.refuted_by.is_empty() && v.head.is_empty() {
        "UNVERIFIED"
    } else {
        &v.state
    }
}

/// A part of a judge's `evidence` line: `how`, `where`, `who`, `tried`, `head`, `base` or `fix`,
/// opening the line or following a `;`, per step 6 of *Steps* in `review-judge/SKILL.md`.
static EVIDENCE_PART: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?:^|;)\s*(how|where|who|tried|head|base|fix):").unwrap());

/// Whether the evidence line carries the part named `key`.
fn has_part(evidence: &str, key: &str) -> bool {
    EVIDENCE_PART.captures_iter(evidence).any(|c| &c[1] == key)
}

/// The value of the part named `key`, empty when the line lacks it.
pub(super) fn part<'a>(evidence: &'a str, key: &str) -> &'a str {
    let found: Vec<regex::Captures> = EVIDENCE_PART.captures_iter(evidence).collect();
    for (i, c) in found.iter().enumerate() {
        if &c[1] == key {
            let start = c.get(0).unwrap().end();
            let end = found.get(i + 1).map_or(evidence.len(), |n| n.get(0).unwrap().start());
            return evidence[start..end].trim();
        }
    }
    ""
}

/// The evidence line with its `who` part set to `who`: in place where the judge wrote one, else
/// after `where`, else at the end.
fn with_who(evidence: &str, who: &str) -> String {
    let found: Vec<regex::Captures> = EVIDENCE_PART.captures_iter(evidence).collect();
    let after = |c: &regex::Captures| {
        let i = found.iter().position(|f| f.get(0).unwrap().start() == c.get(0).unwrap().start()).unwrap();
        found.get(i + 1).map_or(evidence.len(), |n| n.get(0).unwrap().start())
    };
    if let Some(c) = found.iter().find(|c| &c[1] == "who") {
        let end = after(c);
        return format!("{} {who}{}", &evidence[..c.get(0).unwrap().end()], &evidence[end..]);
    }
    match found.iter().find(|c| &c[1] == "where") {
        Some(c) => {
            let end = after(c);
            format!("{}; who: {who}{}", evidence[..end].trim_end(), &evidence[end..])
        }
        None if evidence.is_empty() => format!("who: {who}"),
        None => format!("{}; who: {who}", evidence.trim_end()),
    }
}

/// The verdicts whose `evidence` lacks `how` or `where`, which `--evidence yes` rejects: the line
/// says how the verdict was reached, and one that does not is no verdict.
fn unshaped(v: &Verdict) -> bool {
    !has_part(&v.evidence, "how") || !has_part(&v.evidence, "where")
}

/// The candidate a verdict answers: the one whose index the verdict echoes; for a verdict or a
/// round that carries none, the one at its exact line, else the nearest in the same file within
/// `NEAR` lines that no verdict has taken yet.
fn join_candidate(v: &Verdict, cands: &[Candidate], taken: &[bool]) -> Option<usize> {
    if let Some(i) = v.index {
        if let Some(at) = cands.iter().position(|c| c.index == Some(i)) {
            return (!taken[at]).then_some(at);
        }
    }
    let exact = cands
        .iter()
        .position(|c| c.file == v.file && c.line == v.line && !taken_at(taken, c, cands));
    if exact.is_some() {
        return exact;
    }
    let mut best: Option<(usize, usize)> = None;
    for (i, c) in cands.iter().enumerate() {
        if c.file != v.file || taken[i] {
            continue;
        }
        let distance = c.line.abs_diff(v.line);
        if distance <= NEAR && best.map(|(_, d)| distance < d).unwrap_or(true) {
            best = Some((i, distance));
        }
    }
    best.map(|(i, _)| i)
}

/// Whether the candidate at this position was already joined.
fn taken_at(taken: &[bool], c: &Candidate, cands: &[Candidate]) -> bool {
    cands
        .iter()
        .position(|x| std::ptr::eq(x, c))
        .map(|i| taken[i])
        .unwrap_or(false)
}

/// Every row of the table: a row per verdict, its Check the one the judge ran, else the one the
/// candidate it answers proposed, then a row per candidate no verifier reached, UNVERIFIED whatever
/// its band, its check still to run, except one grouped with a judged candidate, which joins that
/// row's angle. Numbered by the verdict's index
/// where the runner gave one, the rest after the highest.
fn rows(
    verdicts: &[Verdict],
    cands: &[Candidate],
    dropped: &[Dropped],
    groups: &[Vec<(String, usize)>],
    tiers: &HashMap<String, String>,
) -> Vec<Row> {
    let mut taken = vec![false; cands.len()];
    let mut row_of = vec![None; cands.len()];
    let mut out = Vec::new();
    for v in verdicts {
        let joined = join_candidate(v, cands, &taken);
        if let Some(i) = joined {
            taken[i] = true;
            row_of[i] = Some(out.len());
        }
        let cand = joined.map(|i| &cands[i]);
        // The check the judge says it ran, before the one the finder proposed: a judge that could
        // not run the proposal confirms another way and says so in its own verify_by.
        let check = Some(v.verify_by.clone())
            .filter(|s| !s.is_empty())
            .or_else(|| cand.map(|c| c.verify_by.clone()))
            .unwrap_or_default();
        let angle = cand
            .map(|c| c.angle.clone())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| v.angle.clone());
        let refuted = v.state == "REFUTED";
        // A REFUTED quoting neither a disproving line nor a run's head output is no refutation, as
        // in the runner.
        let bare = refuted && v.refuted_by.is_empty() && !has_part(&v.evidence, "head");
        let observed = if refuted && !v.refuted_by.is_empty() {
            v.refuted_by.clone()
        } else {
            v.evidence.clone()
        };
        let band = if v.band.is_empty() {
            cand.map(|c| c.band.clone()).unwrap_or_default()
        } else {
            v.band.clone()
        };
        let check = if check.is_empty() && v.state == "PLAUSIBLE" && matches!(band.as_str(), "Critical" | "Warning") {
            "Run a check of the reported outcome at the head and merge base.".to_string()
        } else {
            check
        };
        out.push(Row {
            index: v.index.unwrap_or(0),
            state: if bare { "UNVERIFIED".to_string() } else { v.state.clone() },
            band,
            file: v.file.clone(),
            line: v.line,
            check,
            observed,
            artifact: v.repro_path.clone(),
            tier: tiers.get(&v.file).cloned().unwrap_or_default(),
            angle,
            tldr: v.tldr.clone(),
            details: v.details.clone(),
            unrun: v.unrun,
            mechanism: v.mechanism.clone(),
            base: v.base,
            // A split is a state no judge wrote, so no judge's reading backs it to post.
            held: if v.split { "its two judges split on it".to_string() } else { String::new() },
            downgraded: if bare {
                "its judge read REFUTED, but quoted neither a disproving line nor a run's head output".to_string()
            } else {
                String::new()
            },
            found_by: cand.map(|c| c.found_by.clone()).unwrap_or_default(),
            disclosure: v.disclosure || cand.is_some_and(|c| c.disclosure),
        });
    }
    for (i, c) in cands.iter().enumerate() {
        let settled = dropped.iter().any(|d| d.file == c.file && d.line == c.line);
        // A disclosure its finder settled still gets a row, for a judge to verify, never a silent drop.
        if taken[i] || (settled && !c.disclosure) {
            continue;
        }
        let at = |f: &String, l: &usize| *f == c.file && *l == c.line;
        let judged = groups
            .iter()
            .filter(|g| g.iter().any(|(f, l)| at(f, l)))
            .flatten()
            .find_map(|(f, l)| (0..cands.len()).find(|&j| taken[j] && cands[j].file == *f && cands[j].line == *l))
            .and_then(|j| row_of[j]);
        if let Some(r) = judged {
            out[r].angle = format!("{} + {} at {}:{}", out[r].angle, c.angle, c.file, c.line);
            out[r].found_by = join_models(&out[r].found_by, &c.found_by);
            out[r].disclosure |= c.disclosure;
            continue;
        }
        let small = c.band == "Nit" || c.band == "Suggestion";
        out.push(Row {
            index: 0,
            // UNVERIFIED whatever the band: only a finder read it, and PLAUSIBLE is a judge's reading.
            state: "UNVERIFIED".to_string(),
            band: c.band.clone(),
            file: c.file.clone(),
            line: c.line,
            check: c.verify_by.clone(),
            observed: if small {
                "not run: on the finder's read".to_string()
            } else {
                "not run: no verifier reached it; the check is still to run".to_string()
            },
            artifact: String::new(),
            tier: tiers.get(&c.file).cloned().unwrap_or_default(),
            angle: c.angle.clone(),
            tldr: c.summary.clone(),
            details: String::new(),
            unrun: true,
            mechanism: String::new(),
            base: None,
            held: String::new(),
            downgraded: String::new(),
            found_by: c.found_by.clone(),
            disclosure: c.disclosure,
        });
    }
    number_rows(&mut out);
    out
}

/// A row per verdict `--evidence yes` rejected that joins no candidate, UNVERIFIED at the verdict's
/// own `file:line` with the rejection as its observation: a candidate the verdict joins is already a
/// row, unjudged, and without this one the finding would leave the record.
/// A verdict kept on the same index, or a second rejected one there, already holds its row.
fn orphans(unused: &[Verdict], kept: &[Verdict], cands: &[Candidate], tiers: &HashMap<String, String>) -> Vec<Row> {
    let mut out: Vec<Row> = Vec::new();
    for v in unused {
        let same = |i: Option<usize>| i.is_some() && i == v.index;
        let by_index = cands.iter().any(|c| same(c.index)) || kept.iter().any(|k| same(k.index));
        let by_line = cands.iter().any(|c| c.file == v.file && c.line.abs_diff(v.line) <= NEAR);
        // A disclosure beside a candidate's line gets its own row all the same: the candidate's row does not carry it.
        if by_index || (by_line && !v.disclosure) {
            continue;
        }
        if let Some(r) = out.iter_mut().find(|r| r.file == v.file && r.line == v.line) {
            r.disclosure |= v.disclosure;
            continue;
        }
        out.push(Row {
            index: v.index.unwrap_or(0),
            state: "UNVERIFIED".to_string(),
            band: v.band.clone(),
            file: v.file.clone(),
            line: v.line,
            check: v.verify_by.clone(),
            observed: "not used: the verdict's evidence lacks how: or where:, so it was rejected; judge it again".to_string(),
            found_by: String::new(),
            artifact: String::new(),
            tier: tiers.get(&v.file).cloned().unwrap_or_default(),
            angle: v.angle.clone(),
            tldr: v.tldr.clone(),
            details: String::new(),
            unrun: true,
            mechanism: String::new(),
            base: None,
            held: String::new(),
            downgraded: String::new(),
            disclosure: v.disclosure,
        });
    }
    out
}

/// A Critical or a Warning is run at the head and the merge base before it ships: a CONFIRMED one
/// whose evidence carries no `base:` part reads PLAUSIBLE, and says why.
fn downgrade_unbased(rows: &mut [Row]) {
    for r in rows.iter_mut() {
        let deciding = r.band == "Critical" || r.band == "Warning";
        if r.state == "CONFIRMED" && deciding && part(&r.observed, "base").is_empty() {
            r.state = "PLAUSIBLE".to_string();
            r.downgraded = "its judge read CONFIRMED, but the evidence carries no base: part, so no run at the merge base backs it".to_string();
        }
    }
}

/// A band correction changes presentation and leaves the assembled evidence and state intact.
fn apply_band_corrections(round: &Path, rows: &mut [Row]) -> Result<(), String> {
    let path = round.join("bands.json");
    let error = |reason: &str| format!("{}: {reason}", path.display());
    let source = match fs::read_to_string(&path) {
        Ok(source) => source,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => return Ok(()),
        Err(e) => return Err(error(&e.to_string())),
    };
    let changes: Vec<Value> = serde_json::from_str(&source).map_err(|e| error(&e.to_string()))?;
    let mut seen = HashSet::new();
    for change in changes {
        let index = number(&change, "index");
        let band = text(&change, "band");
        let reason = text(&change, "reason");
        if index == 0 || !BAND_ORDER.contains(&band.as_str()) || reason.is_empty() {
            return Err(error("each correction needs a positive index, a valid band and a reason"));
        }
        if !seen.insert(index) {
            return Err(error(&format!("duplicate correction for row {index}")));
        }
        let row = rows.iter_mut().find(|row| row.index == index)
            .ok_or_else(|| error(&format!("row {index} does not exist")))?;
        row.details = format!("{} Band corrected from {} to {band}: {reason}", row.details, row.band).trim_start().to_string();
        row.band = band;
    }
    Ok(())
}

/// How strong a row's evidence is, for ranking within a band: its state, then the `how` part of
/// its evidence, an end-to-end run over a unit test over a tool's witness over a grep or a trace
/// over a read.
fn evidence_rank(r: &Row) -> (usize, usize) {
    let state = match r.state.as_str() {
        "CONFIRMED" => 3,
        "PLAUSIBLE" => 2,
        "UNVERIFIED" => 1,
        _ => 0,
    };
    let how = part(&r.observed, "how").to_lowercase();
    let check = [("end-to-end", 5), ("unit test", 4), ("witness", 3), ("grep", 2), ("trace", 2), ("read", 1)]
        .iter()
        .find(|(word, _)| how.contains(word))
        .map_or(0, |(_, rank)| *rank);
    (state, check)
}

/// How many craft Nits a round posts, where a finder still returns one.
const CRAFT_NITS: usize = 3;

/// Every craft Nit past the third, ranked by its evidence and then by number, ships SKIP.
fn cap_craft_nits(rows: &mut [Row]) {
    let mut craft: Vec<usize> = (0..rows.len())
        .filter(|&i| {
            let r = &rows[i];
            r.band == "Nit" && r.state != "REFUTED" && r.angle.split(" + ").any(|a| a.trim() == "craft")
        })
        .collect();
    craft.sort_by_key(|&i| (std::cmp::Reverse(evidence_rank(&rows[i])), rows[i].index));
    for &i in craft.iter().skip(CRAFT_NITS) {
        if rows[i].held.is_empty() {
            rows[i].held = format!("a round posts at most {CRAFT_NITS} craft Nits, and this one ranks past them by its evidence");
        }
    }
}

/// On a pull request combining several reviewed apart, every band below Warning ships SKIP.
fn hold_below_warning(rows: &mut [Row]) {
    for r in rows.iter_mut() {
        if band_rank(&r.band) > 1 && r.state != "REFUTED" && r.held.is_empty() {
            r.held = "a combined pull request carries its Criticals and Warnings alone".to_string();
        }
    }
}

fn is_test(row: &Row) -> bool {
    super::risk::kind_of(&row.file, &[]) == super::Kind::Test
}

fn pending_comparison(row: &Row) -> Option<&'static str> {
    if !matches!(row.band.as_str(), "Critical" | "Warning") || is_test(row)
        || (row.state != "CONFIRMED" && (row.state != "PLAUSIBLE" || row.downgraded.is_empty()))
    {
        return None;
    }
    match (part(&row.observed, "head").is_empty(), part(&row.observed, "base").is_empty(), row.base) {
        (true, true, _) => Some("Record the check's output at the head and merge base."),
        (true, false, _) => Some("Record the check's output at the head."),
        (false, true, _) => Some("Repeat the head check at the merge base."),
        (false, false, None) => Some("Record whether the merge base shows the same outcome."),
        (false, false, Some(_)) => None,
    }
}

fn needs_reproduction(row: &Row) -> bool {
    matches!(row.band.as_str(), "Critical" | "Warning")
        && (row.state == "PLAUSIBLE"
            || row.unrun
            || (pending_comparison(row).is_some()
                && ["head", "base"].iter().any(|key| part(&row.observed, key).is_empty())))
}

/// Critical and Warning rows with a check still needed, counted by band.
fn unresolved(rows: &[Row]) -> String {
    let count = |band: &str| {
        rows.iter()
            .filter(|r| {
                r.band == band
                    && (r.unrun || matches!(r.state.as_str(), "PLAUSIBLE" | "UNVERIFIED")
                        || pending_comparison(r).is_some())
            })
            .count()
    };
    let parts: Vec<String> = [("Critical", "Criticals"), ("Warning", "Warnings")]
        .iter()
        .filter_map(|&(one, many)| match count(one) {
            0 => None,
            1 => Some(format!("1 {one}")),
            n => Some(format!("{n} {many}")),
        })
        .collect();
    parts.join(" and ")
}

/// Only a confirmed Critical or Warning outside test code with a different outcome at the
/// merge base blocks. Inherited defects and unresolved findings warrant a comment.
pub(super) fn round_verdict(rows: &[Row]) -> String {
    let open = unresolved(rows);
    let left = if open.is_empty() { String::new() } else { format!(" {open} unresolved.") };
    if ungated(rows).is_some() {
        return format!("UNVERIFIED. No judge settled any Critical or Warning.{left}");
    }
    let approve = |why: String| {
        if open.is_empty() {
            format!("APPROVE. {why}")
        } else {
            format!("COMMENT. No proven Critical or Warning blocks; {open} unresolved.")
        }
    };
    let deciding: Vec<&Row> = rows
        .iter()
        .filter(|r| {
            !r.unrun
                && r.state == "CONFIRMED"
                && pending_comparison(r).is_none()
                && (r.band == "Critical" || r.band == "Warning")
        })
        .collect();
    let in_code: Vec<&Row> = deciding
        .iter()
        .copied()
        .filter(|r| !is_test(r))
        .collect();
    let named = |r: &Row| format!("row {}, {} at `{}:{}`", r.index, r.band, r.file, r.line);
    if deciding.is_empty() {
        return approve("No Critical or Warning survives.".to_string());
    }
    if in_code.is_empty() {
        let list: Vec<String> = deciding.iter().map(|r| named(r)).collect();
        return approve(format!("Every Critical and Warning left sits in test code: {}.", list.join("; ")));
    }
    let blocking: Vec<String> = in_code
        .iter()
        .filter(|r| r.base == Some(false))
        .map(|r| format!("{}, the merge base behaves differently, so the branch introduces it", named(r)))
        .collect();
    if blocking.is_empty() {
        let list: Vec<String> = in_code.iter().map(|r| format!("{}, the merge base shares it", named(r))).collect();
        return format!("COMMENT. Not blocking, defects the branch did not introduce: {}.{left}", list.join("; "));
    }
    format!("REQUEST CHANGES. Blocking: {}.{left}", blocking.join("; "))
}

/// Rows keep the runner's numbers and the unnumbered take the next ones, so a number in a
/// verifier's transcript still finds its row.
fn number_rows(rows: &mut [Row]) {
    let mut next = rows.iter().map(|r| r.index).max().unwrap_or(0) + 1;
    let mut used: Vec<usize> = Vec::new();
    for r in rows.iter_mut() {
        if r.index == 0 || used.contains(&r.index) {
            r.index = next;
            next += 1;
        }
        used.push(r.index);
    }
}

/// A cell of a markdown table: pipes escaped, whitespace collapsed.
fn cell(s: &str) -> String {
    s.replace('|', "\\|")
        .split_whitespace()
        .collect::<Vec<_>>()
        .join(" ")
}

/// The rows in the table's order: everything kept by number, then the refuted by number.
fn table_order(rows: &[Row]) -> Vec<&Row> {
    let mut kept: Vec<&Row> = rows.iter().filter(|r| r.state != "REFUTED").collect();
    let mut refuted: Vec<&Row> = rows.iter().filter(|r| r.state == "REFUTED").collect();
    kept.sort_by_key(|r| r.index);
    refuted.sort_by_key(|r| r.index);
    kept.extend(refuted);
    kept
}

/// The rows in posting order: by band as the draft posts them, then by file and line; a
/// refuted row never posts.
fn posting_order(rows: &[Row]) -> Vec<&Row> {
    let mut out: Vec<&Row> = rows.iter().filter(|r| r.state != "REFUTED").collect();
    out.sort_by(|a, b| {
        band_rank(&a.band)
            .cmp(&band_rank(&b.band))
            .then_with(|| a.file.cmp(&b.file))
            .then_with(|| a.line.cmp(&b.line))
    });
    out
}

/// The rows in posting order cut into one block per `file:line`, at the place of its first row,
/// so the band that opens a block is its highest: the draft carries one section per anchor.
pub(super) fn blocks(rows: &[Row]) -> Vec<Vec<&Row>> {
    let mut out: Vec<Vec<&Row>> = Vec::new();
    for r in posting_order(rows) {
        match out.iter_mut().find(|b| b[0].file == r.file && b[0].line == r.line) {
            Some(block) => block.push(r),
            None => out.push(vec![r]),
        }
    }
    out
}

/// Whether a block ships SKIP: every row in it does.
pub(super) fn block_skips(block: &[&Row]) -> bool {
    block.iter().all(|r| skips(r))
}

pub(super) fn skip_reason(row: &Row) -> &str {
    if !row.held.is_empty() {
        &row.held
    } else if row.state == "UNVERIFIED" {
        // A judge's own PLAUSIBLE posts, its fold naming it, per skills/review-comment.md.
        "the check is still needed to settle this finding"
    } else if pending_comparison(row).is_some() {
        "the head and base comparison is incomplete"
    } else {
        ""
    }
}

fn skips(row: &Row) -> bool {
    !skip_reason(row).is_empty()
}

/// The sections `claims_md` writes, the old shape's `## Candidates` among them, which a rebuild
/// replaces rather than keeps.
const ASSEMBLED: [&str; 4] = ["## Candidates", "## Findings", "## Cleared by the finder", "## Record"];

/// Where each anchor of the draft stands, read from `comment_*.md` beside `claims.md`: `SKIP`, the
/// `[posted]` link the posting script wrote back, or `posts`, keyed by path and first line.
fn draft_status(round: &Path) -> Option<(HashMap<(String, usize), String>, String)> {
    let draft = fs::read_dir(round).ok()?.filter_map(Result::ok).map(|e| e.path()).find(|p| {
        p.file_name().and_then(|n| n.to_str()).is_some_and(|n| n.starts_with("comment_") && n.ends_with(".md"))
    })?;
    let text = fs::read_to_string(draft).ok()?;
    let mut out = HashMap::new();
    for line in text.lines() {
        let Some(rest) = line.strip_prefix("## ") else { continue };
        let (skip, rest) = match rest.strip_prefix("SKIP ") {
            Some(r) => (true, r),
            None => (false, rest),
        };
        let anchor = rest.split_whitespace().next().unwrap_or("");
        let Some((path, lines)) = anchor.rsplit_once(':') else { continue };
        let Some(first) = lines.split('-').next().and_then(|l| l.parse::<usize>().ok()) else { continue };
        let status = if skip {
            "SKIP".to_string()
        } else if let Some(at) = rest.find("[posted](") {
            let url = &rest[at + 9..];
            format!("[posted]({})", &url[..url.find(')').unwrap_or(url.len())])
        } else {
            "posts".to_string()
        };
        out.insert((path.to_string(), first), status);
    }
    Some((out, text))
}

/// What the draft does with each row: `with row <n>` for a row sharing its anchor with an earlier one,
/// whose section carries it; else the draft's own status where a draft exists, `Body` for a row it
/// cites outside any section and `not in the draft` for one it lacks; else what the row will do,
/// `SKIP` or `posts`. A refuted row posts nothing.
fn draft_cells<'a>(rows: &'a [Row], draft: &Option<(HashMap<(String, usize), String>, String)>) -> HashMap<usize, String> {
    let mut out = HashMap::new();
    for block in blocks(rows) {
        let first = block.iter().copied().find(|r| !skips(r)).unwrap_or(block[0]);
        for r in &block {
            let cell = if r.index != first.index && skips(r) {
                "SKIP".to_string()
            } else if r.index != first.index {
                format!("with row {}", first.index)
            } else if let Some((map, text)) = draft {
                match map.get(&(r.file.clone(), r.line)) {
                    Some(_) if skips(r) => "SKIP".to_string(),
                    Some(s) => s.clone(),
                    None if text.contains(&format!("{}#L{}", r.file, r.line)) || text.contains(&format!("{}:{}", r.file, r.line)) => "Body".to_string(),
                    None => "not in the draft".to_string(),
                }
            } else if skips(r) {
                "SKIP".to_string()
            } else {
                "posts".to_string()
            };
            out.insert(r.index, cell);
        }
    }
    for r in rows.iter().filter(|r| r.state == "REFUTED") {
        out.insert(r.index, String::new());
    }
    out
}

/// A row's anchor as a link at the reviewed sha where the blob URL is known, its file's last
/// segment in the text, else the bare anchor.
/// The blob URL is cut to a 9-character sha, which the forge resolves the same.
pub(super) fn anchor_link(file: &str, line: usize, url: &str) -> String {
    let shown = file.rsplit('/').next().unwrap_or(file);
    if url.is_empty() || line == 0 {
        return format!("`{shown}:{line}`");
    }
    let url = url.trim_end_matches('/');
    let url = match url.rsplit_once('/') {
        Some((head, sha)) if sha.len() == 40 && sha.bytes().all(|b| b.is_ascii_hexdigit()) => format!("{head}/{}", &sha[..9]),
        _ => url.to_string(),
    };
    format!("[`{shown}:{line}`]({url}/{file}#L{line})")
}

/// A sentence as the judge wrote it, its first letter raised where its first word is a plain
/// lowercase word, never a code name such as `parenEnd`.
fn sentence(s: &str) -> String {
    let s = cell(s);
    let first = s.split_whitespace().next().unwrap_or("");
    if first.is_empty() || !first.trim_end_matches([',', ':']).bytes().all(|b| b.is_ascii_lowercase()) {
        return s;
    }
    let mut chars = s.chars();
    match chars.next() {
        Some(c) => c.to_uppercase().chain(chars).collect(),
        None => s,
    }
}

/// An artifact path as a link relative to `claims.md`: the round's `tests/` tail where the path
/// carries one, so the link resolves on the forge as well as on disk.
fn artifact_link(path: &str) -> String {
    let rel = match path.find("/tests/") {
        Some(at) => &path[at + 1..],
        None => path,
    };
    format!("[`{rel}`]({rel})")
}

/// `claims.md`, written for a reader first: the Findings table, one row per finding with its link,
/// its band and state, whether the merge base behaves the same, and what the draft does with it;
/// then one block per finding in posting order, the refuted last, carrying the claim, the check,
/// what it printed and the test, the judge's longer account staying in `verdicts/`; then what the finders cleared; then the Record, the slim
/// table `round prior`, `round risk`, `round stop` and the scripts parse, folded since a reader
/// has it above; then an empty Completeness section for the writer's answers.
fn claims_md(
    title: &str,
    shape: &str,
    rows: &[Row],
    dropped: &[Dropped],
    tiers: &HashMap<String, String>,
    url: &str,
    draft: &Option<(HashMap<(String, usize), String>, String)>,
) -> String {
    let mut out = String::new();
    if !title.is_empty() {
        out.push_str(&format!("# {title}\n\n"));
    }
    if !shape.is_empty() {
        out.push_str(&format!("Round shape: {shape}\n\n"));
    }
    // The line `./scripts/post-review.sh` reads the verdict from where the draft carries none.
    out.push_str(&format!("Verdict: {}\n\n", round_verdict(rows)));
    let cells = draft_cells(rows, draft);
    let mut order: Vec<&Row> = blocks(rows).into_iter().flatten().collect();
    order.extend(table_order(rows).into_iter().filter(|r| r.state == "REFUTED"));
    let base = |r: &Row| match (r.state.as_str(), r.base) {
        ("REFUTED", _) | (_, None) => "",
        (_, Some(true)) => "same",
        (_, Some(false)) => "differs",
    };
    out.push_str("## Findings\n\n| Line | # | Band | State | Merge base | Draft |\n| --- | --- | --- | --- | --- | --- |\n");
    for r in &order {
        out.push_str(&format!(
            "| {} | {} | {} | {} | {} | {} |\n",
            anchor_link(&r.file, r.line, url),
            r.index,
            cell(&r.band),
            r.state,
            base(r),
            cells.get(&r.index).map(String::as_str).unwrap_or("")
        ));
    }
    for r in &order {
        out.push_str(&format!("\n### {} · {} · {} · `{}:{}`\n\n", r.index, cell(&r.band), r.state, r.file, r.line));
        if !r.tldr.is_empty() {
            out.push_str(&format!("{}\n\n", sentence(&r.tldr)));
        }
        out.push_str(&format!("- Check: {}\n", cell(&r.check)));
        if needs_reproduction(r) {
            out.push_str("- Needs reproduction\n");
        }
        if !r.found_by.is_empty() {
            out.push_str(&format!("- Found by: {}\n", r.found_by));
        }
        let label = if r.state == "REFUTED" { "Refuted by" } else { "Observed" };
        out.push_str(&format!("- {label}: {}\n", cell(&r.observed)));
        if !r.artifact.is_empty() {
            out.push_str(&format!("- Test: {}\n", artifact_link(&r.artifact)));
        }
        if !r.downgraded.is_empty() {
            out.push_str(&format!("- Downgraded: {}\n", r.downgraded));
        }
        if skips(r) {
            out.push_str(&format!("- Not posted: {}\n", skip_reason(r)));
        }
    }
    if !dropped.is_empty() {
        out.push_str("\n## Cleared by the finder\n\nNo verifier ran these: the finder's own read or run settled each.\n\n| Line | Angle | Suspected | Cleared by |\n| --- | --- | --- | --- |\n");
        for d in dropped {
            out.push_str(&format!(
                "| {} | {} | {} | {} |\n",
                anchor_link(&d.file, d.line, url),
                cell(&d.angle),
                cell(&d.summary),
                cell(&d.settled_by)
            ));
        }
    }
    out.push_str("\n## Record\n\n<details><summary>One row per candidate, the table the round tools parse</summary>\n\n| # | State | Band | file:line | Check | Tier | Mechanism |\n| --- | --- | --- | --- | --- | --- | --- |\n");
    for r in table_order(rows) {
        out.push_str(&format!(
            "| {} | {} | {} | {}:{} | {} | {} | {} |\n",
            r.index,
            r.state,
            cell(&r.band),
            r.file,
            r.line,
            cell(&r.check),
            r.tier,
            cell(&r.mechanism)
        ));
    }
    out.push_str("\n</details>\n");
    if !tiers.is_empty() {
        out.push_str(&format!("\n{}\n", hit_rate(rows, tiers)));
    }
    out.push_str("\n## Completeness\n\n(the writer's answers)\n");
    out
}

/// A markdown file cut at its `## ` headings: the text before the first, then each heading with
/// its body.
fn sections(text: &str) -> (String, Vec<(String, String)>) {
    let mut head = String::new();
    let mut out: Vec<(String, String)> = Vec::new();
    for line in text.split_inclusive('\n') {
        if line.starts_with("## ") {
            out.push((line.trim_end().to_string(), String::new()));
        } else if let Some(last) = out.last_mut() {
            last.1.push_str(line);
        } else {
            head.push_str(line);
        }
    }
    (head, out)
}

/// `claims.md` rebuilt, keeping what was written into the old one: a filled Completeness section,
/// and every section assemble does not write, a Retro or an Outcomes table.
fn keep_written_claims(new: &str, old: &str) -> String {
    if old.is_empty() {
        return new.to_string();
    }
    let (head, mut fresh) = sections(new);
    let (_, kept) = sections(old);
    for (heading, body) in &kept {
        if ASSEMBLED.contains(&heading.as_str()) {
            continue;
        }
        match fresh.iter_mut().find(|(h, _)| h == heading) {
            Some((h, b)) if h == "## Completeness" && !body.contains("(the writer's answers)") && !body.trim().is_empty() => {
                *b = body.clone();
            }
            Some(_) => {}
            None => fresh.push((heading.clone(), body.clone())),
        }
    }
    let mut out = head;
    for (h, b) in fresh {
        out.push_str(&h);
        out.push('\n');
        out.push_str(&b);
    }
    out
}

/// `findings.md` rebuilt, keeping every `Fix:` line written under a finding, matched by its
/// `file:line`.
fn keep_fix_lines(new: &str, old: &str) -> String {
    let anchor = |h: &str| h.trim_start_matches("## ").trim_start_matches("SKIP ").split([' ', '\t']).next().unwrap_or("").to_string();
    let (_, old_secs) = sections(old);
    let (head, mut fresh) = sections(new);
    for (heading, body) in &old_secs {
        let fixes: Vec<&str> = body.lines().filter(|l| l.starts_with("Fix:")).collect();
        if fixes.is_empty() {
            continue;
        }
        if let Some((_, b)) = fresh.iter_mut().find(|(h, _)| anchor(h) == anchor(heading)) {
            for f in fixes {
                if !b.lines().any(|l| l == f) {
                    if !b.ends_with('\n') && !b.is_empty() {
                        b.push('\n');
                    }
                    b.push_str(f);
                    b.push('\n');
                }
            }
        }
    }
    let mut out = head;
    for (h, b) in fresh {
        out.push_str(&h);
        out.push('\n');
        out.push_str(&b);
    }
    out
}

/// The hit rate per tier: confirmed rows over rows, over the files the tier holds.
fn hit_rate(rows: &[Row], tiers: &HashMap<String, String>) -> String {
    let parts: Vec<String> = ["hot", "warm", "cold"]
        .iter()
        .map(|t| {
            let of_tier: Vec<&Row> = rows.iter().filter(|r| r.tier == *t).collect();
            let confirmed = of_tier.iter().filter(|r| r.state == "CONFIRMED").count();
            let files = tiers.values().filter(|v| v == t).count();
            format!(
                "{t} {confirmed}/{} confirmed over {files} files",
                of_tier.len()
            )
        })
        .collect();
    format!(
        "Hit rate per tier, from the record: {}.",
        parts.join(", ")
    )
}

/// `findings.md`: one block per anchor in posting order, the header the draft will carry,
/// SKIP in front where no row of it posts, and every field the writer composes from, row
/// after row where two findings share the line; the check is on every row, since an unrun
/// row is one the reader runs by hand. A block whose line no hunk of `hunks` covers is a
/// bullet under `## Body` instead, since GitHub refuses the whole review for an anchor off the
/// diff; where the diff yields no hunk, a block on a file the risk table does not list is. The
/// risk table measures only the commits a re-review round names, so it never overrides a hunk.
/// A block outside the diff that ships SKIP keeps its `## SKIP` section, since the Body posts
/// whole and `./scripts/post-review.sh` refuses a Body bullet opening on SKIP.
fn findings_md(
    rows: &[Row],
    url: &str,
    misses: &[String],
    diff_files: &HashMap<String, String>,
    hunks: &HashMap<String, Vec<(usize, usize)>>,
) -> String {
    let blocks = blocks(rows);
    let skipped = blocks.iter().filter(|b| block_skips(b)).count();
    let refuted = rows.iter().filter(|r| r.state == "REFUTED").count();
    let section = |b: &&Vec<&Row>| in_diff(b[0], diff_files, hunks) || block_skips(b);
    let link = |r: &Row| {
        if url.is_empty() {
            String::new()
        } else {
            format!(
                " [gh]({}/{}#L{})",
                url.trim_end_matches('/'),
                r.file,
                r.line
            )
        }
    };
    let outside: Vec<&Vec<&Row>> = blocks.iter().filter(|b| !section(b)).collect();
    // Two findings on one line share one section, so the header counts findings, the anchors
    // they sit under and the Body bullets, which anchor on no line.
    let findings = rows.len() - refuted;
    let plural = |n: usize, word: &str| format!("{n} {word}{}", if n == 1 { "" } else { "s" });
    let bullets = if outside.is_empty() {
        String::new()
    } else {
        format!(" and {}", plural(outside.len(), "body bullet"))
    };
    let mut out = format!(
        "# Findings in posting order, from round assemble: {} under {}{bullets}, of which {} to post, {skipped} SKIP; {refuted} refuted kept out\n",
        plural(findings, "finding"),
        plural(blocks.len() - outside.len(), "anchor"),
        blocks.len() - skipped
    );
    if !misses.is_empty() {
        out.push_str("\n## Anchors that miss at the head\n\n");
        for m in misses {
            out.push_str(&format!("- {m}\n"));
        }
    }
    if !outside.is_empty() {
        out.push_str("\n## Body\n\n");
        for block in outside {
            let r = block.iter().copied().find(|r| !skips(r)).unwrap_or(block[0]);
            out.push_str(&format!(
                "- {}: {}:{}{}, outside the diff, so no anchor\n",
                r.band, r.file, r.line, link(r)
            ));
            for r in block {
                row_fields(&mut out, r, "  ");
            }
        }
    }
    for block in blocks.iter().filter(section) {
        let r = block.iter().copied().find(|r| !skips(r)).unwrap_or(block[0]);
        let skip = if block_skips(block) { "SKIP " } else { "" };
        let link = link(r);
        // The band closes the header, which is what ./scripts/post-review.sh --list and --band read:
        // untagged, a section can only be chosen by editing the draft.
        out.push_str(&format!(
            "\n## {skip}{}:{}{link} · {}\n",
            r.file, r.line, r.band
        ));
        for r in block {
            row_fields(&mut out, r, "");
        }
    }
    out
}

/// Whether a row's line sits in a hunk of the diff, where a comment may anchor: with no hunks, a
/// file the --risk table lists, or every file where that table is empty too.
pub(super) fn in_diff(r: &Row, diff_files: &HashMap<String, String>, hunks: &HashMap<String, Vec<(usize, usize)>>) -> bool {
    if hunks.is_empty() {
        return diff_files.is_empty() || diff_files.contains_key(&r.file);
    }
    hunks
        .get(&r.file)
        .is_some_and(|rs| rs.iter().any(|&(a, z)| a <= r.line && r.line <= z))
}

/// The fields of one row under its block's header, each line opening on `indent`.
fn row_fields(out: &mut String, r: &Row, indent: &str) {
    let read_only = if r.unrun {
        ", on the finder's read only"
    } else {
        ""
    };
    out.push_str(&format!(
        "{indent}State: {}, band: {}, angle: {}{read_only}\n",
        r.state, r.band, r.angle
    ));
    out.push_str(&format!("{indent}TL;DR: {}\n", r.tldr));
    if !r.check.is_empty() {
        out.push_str(&format!("{indent}Check: {}\n", r.check));
    }
    if needs_reproduction(r) {
        out.push_str(&format!("{indent}Needs reproduction\n"));
    }
    if !r.details.is_empty() {
        out.push_str(&format!("{indent}Details: {}\n", r.details));
    }
    if !r.observed.is_empty() {
        out.push_str(&format!("{indent}Evidence: {}\n", r.observed));
    }
    if !r.artifact.is_empty() {
        out.push_str(&format!("{indent}Artifact: {}\n", r.artifact));
    }
    if !r.downgraded.is_empty() {
        out.push_str(&format!("{indent}Downgraded: {}\n", r.downgraded));
    }
    if skips(r) {
        out.push_str(&format!("{indent}Not posted: {}\n", skip_reason(r)));
    }
}

/// Every row whose file is not at the head or whose line lies past its end: with a sha,
/// through `git show`; without, the file in the worktree.
/// The head-side line ranges of every hunk in `git diff <base> <head>`, three lines of context
/// as GitHub shows them, per file: the lines a review comment may anchor on.
fn diff_hunks(repo: &str, base: &str, head: &str) -> Result<HashMap<String, Vec<(usize, usize)>>, String> {
    let out = super::command("git", &["-C", repo, "diff", "-U3", "--no-color", base, head])
        .map_err(|why| format!("git diff {base} {head}: {why}"))?;
    let mut hunks: HashMap<String, Vec<(usize, usize)>> = HashMap::new();
    let mut file = None;
    for line in String::from_utf8_lossy(&out).lines() {
        if let Some(path) = line.strip_prefix("+++ ") {
            file = path.strip_prefix("b/").map(str::to_string);
        } else if let (Some(f), Some(rest)) = (&file, line.strip_prefix("@@ ")) {
            let new = rest.split_whitespace().find(|w| w.starts_with('+')).unwrap_or("+0,0");
            let mut parts = new[1..].split(',');
            let start: usize = parts.next().and_then(|n| n.parse().ok()).unwrap_or(0);
            let count: usize = parts.next().and_then(|n| n.parse().ok()).unwrap_or(1);
            if count > 0 {
                hunks.entry(f.clone()).or_default().push((start, start + count - 1));
            }
        }
    }
    Ok(hunks)
}

fn anchor_misses(rows: &[Row], repo: &str, sha: &str) -> Vec<String> {
    let mut out = Vec::new();
    for r in rows {
        if r.state == "REFUTED" {
            continue;
        }
        let blob = if sha.is_empty() {
            fs::read(Path::new(repo).join(&r.file)).map_err(|e| e.to_string())
        } else {
            super::command("git", &["-C", repo, "show", &format!("{sha}:{}", r.file)])
        };
        match blob {
            Err(why) => out.push(format!(
                "#{} {}:{}: the file is not at the head: {}",
                r.index,
                r.file,
                r.line,
                why.lines().next().unwrap_or("")
            )),
            Ok(bytes) => {
                let lines = count_lines(&bytes);
                if r.line > lines {
                    out.push(format!(
                        "#{} {}:{}: the file has {lines} lines",
                        r.index, r.file, r.line
                    ));
                }
            }
        }
    }
    out
}

/// The tiers of `round risk --json`: the file lists under hot, warm and cold.
fn read_tiers(path: &str) -> Result<HashMap<String, String>, String> {
    let text = fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
    let value: Value = serde_json::from_str(&text).map_err(|e| format!("{path}: {e}"))?;
    let mut out = HashMap::new();
    for tier in ["hot", "warm", "cold"] {
        for f in value
            .get(tier)
            .and_then(Value::as_array)
            .into_iter()
            .flatten()
        {
            if let Some(name) = f.as_str() {
                out.insert(name.to_string(), tier.to_string());
            }
        }
    }
    Ok(out)
}

/// The pull request's head now, `--pr <owner/repo>#<n>`, read from the forge.
fn pr_head(pr: &str) -> Result<String, String> {
    let (repo, number) = pr.rsplit_once('#').ok_or(format!("--pr {pr}: not <owner/repo>#<n>"))?;
    let out = super::command("gh", &["pr", "view", number, "-R", repo, "--json", "headRefOid", "--jq", ".headRefOid"])?;
    Ok(String::from_utf8_lossy(&out).trim().to_string())
}

/// The pull request's state and whether the account running the round already reviewed `sha`,
/// as the draft's `Status:` line says it: one GraphQL read, the viewer's login with it.
fn pr_status(pr: &str, sha: &str) -> Result<String, String> {
    let bad = || format!("--pr {pr}: not <owner/repo>#<n>");
    let (repo, number) = pr.rsplit_once('#').ok_or_else(bad)?;
    let (owner, name) = repo.split_once('/').ok_or_else(bad)?;
    let query = "query=query($o:String!,$r:String!,$n:Int!){viewer{login} repository(owner:$o,name:$r){pullRequest(number:$n){state viewerLatestReview{commit{oid}}}}}";
    let jq = r#"[.data.viewer.login, .data.repository.pullRequest.state, (.data.repository.pullRequest.viewerLatestReview.commit.oid // "")] | @tsv"#;
    let (o, r, n) = (format!("o={owner}"), format!("r={name}"), format!("n={number}"));
    let out = super::command("gh", &["api", "graphql", "-f", query, "-f", &o, "-f", &r, "-F", &n, "--jq", jq])?;
    let out = String::from_utf8_lossy(&out);
    let mut cells = out.trim_end().split('\t');
    match (cells.next(), cells.next(), cells.next()) {
        (Some(login), Some(state), oid) if !login.is_empty() && !state.is_empty() => {
            Ok(draft::status_of(login, state, oid.unwrap_or(""), sha))
        }
        _ => Err(format!("unexpected answer: {}", out.trim())),
    }
}

/// `Err((1, why))` when the pull request `--pr` names sits on a head other than `--sha`, the one
/// the round reviewed: another push landed mid-round, and the findings describe code the head no
/// longer holds. `Err((2, why))` for a bad call: `--pr` without `--sha`, or not `<owner/repo>#<n>`.
/// A round with no `--pr`, on a branch or a red CI, is not checked; a forge that does not answer
/// is a warning, so an offline run still assembles.
fn same_head(opts: &HashMap<String, String>, read_head: impl Fn(&str) -> Result<String, String>) -> Result<(), (i32, String)> {
    let Some(pr) = opts.get("pr") else { return Ok(()) };
    let sha = opts.get("sha").ok_or((2, "--pr needs --sha, the head the round reviewed".to_string()))?;
    match pr.rsplit_once('#') {
        Some((repo, n)) if repo.contains('/') && !n.is_empty() && n.bytes().all(|b| b.is_ascii_digit()) => {}
        _ => return Err((2, format!("--pr {pr}: not <owner/repo>#<n>"))),
    }
    match read_head(pr) {
        Ok(head) if !sha.is_empty() && head.starts_with(sha.as_str()) => Ok(()),
        Ok(head) => Err((1, format!("{pr} moved: the round reviewed {sha}, the pull request's head is {head}; nothing assembled"))),
        Err(why) => {
            eprintln!("warning: {pr}: head not read, so not compared with {sha}: {why}");
            Ok(())
        }
    }
}

/// The command: reads the round directory, writes `claims.md` and `findings.md` beside its
/// inputs, prints the counts, and exits 1 when an anchor misses at the head, when `--evidence yes`
/// rejected a verdict, or, under `--own-pr yes`, while a row is still PLAUSIBLE or UNVERIFIED.
/// It exits 1 before writing anything when `--pr`'s head is not `--sha`, and 2 on a bad call.
/// A candidate or a verdict carrying `disclosure` true writes nothing and exits 3: the round goes
/// to the user before any draft, per Invariant 6, unless `--disclosure-in-review yes` says the
/// repository is itself the private tree a disclosure goes to.
pub fn assemble_cmd(args: &[String]) -> i32 {
    let opts = match options(args) {
        Ok(opts) => opts,
        Err(why) => {
            eprintln!("{why}\n\n{USAGE}");
            return 2;
        }
    };
    if let Err((code, why)) = same_head(&opts, pr_head) {
        eprintln!("{why}");
        return code;
    }
    match run(args) {
        Ok(out) if !out.disclosed.is_empty() => {
            for path in &out.disclosed {
                eprintln!("disclosure: {path} carries disclosure true; nothing written, the finding goes to the user before any draft");
            }
            3
        }
        Ok(Outcome { summary, misses, ungated, unsettled, rejected, drafts, .. }) => {
            println!("{summary}");
            for d in &drafts {
                println!("{d}");
            }
            for m in &misses {
                println!("anchor miss: {m}");
            }
            if let Some(why) = &ungated {
                println!("ungated: {why}");
            }
            for u in &unsettled {
                println!("unsettled: {u}");
            }
            for r in &rejected {
                println!("rejected: {r}");
            }
            if misses.is_empty() && ungated.is_none() && unsettled.is_empty() && rejected.is_empty() {
                0
            } else {
                1
            }
        }
        Err(why) => {
            eprintln!("{why}\n\n{USAGE}");
            2
        }
    }
}

/// Whether the verdict a draft will carry rests on anything. `Some(why)` when the round holds
/// candidates at a band that decides the verdict, Critical or Warning, and no verifier answered
/// one of them: a whole round once reached its token target before the first judge and produced
/// a well-formed `REQUEST CHANGES` over an empty `verdicts/`, every row reading "not run". A
/// round that judged some and ran out on the rest is not this: those rows carry their checks and
/// the count goes in the summary.
fn ungated(rows: &[Row]) -> Option<String> {
    let deciding = |r: &&Row| r.band == "Critical" || r.band == "Warning";
    let total = rows.iter().filter(deciding).count();
    if total == 0 {
        return None;
    }
    let judged = rows.iter().filter(deciding).filter(|r| !r.unrun).count();
    if judged > 0 {
        return None;
    }
    Some(format!(
        "{total} candidate{} at Critical or Warning and no verdict behind any of them, so the draft's verdict would rest on the finders alone; the header reads UNVERIFIED and no band posts until a judge runs",
        if total == 1 { "" } else { "s" }
    ))
}

/// A scratch worktree's prefix in a quoted command: `<scratch>/judge-3/`, `<scratch>/find-b1-lines/`.
static SCRATCH_WORKTREE: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r#"/[^\s"'`]*?/(judge-\d+|find-[^/\s"'`]+)/"#).unwrap());

/// One cell with the head worktree and every scratch worktree prefix cut, so the path is the
/// repo's own: a judge quotes the command it ran, and that line carries where it ran it.
fn strip_local(s: &str, repo: &str) -> String {
    let repo = repo.trim_end_matches('/');
    let s = s.replace(&format!("{repo}/"), "").replace(repo, ".");
    SCRATCH_WORKTREE.replace_all(&s, "").into_owned()
}

/// Every cell a stage wrote from its own command line, rewritten by `strip_local`.
fn strip_local_paths(cands: &mut [Candidate], verdicts: &mut [Verdict], dropped: &mut [Dropped], repo: &str) {
    for c in cands.iter_mut() {
        c.verify_by = strip_local(&c.verify_by, repo);
        c.summary = strip_local(&c.summary, repo);
    }
    for v in verdicts.iter_mut() {
        for cell in [&mut v.tldr, &mut v.details, &mut v.evidence, &mut v.refuted_by, &mut v.verify_by, &mut v.repro_path] {
            *cell = strip_local(cell, repo);
        }
    }
    for d in dropped.iter_mut() {
        d.settled_by = strip_local(&d.settled_by, repo);
        d.summary = strip_local(&d.summary, repo);
    }
}

/// On the author's own pull request every row reaches the handover settled: the author reads each
/// as theirs to fix, and a row no run decided is one they cannot act on.
fn unsettled(rows: &[Row]) -> Vec<String> {
    rows.iter()
        .filter(|r| r.state == "PLAUSIBLE" || r.state == "UNVERIFIED" || pending_comparison(r).is_some())
        .map(|r| {
            format!(
                "#{} {} {} {}:{}, run its check until it reads CONFIRMED or REFUTED",
                r.index, r.state, r.band, r.file, r.line
            )
        })
        .collect()
}

/// What `run` found: the summary line, the anchor misses, the ungating reason, the rows an own
/// pull request still has to settle, the verdicts `--evidence yes` rejected, and the files
/// carrying a disclosure, which stop the run before anything is written.
#[derive(Default)]
struct Outcome {
    summary: String,
    misses: Vec<String>,
    ungated: Option<String>,
    unsettled: Vec<String>,
    rejected: Vec<String>,
    disclosed: Vec<String>,
    /// What the run did to each `comment_*.md`, one line per draft.
    drafts: Vec<String>,
}

/// Whether any object in the value, at any depth, carries `"disclosure": true`: a finder returns
/// a disclosure alone, at the top of its file or on its candidate.
fn discloses(v: &Value) -> bool {
    match v {
        Value::Object(map) => {
            map.get("disclosure").and_then(Value::as_bool) == Some(true) || map.values().any(discloses)
        }
        Value::Array(items) => items.iter().any(discloses),
        _ => false,
    }
}

/// Whether a file carries a disclosure no row can hold: outside the entries of its main list,
/// `key`, or on an entry naming no file, which the parse skips.
fn stray(v: &Value, key: &str) -> bool {
    let entry = |x: &Value| discloses(x) && (!x.is_object() || text(x, "file").is_empty());
    match v {
        Value::Array(items) => items.iter().any(entry),
        Value::Object(map) => map.iter().any(|(k, x)| match (k.as_str(), x.as_array()) {
            (name, Some(items)) if name == key => items.iter().any(entry),
            ("disclosure", _) => x.as_bool() == Some(true),
            _ => discloses(x),
        }),
        _ => false,
    }
}

/// A flag of the form `--<name> yes`.
fn flag(opts: &HashMap<String, String>, name: &str) -> bool {
    opts.get(name).is_some_and(|v| v == "yes")
}

/// The work of `assemble_cmd`.
fn run(args: &[String]) -> Result<Outcome, String> {
    let round = Path::new(&args[0]);
    let opts = options(args)?;
    let empty = String::new();
    let cand_files = read_json_dir(&round.join("candidates"))?;
    let mut verdict_files = read_json_dir(&round.join("verdicts"))?;
    // A finding judged again keeps its latest verdict: the files are read oldest first.
    verdict_files.sort_by_key(|(path, _)| fs::metadata(path).and_then(|m| m.modified()).ok());
    if cand_files.is_empty() && verdict_files.is_empty() {
        return Err(format!(
            "{}: no candidates/*.json and no verdicts/*.json",
            round.display()
        ));
    }
    let disclosed: Vec<String> = cand_files
        .iter()
        .chain(verdict_files.iter())
        .filter(|(_, v)| discloses(v))
        .map(|(path, _)| path.clone())
        .collect();
    if !disclosed.is_empty() && !flag(&opts, "disclosure-in-review") {
        return Ok(Outcome { disclosed, ..Outcome::default() });
    }
    let tiers = match opts.get("risk") {
        Some(path) => read_tiers(path)?,
        None => HashMap::new(),
    };
    let evidence = flag(&opts, "evidence");
    let (mut cands, mut dropped) = candidates(&cand_files);
    let mut raw = raw_verdicts(&verdict_files);
    // Every disclosure goes to a row or to the user, per Invariant 6: an index any verdict or candidate
    // marks is marked on all of them, whichever verdict stands, and one no row carries holds the round.
    let marked: HashSet<usize> = raw.iter().filter(|v| v.disclosure).filter_map(|v| v.index)
        .chain(cands.iter().filter(|c| c.disclosure).filter_map(|c| c.index))
        .collect();
    let unnumbered: Vec<(String, String, usize)> = raw.iter().filter(|v| v.disclosure && v.index.is_none())
        .map(|v| (v.source.clone(), v.file.clone(), v.line)).collect();
    let mut unplaced: Vec<String> = cand_files.iter().filter(|(_, v)| stray(v, "candidates"))
        .chain(verdict_files.iter().filter(|(_, v)| stray(v, "verdicts")))
        .map(|(path, _)| format!("{path} (outside any finding)"))
        .collect();
    let mut rejected = Vec::new();
    let mut unused: Vec<Verdict> = Vec::new();
    if evidence {
        raw.retain(|v| {
            if !unshaped(v) {
                return true;
            }
            let number = v.index.map(|i| format!("#{i} ")).unwrap_or_default();
            rejected.push(format!(
                "{}: {number}{}:{}: its evidence lacks how: or where:, so the verdict is not used and the candidate reads as unjudged; judge it again",
                v.source, v.file, v.line
            ));
            unused.push(v.clone());
            false
        });
        // A second-family verdict stands beside a first judge's, never in place of one this rule
        // rejected: the row reads unjudged, as the rejection says, until the first judge runs again.
        // Only a rejected first judge's verdict drops it: a rejected settle or master verdict leaves
        // the two judges' disagreement standing. Paired by batch as `latest` pairs them, since the
        // second judge may spell the file its own way.
        raw.retain(|v| {
            !(from_file(v, "second-")
                && unused.iter().any(|u| {
                    u.index.is_some()
                        && u.index == v.index
                        && (u.file == v.file || (batch_of(u).is_some() && batch_of(u) == batch_of(v)))
                        && !["second-", "settle-", "zz-master-"].iter().any(|p| from_file(u, p))
                }))
        });
    }
    // Every judge's verdict as it stands, for the draft's folds, which name each judge, not only the one a row keeps.
    let judgements: Vec<Judgement> = raw
        .iter()
        .map(|v| Judgement {
            index: v.index,
            file: v.file.clone(),
            line: v.line,
            state: v.state.clone(),
            how: part(&v.evidence, "how").to_string(),
            tldr: opts.get("repo").map_or(v.tldr.clone(), |repo| strip_local(&v.tldr, repo)),
            source: v.source.clone(),
        })
        .collect();
    let mut verdicts = latest(raw);
    if evidence {
        for v in verdicts.iter_mut() {
            let (agree, total) = v.judges;
            v.evidence = with_who(&v.evidence, &format!("{agree} of {total} judges"));
        }
    }
    if let Some(repo) = opts.get("repo") {
        strip_local_paths(&mut cands, &mut verdicts, &mut dropped, repo);
        strip_local_paths(&mut [], &mut unused, &mut [], repo);
    }
    let on = |i: Option<usize>| i.is_some_and(|i| marked.contains(&i));
    verdicts.iter_mut().chain(unused.iter_mut()).for_each(|v| v.disclosure |= on(v.index));
    cands.iter_mut().for_each(|c| c.disclosure |= on(c.index));
    let mut rows = rows(&verdicts, &cands, &dropped, &groups(&verdict_files), &tiers);
    let orphaned = orphans(&unused, &verdicts, &cands, &tiers);
    for &i in &marked {
        if !(verdicts.iter().any(|v| v.index == Some(i))
            || cands.iter().any(|c| c.index == Some(i))
            || orphaned.iter().any(|r| {
                r.index == i
                    || (r.disclosure && unused.iter().any(|u| u.index == Some(i) && u.file == r.file && u.line == r.line))
            }))
        {
            unplaced.push(format!("index {i} (no row carries it)"));
        }
    }
    for (source, file, line) in &unnumbered {
        if !(verdicts.iter().any(|v| v.index.is_none() && v.source == *source && v.file == *file && v.line == *line)
            || orphaned.iter().any(|r| r.disclosure && r.file == *file && r.line == *line))
        {
            unplaced.push(format!("{source} at {file}:{line} (no row carries it)"));
        }
    }
    if !unplaced.is_empty() {
        return Ok(Outcome { disclosed: unplaced, ..Outcome::default() });
    }
    rows.extend(orphaned);
    number_rows(&mut rows);
    if evidence {
        downgrade_unbased(&mut rows);
    }
    apply_band_corrections(round, &mut rows)?;
    for row in &mut rows {
        if let Some(check) = pending_comparison(row) {
            row.check = if row.check.is_empty() {
                check.to_string()
            } else {
                format!("{}; {check}", row.check)
            };
        }
    }
    cap_craft_nits(&mut rows);
    if flag(&opts, "combined") {
        hold_below_warning(&mut rows);
    }
    let misses = match opts.get("repo") {
        Some(repo) => anchor_misses(&rows, repo, opts.get("sha").unwrap_or(&empty)),
        None => Vec::new(),
    };
    let claims = claims_md(
        opts.get("title").unwrap_or(&empty),
        opts.get("shape").unwrap_or(&empty),
        &rows,
        &dropped,
        &tiers,
        opts.get("url").unwrap_or(&empty),
        &draft_status(round),
    );
    let hunks = match (opts.get("repo"), opts.get("base")) {
        (Some(repo), Some(base)) => diff_hunks(repo, base, opts.get("sha").map_or("HEAD", |s| s))?,
        _ => HashMap::new(),
    };
    let findings = findings_md(&rows, opts.get("url").unwrap_or(&empty), &misses, &tiers, &hunks);
    let own_pr = flag(&opts, "own-pr");
    let old_claims = fs::read_to_string(round.join("claims.md")).unwrap_or_default();
    let old_findings = fs::read_to_string(round.join("findings.md")).unwrap_or_default();
    let claims = keep_written_claims(&claims, &old_claims);
    let findings = keep_fix_lines(&findings, &old_findings);
    fs::write(round.join("claims.md"), claims).map_err(|e| format!("claims.md: {e}"))?;
    // The state each row ships, for every later reader, the tally included, so none re-derives it from the verdicts.
    let shipped: Vec<_> = rows
        .iter()
        .map(|r| serde_json::json!({
            "index": r.index, "state": r.state, "band": r.band, "file": r.file, "line": r.line,
            "angle": r.angle, "needs_reproduction": needs_reproduction(r), "disclosure": r.disclosure
        }))
        .collect();
    fs::write(round.join("rows.json"), serde_json::to_string_pretty(&shipped).unwrap_or_default())
        .map_err(|e| format!("rows.json: {e}"))?;
    fs::write(round.join("findings.md"), findings).map_err(|e| format!("findings.md: {e}"))?;
    // The author's own pull request ends at findings.md and gets no draft.
    let drafts = if own_pr {
        Vec::new()
    } else {
        let sha = opts.get("sha").unwrap_or(&empty);
        let status = opts.get("pr").and_then(|pr| match pr_status(pr, sha) {
            Ok(s) => Some(s),
            Err(why) => {
                eprintln!("warning: {pr}: its state not read, so the draft's Status: line is not written: {why}");
                None
            }
        });
        draft::write(&draft::Round {
            dir: round,
            rows: &rows,
            judgements: &judgements,
            verdict_files: &verdict_files,
            cand_files: &cand_files,
            url: opts.get("url").unwrap_or(&empty),
            sha,
            status,
            diff_files: &tiers,
            hunks: &hunks,
        })
    };
    Ok(Outcome {
        summary: summary(&rows, &dropped, &verdict_files, &cand_files),
        misses,
        ungated: ungated(&rows),
        unsettled: if own_pr { unsettled(&rows) } else { Vec::new() },
        rejected,
        disclosed: Vec::new(),
        drafts,
    })
}

/// One line of counts: rows by state, dropped rows, files read, and what posts.
fn summary(
    rows: &[Row],
    dropped: &[Dropped],
    verdict_files: &[(String, Value)],
    cand_files: &[(String, Value)],
) -> String {
    let count = |state: &str| rows.iter().filter(|r| r.state == state).count();
    let blocks = blocks(rows);
    let skipped = blocks.iter().filter(|b| block_skips(b)).count();
    format!(
        "assemble: {} rows from {} verdict files and {} candidate files: {} CONFIRMED, {} PLAUSIBLE, {} REFUTED, {} UNVERIFIED, {} settled by a finder; anchors {} to post, {} SKIP; claims.md and findings.md written",
        rows.len(),
        verdict_files.len(),
        cand_files.len(),
        count("CONFIRMED"),
        count("PLAUSIBLE"),
        count("REFUTED"),
        count("UNVERIFIED"),
        dropped.len(),
        blocks.len() - skipped,
        skipped
    )
}

#[cfg(test)]
mod tests {
    use super::super::testutil::{git, tmp};
    use super::*;

    #[test]
    fn a_bare_refuted_reads_the_head_field_as_the_runner_does() {
        let first = ("v/judge-g1.json".to_string(), serde_json::json!({"verdicts": [
            {"index": 1, "state": "CONFIRMED", "file": "pkg/a.go", "line": 10, "tldr": "first",
             "how": "unit test", "where": "head and merge base", "head": "--- FAIL: TestX"}]}));
        let second = ("v/second-judge-g1.json".to_string(), serde_json::json!({"verdicts": [
            {"index": 1, "state": "REFUTED", "file": "pkg/a.go", "line": 10, "tldr": "second", "refuted_by": "",
             "head": "ok  pkg/a 0.01s", "evidence": "how: unit test; where: head and merge base; tried: present a.go:10"}]}));
        let settle = ("v/settle-g1-1.json".to_string(), serde_json::json!({"verdicts": [
            {"index": 1, "state": "REFUTED", "file": "pkg/a.go", "line": 10, "tldr": "settle", "refuted_by": "a.go:3 guards it",
             "how": "unit test", "where": "head and merge base", "head": "ok"}]}));
        // A head field with no head part in the line: the runner read REFUTED, a split, and the settle judge's verdict stands.
        let got = verdicts(&[first.clone(), second, settle]);
        assert_eq!(got[0].state, "REFUTED", "the settle judge's verdict, from {}", got[0].source);
        let second = ("v/second-judge-g1.json".to_string(), serde_json::json!({"verdicts": [
            {"index": 1, "state": "REFUTED", "file": "pkg/a.go", "line": 10, "tldr": "second", "refuted_by": "",
             "evidence": "how: unit test; where: head only; head: ok  pkg/a 0.01s"}]}));
        // A head part in the line with no head field: the runner read UNVERIFIED, no split, and the first judge stands.
        let got = verdicts(&[first, second]);
        assert_eq!(got[0].state, "CONFIRMED", "the first judge's verdict, from {}", got[0].source);
    }

    #[test]
    fn a_later_verdict_replaces_the_earlier_one_on_its_index() {
        let files = vec![
            ("v/a.json".to_string(), serde_json::json!({"verdicts": [
                {"index": 3, "state": "PLAUSIBLE", "file": "pkg/a.go", "line": 10}
            ]})),
            ("v/b.json".to_string(), serde_json::json!({"verdicts": [
                {"index": 3, "state": "CONFIRMED", "file": "pkg/a.go", "line": 10}
            ]})),
        ];
        let got = verdicts(&files);
        assert_eq!(got.len(), 1);
        assert_eq!(got[0].state, "CONFIRMED");
    }

    #[test]
    fn a_master_verdict_whose_index_is_a_string_still_replaces_the_earlier_one() {
        let files = vec![
            ("v/judge-g1.json".to_string(), serde_json::json!({"verdicts": [
                {"index": 1, "state": "CONFIRMED", "file": "pkg/a.go", "line": 10}
            ]})),
            ("v/zz-master-1.json".to_string(), serde_json::json!({"verdicts": [
                {"index": "1", "state": "REFUTED", "file": "pkg/a.go", "line": 10, "refuted_by": "a.go:3 guards it"}
            ]})),
        ];
        let got = verdicts(&files);
        assert_eq!(got.len(), 1);
        assert_eq!(got[0].state, "REFUTED");
    }

    #[test]
    fn a_candidate_grouped_with_a_judged_one_joins_its_row_and_no_other() {
        let cands = vec![("c/a.json".to_string(), serde_json::json!({"candidates": [
            {"file": "pkg/a.go", "line": 10, "angle": "A", "summary": "cap skipped", "band": "Warning"},
            {"file": "pkg/a.go", "line": 30, "angle": "B", "summary": "the same cap, reworded", "band": "Warning"},
            {"file": "pkg/a.go", "line": 40, "angle": "B", "summary": "another defect", "band": "Warning"}
        ]}))];
        let verdict_files = vec![
            ("v/g1.json".to_string(), serde_json::json!({"verdicts": [
                {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10}
            ]})),
            ("v/reflect.json".to_string(), serde_json::json!({"other_bugs": [], "groups": [[
                {"index": 1, "file": "pkg/a.go", "line": 10}, {"index": 2, "file": "pkg/a.go", "line": 30}
            ]]})),
        ];
        let (cands, dropped) = candidates(&cands);
        let got = rows(&verdicts(&verdict_files), &cands, &dropped, &groups(&verdict_files), &HashMap::new());
        let shape: Vec<(usize, &str, &str)> = got.iter().map(|r| (r.line, r.state.as_str(), r.angle.as_str())).collect();
        assert_eq!(shape, vec![(10, "CONFIRMED", "A + B at pkg/a.go:30"), (40, "UNVERIFIED", "B")]);
    }

    #[test]
    fn groups_sharing_a_member_join_so_a_chained_member_reaches_the_judged_row() {
        let m = |line: usize| serde_json::json!({"file": "pkg/a.go", "line": line});
        let files = vec![("v/reflect.json".to_string(), serde_json::json!({"groups": [[m(20), m(30)], [m(10), m(20)], [m(40)]]}))];
        let got = groups(&files);
        let lines: Vec<Vec<usize>> = got.iter().map(|g| g.iter().map(|(_, l)| *l).collect()).collect();
        assert_eq!(lines, vec![vec![10, 20, 30], vec![40]]);
    }

    #[test]
    fn a_second_family_judge_replaces_no_verdict_and_a_disagreement_ships_plausible_until_the_master_settles_it() {
        let v = |name: &str, index: u64, state: &str| {
            (format!("v/{name}.json"), serde_json::json!({"verdicts": [
                {"index": index, "state": state, "file": "pkg/a.go", "line": 10, "tldr": format!("{name} says so"),
                 "refuted_by": if state == "REFUTED" { "a.go:3 `if i < len(y)`" } else { "" }}
            ]}))
        };
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), v("second-judge-g1", 1, "CONFIRMED")]);
        assert_eq!((got[0].state.as_str(), got[0].judges), ("CONFIRMED", (2, 2)), "agreeing judges");
        let got = verdicts(&[v("second-judge-g1", 1, "REFUTED"), v("judge-g1", 1, "CONFIRMED")]);
        assert_eq!(got[0].state, "PLAUSIBLE", "a disagreement, whichever wrote last");
        assert!(got[0].details.contains("the first reads CONFIRMED, the second-family judge REFUTED: second-judge-g1 says so"), "{}", got[0].details);
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), v("second-judge-g1", 1, "REFUTED"), v("zz-master-1", 1, "CONFIRMED")]);
        assert_eq!(got[0].state, "CONFIRMED", "the master's settlement stands");
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), v("second-judge-g1", 1, "REFUTED"), v("settle-g1-1", 1, "REFUTED")]);
        assert_eq!(got[0].state, "REFUTED", "the settling judge's verdict stands");
        let got = verdicts(&[v("settle-g1-1", 1, "REFUTED"), v("judge-g1", 1, "CONFIRMED"), v("second-judge-g1", 1, "REFUTED")]);
        assert_eq!(got[0].state, "REFUTED", "the settling judge's verdict stands, its file read before the first judge's");
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), v("second-judge-g1", 1, "REFUTED"), v("settle-g1-1", 1, "PLAUSIBLE")]);
        assert_eq!(got[0].state, "PLAUSIBLE", "a settle run that decides nothing");
        assert!(got[0].details.contains("the first reads CONFIRMED, the second-family judge REFUTED"), "{}", got[0].details);
        assert_eq!(got[0].judges, (1, 3), "the settle judge read PLAUSIBLE too");
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), v("second-judge-g1", 1, "PLAUSIBLE")]);
        assert_eq!(got[0].state, "CONFIRMED", "a second judge that decided nothing demotes nothing");
        let got = verdicts(&[v("second-judge-g1", 2, "CONFIRMED")]);
        assert_eq!(got[0].state, "CONFIRMED", "an index only the second judge settled");
        let elsewhere = (
            "v/second-judge-g2.json".to_string(),
            serde_json::json!({"verdicts": [{"index": 1, "state": "REFUTED", "file": "pkg/b.go", "line": 3, "refuted_by": "b.go:1"}]}),
        );
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), elsewhere]);
        assert_eq!(got[0].state, "CONFIRMED", "a second verdict on another file reads nothing of this row");
        let respelled = (
            "v/second-judge-g1.json".to_string(),
            serde_json::json!({"verdicts": [{"index": 1, "state": "REFUTED", "file": "./pkg/a.go", "line": 10, "refuted_by": "a.go:3"}]}),
        );
        let got = verdicts(&[v("judge-g1", 1, "CONFIRMED"), respelled]);
        assert_eq!(got[0].state, "PLAUSIBLE", "the batch's second judge spelling the file its own way still disagrees");
        let indexless = ("v/second-judge-g1.json".to_string(), serde_json::json!({"verdicts": [{"state": "REFUTED", "file": "pkg/a.go", "line": 10}]}));
        assert_eq!(verdicts(&[v("judge-g1", 1, "CONFIRMED"), indexless]).len(), 1, "an indexless second verdict makes no row");
    }

    /// A round directory with two finders' candidates, one reflector drop and two verifiers'
    /// verdicts, over a head worktree of two files.
    fn fixture(name: &str) -> (PathBuf, PathBuf) {
        let round = tmp(&format!("assemble-{name}"));
        let head = tmp(&format!("assemble-{name}-head"));
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::create_dir_all(head.join("pkg")).unwrap();
        fs::write(head.join("pkg/a.go"), "package a\n".repeat(50)).unwrap();
        fs::write(head.join("pkg/b.go"), "package b\n".repeat(10)).unwrap();
        fs::write(
            round.join("candidates/b1-lines.json"),
            r#"{"candidates": [
                {"file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "zero ttl never expires", "verify_by": "go test ./pkg -run TestTTL", "band": "Warning", "checked": true},
                {"file": "pkg/a.go", "line": 30, "angle": "lines", "summary": "name shadows import", "verify_by": "grep -n 'ttl :=' pkg/a.go", "band": "Nit", "checked": true},
                {"file": "pkg/b.go", "line": 4, "angle": "lines", "summary": "unchecked error", "verify_by": "grep -n 'err' pkg/b.go", "band": "Nit", "checked": false}
              ], "dropped": [
                {"file": "pkg/a.go", "line": 40, "angle": "lines", "summary": "missing guard", "settled_by": "a.go:38 guards it"}
              ]}"#,
        )
        .unwrap();
        fs::write(
            round.join("candidates/b1-tests.json"),
            r#"{"candidates": [
                {"file": "pkg/a.go", "line": 10, "angle": "tests", "summary": "no test for zero ttl", "verify_by": "mutate TTL to 0", "band": "Missing test", "checked": true}
              ]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/big-1.json"),
            r#"{"verdicts": [
                {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 12, "tldr": "a zero TTL never expires", "details": "The clamp is missing. Fix: clamp at the setter.", "evidence": "head: go test -run TestTTL: FAIL, entry alive at 5m; base: PASS", "repro_path": "tests/01-ttl.go", "base_behaves_the_same": false, "refuted_by": ""}
              ]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/nits-1.json"),
            r#"{"verdicts": [
                {"index": 2, "state": "REFUTED", "band": "Nit", "file": "pkg/a.go", "line": 30, "tldr": "shadowing", "details": "", "evidence": "grep shows one binding", "repro_path": "", "base_behaves_the_same": true, "refuted_by": "a.go:30 declares ttl once"},
                {"index": 3, "state": "UNVERIFIED", "band": "Nit", "file": "pkg/b.go", "line": 60, "tldr": "unchecked error", "details": "", "evidence": "the read could not settle it", "repro_path": "", "base_behaves_the_same": true, "refuted_by": ""}
              ]}"#,
        )
        .unwrap();
        (round, head)
    }

    fn run_on(round: &Path, extra: &[&str]) -> (i32, String, String) {
        let mut args: Vec<String> = vec![round.display().to_string()];
        args.extend(extra.iter().map(|s| s.to_string()));
        let code = assemble_cmd(&args);
        let claims = fs::read_to_string(round.join("claims.md")).unwrap_or_default();
        let findings = fs::read_to_string(round.join("findings.md")).unwrap_or_default();
        (code, claims, findings)
    }

    #[test]
    fn a_pull_request_pushed_past_the_reviewed_head_stops_the_round() {
        let opts = |list: &[(&str, &str)]| list.iter().map(|(k, v)| (k.to_string(), v.to_string())).collect::<HashMap<_, _>>();
        let at = |head: &'static str| move |_: &str| Ok::<_, String>(head.to_string());
        let reviewed = opts(&[("pr", "o/r#7"), ("sha", "abc123")]);
        assert_eq!(same_head(&reviewed, at("abc123def")), Ok(()));
        let (code, why) = same_head(&reviewed, at("fed987cba")).unwrap_err();
        assert_eq!(code, 1);
        assert!(why.contains("abc123") && why.contains("fed987cba"), "{why}");
        assert_eq!(same_head(&reviewed, |_: &str| Err("offline".to_string())), Ok(()));
        assert_eq!(same_head(&opts(&[("sha", "abc123")]), at("fed987cba")), Ok(()), "no pull request, no check");
        assert_eq!(same_head(&opts(&[("pr", "o/r#7")]), at("abc123")).unwrap_err().0, 2, "no --sha is a bad call");
        for bad in ["7", "o/r#", "o/r#x", "r#7"] {
            assert_eq!(same_head(&opts(&[("pr", bad), ("sha", "abc123")]), at("abc123")).unwrap_err().0, 2, "{bad}");
        }
    }

    #[test]
    fn rows_json_carries_the_state_each_row_ships() {
        let (round, _) = fixture("rows-json");
        let (code, claims, _) = run_on(&round, &[]);
        assert_eq!(code, 0);
        let rows: Vec<serde_json::Value> =
            serde_json::from_str(&fs::read_to_string(round.join("rows.json")).unwrap()).unwrap();
        assert!(!rows.is_empty());
        // Each row of rows.json is its own row of claims.md's table: its number, state, band and anchor.
        for r in &rows {
            let row = format!(
                "| {} | {} | {} | {}:{} |",
                r["index"], r["state"].as_str().unwrap(), r["band"].as_str().unwrap(), r["file"].as_str().unwrap(), r["line"]
            );
            assert!(claims.contains(&row), "{row} not in claims.md: {claims}");
        }
    }

    #[test]
    fn findings_carry_a_reproduction_tag_when_runtime_evidence_is_pending() {
        let round = round_of(
            "needs-reproduction",
            &[("finder.json", r#"{"candidates":[
                {"index":1,"file":"pkg/a.go","line":10,"summary":"tie ordering changes","band":"Warning","verify_by":"TestStableOrder"}
            ]}"#)],
            &[("judge.json", r#"{"verdicts":[
                {"index":2,"file":"pkg/a.go","line":20,"state":"PLAUSIBLE","band":"Warning","how":"read","where":"head only","verify_by":"TestSort"},
                {"index":3,"file":"pkg/a.go","line":30,"state":"CONFIRMED","band":"Warning","how":"unit test","where":"head only","head":"FAIL"},
                {"index":4,"file":"pkg/a.go","line":40,"state":"CONFIRMED","band":"Warning","how":"unit test","where":"head and merge base","head":"FAIL","base":"PASS","base_behaves_the_same":false},
                {"index":5,"file":"pkg/a.go","line":50,"state":"REFUTED","band":"Warning","how":"read","where":"head only","refuted_by":"pkg/a.go:51 preserves input order"},
                {"index":6,"file":"pkg/a.go","line":60,"state":"UNVERIFIED","band":"Nit","how":"read","where":"head only"},
                {"index":7,"file":"pkg/a.go","line":70,"state":"UNVERIFIED","band":"Warning","how":"read","where":"head only","tried":"refused pkg/a.go"}
            ]}"#)],
        );
        let (code, claims, findings) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 0, "{claims}");
        assert_eq!(claims.matches("Needs reproduction").count(), 3, "{claims}");
        assert_eq!(findings.matches("Needs reproduction").count(), 3, "{findings}");
        assert!(findings.contains("Check: TestStableOrder\nNeeds reproduction\n"), "{findings}");
        assert!(findings.contains("Check: Repeat the head check at the merge base.\nNeeds reproduction\n"), "{findings}");
        let rows: Vec<Value> = serde_json::from_str(&fs::read_to_string(round.join("rows.json")).unwrap()).unwrap();
        let mut tagged: Vec<_> = rows.iter().filter(|r| r["needs_reproduction"] == true)
            .map(|r| r["line"].as_u64().unwrap()).collect();
        tagged.sort_unstable();
        assert_eq!(tagged, [10, 20, 30]);
    }

    #[test]
    fn the_head_worktree_and_a_scratch_worktree_leave_every_cell() {
        assert_eq!(strip_local("grep -n Foo /w/head/pkg/a.go: 12", "/w/head/"), "grep -n Foo pkg/a.go: 12");
        assert_eq!(strip_local("cd /w/head && go test ./pkg", "/w/head"), "cd . && go test ./pkg");
        assert_eq!(strip_local("go test /tmp/claude/x/judge-3/pkg/... and /tmp/claude/x/find-b1-lines/pkg/a.go", "/w/head"), "go test pkg/... and pkg/a.go");
        assert_eq!(strip_local("pkg/a.go:10 holds", "/w/head"), "pkg/a.go:10 holds");
    }

    #[test]
    fn each_finding_names_the_model_of_every_finder_that_raised_it() {
        let (round, _) = fixture("found-by");
        fs::write(
            round.join("candidates/find-8.json"),
            r#"{"share": {"model": "model-b", "effort": "high", "skills": "2c8b107"}, "candidates": [{"file": "pkg/b.go", "line": 4, "angle": "B", "summary": "unchecked error", "verify_by": "grep -n 'err' pkg/b.go", "band": "Nit"}]}"#,
        )
        .unwrap();
        fs::write(
            round.join("candidates/find-9.json"),
            r#"{"share": {"model": "model-a"}, "candidates": [{"file": "pkg/a.go", "line": 10, "angle": "A", "summary": "zero ttl never expires", "verify_by": "go test ./pkg -run TestTTL", "band": "Warning"}, {"file": "pkg/b.go", "line": 4, "angle": "A", "summary": "unchecked error", "verify_by": "grep -n 'err' pkg/b.go", "band": "Nit"}]}"#,
        )
        .unwrap();
        let (_, claims, _) = run_on(&round, &[]);
        assert!(claims.contains("- Check: go test ./pkg -run TestTTL \\| mutate TTL to 0\n- Found by: model-a\n"), "{claims}");
        assert!(
            claims.contains("- Found by: model-b at high on skills 2c8b107, model-a\n"),
            "a line two finders raised names both, each with the effort and skills commit its share carries: {claims}"
        );
        assert!(!claims.contains("- Found by: \n"), "a finding no finder recorded a model for prints no line: {claims}");
    }

    #[test]
    fn the_judges_mechanism_is_the_last_cell_and_round_stop_reads_it() {
        let (round, _) = fixture("mechanism");
        fs::write(
            round.join("verdicts/big-1.json"),
            r#"{"verdicts": [{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 12, "tldr": "a zero TTL never expires", "evidence": "head: TestTTL: FAIL; base: PASS", "verify_by": "go test -run 'A|B'", "mechanism": "ttl-clamp", "base_behaves_the_same": false}]}"#,
        )
        .unwrap();
        let (_, claims, _) = run_on(&round, &[]);
        assert!(claims.contains("| Tier | Mechanism |\n"), "{claims}");
        assert!(claims.contains("| 1 | CONFIRMED | Warning | pkg/a.go:12 | go test -run 'A\\|B' |  | ttl-clamp |\n"), "{claims}");
        assert!(claims.contains("- Observed: head: TestTTL: FAIL; base: PASS\n"), "{claims}");
        assert!(claims.contains("| UNVERIFIED | Nit | pkg/b.go:4 | grep -n 'err' pkg/b.go |  |  |\n"), "a row no judge ran names no mechanism: {claims}");
        let blocking = super::super::blocking_rows(&claims).unwrap();
        assert_eq!(blocking.len(), 1, "{blocking:?}");
        assert_eq!(blocking[0].mechanism, "ttl-clamp");
    }

    #[test]
    fn a_rerun_keeps_the_completeness_answers_the_later_sections_and_every_fix_line() {
        let (round, _) = fixture("rerun");
        let (code, claims, findings) = run_on(&round, &[]);
        assert_eq!(code, 0);
        let answered = claims.replace("(the writer's answers)", "Every changed line was read; the callers of Set were mapped.")
            + "\n## Retro\n\nThe finder held.\n";
        fs::write(round.join("claims.md"), answered).unwrap();
        let header = findings.lines().find(|l| l.starts_with("## ") && l.contains("pkg/a.go")).unwrap().to_string();
        fs::write(round.join("findings.md"), findings.replacen(&header, &format!("{header}\nFix: clamp the TTL at the setter."), 1)).unwrap();
        let (code, claims, findings) = run_on(&round, &[]);
        assert_eq!(code, 0);
        assert!(claims.contains("the callers of Set were mapped"), "{claims}");
        assert!(!claims.contains("(the writer's answers)"), "{claims}");
        assert!(claims.contains("## Retro\n\nThe finder held."), "{claims}");
        assert_eq!(findings.matches("Fix: clamp the TTL at the setter.").count(), 1, "{findings}");
    }

    #[test]
    fn a_candidate_copied_beside_its_finder_keeps_one_check() {
        let mut a = Candidate { index: None, file: "f".into(), line: 1, angle: "lines".into(), summary: "s".into(), verify_by: "go test".into(), band: "Warning".into(), found_by: "m1".into(), disclosure: false };
        let b = a.clone();
        merge_into(&mut a, &b);
        assert_eq!(a.verify_by, "go test");
        assert_eq!(a.summary, "s");
    }

    #[test]
    fn a_round_with_no_verdict_behind_a_warning_exits_one_and_says_so() {
        let (round, _) = fixture("ungated");
        for f in fs::read_dir(round.join("verdicts")).unwrap() {
            fs::remove_file(f.unwrap().path()).unwrap();
        }
        let (code, _, _) = run_on(&round, &[]);
        assert_eq!(code, 1);
    }

    #[test]
    fn an_own_pull_request_with_a_plausible_row_exits_one() {
        let (round, _) = fixture("own-pr");
        let nits = round.join("verdicts/nits-1.json");
        fs::write(&nits, fs::read_to_string(&nits).unwrap().replace(r#""state": "UNVERIFIED""#, r#""state": "PLAUSIBLE""#)).unwrap();
        let (code, _, _) = run_on(&round, &[]);
        assert_eq!(code, 0);
        let (code, claims, _) = run_on(&round, &["--own-pr", "yes"]);
        assert!(claims.contains("PLAUSIBLE"), "{claims}");
        assert_eq!(code, 1);
    }

    #[test]
    fn one_verdict_at_a_deciding_band_is_enough_to_gate_the_round() {
        let (round, _) = fixture("gated");
        // The Warning keeps its verdict; the Nits lose theirs, which a budget stop does.
        fs::remove_file(round.join("verdicts/nits-1.json")).unwrap();
        let (code, _, _) = run_on(&round, &[]);
        assert_eq!(code, 0);
    }

    #[test]
    fn joins_a_verdict_to_the_nearest_candidate_and_merges_angles() {
        let (round, _) = fixture("join");
        let (code, claims, _) = run_on(&round, &[]);
        assert_eq!(code, 0);
        assert!(
            claims.contains("| 1 | CONFIRMED | Warning | pkg/a.go:12 | go test ./pkg -run TestTTL \\| mutate TTL to 0 |  |")
                && claims.contains("- Observed: head: go test -run TestTTL: FAIL, entry alive at 5m; base: PASS\n- Test: [`tests/01-ttl.go`](tests/01-ttl.go)\n"),
            "{claims}"
        );
    }

    #[test]
    fn the_findings_table_reads_the_draft_and_a_rebuild_drops_the_old_table() {
        let (round, _) = fixture("draft-status");
        fs::write(
            round.join("comment_m.md"),
            "## Body\n\n## pkg/a.go:12 [gh](x) · Warning [posted](https://forge/c/1)\n\nText.\n\n## SKIP pkg/b.go:60 · Nit\n\nText.\n",
        )
        .unwrap();
        fs::write(
            round.join("claims.md"),
            "# old\n\n## Candidates\n\n| 9 | CONFIRMED | Warning | old.go:1 | x | | | | |\n\n## Retro\n\nkept\n",
        )
        .unwrap();
        let (_, claims, _) = run_on(&round, &["--url", "https://forge/o/r/blob/0123456789abcdef0123456789abcdef01234567"]);
        assert!(
            claims.contains("| [`a.go:12`](https://forge/o/r/blob/012345678/pkg/a.go#L12) | 1 | Warning | CONFIRMED | differs | [posted](https://forge/c/1) |\n"),
            "{claims}"
        );
        assert!(claims.contains("| 3 | Nit | UNVERIFIED | same | SKIP |\n"), "{claims}");
        assert!(claims.contains("| Nit | UNVERIFIED |  | not in the draft |\n"), "a row the draft lacks is named: {claims}");
        assert!(claims.contains("### 1 · Warning · CONFIRMED · `pkg/a.go:12`\n\nA zero TTL never expires\n"), "{claims}");
        assert!(!claims.contains("old.go:1") && !claims.contains("## Candidates"), "the old table is replaced: {claims}");
        assert!(claims.contains("## Retro\n\nkept\n"), "{claims}");
    }

    #[test]
    fn a_refuted_row_keeps_its_proving_line_and_sits_last() {
        let (round, _) = fixture("refuted");
        let (_, claims, findings) = run_on(&round, &[]);
        let candidates = claims.split("## Record").nth(1).unwrap();
        let table: Vec<&str> = candidates
            .lines()
            .filter(|l| l.starts_with("| ") && !l.starts_with("| #"))
            .collect();
        assert!(table.last().unwrap().starts_with("| 2 | REFUTED | Nit | pkg/a.go:30 | grep -n 'ttl :=' pkg/a.go |"), "{claims}");
        assert!(claims.contains("- Refuted by: a.go:30 declares ttl once\n"), "{claims}");
        assert!(claims.contains("| `a.go:30` | 2 | Nit | REFUTED |  |  |\n"), "a refuted row posts nothing and names no base: {claims}");
        assert!(!findings.contains("pkg/a.go:30"), "{findings}");
    }

    #[test]
    fn an_unverified_nit_ships_skip_and_a_judges_plausible_one_posts() {
        let (round, _) = fixture("skip");
        let (_, _, findings) = run_on(&round, &["--url", "https://x/blob/abc"]);
        assert!(
            findings.contains("## SKIP pkg/b.go:60 [gh](https://x/blob/abc/pkg/b.go#L60)"),
            "{findings}"
        );
        assert!(
            findings.contains("3 findings under 3 anchors, of which 1 to post, 2 SKIP; 1 refuted kept out"),
            "{findings}"
        );
        let nits = round.join("verdicts/nits-1.json");
        fs::write(&nits, fs::read_to_string(&nits).unwrap().replace(r#""state": "UNVERIFIED""#, r#""state": "PLAUSIBLE""#)).unwrap();
        let (_, _, findings) = run_on(&round, &["--url", "https://x/blob/abc"]);
        assert!(findings.contains("\n## pkg/b.go:60 [gh](https://x/blob/abc/pkg/b.go#L60) · Nit\nState: PLAUSIBLE"), "{findings}");
        assert!(findings.contains("of which 2 to post, 1 SKIP"), "{findings}");
        // A PLAUSIBLE no judge's reading backs, a runner's unrun row or a disk stop, ships SKIP.
        let plausible = fs::read_to_string(&nits).unwrap();
        for mark in [r#""unrun": true, "state": "PLAUSIBLE""#, r#""tried": "disk: 90 MB free", "state": "PLAUSIBLE""#] {
            fs::write(&nits, plausible.replace(r#""state": "PLAUSIBLE""#, mark)).unwrap();
            let (_, _, findings) = run_on(&round, &["--url", "https://x/blob/abc"]);
            assert!(findings.contains("## SKIP pkg/b.go:60 [gh](https://x/blob/abc/pkg/b.go#L60)"), "{mark}: {findings}");
        }
    }

    #[test]
    fn a_candidate_no_verifier_reached_is_a_row_and_a_dropped_one_is_not() {
        let (round, _) = fixture("unrun");
        fs::write(
            round.join("candidates/critic.json"),
            r#"{"candidates": [{"file": "pkg/b.go", "line": 2, "angle": "critic", "summary": "nothing covers the empty case", "verify_by": "go test -run TestEmpty", "band": "Warning", "checked": false}]}"#,
        )
        .unwrap();
        let (_, claims, findings) = run_on(&round, &[]);
        assert!(claims.contains("| 5 | UNVERIFIED | Warning | pkg/b.go:2 | go test -run TestEmpty |  |  |"), "{claims}");
        assert!(claims.contains("- Observed: not run: no verifier reached it; the check is still to run\n"), "{claims}");
        assert!(
            claims.contains("| `a.go:40` | lines | missing guard | a.go:38 guards it |"),
            "{claims}"
        );
        assert!(!claims.contains("pkg/a.go:40 | grep"), "{claims}");
        assert!(findings.contains("## SKIP pkg/b.go:2 · Warning\nState: UNVERIFIED, band: Warning, angle: critic, on the finder's read only\nTL;DR: nothing covers the empty case\nCheck: go test -run TestEmpty\n"), "{findings}");
    }

    #[test]
    fn posting_order_is_band_then_file_then_line() {
        let (round, _) = fixture("order");
        fs::write(
            round.join("verdicts/big-2.json"),
            r#"{"verdicts": [{"index": 5, "state": "CONFIRMED", "band": "Missing test", "file": "pkg/a.go", "line": 20, "tldr": "no zero case", "details": "", "evidence": "mutation survives", "repro_path": "tests/05-zero.go", "base_behaves_the_same": true, "refuted_by": ""}]}"#,
        )
        .unwrap();
        let (_, _, findings) = run_on(&round, &[]);
        let a = findings.find("## pkg/a.go:12").unwrap();
        let m = findings.find("## pkg/a.go:20").unwrap();
        let s = findings.find("## SKIP pkg/b.go:60").unwrap();
        assert!(a < m && m < s, "{findings}");
    }

    #[test]
    fn an_anchor_past_the_file_exits_one_and_is_listed() {
        let (round, head) = fixture("anchor");
        let (code, _, findings) = run_on(&round, &["--repo", &head.display().to_string()]);
        assert_eq!(code, 1);
        assert!(
            findings.contains("- #3 pkg/b.go:60: the file has 10 lines"),
            "{findings}"
        );
        assert!(!findings.contains("#1 pkg/a.go:12"), "{findings}");
    }

    #[test]
    fn tiers_and_the_hit_rate_come_from_the_risk_json() {
        let (round, _) = fixture("tiers");
        let risk = round.join("risk.json");
        fs::write(
            &risk,
            r#"{"hot": ["pkg/a.go"], "warm": [], "cold": ["pkg/b.go", "docs/x.md"]}"#,
        )
        .unwrap();
        let (_, claims, _) = run_on(
            &round,
            &[
                "--risk",
                &risk.display().to_string(),
                "--title",
                "Claims: PR 1 round 1",
                "--shape",
                "2 finders",
            ],
        );
        assert!(
            claims.starts_with("# Claims: PR 1 round 1\n\nRound shape: 2 finders\n\nVerdict: REQUEST CHANGES. Blocking: row 1, Warning at `pkg/a.go:12`, the merge base behaves differently, so the branch introduces it.\n\n## Findings"),
            "{claims}"
        );
        assert!(claims.contains("| mutate TTL to 0 | hot |"), "{claims}");
        assert!(claims.contains("Hit rate per tier, from the record: hot 1/2 confirmed over 1 files, warm 0/0 confirmed over 0 files, cold 0/2 confirmed over 2 files."), "{claims}");
    }

    #[test]
    fn a_verdict_file_holding_a_bare_list_joins_its_rows_and_takes_the_candidates_band() {
        let (round, _) = fixture("bare-list");
        fs::remove_file(round.join("verdicts/nits-1.json")).unwrap();
        fs::write(
            round.join("verdicts/big-1.json"),
            r#"[{"state": "CONFIRMED", "file": "pkg/a.go", "line": 10, "angle": "lines", "tldr": "a zero TTL never expires", "details": "", "evidence": "go test -run TestTTL: FAIL", "refuted_by": ""}]"#,
        )
        .unwrap();
        let (code, claims, _) = run_on(&round, &[]);
        assert_eq!(code, 0, "{claims}");
        assert!(claims.contains("| 1 | CONFIRMED | Warning | pkg/a.go:10 |"), "{claims}");
    }

    #[test]
    fn a_verdict_joins_the_candidate_its_index_names_not_the_nearest_line() {
        let round = tmp("assemble-by-index");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(
            round.join("candidates/judge.json"),
            r#"{"candidates": [
                {"index": 1, "file": "pkg/pool.go", "line": 227, "angle": "refactor", "summary": "rename the field", "verify_by": "apply the rename patch", "band": "Suggestion"},
                {"index": 2, "file": "pkg/pool.go", "line": 231, "angle": "bounds", "summary": "the bound is off by one", "verify_by": "go test -run TestBound", "band": "Warning"}
              ]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/judge.json"),
            r#"{"verdicts": [{"index": 2, "state": "CONFIRMED", "band": "Warning", "file": "pkg/pool.go", "line": 228, "tldr": "off by one", "evidence": "head: TestBound: FAIL; base: PASS", "base_behaves_the_same": false}]}"#,
        )
        .unwrap();
        let (code, claims, _) = run_on(&round, &[]);
        assert_eq!(code, 0, "{claims}");
        assert!(claims.contains("| 2 | CONFIRMED | Warning | pkg/pool.go:228 | go test -run TestBound |"), "{claims}");
        assert!(claims.contains("- Observed: head: TestBound: FAIL; base: PASS\n"), "{claims}");
        assert!(claims.contains("| UNVERIFIED | Suggestion | pkg/pool.go:227 | apply the rename patch |"), "{claims}");
    }

    #[test]
    fn two_numbered_candidates_on_one_line_keep_their_own_checks() {
        let round = tmp("assemble-one-anchor");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(
            round.join("candidates/finder.json"),
            r#"{"candidates": [{"file": "pkg/render.go", "line": 96, "angle": "lines", "summary": "the lexer is quadratic", "verify_by": "go test -run TestQuadratic", "band": "Warning"}]}"#,
        )
        .unwrap();
        fs::write(
            round.join("candidates/judge.json"),
            r#"{"candidates": [{"index": 1, "file": "pkg/render.go", "line": 96, "angle": "lines", "summary": "the lexer is quadratic", "verify_by": "go test -run TestQuadratic", "band": "Warning"}]}"#,
        )
        .unwrap();
        fs::write(
            round.join("candidates/reflector.json"),
            r#"{"candidates": [{"index": 2, "file": "pkg/render.go", "line": 96, "angle": "reflector", "summary": "a toml fence escapes", "verify_by": "go test -run TestFenceToml", "band": "Warning"}]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/judge.json"),
            r#"{"verdicts": [
                {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/render.go", "line": 96, "tldr": "quadratic", "evidence": "head: TestQuadratic: FAIL; base: PASS", "base_behaves_the_same": false},
                {"index": 2, "state": "REFUTED", "band": "Warning", "file": "pkg/render.go", "line": 96, "tldr": "toml fence", "refuted_by": "TestFenceToml: PASS"}
              ]}"#,
        )
        .unwrap();
        let (_, claims, _) = run_on(&round, &[]);
        let record = claims.split("## Record").nth(1).unwrap();
        let rows: Vec<&str> = record.lines().filter(|l| l.starts_with("| ") && !l.starts_with("| #") && !l.starts_with("| -")).collect();
        assert_eq!(rows.len(), 2, "{claims}");
        assert!(claims.contains("| 1 | CONFIRMED | Warning | pkg/render.go:96 | go test -run TestQuadratic |"), "{claims}");
        assert!(claims.contains("| 2 | REFUTED | Warning | pkg/render.go:96 | go test -run TestFenceToml |"), "{claims}");
        assert!(claims.contains("- Observed: head: TestQuadratic: FAIL; base: PASS\n") && claims.contains("- Refuted by: TestFenceToml: PASS\n"), "{claims}");
    }

    #[test]
    fn a_nit_no_judge_ran_ships_skip_and_is_not_counted_to_post() {
        let (round, _) = fixture("unverified");
        let (_, claims, findings) = run_on(&round, &[]);
        assert!(claims.contains("| UNVERIFIED | Nit | pkg/b.go:4 |"), "{claims}");
        assert!(findings.contains("## SKIP pkg/b.go:4 · Nit\n"), "{findings}");
        assert!(findings.starts_with("# Findings in posting order, from round assemble: 3 findings under 3 anchors, of which 1 to post, 2 SKIP;"), "{findings}");
    }

    #[test]
    fn an_empty_round_and_a_bad_file_are_errors() {
        let round = tmp("assemble-empty");
        assert_eq!(assemble_cmd(&[round.display().to_string()]), 2);
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(round.join("verdicts/x.json"), "{not json").unwrap();
        assert_eq!(assemble_cmd(&[round.display().to_string()]), 2);
    }

    #[test]
    fn two_findings_on_one_line_write_one_block() {
        let round = tmp("assemble-one-block");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(
            round.join("candidates/judge.json"),
            r#"{"candidates": [
                {"index": 1, "file": "pkg/team.go", "line": 87, "angle": "lines", "summary": "an upper-case address is accepted", "verify_by": "go test -run TestUpper", "band": "Warning"},
                {"index": 2, "file": "pkg/team.go", "line": 87, "angle": "reach", "summary": "the same address locks the team", "verify_by": "go test -run TestTransfer", "band": "Nit"},
                {"index": 3, "file": "pkg/render.go", "line": 12, "angle": "lines", "summary": "the picker drops a page", "verify_by": "go test -run TestPicker", "band": "Nit"}
              ]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/judge.json"),
            r#"{"verdicts": [
                {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/team.go", "line": 87, "tldr": "accepted", "evidence": "head: TestUpper: FAIL; base: PASS", "base_behaves_the_same": false},
                {"index": 2, "state": "CONFIRMED", "band": "Nit", "file": "pkg/team.go", "line": 87, "tldr": "locked", "evidence": "TestTransfer: FAIL"},
                {"index": 3, "state": "CONFIRMED", "band": "Nit", "file": "pkg/render.go", "line": 12, "tldr": "dropped", "evidence": "TestPicker: FAIL"}
              ]}"#,
        )
        .unwrap();
        let (code, claims, findings) = run_on(&round, &[]);
        assert_eq!(code, 0, "{findings}");
        assert_eq!(claims.matches("| pkg/team.go:87 |").count(), 2, "{claims}");
        assert_eq!(findings.matches("## pkg/team.go:87").count(), 1, "{findings}");
        assert!(findings.contains("## pkg/team.go:87 · Warning\nState: CONFIRMED, band: Warning, angle: lines\nTL;DR: accepted\nCheck: go test -run TestUpper\nEvidence: head: TestUpper: FAIL; base: PASS\nState: CONFIRMED, band: Nit, angle: reach\nTL;DR: locked\n"), "{findings}");
        assert!(findings.starts_with("# Findings in posting order, from round assemble: 3 findings under 2 anchors, of which 2 to post, 0 SKIP;"), "two findings share pkg/team.go:87: {findings}");
    }

    #[test]
    fn a_finding_on_a_file_the_diff_does_not_touch_is_a_body_bullet() {
        let (round, _) = fixture("outside-diff");
        fs::write(
            round.join("verdicts/outside.json"),
            r#"{"verdicts": [{"index": 7, "state": "CONFIRMED", "band": "Warning", "file": "locales/en/settings.json", "line": 25, "tldr": "the label still names the old setting", "evidence": "head: old label displayed; base: correct label displayed", "base_behaves_the_same": false}]}"#,
        )
        .unwrap();
        let risk = round.join("risk.json");
        fs::write(&risk, r#"{"hot": ["pkg/a.go"], "warm": [], "cold": ["pkg/b.go"]}"#).unwrap();
        let (_, _, findings) = run_on(&round, &["--risk", &risk.display().to_string(), "--url", "https://x/blob/abc"]);
        assert!(!findings.contains("## locales/en/settings.json"), "{findings}");
        assert!(findings.contains("\n## Body\n\n- Warning: locales/en/settings.json:25 [gh](https://x/blob/abc/locales/en/settings.json#L25), outside the diff, so no anchor\n  State: CONFIRMED, band: Warning, angle: \n  TL;DR: the label still names the old setting\n"), "{findings}");
        assert!(findings.contains("\n## pkg/a.go:12 [gh]"), "{findings}");
        assert!(findings.starts_with("# Findings in posting order, from round assemble: 4 findings under 3 anchors and 1 body bullet, of which 2 to post,"), "{findings}");
    }

    #[test]
    fn a_finding_on_a_diffed_file_outside_every_hunk_is_a_body_bullet() {
        let (round, head) = fixture("outside-hunk");
        git(&head, &["init", "-q"]);
        git(&head, &["add", "."]);
        git(&head, &["commit", "-q", "-m", "base"]);
        let base = git(&head, &["rev-parse", "HEAD"]);
        let mut lines: Vec<String> = "package a\n".repeat(50).lines().map(str::to_string).collect();
        lines[11] = "package changed".to_string();
        fs::write(head.join("pkg/a.go"), lines.join("\n") + "\n").unwrap();
        git(&head, &["commit", "-q", "-am", "head"]);
        fs::write(
            round.join("verdicts/far.json"),
            r#"{"verdicts": [{"index": 9, "state": "CONFIRMED", "band": "Nit", "file": "pkg/a.go", "line": 40, "tldr": "far from the change", "evidence": "read"}]}"#,
        )
        .unwrap();
        let (_, _, findings) = run_on(&round, &["--repo", &head.display().to_string(), "--base", base.trim()]);
        assert!(findings.contains("\n## pkg/a.go:12"), "{findings}");
        assert!(findings.contains("- Nit: pkg/a.go:40, outside the diff, so no anchor"), "{findings}");
        assert!(!findings.contains("\n## pkg/a.go:40"), "{findings}");
        assert!(findings.lines().next().unwrap().contains(" anchors and 1 body bullet, of which "), "{findings}");
    }

    /// The fixture's head made a git repository whose one commit after the base changes
    /// `pkg/a.go:12`; returns the base sha.
    fn change_line_twelve(head: &Path) -> String {
        git(head, &["init", "-q"]);
        git(head, &["add", "."]);
        git(head, &["commit", "-q", "-m", "base"]);
        let base = git(head, &["rev-parse", "HEAD"]).trim().to_string();
        let mut lines: Vec<String> = "package a\n".repeat(50).lines().map(str::to_string).collect();
        lines[11] = "package changed".to_string();
        fs::write(head.join("pkg/a.go"), lines.join("\n") + "\n").unwrap();
        git(head, &["commit", "-q", "-am", "head"]);
        base
    }

    #[test]
    fn a_hunk_covered_line_anchors_though_the_risk_table_lacks_its_file() {
        let (round, head) = fixture("hunk-over-risk");
        let base = change_line_twelve(&head);
        // A re-review round's risk table: only the files its own commits touched, pkg/a.go changed
        // through a base merge alone.
        let risk = round.join("risk.json");
        fs::write(&risk, r#"{"hot": ["pkg/b.go"], "warm": [], "cold": []}"#).unwrap();
        let (_, _, findings) = run_on(
            &round,
            &["--repo", &head.display().to_string(), "--base", &base, "--risk", &risk.display().to_string()],
        );
        assert!(findings.contains("\n## pkg/a.go:12 · Warning\n"), "{findings}");
        assert!(!findings.contains("- Warning: pkg/a.go:12"), "{findings}");
    }

    #[test]
    fn a_skipped_finding_outside_the_diff_is_a_skip_section_never_a_body_bullet() {
        let (round, head) = fixture("skip-outside");
        let base = change_line_twelve(&head);
        let (_, _, findings) = run_on(&round, &["--repo", &head.display().to_string(), "--base", &base]);
        assert!(findings.contains("\n## SKIP pkg/b.go:4 · Nit\n"), "{findings}");
        assert!(findings.contains("\n## SKIP pkg/b.go:60 · Nit\n"), "{findings}");
        assert!(!findings.lines().any(|l| l.starts_with("- SKIP")), "{findings}");
        assert!(!findings.contains("\n## Body\n"), "only skipped blocks lie outside the diff: {findings}");
    }

    #[test]
    fn an_unjudged_missing_test_ships_skip() {
        let round = tmp("assemble-unjudged-missing-test");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(
            round.join("candidates/b1.json"),
            r#"{"candidates": [{"file": "pkg/a.go", "line": 5, "angle": "reach", "summary": "no test covers the refusal", "verify_by": "grep -rn Refusal", "band": "Missing test", "checked": true}]}"#,
        )
        .unwrap();
        let (_, claims, findings) = run_on(&round, &[]);
        assert!(claims.contains("| UNVERIFIED | Missing test | pkg/a.go:5 |"), "{claims}");
        assert!(findings.contains("## SKIP pkg/a.go:5 · Missing test"), "{findings}");
    }

    #[test]
    fn a_judged_row_carries_the_check_the_judge_ran_not_the_finders_proposal() {
        let round = tmp("assemble-judge-check");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(
            round.join("candidates/judge.json"),
            r#"{"candidates": [{"index": 5, "file": "chart/values.yaml", "line": 336, "angle": "two versions", "summary": "an upgrade drops the old keys", "verify_by": "helm template chart -f old-values.yaml: expect no media Ingress", "band": "Warning"}]}"#,
        )
        .unwrap();
        fs::write(
            round.join("verdicts/judge.json"),
            r#"{"verdicts": [{"index": 5, "state": "CONFIRMED", "band": "Warning", "file": "chart/values.yaml", "line": 336, "verify_by": "grep -rn oldKey over the chart; helm template not run, no helm on this host", "tldr": "the old keys are read by nothing", "evidence": "grep: no hit at the head"}]}"#,
        )
        .unwrap();
        let (_, claims, findings) = run_on(&round, &[]);
        assert!(claims.contains("| 5 | CONFIRMED | Warning | chart/values.yaml:336 | grep -rn oldKey over the chart; helm template not run, no helm on this host; Record the check's output at the head and merge base. |"), "{claims}");
        assert!(claims.contains("- Observed: grep: no hit at the head\n"), "{claims}");
        assert!(!findings.contains("Check: helm template"), "{findings}");
    }

    /// A round directory holding the given candidates and verdicts files, each `(name, json)`.
    fn round_of(name: &str, cands: &[(&str, &str)], verdicts: &[(&str, &str)]) -> PathBuf {
        let round = tmp(&format!("assemble-{name}"));
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::create_dir_all(round.join("verdicts")).unwrap();
        for (file, json) in cands {
            fs::write(round.join("candidates").join(file), json).unwrap();
        }
        for (file, json) in verdicts {
            fs::write(round.join("verdicts").join(file), json).unwrap();
        }
        round
    }

    #[test]
    fn a_disclosure_in_a_candidate_or_a_verdict_exits_three_and_writes_nothing() {
        let (round, _) = fixture("disclosure-verdict");
        fs::write(
            round.join("verdicts/sec.json"),
            r#"{"verdicts": [{"index": 8, "state": "CONFIRMED", "band": "Critical", "file": "pkg/a.go", "line": 3, "disclosure": true}]}"#,
        )
        .unwrap();
        let (code, claims, findings) = run_on(&round, &[]);
        assert_eq!(code, 3);
        assert!(claims.is_empty() && findings.is_empty(), "nothing is written: {claims}{findings}");
        let round = round_of("disclosure-finder", &[("find-1.json", r#"{"disclosure": true, "candidates": []}"#)], &[]);
        assert_eq!(run_on(&round, &[]).0, 3);
        let (round, _) = fixture("disclosure-false");
        fs::write(round.join("verdicts/sec.json"), r#"{"verdicts": [{"index": 8, "state": "REFUTED", "band": "Nit", "file": "pkg/a.go", "line": 3, "disclosure": false}]}"#).unwrap();
        assert_eq!(run_on(&round, &[]).0, 0, "disclosure false is no disclosure");
    }

    #[test]
    fn a_disclosure_in_review_assembles_like_any_finding() {
        let (round, _) = fixture("disclosure-in-review");
        fs::write(
            round.join("verdicts/sec.json"),
            r#"{"verdicts": [{"index": 8, "state": "CONFIRMED", "band": "Critical", "file": "pkg/a.go", "line": 3, "disclosure": true}]}"#,
        )
        .unwrap();
        let (code, claims, findings) = run_on(&round, &["--disclosure-in-review", "yes"]);
        let (plain, _) = fixture("disclosure-in-review-plain");
        fs::write(
            plain.join("verdicts/sec.json"),
            r#"{"verdicts": [{"index": 8, "state": "CONFIRMED", "band": "Critical", "file": "pkg/a.go", "line": 3}]}"#,
        )
        .unwrap();
        assert_eq!(code, run_on(&plain, &[]).0, "the same exit as the finding without the flag");
        assert!(!claims.is_empty() && !findings.is_empty(), "both are written");
        let rows: Vec<Value> = serde_json::from_str(&fs::read_to_string(round.join("rows.json")).unwrap()).unwrap();
        let marked: Vec<_> = rows.iter().filter(|r| r["disclosure"] == true).map(|r| (r["file"].clone(), r["line"].clone())).collect();
        assert_eq!(marked, vec![(Value::from("pkg/a.go"), Value::from(3))], "only the disclosing row is marked: {rows:?}");
        assert!(rows.iter().all(|r| r["disclosure"].is_boolean()), "every row says whether it discloses");
        let unplaced = round_of("disclosure-in-review-unplaced", &[("find-1.json", r#"{"disclosure": true, "candidates": []}"#)], &[]);
        assert_eq!(run_on(&unplaced, &["--disclosure-in-review", "yes"]).0, 3, "a disclosure no row places goes to the user");
        assert!(!unplaced.join("rows.json").exists(), "and nothing is written");
    }

    #[test]
    fn a_disclosure_follows_the_join_and_one_outside_any_finding_holds_the_round() {
        let in_review = ["--disclosure-in-review", "yes"];
        let rows_of = |round: &Path| -> Vec<(String, u64, bool)> {
            let rows: Vec<Value> = serde_json::from_str(&fs::read_to_string(round.join("rows.json")).unwrap()).unwrap();
            rows.iter().map(|r| (r["file"].as_str().unwrap().to_string(), r["line"].as_u64().unwrap(), r["disclosure"] == true)).collect()
        };
        let near = round_of(
            "disclosure-near",
            &[("b1-lines.json", r#"{"candidates": [{"file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "s", "verify_by": "go test", "band": "Critical", "disclosure": true}]}"#)],
            &[("judge-g1.json", r#"{"verdicts": [{"index": 1, "state": "CONFIRMED", "band": "Critical", "file": "pkg/a.go", "line": 12, "tldr": "t"}]}"#)],
        );
        assert_eq!(run_on(&near, &in_review).0, 0, "an unnumbered candidate the judge moved");
        assert_eq!(rows_of(&near), vec![("pkg/a.go".into(), 12, true)]);
        let grouped = round_of(
            "disclosure-grouped",
            &[
                ("b1-tests.json", r#"{"candidates": [{"file": "pkg/b.go", "line": 5, "angle": "tests", "summary": "loose", "verify_by": "v", "band": "Warning"}]}"#),
                ("runner.json", r#"{"candidates": [
                    {"index": 1, "file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "s1", "verify_by": "v", "band": "Critical"},
                    {"index": 2, "file": "pkg/a.go", "line": 20, "angle": "lines", "summary": "s2", "verify_by": "v", "band": "Warning"},
                    {"index": 3, "file": "pkg/a.go", "line": 30, "angle": "security", "summary": "s3", "verify_by": "v", "band": "Critical", "disclosure": true}]}"#),
            ],
            &[
                ("group.json", r#"{"groups": [[{"index": 1, "file": "pkg/a.go", "line": 10}, {"index": 3, "file": "pkg/a.go", "line": 30}]], "other_bugs": []}"#),
                ("judge-g1.json", r#"{"verdicts": [{"index": 1, "state": "PLAUSIBLE", "band": "Critical", "file": "pkg/a.go", "line": 10, "tldr": "t1"},
                    {"index": 2, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 20, "tldr": "t2"}]}"#),
            ],
        );
        assert_eq!(run_on(&grouped, &in_review).0, 0);
        let marked: Vec<_> = rows_of(&grouped).into_iter().filter(|r| r.2).collect();
        assert_eq!(marked, vec![("pkg/a.go".into(), 10, true)], "the row its group joined, never the one renumbered 3");
        let verdict = r#"{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "t1"}"#;
        let candidate = r#"{"candidates": [{"index": 1, "file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "s1", "verify_by": "v", "band": "Warning"}]}"#;
        for (name, beside) in [
            ("disclosure-question", r#""questions": [{"candidate": 1, "file": "pkg/a.go", "line": 10, "question": "q", "disclosure": true}]"#),
            ("disclosure-other-bug", r#""other_bugs": [{"file": "pkg/a.go", "line": 44, "summary": "s", "disclosure": true}]"#),
        ] {
            let round = round_of(name, &[("runner.json", candidate)], &[("judge-g1.json", &format!(r#"{{"verdicts": [{verdict}], {beside}}}"#))]);
            assert_eq!(run_on(&round, &in_review).0, 3, "{name} holds the round");
            assert!(!round.join("rows.json").exists(), "{name} writes nothing");
        }
        let settled = round_of(
            "disclosure-settled",
            &[("find.json", r#"{"candidates": [{"file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "s", "verify_by": "v", "band": "Warning", "disclosure": true}],
                "dropped": [{"angle": "tests", "file": "pkg/a.go", "line": 10, "summary": "other", "settled_by": "go test ok"}]}"#)],
            &[("judge-1.json", r#"{"verdicts": [{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "t"}]}"#)],
        );
        assert_eq!(run_on(&settled, &in_review).0, 0, "a dropped entry at the line of a judged disclosure holds nothing");
        assert_eq!(rows_of(&settled), vec![("pkg/a.go".into(), 10, true)]);
        let rejected = round_of(
            "disclosure-rejected",
            &[("find.json", r#"{"candidates": [{"file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "s", "verify_by": "v", "band": "Warning"}]}"#)],
            &[("judge-1.json", r#"{"verdicts": [
                {"state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "t", "disclosure": true, "evidence": "x"},
                {"state": "CONFIRMED", "band": "Warning", "file": "pkg/b.go", "line": 10, "tldr": "t2", "evidence": "how: go test; where: head and base; head: FAIL; base: ok"}]}"#)],
        );
        run_on(&rejected, &["--disclosure-in-review", "yes", "--evidence", "yes"]);
        assert!(rows_of(&rejected).contains(&("pkg/a.go".into(), 10, true)), "a rejected disclosure keeps a row of its own: {:?}", rows_of(&rejected));
        let merged = round_of(
            "disclosure-rejected-twice",
            &[],
            &[("judge-1.json", r#"{"verdicts": [
                {"index": 5, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "t5", "evidence": "x"},
                {"index": 6, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "t6", "evidence": "x", "disclosure": true}]}"#)],
        );
        assert_ne!(run_on(&merged, &["--disclosure-in-review", "yes", "--evidence", "yes"]).0, 3, "the row it merged into carries it");
        assert_eq!(rows_of(&merged), vec![("pkg/a.go".into(), 10, true)]);
    }

    #[test]
    fn a_disclosure_marks_the_row_of_its_index_where_lines_collide_or_move() {
        let marked = |name: &str, cands: &str, verdicts: &str| -> Vec<(u64, bool)> {
            let round = round_of(name, &[("find-1.json", cands)], &[("judge-1.json", verdicts)]);
            assert_eq!(run_on(&round, &["--disclosure-in-review", "yes"]).0, 0, "{name} assembles");
            let rows: Vec<Value> = serde_json::from_str(&fs::read_to_string(round.join("rows.json")).unwrap()).unwrap();
            rows.iter().map(|r| (r["index"].as_u64().unwrap(), r["disclosure"] == true)).collect()
        };
        let cand = |index: u8, line: &str, disclosure: bool| format!(
            r#"{{"index": {index}, "file": "pkg/a.go", "line": {line}, "angle": "lines", "summary": "s{index}", "verify_by": "go test", "band": "Warning", "disclosure": {disclosure}}}"#);
        let verdict = |index: u8, line: u8, state: &str| format!(
            r#"{{"index": {index}, "state": "{state}", "band": "Warning", "file": "pkg/a.go", "line": {line}, "tldr": "t{index}"}}"#);
        let two_at_one_line = marked(
            "disclosure-same-line",
            &format!(r#"{{"candidates": [{}, {}]}}"#, cand(1, "10", false), cand(2, "10", true)),
            &format!(r#"{{"verdicts": [{}, {}]}}"#, verdict(1, 10, "CONFIRMED"), verdict(2, 10, "UNVERIFIED")),
        );
        assert!(two_at_one_line.contains(&(2, true)) && two_at_one_line.contains(&(1, false)), "{two_at_one_line:?}");
        let moved = marked(
            "disclosure-moved",
            &format!(r#"{{"candidates": [{}]}}"#, cand(1, r#""10""#, true)),
            &format!(r#"{{"verdicts": [{}]}}"#, verdict(1, 12, "PLAUSIBLE")),
        );
        assert_eq!(moved, vec![(1, true)], "a verdict that moved the line, from a line written as a string");
    }

    #[test]
    fn craft_nits_past_the_third_ship_skip_ranked_by_their_evidence() {
        let verdicts: Vec<String> = [
            (1, "CONFIRMED", "how: read; where: head only"),
            (2, "CONFIRMED", "how: unit test run; where: head only"),
            (3, "PLAUSIBLE", "how: read; where: head only"),
            (4, "CONFIRMED", "how: grep; where: head only"),
            (5, "CONFIRMED", "how: end-to-end run; where: head only"),
        ]
        .iter()
        .map(|(i, state, ev)| format!(r#"{{"index": {i}, "state": "{state}", "band": "Nit", "angle": "craft", "file": "pkg/c.go", "line": {}, "tldr": "t{i}", "evidence": "{ev}"}}"#, i * 10))
        .collect();
        let lines = r#"{"index": 6, "state": "CONFIRMED", "band": "Nit", "angle": "lines", "file": "pkg/c.go", "line": 60, "tldr": "t6", "evidence": "how: read; where: head only"}"#;
        let json = format!("{{\"verdicts\": [{}, {lines}]}}", verdicts.join(", "));
        let round = round_of("craft-cap", &[], &[("judge.json", &json)]);
        let (code, claims, findings) = run_on(&round, &[]);
        assert_eq!(code, 0, "{claims}");
        for kept in [20, 40, 50, 60] {
            assert!(findings.contains(&format!("\n## pkg/c.go:{kept} · Nit\n")), "line {kept} posts: {findings}");
        }
        assert!(findings.contains("\n## SKIP pkg/c.go:10 · Nit\n"), "the weakest CONFIRMED craft Nit is the fourth: {findings}");
        assert!(findings.contains("Not posted: a round posts at most 3 craft Nits, and this one ranks past them by its evidence\n"), "{findings}");
        assert!(claims.contains("### 1 · Nit · CONFIRMED · `pkg/c.go:10`\n\nt1\n\n- Check: \n- Observed: how: read; where: head only\n- Not posted: a round posts at most 3 craft Nits"), "{claims}");
        assert_eq!(claims.matches("- Not posted:").count(), 2, "rows 1 and 3, the lines Nit uncounted: {claims}");
    }

    #[test]
    fn the_verdict_follows_the_bands_the_base_and_test_code() {
        let row = |index: usize, band: &str, file: &str, state: &str, base: Option<bool>| Row {
            index,
            state: state.into(),
            band: band.into(),
            file: file.into(),
            line: 5,
            check: String::new(),
            observed: "head: FAIL; base: PASS".into(),
            artifact: String::new(),
            tier: String::new(),
            angle: String::new(),
            tldr: String::new(),
            details: String::new(),
            unrun: false,
            mechanism: String::new(),
            base,
            held: String::new(),
            downgraded: String::new(),
            found_by: String::new(),
            disclosure: false,
        };
        let nit = row(1, "Nit", "pkg/a.go", "CONFIRMED", Some(false));
        let refuted = row(2, "Warning", "pkg/a.go", "REFUTED", Some(false));
        assert_eq!(round_verdict(&[nit.clone(), refuted.clone()]), "APPROVE. No Critical or Warning survives.");
        let in_test = row(3, "Warning", "pkg/a_test.go", "CONFIRMED", Some(false));
        assert_eq!(
            round_verdict(&[nit.clone(), in_test.clone()]),
            "APPROVE. Every Critical and Warning left sits in test code: row 3, Warning at `pkg/a_test.go:5`."
        );
        let shared = row(4, "Warning", "pkg/a.go", "CONFIRMED", Some(true));
        assert_eq!(
            round_verdict(&[in_test.clone(), shared.clone()]),
            "COMMENT. Not blocking, defects the branch did not introduce: row 4, Warning at `pkg/a.go:5`, the merge base shares it."
        );
        let caused = row(5, "Critical", "pkg/b.go", "CONFIRMED", Some(false));
        let no_base = row(6, "Warning", "pkg/b.go", "PLAUSIBLE", None);
        assert_eq!(
            round_verdict(&[shared.clone(), caused, no_base]),
            "REQUEST CHANGES. Blocking: row 5, Critical at `pkg/b.go:5`, the merge base behaves differently, so the branch introduces it. 1 Warning unresolved."
        );
        // A row no judge settled decides nothing and is counted instead: an UNVERIFIED verdict, a
        // candidate no verdict reached.
        let refused = row(7, "Warning", "pkg/c.go", "UNVERIFIED", None);
        let unrun = Row { unrun: true, ..row(8, "Warning", "pkg/c.go", "UNVERIFIED", None) };
        let unrun_critical = Row { unrun: true, ..row(9, "Critical", "pkg/c.go", "UNVERIFIED", None) };
        assert_eq!(
            round_verdict(&[shared.clone(), refused.clone(), unrun.clone(), unrun_critical.clone()]),
            "COMMENT. Not blocking, defects the branch did not introduce: row 4, Warning at `pkg/a.go:5`, the merge base shares it. 1 Critical and 2 Warnings unresolved."
        );
        // An unjudged one blocks nothing but rules out APPROVE.
        assert_eq!(
            round_verdict(&[nit.clone(), refuted.clone(), refused.clone()]),
            "COMMENT. No proven Critical or Warning blocks; 1 Warning unresolved."
        );
        assert_eq!(
            round_verdict(&[in_test.clone(), refused.clone()]),
            "COMMENT. No proven Critical or Warning blocks; 1 Warning unresolved."
        );
        assert_eq!(
            round_verdict(&[row(5, "Critical", "pkg/b.go", "CONFIRMED", Some(false)), refused.clone()]),
            "REQUEST CHANGES. Blocking: row 5, Critical at `pkg/b.go:5`, the merge base behaves differently, so the branch introduces it. 1 Warning unresolved."
        );
        // No judge settled any: the runner's ungated case.
        assert_eq!(
            round_verdict(&[nit.clone(), unrun, unrun_critical]),
            "UNVERIFIED. No judge settled any Critical or Warning. 1 Critical and 1 Warning unresolved."
        );
        // The line post-review.sh reads the verdict from.
        let read = Regex::new(r"^Verdict:\s*([A-Z][A-Z ]*[A-Z])").unwrap();
        for (rows, word) in [(vec![nit], "APPROVE"), (vec![shared], "COMMENT")] {
            let line = format!("Verdict: {}", round_verdict(&rows));
            assert_eq!(&read.captures(&line).unwrap()[1], word);
        }
    }

    #[test]
    fn the_evidence_parts_are_read_and_who_is_written() {
        let ev = "how: unit test run; where: head and merge base; who: 1 of 1 judges, 1 family; tried: present a.go:3; head: --- FAIL: T; base: --- FAIL: T; fix: fixed";
        assert!(has_part(ev, "how") && has_part(ev, "base") && !has_part("head: x", "base"));
        assert_eq!(part(ev, "how"), "unit test run");
        assert_eq!(part(ev, "head"), "--- FAIL: T");
        assert_eq!(
            with_who(ev, "2 of 3 judges"),
            "how: unit test run; where: head and merge base; who: 2 of 3 judges; tried: present a.go:3; head: --- FAIL: T; base: --- FAIL: T; fix: fixed"
        );
        assert_eq!(with_who("how: read; where: head only; tried: x", "1 of 1 judges"), "how: read; where: head only; who: 1 of 1 judges; tried: x");
        assert_eq!(with_who("how: read; where: head only", "1 of 1 judges"), "how: read; where: head only; who: 1 of 1 judges");
    }

    #[test]
    fn under_evidence_a_verdict_without_how_and_where_is_rejected_and_who_is_counted() {
        let round = round_of(
            "evidence",
            &[("judge.json", r#"{"candidates": [
                {"index": 1, "file": "pkg/a.go", "line": 10, "angle": "lines", "summary": "zero ttl", "verify_by": "go test -run TestTTL", "band": "Warning"},
                {"index": 2, "file": "pkg/a.go", "line": 30, "angle": "lines", "summary": "shadow", "verify_by": "grep ttl", "band": "Nit"}
              ]}"#)],
            &[
                ("a.json", r#"{"verdicts": [
                    {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "zero ttl", "evidence": "how: unit test run; where: head and merge base; who: 1 of 1 judges; head: FAIL; base: FAIL", "base_behaves_the_same": true},
                    {"index": 2, "state": "CONFIRMED", "band": "Nit", "file": "pkg/a.go", "line": 30, "tldr": "shadow", "evidence": "grep shows two bindings"}
                  ]}"#),
                ("b.json", r#"{"verdicts": [
                    {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "zero ttl", "evidence": "how: unit test run; where: head and merge base; head: FAIL; base: FAIL", "base_behaves_the_same": true}
                  ]}"#),
            ],
        );
        let (code, claims, _) = run_on(&round, &[]);
        assert_eq!(code, 0, "without --evidence nothing is rejected: {claims}");
        assert!(claims.contains("| 2 | CONFIRMED | Nit | pkg/a.go:30 |"), "{claims}");
        assert!(claims.contains("- Observed: how: unit test run; where: head and merge base; head: FAIL; base: FAIL\n"), "and who is not written: {claims}");
        let (code, claims, _) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 1, "{claims}");
        assert!(claims.contains("| 2 | UNVERIFIED | Nit | pkg/a.go:30 | grep ttl |"), "the rejected verdict's candidate reads unjudged: {claims}");
        assert!(claims.contains("- Observed: how: unit test run; where: head and merge base; who: 2 of 2 judges; head: FAIL; base: FAIL\n"), "{claims}");
    }

    #[test]
    fn a_refuted_verdict_quoting_nothing_ships_unverified_and_blocks_approve() {
        let round = round_of(
            "bare-refuted",
            &[],
            &[("a.json", r#"{"verdicts": [
                {"index": 1, "state": "REFUTED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "lost write", "how": "read", "where": "head only"},
                {"index": 2, "state": "REFUTED", "band": "Warning", "file": "pkg/a.go", "line": 20, "tldr": "overflow", "how": "read", "where": "head only", "refuted_by": "a.go:18 caps it"}
              ]}"#)],
        );
        let (_, claims, _) = run_on(&round, &["--evidence", "yes"]);
        assert!(claims.contains("| 1 | UNVERIFIED | Warning | pkg/a.go:10 |"), "{claims}");
        assert!(claims.contains("- Downgraded: its judge read REFUTED"), "the reason is on the row: {claims}");
        assert!(claims.contains("| 2 | REFUTED | Warning | pkg/a.go:20 |"), "{claims}");
        assert!(!claims.contains("Verdict: APPROVE"), "{claims}");
    }

    #[test]
    fn evidence_is_composed_from_separate_fields_and_a_string_keeps_its_path() {
        let fields = serde_json::json!({"how": "unit test run", "where": "head and merge base", "tried": "present a.go:3; ships main.go:9", "head": "--- FAIL: T", "fix": "fixed"});
        assert_eq!(
            evidence_of(&fields),
            "how: unit test run; where: head and merge base; tried: present a.go:3, ships main.go:9; head: --- FAIL: T; fix: fixed"
        );
        let both = serde_json::json!({"evidence": "TestTTL: FAIL; x", "how": "read"});
        assert_eq!(evidence_of(&both), "how: read", "a how field wins over the string, as in the runner");
        let string = serde_json::json!({"evidence": "how: grep; where: head only"});
        assert_eq!(evidence_of(&string), "how: grep; where: head only", "with no how field the string stands");
        assert_eq!(evidence_of(&serde_json::json!({"state": "CONFIRMED"})), "");
        let round = round_of(
            "evidence-fields",
            &[],
            &[("a.json", r#"{"verdicts": [
                {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "zero ttl", "how": "unit test run", "where": "head only", "head": "--- FAIL: TestTTL"},
                {"index": 2, "state": "CONFIRMED", "band": "Critical", "file": "pkg/a.go", "line": 20, "tldr": "overflow", "how": "end-to-end run", "where": "head and merge base", "tried": "present a.go:20; ships main.go:4", "head": "panic", "base": "ok", "base_behaves_the_same": false},
                {"index": 3, "state": "CONFIRMED", "band": "Nit", "file": "pkg/a.go", "line": 30, "tldr": "name", "how": "read"},
                {"index": 4, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 40, "tldr": "lost write", "evidence": "TestLost FAILs at both", "how": "unit test run", "where": "head and merge base", "head": "FAIL", "base": "FAIL", "base_behaves_the_same": true}
              ]}"#)],
        );
        let (code, claims, _) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 1, "row 3 lacks where: {claims}");
        assert!(claims.contains("| 1 | PLAUSIBLE | Warning | pkg/a.go:10 |"), "no base field, so downgraded: {claims}");
        assert!(claims.contains("- Observed: how: unit test run; where: head only; who: 1 of 1 judges; head: --- FAIL: TestTTL\n"), "{claims}");
        assert!(claims.contains("| 2 | CONFIRMED | Critical | pkg/a.go:20 |"), "{claims}");
        assert!(
            claims.contains("- Observed: how: end-to-end run; where: head and merge base; who: 1 of 1 judges; tried: present a.go:20, ships main.go:4; head: panic; base: ok\n"),
            "{claims}"
        );
        assert!(claims.contains("| 3 | UNVERIFIED | Nit | pkg/a.go:30 |"), "fields without where are rejected like a string: {claims}");
        assert!(claims.contains("| 4 | CONFIRMED | Warning | pkg/a.go:40 |"), "{claims}");
        assert!(claims.contains("- Observed: how: unit test run; where: head and merge base; who: 1 of 1 judges; head: FAIL; base: FAIL\n"), "the fields win over a hand-written string that would fail the parse: {claims}");
        assert!(claims.contains("Verdict: REQUEST CHANGES. Blocking: row 2, Critical"), "{claims}");
    }

    #[test]
    fn under_evidence_a_rejected_verdict_joining_no_candidate_is_an_unverified_row() {
        let round = round_of(
            "evidence-orphan",
            &[],
            &[("a.json", r#"{"verdicts": [
                {"index": 4, "state": "CONFIRMED", "band": "Warning", "file": "pkg/z.go", "line": 7, "tldr": "a lost write", "verify_by": "go test -run TestWrite", "evidence": "TestWrite: FAIL"}
              ]}"#)],
        );
        let (code, claims, findings) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 1, "{claims}");
        assert!(claims.contains("| 4 | UNVERIFIED | Warning | pkg/z.go:7 | go test -run TestWrite |"), "{claims}");
        assert!(claims.contains("- Observed: not used: the verdict's evidence lacks how: or where:, so it was rejected; judge it again\n"), "{claims}");
        assert!(claims.contains("Verdict: UNVERIFIED. No judge settled any Critical or Warning. 1 Warning unresolved.\n"), "{claims}");
        assert!(findings.contains("## SKIP pkg/z.go:7 · Warning\n"), "{findings}");
    }

    #[test]
    fn under_evidence_a_confirmed_warning_with_no_base_part_reads_plausible() {
        let round = round_of(
            "unbased",
            &[],
            &[("a.json", r#"{"verdicts": [
                {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "zero ttl", "evidence": "how: unit test run; where: head only; head: FAIL"},
                {"index": 2, "state": "CONFIRMED", "band": "Critical", "file": "pkg/a.go", "line": 20, "tldr": "overflow", "evidence": "how: unit test run; where: head and merge base; head: FAIL; base: PASS", "base_behaves_the_same": false},
                {"index": 3, "state": "CONFIRMED", "band": "Nit", "file": "pkg/a.go", "line": 30, "tldr": "name", "evidence": "how: read; where: head only"}
              ]}"#)],
        );
        let (_, claims, _) = run_on(&round, &[]);
        assert!(claims.contains("| 1 | CONFIRMED | Warning | pkg/a.go:10 |"), "without --evidence the row stays: {claims}");
        let (code, claims, findings) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 0, "{claims}");
        assert!(claims.contains("| 1 | PLAUSIBLE | Warning | pkg/a.go:10 |"), "{claims}");
        assert!(findings.contains("## SKIP pkg/a.go:10 · Warning\n"), "{findings}");
        assert!(findings.contains("Check: Repeat the head check at the merge base.\n"), "{findings}");
        assert!(claims.contains("- Downgraded: its judge read CONFIRMED, but the evidence carries no base: part, so no run at the merge base backs it\n"), "{claims}");
        assert!(findings.contains("State: PLAUSIBLE, band: Warning"), "{findings}");
        assert!(claims.contains("| 2 | CONFIRMED | Critical | pkg/a.go:20 |"), "{claims}");
        assert!(claims.contains("| 3 | CONFIRMED | Nit | pkg/a.go:30 |"), "a Nit needs no base run: {claims}");
        assert_eq!(claims.matches("- Downgraded:").count(), 1, "{claims}");
    }

    #[test]
    fn a_band_correction_leaves_a_judge_disagreement_plausible() {
        let round = round_of(
            "band-correction",
            &[],
            &[
                ("judge-g1.json", r#"{"verdicts":[{"index":1,"file":"pkg/a.go","line":10,"state":"CONFIRMED","band":"Warning","how":"unit test","where":"head and merge base","head":"FAIL","base":"PASS","base_behaves_the_same":false,"verify_by":"go test -run TestTTL"}]}"#),
                ("second-judge-g1.json", r#"{"verdicts":[{"index":1,"file":"pkg/a.go","line":10,"state":"REFUTED","band":"Warning","how":"read","where":"head only","refuted_by":"pkg/a.go:8 guards the interval"}]}"#),
            ],
        );
        let (code, claims, _) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 0, "{claims}");
        assert!(claims.contains("Verdict: COMMENT. No proven Critical or Warning blocks; 1 Warning unresolved."), "{claims}");

        fs::write(round.join("bands.json"), r#"[{"index":1,"band":"Nit","reason":"Recovery only takes a refresh"}]"#).unwrap();
        let (code, claims, findings) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 0, "{claims}");
        assert!(claims.contains("| 1 | PLAUSIBLE | Nit |"), "{claims}");
        assert!(findings.contains("## SKIP pkg/a.go:10 · Nit\n"), "{findings}");
        assert!(findings.contains("Check: go test -run TestTTL\n"), "{findings}");
        assert!(findings.contains("Band corrected from Warning to Nit: Recovery only takes a refresh"), "{findings}");
        assert!(findings.contains("the first reads CONFIRMED, the second-family judge REFUTED"), "{findings}");
    }

    #[test]
    fn an_upgraded_band_preserves_the_state_but_needs_comparison_to_block() {
        let round = round_of(
            "band-upgrade",
            &[],
            &[("judge-g1.json", r#"{"verdicts":[{"index":1,"file":"pkg/a.go","line":10,"state":"CONFIRMED","band":"Nit","how":"read","where":"head only","verify_by":"go test -run TestTTL"}]}"#)],
        );
        fs::write(round.join("bands.json"), r#"[{"index":1,"band":"Warning","reason":"The value controls retries"}]"#).unwrap();
        let (code, claims, findings) = run_on(&round, &["--evidence", "yes"]);
        assert_eq!(code, 0, "{claims}");
        assert!(claims.contains("Verdict: COMMENT. No proven Critical or Warning blocks; 1 Warning unresolved."), "{claims}");
        assert!(claims.contains("| 1 | CONFIRMED | Warning |"), "{claims}");
        assert!(findings.contains("## SKIP pkg/a.go:10 · Warning\n"), "{findings}");
        assert!(findings.contains("Check: go test -run TestTTL; Record the check's output at the head and merge base.\n"), "{findings}");
    }

    #[test]
    fn a_combined_pull_request_ships_every_band_below_warning_skip() {
        let (round, _) = fixture("combined");
        fs::write(
            round.join("verdicts/big-2.json"),
            r#"{"verdicts": [{"index": 5, "state": "CONFIRMED", "band": "Missing test", "file": "pkg/a.go", "line": 20, "tldr": "no zero case", "evidence": "mutation survives"}]}"#,
        )
        .unwrap();
        let (_, _, findings) = run_on(&round, &[]);
        assert!(findings.contains("\n## pkg/a.go:20 · Missing test\n"), "{findings}");
        let (code, claims, findings) = run_on(&round, &["--combined", "yes"]);
        assert_eq!(code, 0, "{findings}");
        assert!(findings.contains("\n## pkg/a.go:12 · Warning\n"), "{findings}");
        assert!(findings.contains("\n## SKIP pkg/a.go:20 · Missing test\n"), "{findings}");
        assert!(findings.contains("Not posted: a combined pull request carries its Criticals and Warnings alone\n"), "{findings}");
        assert!(claims.contains("| 5 | Missing test | CONFIRMED |  | SKIP |\n"), "{claims}");
        assert_eq!(
            claims.matches("- Not posted: a combined pull request").count(),
            3,
            "rows 3, 4 and 5, never the Warning or the refuted Nit: {claims}"
        );
    }
}
