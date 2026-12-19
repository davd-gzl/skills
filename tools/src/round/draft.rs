//! The mechanical lines of `comment_<model>.md`, which `round assemble` writes from the round's
//! records so the drafter writes sentences alone: the `Status:` line, the `### Finders and judges`
//! section, each finding's fold naming its judges by model with the check each ran, and a security
//! fix's Nits fold. With no draft in the round it writes a skeleton; over an unposted review draft
//! it rewrites those lines in place, matched by anchor, and keeps every sentence and `SKIP` marker.
//! A draft carrying `Posted:` is left as it went out.

use std::collections::HashMap;
use std::fs;
use std::io::Write;
use std::path::Path;
use std::sync::LazyLock;

use regex::Regex;
use serde_json::Value;

use super::assemble::{anchor_link, blocks, in_diff, round_verdict, skip_reason, text, Row, NEAR};
use crate::lint::text::unfenced;

/// One judge's verdict on one index, as its file holds it.
pub(super) struct Judgement {
    pub index: Option<usize>,
    pub file: String,
    pub line: usize,
    pub state: String,
    /// The verdict's `how`: read, grep, trace, witness, unit test or end-to-end.
    pub how: String,
    pub tldr: String,
    /// The verdict file, which names the judge through result.json's `judges`.
    pub source: String,
}

/// What `round assemble` hands over: its rows, every verdict, and the diff the anchors sit in.
pub(super) struct Round<'a> {
    pub dir: &'a Path,
    pub rows: &'a [Row],
    pub judgements: &'a [Judgement],
    pub verdict_files: &'a [(String, Value)],
    pub cand_files: &'a [(String, Value)],
    pub url: &'a str,
    pub sha: &'a str,
    /// The `Status:` line's text, read from the forge under `--pr`; `None` offline.
    pub status: Option<String>,
    pub diff_files: &'a HashMap<String, String>,
    pub hunks: &'a HashMap<String, Vec<(usize, usize)>>,
}

const UNREAD: &str = "not read from the forge: round assemble --pr <owner/repo>#<n> writes it";
const NITS_MARK: &str = "Not posted: in the Nits fold.";
const EFFORTS: [&str; 6] = ["minimal", "low", "medium", "high", "xhigh", "max"];

static SECTION: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^## (SKIP )?(\S+):(\d+)(?:-(\d+))?(?:\s|$)").unwrap());
static BAND_TAG: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"·\s*(Critical|Warning|Missing test|Nit|Suggestion|Refactor|Test)\b").unwrap());
static BULLET: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"^> - ([^:(]+?)(?: \(([^)]*)\))?: (.*)$").unwrap());
/// A `Status:` line in the generator's own shape, the one a rerun rewrites: any other, the
/// `refused` line post-review.sh writes among them, is the drafter's or the poster's.
static OWN_STATUS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"^Status: (not read from the forge: .*|open, (reviewed by|no review from) \S+ at [0-9a-f]+|[a-z]+)$").unwrap()
});
static ROUND_AT: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^\*\*(Round [^,*]+, at|At) [^*]+\*\*$").unwrap());
static LINK: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\]\(([^)\s]+)\)").unwrap());
static GPT: LazyLock<Regex> =
    LazyLock::new(|| Regex::new(r"(?i)^gpt-(\d+(?:\.\d+)*)(?:-(sol|luna))?$").unwrap());

/// A model id as the comment names it, never its harness: `claude-opus-5-5` reads `Opus 5.5`,
/// `mistral-large-4-0` `Mistral Large 4`, and `gpt-6.2-sol` `GPT-6.2 Sol`, as `label` in
/// scripts/review-byline.py names a GPT.
pub(super) fn display(model: &str) -> String {
    let m = model.trim().rsplit('/').next().unwrap_or("");
    let m = m.strip_prefix("claude-").unwrap_or(m);
    if let Some(c) = GPT.captures(m) {
        let tier = c.get(2).map(|t| {
            let t = t.as_str().to_lowercase();
            format!(" {}{}", t[..1].to_uppercase(), &t[1..])
        });
        return format!("GPT-{}{}", &c[1], tier.unwrap_or_default());
    }
    let (mut words, mut version): (Vec<String>, Vec<&str>) = (Vec::new(), Vec::new());
    let flush = |words: &mut Vec<String>, version: &mut Vec<&str>| {
        if !version.is_empty() {
            let mut v = version.join(".");
            while v.contains('.') && v.ends_with(".0") {
                v.truncate(v.len() - 2);
            }
            words.push(v);
            version.clear();
        }
    };
    for t in m.split('-').filter(|t| !t.is_empty()) {
        if t.bytes().all(|b| b.is_ascii_digit() || b == b'.') {
            version.push(t);
            continue;
        }
        flush(&mut words, &mut version);
        let mut chars = t.chars();
        words.push(chars.next().map(|c| c.to_uppercase().chain(chars).collect()).unwrap_or_default());
    }
    flush(&mut words, &mut version);
    words.join(" ")
}

/// A verdict's `how` as the fold writes it: end-to-end is `e2e`.
fn how_word(how: &str) -> &str {
    if how == "end-to-end" {
        "e2e"
    } else {
        how
    }
}

/// A model and the effort its record names.
#[derive(Clone, Default)]
struct Who {
    model: String,
    effort: String,
}

impl Who {
    fn of(v: &Value) -> Who {
        let effort = ["effective_effort", "effort", "variant"]
            .iter()
            .map(|k| text(v, k))
            .find(|e| EFFORTS.contains(&e.as_str()))
            .unwrap_or_default();
        Who { model: text(v, "model"), effort }
    }

    fn name(&self) -> String {
        if self.model.is_empty() {
            "a model no record names".to_string()
        } else {
            display(&self.model)
        }
    }

    fn with_effort(&self) -> String {
        if self.effort.is_empty() {
            self.name()
        } else {
            format!("{}, {}", self.name(), self.effort)
        }
    }
}

/// The round's own records beside the verdicts: what the runner returned, each stage's model,
/// the review profile, the drafter's metrics and the launch.
struct Records {
    result: Value,
    models: Value,
    profile: Value,
    metrics: Value,
    launch: Value,
}

impl Records {
    fn read(dir: &Path) -> Records {
        let json = |name: &str| {
            fs::read_to_string(dir.join(name))
                .ok()
                .and_then(|s| serde_json::from_str(&s).ok())
                .unwrap_or(Value::Null)
        };
        Records {
            result: json("result.json"),
            models: json("models.json"),
            profile: json("review-profile.json"),
            metrics: json("draft.metrics.json"),
            launch: json("launch.json"),
        }
    }

    /// The model writing the draft, which the master's own verdicts name too.
    fn drafter(&self) -> Who {
        [&self.profile["drafting"], &self.metrics]
            .into_iter()
            .map(Who::of)
            .find(|w| !w.model.is_empty())
            .unwrap_or_else(|| Who { model: text(&self.launch["args"], "model"), effort: String::new() })
    }

    /// Every models.json entry whose key is `<label>@...`, one that ran first.
    fn by_label(&self, label: &str) -> Option<(&String, &Value)> {
        let map = self.models.as_object()?;
        let mut hits: Vec<(&String, &Value)> =
            map.iter().filter(|(k, _)| k.split('@').next() == Some(label)).collect();
        hits.sort_by_key(|(_, v)| failed(v));
        hits.into_iter().next()
    }

    /// The judge behind `verdicts/<name>`: result.json's `judges` ties the file to a label and
    /// models.json the label to a model; the master's own `zz-master-` files are the drafter's; a
    /// round from before `judges` was recorded falls back to the profile's verifier.
    fn judge(&self, name: &str) -> Who {
        let file = format!("verdicts/{name}");
        let listed = self.result["judges"].as_array().into_iter().flatten().chain(self.result["judges_failed"].as_array().into_iter().flatten());
        if let Some(entry) = listed.into_iter().find(|e| text(e, "verdicts") == file) {
            return self.by_label(&text(entry, "label")).map(|(_, v)| Who::of(v)).unwrap_or_default();
        }
        if name.starts_with("zz-master-") {
            return self.drafter();
        }
        Who::of(&self.profile["stages"]["verifier"])
    }
}

/// Whether a models.json entry records a stage that did not finish.
fn failed(v: &Value) -> bool {
    text(v, "status") == "failed" || v.get("code").and_then(Value::as_i64).is_some_and(|c| c != 0)
}

/// How a stage died, for its table cell.
fn died(v: &Value) -> String {
    match v.get("code").and_then(Value::as_i64) {
        Some(c) if c != 0 => format!("none: it exited {c}"),
        _ => "none: it failed".to_string(),
    }
}

/// A file's main list, the array under `key` or the file itself where it is bare.
fn listed<'a>(v: &'a Value, key: &str) -> Vec<&'a Value> {
    v.as_array().or_else(|| v.get(key).and_then(Value::as_array)).into_iter().flatten().filter(|x| x.is_object()).collect()
}

fn file_name(path: &str) -> String {
    Path::new(path).file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default()
}

/// The `Status:` line from the forge's answer, per *Rounds & regeneration* in review-comment.md.
pub(super) fn status_of(login: &str, state: &str, reviewed_at: &str, sha: &str) -> String {
    let state = state.to_lowercase();
    if state != "open" {
        return state;
    }
    let short = &sha[..sha.len().min(9)];
    let ours = !reviewed_at.is_empty() && !sha.is_empty() && (reviewed_at.starts_with(sha) || sha.starts_with(reviewed_at));
    if ours {
        format!("open, reviewed by {login} at {short}")
    } else {
        format!("open, no review from {login} at {short}")
    }
}

/// The opener of a Body bullet, per *Building each inline comment*: a Warning none, `Related:`
/// where the merge base shows it, the band in words otherwise.
fn opener(band: &str, related: bool) -> String {
    let band = if band == "Warning" { "" } else { band };
    match (related, band.is_empty()) {
        (false, true) => String::new(),
        (true, true) => "Related: ".to_string(),
        (false, false) => format!("{band}: "),
        (true, false) => format!("Related {}: ", band.to_lowercase()),
    }
}

/// The draft's lines with every fenced block blanked, so a `## ` line inside code is never a heading.
fn fenceless(lines: &[String]) -> Vec<String> {
    if lines.is_empty() {
        return Vec::new();
    }
    unfenced(&lines.join("\n")).split('\n').map(String::from).collect()
}

/// The first H2 at or after `from`, else the end.
fn next_h2(plain: &[String], from: usize) -> usize {
    (from..plain.len()).find(|&k| plain[k].starts_with("## ")).unwrap_or(plain.len())
}

/// A finding's section: its header's line, file, range and band tag.
struct Section {
    at: usize,
    file: String,
    start: usize,
    end: usize,
    band: Option<String>,
}

fn sections(plain: &[String]) -> Vec<Section> {
    plain
        .iter()
        .enumerate()
        .filter_map(|(at, l)| {
            let c = SECTION.captures(l)?;
            let start: usize = c[3].parse().unwrap_or(0);
            Some(Section {
                at,
                file: c[2].to_string(),
                start,
                end: c.get(4).and_then(|m| m.as_str().parse().ok()).unwrap_or(start),
                band: BAND_TAG.captures(l).map(|b| b[1].to_string()),
            })
        })
        .collect()
}

/// A fold's body with each judge's bullet matched to its judge, by model and check first and by
/// model alone next: a matched bullet keeps its words and gets its model and `(how)` from the
/// records, every other line stays as it is, and a judge with no bullet gets one after the last.
fn refold(old: &[String], judges: &[(String, String, String)]) -> Vec<String> {
    let parsed: Vec<Option<(String, String, String)>> = old
        .iter()
        .map(|l| BULLET.captures(l).map(|b| (b[1].to_string(), b.get(2).map_or("", |h| h.as_str()).to_string(), b[3].to_string())))
        .collect();
    let (mut owner, mut used) = (vec![None; old.len()], vec![false; judges.len()]);
    for exact in [true, false] {
        for (li, p) in parsed.iter().enumerate() {
            let Some((name, how, _)) = p else { continue };
            if owner[li].is_some() {
                continue;
            }
            if let Some(j) = (0..judges.len()).find(|&j| !used[j] && judges[j].0 == *name && (!exact || judges[j].1 == *how)) {
                used[j] = true;
                owner[li] = Some(j);
            }
        }
    }
    let bullet = |name: &str, how: &str, said: &str| {
        if how.is_empty() { format!("> - {name}: {said}") } else { format!("> - {name} ({how}): {said}") }
    };
    let mut out: Vec<String> = old
        .iter()
        .zip(&parsed)
        .zip(&owner)
        .map(|((l, p), o)| match (p, o) {
            (Some((_, _, said)), Some(j)) => bullet(&judges[*j].0, &judges[*j].1, said),
            _ => l.clone(),
        })
        .collect();
    // After the last bullet and the indented lines under it; with none, before the closing `>`.
    let at = match parsed.iter().rposition(Option::is_some) {
        Some(b) => b + 1 + old[b + 1..].iter().take_while(|l| l.starts_with(">  ")).count(),
        None if old.last().is_some_and(|l| l.trim() == ">") => old.len() - 1,
        None => old.len(),
    };
    let new: Vec<String> = judges
        .iter()
        .zip(&used)
        .filter(|(_, u)| !**u)
        .map(|((name, how, tldr), _)| bullet(name, how, &tldr.split_whitespace().collect::<Vec<_>>().join(" ")))
        .collect();
    out.splice(at..at, new);
    out
}

/// Whether a Nits bullet links `file:line` itself: a link target `<blob root>/<file>#L<line>`
/// exactly, or, in a round with no URL, the bare `` `<name>:<line>` `` the skeleton writes.
fn links_to(bullet: &str, file: &str, line: usize, url: &str) -> bool {
    let tail = format!("/{file}#L{line}");
    let linked = LINK.captures_iter(bullet).any(|c| {
        c[1].strip_suffix(&tail).and_then(|root| root.rsplit_once('/')).is_some_and(|(blob, _)| blob.ends_with("/blob"))
    });
    linked || (url.is_empty() && bullet.contains(&anchor_link(file, line, "")))
}

impl Round<'_> {
    /// Every judge's verdict on the rows: by index, or by line where the verdict carries none.
    fn judged(&self, rows: &[&Row]) -> Vec<&Judgement> {
        self.judgements
            .iter()
            .filter(|j| rows.iter().any(|r| match j.index {
                Some(i) => i == r.index,
                None => j.file == r.file && j.line == r.line,
            }))
            .collect()
    }

    /// The fold's summary and one `(<Model> (<how>), <tldr>)` per judge, in the summary's order.
    fn fold(&self, rec: &Records, rows: &[&Row]) -> (String, Vec<(String, String, String)>) {
        let related = rows.iter().any(|r| r.base == Some(true));
        let head = format!("{}{}", rows[0].band, if related { " - Related" } else { "" });
        let judged = self.judged(rows);
        if judged.is_empty() {
            return (format!("{head} · UNVERIFIED"), vec![("No judge ran it".into(), String::new(), rows[0].tldr.clone())]);
        }
        let master = |j: &Judgement| file_name(&j.source).starts_with("zz-master-");
        let settles = |j: &Judgement| {
            file_name(&j.source).starts_with("settle-") || (master(j) && judged.iter().any(|o| !master(o)))
        };
        let named = |j: &Judgement| {
            let how = how_word(&j.how);
            let name = rec.judge(&file_name(&j.source)).name();
            if how.is_empty() {
                (name.clone(), String::new(), name)
            } else {
                (name.clone(), how.to_string(), format!("{name} ({how})"))
            }
        };
        let mut states: Vec<&str> = vec!["CONFIRMED", "PLAUSIBLE", "REFUTED", "UNVERIFIED"];
        for j in &judged {
            if !states.contains(&j.state.as_str()) {
                states.push(&j.state);
            }
        }
        let (mut parts, mut bullets) = (vec![head], Vec::new());
        for state in states {
            let these: Vec<&&Judgement> = judged.iter().filter(|j| j.state == state && !settles(j)).collect();
            if these.is_empty() {
                continue;
            }
            parts.push(format!("{state}: {}", these.iter().map(|j| named(j).2).collect::<Vec<_>>().join(", ")));
            bullets.extend(these.iter().map(|j| (named(j).0, named(j).1, j.tldr.clone())));
        }
        for j in judged.iter().filter(|j| settles(j)) {
            parts.push(format!("Settled by {}: {}", named(j).2, j.state));
            bullets.push((named(j).0, named(j).1, j.tldr.clone()));
        }
        (parts.join(" · "), bullets)
    }

    /// The rows each section's header anchors, in the draft's order. A section takes the rows on its
    /// file within its range, not refuted, those of its band where the range holds more than one;
    /// sections sharing one anchor take its rows one each, in posting order, the last the rest. A
    /// section no row sits in takes the nearest unclaimed row of its band within `NEAR` lines, as a
    /// drafter's re-anchoring moves it, once every exact match has claimed its own.
    fn assign(&self, secs: &[Section]) -> Vec<Vec<&Row>> {
        let order: Vec<&Row> = blocks(self.rows).into_iter().flatten().filter(|r| r.state != "REFUTED").collect();
        let mut taken = vec![false; order.len()];
        let mut out: Vec<Vec<&Row>> = Vec::new();
        for (s, sec) in secs.iter().enumerate() {
            let at: Vec<usize> = (0..order.len()).filter(|&k| order[k].file == sec.file && sec.start <= order[k].line && order[k].line <= sec.end).collect();
            let banded: Vec<usize> = at.iter().copied().filter(|&k| Some(order[k].band.as_str()) == sec.band.as_deref()).collect();
            let at = if at.len() > 1 && !banded.is_empty() { banded } else { at };
            let free: Vec<usize> = at.iter().copied().filter(|&k| !taken[k]).collect();
            let siblings = secs[s + 1..].iter().filter(|o| (&o.file, o.start, o.end, &o.band) == (&sec.file, sec.start, sec.end, &sec.band)).count();
            let mine = if free.is_empty() { at } else { free[..free.len().saturating_sub(siblings).max(1)].to_vec() };
            for &k in &mine {
                taken[k] = true;
            }
            out.push(mine.into_iter().map(|k| order[k]).collect());
        }
        let mut near: Vec<(usize, usize, usize)> = Vec::new();
        for (s, sec) in secs.iter().enumerate().filter(|(s, _)| out[*s].is_empty()) {
            for (k, r) in order.iter().enumerate() {
                if taken[k] || r.file != sec.file || sec.band.as_deref().is_some_and(|b| b != r.band) {
                    continue;
                }
                let d = if r.line < sec.start { sec.start - r.line } else { r.line - sec.end };
                if d <= NEAR {
                    near.push((d, s, k));
                }
            }
        }
        near.sort();
        for (_, s, k) in near {
            if out[s].is_empty() && !taken[k] {
                taken[k] = true;
                out[s].push(order[k]);
            }
        }
        out
    }

    /// `### Finders and judges`, per *Finder and judge summary* in review-comment.md, every stage
    /// named by its model and a stage that died saying so.
    fn summary(&self, rec: &Records) -> Vec<String> {
        let name = file_name(&self.dir.to_string_lossy());
        let (round, at) = name.split_once('-').unwrap_or(("", &name));
        let at = if self.sha.is_empty() { at } else { &self.sha[..self.sha.len().min(9)] };
        let mut out = vec!["### Finders and judges".to_string(), String::new()];
        out.push(if round.is_empty() { format!("**At {at}**") } else { format!("**Round {round}, at {at}**") });
        out.extend(["".into(), "| Finder | Candidates |".into(), "| --- | --- |".into()]);
        for (path, v) in self.cand_files {
            let n = listed(v, "candidates").len();
            let f = file_name(path);
            out.push(format!("| {} | [{n}](candidates/{f}) |", Who::of(&v["share"]).with_effort()));
        }
        let models = rec.models.as_object().cloned().unwrap_or_default();
        let base = |k: &str| k.split('@').next().unwrap_or("").to_string();
        for (k, v) in models.iter().filter(|(k, v)| k.starts_with("find") && failed(v)) {
            if !models.iter().any(|(o, w)| base(o) == base(k) && !failed(w)) {
                out.push(format!("| {} | {} |", Who::of(v).with_effort(), died(v)));
            }
        }
        // run-local keys a retry `reflect@<m>#2`, `#3`, ...: the last attempt is the one that counts.
        let attempt = |k: &str| k.rsplit_once('#').and_then(|(_, n)| n.parse::<usize>().ok()).unwrap_or(1);
        if let Some((k, v)) = models.iter().filter(|(k, _)| k.starts_with("reflect")).max_by_key(|(k, _)| attempt(k)) {
            let said = text(&rec.result, "reflector");
            let cell = if !said.is_empty() {
                format!("none: it {said}")
            } else if self.dir.join("verdicts/reflect.json").is_file() {
                "[groups and leads](verdicts/reflect.json)".to_string()
            } else if failed(v) {
                died(v)
            } else {
                format!("no record of {k}")
            };
            out.push(format!("| {}, reflector | {cell} |", Who::of(v).with_effort()));
        }
        out.extend(["".into(), "| Judge | Result |".into(), "| --- | --- |".into()]);
        for (path, v) in self.verdict_files {
            let verdicts = listed(v, "verdicts");
            if verdicts.is_empty() {
                continue;
            }
            let f = file_name(path);
            let counts: Vec<String> = ["CONFIRMED", "PLAUSIBLE", "REFUTED", "UNVERIFIED"]
                .iter()
                .filter_map(|s| {
                    let n = verdicts.iter().filter(|x| text(x, "state") == *s).count();
                    (n > 0).then(|| format!("{n} {}", s.to_lowercase()))
                })
                .collect();
            out.push(format!("| {} | [{}](verdicts/{f}) |", rec.judge(&f).with_effort(), counts.join(", ")));
        }
        for e in rec.result["judges_failed"].as_array().into_iter().flatten() {
            let file = text(e, "verdicts");
            if self.verdict_files.iter().any(|(p, _)| p.ends_with(&file)) {
                continue;
            }
            let cell = match e.get("exit").and_then(Value::as_i64) {
                Some(c) => format!("none: it exited {c}"),
                None if !text(e, "unparsed").is_empty() => "none: its answer did not parse".to_string(),
                None => "none: it failed".to_string(),
            };
            out.push(format!("| {} | {cell} |", rec.judge(&file_name(&file)).with_effort()));
        }
        out.push(String::new());
        out
    }

    /// A first draft, every mechanical line in place and each finding's judge sentence standing in
    /// for the drafter's: `None` where no pull request or drafting model is recorded.
    fn skeleton(&self, rec: &Records) -> Option<(String, String)> {
        let target = text(&rec.result, "target");
        let target = if target.is_empty() { text(&rec.launch["args"], "pr") } else { target };
        let (repo, number) = target.rsplit_once('#').filter(|(r, n)| r.contains('/') && n.bytes().all(|b| b.is_ascii_digit()))?;
        let drafter = rec.drafter();
        if drafter.model.is_empty() {
            return None;
        }
        let file = format!(
            "comment_{}.md",
            drafter.model.to_lowercase().chars().map(|c| if c.is_ascii_alphanumeric() || c == '.' { c } else { '-' }).collect::<String>()
        );
        let verdict = round_verdict(self.rows);
        let word = verdict.split('.').next().unwrap_or("").trim().to_string();
        let event = match word.as_str() {
            "APPROVE" => "APPROVE",
            "REQUEST CHANGES" => "REQUEST_CHANGES",
            _ => "COMMENT",
        };
        let name = file_name(&self.dir.to_string_lossy());
        let round = name.split_once('-').map_or("", |(n, _)| n);
        let short = &self.sha[..self.sha.len().min(9)];
        let mut out = vec![format!("# Review: [#{number}](https://github.com/{repo}/pull/{number})")];
        out.push(format!("Event: {event}"));
        out.push(format!("Verdict: {word}."));
        out.push(if drafter.effort.is_empty() { format!("Model: {}", drafter.model) } else { format!("Model: {} · {} effort", drafter.model, drafter.effort) });
        out.push(format!("Commit: {short}{}", if self.status.is_some() { " (latest)" } else { "" }));
        out.push("Overview: [overview](../overview.md)".into());
        if let Some(tree) = self.url.trim_end_matches('/').strip_prefix("https://github.com/").map(|p| p.replacen("/blob/", "/tree/", 1)) {
            out.push(format!("Open the code: [github.dev](https://github.dev/{tree}) · [vscode.dev](https://vscode.dev/github/{tree})"));
        }
        if !round.is_empty() {
            out.push(format!("Round: {round}."));
        }
        out.extend(["".into(), "## Body".into(), "".into()]);
        let security = rec.launch["args"]["critical_path"].as_bool() == Some(true);
        let link = |r: &Row| if self.url.is_empty() { String::new() } else { format!(" [gh]({}/{}#L{})", self.url.trim_end_matches('/'), r.file, r.line) };
        let mut sections = Vec::new();
        // A section per finding, so each fold names its own judges; two on one line share its anchor.
        for r in blocks(self.rows).into_iter().flatten() {
            let mut skip = Some(skip_reason(r).to_string()).filter(|s| !s.is_empty());
            // On a security fix every confirmed Nit posts in the Body's Nits fold, and one its judges split on stays alone.
            if security && skip.is_none() && r.band == "Nit" && r.state == "CONFIRMED" {
                let split = self.judged(&[r]).iter().any(|j| j.state != "CONFIRMED");
                skip = Some(if split { "its judges split on it".into() } else { "in the Nits fold".into() });
            }
            let tldr = r.tldr.split_whitespace().collect::<Vec<_>>().join(" ");
            if skip.is_none() && !in_diff(r, self.diff_files, self.hunks) {
                out.push(format!("- {}{} {tldr}", opener(&r.band, r.base == Some(true)), anchor_link(&r.file, r.line, self.url)));
                continue;
            }
            sections.extend(["".into(), format!("## {}{}:{}{} · {}", if skip.is_some() { "SKIP " } else { "" }, r.file, r.line, link(r), r.band)]);
            sections.extend(["".into(), tldr]);
            if let Some(why) = skip {
                sections.extend(["".into(), format!("Not posted: {}.", why.trim_end_matches('.'))]);
            }
        }
        out.extend(sections);
        Some((file, out.join("\n") + "\n"))
    }
    /// The draft with its mechanical lines written from the records and every other line kept.
    fn refresh(&self, rec: &Records, text: &str) -> String {
        let mut lines: Vec<String> = text.lines().map(String::from).collect();
        self.set_status(&mut lines);
        self.set_summary(rec, &mut lines);
        self.set_folds(rec, &mut lines);
        self.set_nits(&mut lines);
        let eol = if text.contains("\r\n") { "\r\n" } else { "\n" };
        lines.join(eol) + eol
    }

    /// Rewrites a `Status:` line of the generator's own shape, never a `refused` one, and writes one
    /// where the header has none.
    fn set_status(&self, lines: &mut Vec<String>) {
        let end = lines.iter().position(|l| l.starts_with("## ") || l.starts_with("### ")).unwrap_or(lines.len());
        let any = lines[..end].iter().any(|l| l.starts_with("Status:"));
        let own = lines[..end].iter().position(|l| OWN_STATUS.is_match(l) && !l.starts_with("Status: refused"));
        match (own, &self.status) {
            (Some(at), Some(s)) => lines[at] = format!("Status: {s}"),
            (None, s) if !any => lines.insert(1.min(lines.len()), format!("Status: {}", s.as_deref().unwrap_or(UNREAD))),
            _ => {}
        }
    }

    /// Rewrites the `**Round <n>, at <sha>**` line and the two tables in place, every other line
    /// of the section kept. A section holding a table of the drafter's own and neither of the
    /// generator's is left as it is; one holding no table gets them right under its heading.
    fn set_summary(&self, rec: &Records, lines: &mut Vec<String>) {
        let new = self.summary(rec);
        let plain = fenceless(lines);
        let Some(start) = plain.iter().position(|l| l.trim_end() == "### Finders and judges") else {
            let at = plain
                .iter()
                .position(|l| l.trim_end() == "## Body")
                .or_else(|| plain.iter().position(|l| l.starts_with("## ")))
                .unwrap_or(lines.len());
            if at > 0 && !lines[at - 1].is_empty() {
                lines.insert(at, String::new());
                lines.splice(at + 1..at + 1, new);
            } else {
                lines.splice(at..at, new);
            }
            return;
        };
        let end = (start + 1..plain.len()).find(|&k| plain[k].starts_with("## ") || plain[k].starts_with("### ")).unwrap_or(plain.len());
        // The owned blocks: the round line, and each table, its header and the rows right under it.
        let heads = ["| Finder | Candidates |", "| Judge | Result |"];
        let span = |ls: &[String], from: usize, to: usize, block: usize| {
            let k = (from..to).find(|&k| if block == 0 { ROUND_AT.is_match(&ls[k]) } else { ls[k].trim_end() == heads[block - 1] })?;
            let rows = if block == 0 { 0 } else { ls[k + 1..to].iter().take_while(|l| l.starts_with('|') && !heads.contains(&l.trim_end())).count() };
            Some((k, k + 1 + rows))
        };
        let mut edits: Vec<(usize, usize, Vec<String>)> = Vec::new();
        for block in 0..3 {
            if let (Some((a, b)), Some((c, d))) = (span(&plain, start + 1, end, block), span(&new, 0, new.len(), block)) {
                edits.push((a, b, new[c..d].to_vec()));
            }
        }
        if edits.is_empty() {
            if plain[start + 1..end].iter().any(|l| l.starts_with('|')) {
                return;
            }
            let mut add = new[1..new.len() - 1].to_vec();
            if lines.get(start + 1).is_some_and(|l| !l.trim().is_empty()) {
                add.push(String::new());
            }
            lines.splice(start + 1..start + 1, add);
            return;
        }
        edits.sort_by_key(|e| std::cmp::Reverse(e.0));
        for (a, b, v) in edits {
            lines.splice(a..b, v);
        }
    }

    /// Each finding's fold, its summary from the records and its bullets per `refold`; a section
    /// with none gets one under its header, and a fold whose closing line is missing is left alone.
    fn set_folds(&self, rec: &Records, lines: &mut Vec<String>) {
        let plain = fenceless(lines);
        let secs = sections(&plain);
        let rows = self.assign(&secs);
        // Bottom up, so an edit never moves a header still to come.
        for (sec, rows) in secs.iter().zip(rows).rev() {
            if rows.is_empty() {
                continue;
            }
            let (summary, judges) = self.fold(rec, &rows);
            let (i, next) = (sec.at, next_h2(&plain, sec.at + 1));
            // The judges' fold opens on its band, so a quoted fold of the drafter's own is never taken for it.
            let opens = |l: &str| l.strip_prefix("> <details><summary>").is_some_and(|s| BAND_TAG.find(&format!("· {s}")).is_some_and(|m| m.start() == 0));
            let Some(k) = (i + 1..next).find(|&k| opens(&plain[k])) else {
                // No fold yet: it goes right under the header, a blank line on each side.
                let mut add = vec![String::new(), format!("> <details><summary>{summary}</summary>"), ">".to_string()];
                add.extend(refold(&[], &judges));
                add.extend([">".to_string(), "> </details>".to_string()]);
                if lines.get(i + 1).is_some_and(|l| !l.trim().is_empty()) {
                    add.push(String::new());
                }
                lines.splice(i + 1..i + 1, add);
                continue;
            };
            let Some(close) = (k + 1..next).find(|&e| plain[e].trim() == "> </details>") else { continue };
            let body = refold(&lines[k + 1..close], &judges);
            lines[k] = format!("> <details><summary>{summary}</summary>");
            lines.splice(k + 1..close, body);
        }
    }

    /// The Body's Nits fold: a bullet per section saying `Not posted: in the Nits fold.`, in file
    /// order, each the drafter's own where one links that anchor exactly, with the lines under it;
    /// every other line of the old fold is kept after them. A fold whose closing line is missing
    /// is left alone. A confirmed Nit still inline on a security fix is not moved: `round check`
    /// names it, since folding it would rewrite the drafter's header.
    fn set_nits(&self, lines: &mut Vec<String>) {
        let plain = fenceless(lines);
        let secs = sections(&plain);
        let rows = self.assign(&secs);
        // The sections the drafter or the skeleton marked for the fold, in the draft's order.
        let mut nits: Vec<(String, usize, Option<&Row>)> = Vec::new();
        for (sec, rows) in secs.iter().zip(&rows) {
            if plain[sec.at + 1..next_h2(&plain, sec.at + 1)].iter().any(|l| l.trim() == NITS_MARK) {
                nits.push((sec.file.clone(), sec.start, rows.first().copied()));
            }
        }
        // File order, as the bands post, whatever order the sections sit in.
        nits.sort_by(|a, b| (&a.0, a.1).cmp(&(&b.0, b.1)));
        let body = plain.iter().position(|l| l.trim_end() == "## Body");
        // The old fold's lines: a bullet with the lines under it, or one other line.
        let mut items: Vec<(bool, Vec<String>)> = Vec::new();
        let mut had = false;
        if let Some(b) = body {
            let end = next_h2(&plain, b + 1);
            if let Some(s) = (b + 1..end).find(|&k| plain[k].starts_with("<details><summary>Nits (")) {
                let Some(close) = (s + 1..end).find(|&k| plain[k].trim() == "</details>") else { return };
                for l in &lines[s + 1..close] {
                    match items.last_mut() {
                        Some((true, v)) if !l.starts_with("- ") && !l.trim().is_empty() => v.push(l.clone()),
                        _ => items.push((l.starts_with("- "), vec![l.clone()])),
                    }
                }
                lines.drain(s..=close);
                had = true;
            }
        }
        let mut used = vec![false; items.len()];
        let mut bullets = Vec::new();
        for (file, line, row) in &nits {
            match (0..items.len()).find(|&k| !used[k] && items[k].0 && links_to(&items[k].1[0], file, *line, self.url)) {
                Some(k) => {
                    used[k] = true;
                    bullets.extend(items[k].1.clone());
                }
                None => {
                    let related = row.is_some_and(|r| r.base == Some(true));
                    let tldr = row.map(|r| r.tldr.split_whitespace().collect::<Vec<_>>().join(" ")).unwrap_or_default();
                    bullets.push(format!("- {}{} {tldr}", if related { "Related: " } else { "" }, anchor_link(file, *line, self.url)).trim_end().to_string());
                }
            }
        }
        // The rest of the old fold, the drafter's: what sat above its first bullet stays above.
        let first = items.iter().position(|i| i.0).unwrap_or(items.len());
        let trim = |part: Vec<String>| {
            let s = part.iter().position(|l| !l.trim().is_empty()).unwrap_or(part.len());
            let e = part.iter().rposition(|l| !l.trim().is_empty()).map_or(s, |e| e + 1);
            part[s..e].to_vec()
        };
        let rest = |range: std::ops::Range<usize>| trim(range.filter(|&k| !used[k]).flat_map(|k| items[k].1.clone()).collect());
        let (above, below) = (rest(0..first), rest(first..items.len()));
        let count = nits.len() + (first..items.len()).filter(|&k| !used[k] && items[k].0).count();
        let empty = count == 0 && above.is_empty() && below.is_empty();
        if empty && !had {
            return;
        }
        let b = match body {
            Some(b) => b,
            None => {
                let at = plain.iter().position(|l| SECTION.is_match(l)).unwrap_or(lines.len());
                lines.splice(at..at, ["## Body".to_string(), String::new()]);
                at
            }
        };
        let mut end = next_h2(&fenceless(lines), b + 1);
        while end > b + 1 && lines[end - 1].trim().is_empty() {
            lines.remove(end - 1);
            end -= 1;
        }
        if empty {
            lines.insert(end, String::new());
            return;
        }
        let mut fold = vec![String::new(), format!("<details><summary>Nits ({count})</summary>"), String::new()];
        for part in [above, bullets, below] {
            if !part.is_empty() {
                fold.extend(part);
                fold.push(String::new());
            }
        }
        fold.extend(["</details>".to_string(), String::new()]);
        lines.splice(end..end, fold);
    }
}

/// Writes or refreshes the round's drafts, and says what it did to each, one line per draft.
pub(super) fn write(round: &Round) -> Vec<String> {
    let rec = Records::read(round.dir);
    let mut drafts: Vec<String> = fs::read_dir(round.dir)
        .into_iter()
        .flatten()
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .filter(|n| n.starts_with("comment_") && n.ends_with(".md"))
        .collect();
    drafts.sort();
    let mut notes = Vec::new();
    // A source-only round's draft is its comment.md: a comment_<model>.md beside it would be a second, postable one.
    if [&rec.result["source_only"], &rec.launch["args"]["source_only"]].iter().any(|v| v.as_bool() == Some(true)) {
        notes.push("draft: none written, since a source-only round's draft is its comment.md".to_string());
        return notes;
    }
    if drafts.is_empty() {
        match round.skeleton(&rec) {
            // create_new: a draft the drafter wrote since the directory was read is never overwritten.
            Some((name, text)) => match fs::OpenOptions::new()
                .write(true)
                .create_new(true)
                .open(round.dir.join(&name))
                .and_then(|mut f| f.write_all(round.refresh(&rec, &text).as_bytes()))
            {
                Ok(()) => notes.push(format!("draft: {name} written, every mechanical line from the records; write its sentences")),
                Err(e) => notes.push(format!("draft: {name} not written: {e}")),
            },
            None => notes.push("draft: none written, since the round records no pull request or no drafting model".to_string()),
        }
        return notes;
    }
    for name in drafts {
        let path = round.dir.join(&name);
        let Ok(text) = fs::read_to_string(&path) else { continue };
        let header: Vec<&str> = text.lines().take_while(|l| !l.starts_with("## ")).collect();
        if header.iter().any(|l| l.starts_with("Posted:")) {
            notes.push(format!("draft: {name} left as it was posted"));
            continue;
        }
        let event = header.iter().find_map(|l| l.strip_prefix("Event:")).and_then(|e| e.split_whitespace().next()).unwrap_or("");
        if !["APPROVE", "REQUEST_CHANGES", "COMMENT"].contains(&event) {
            continue;
        }
        let new = round.refresh(&rec, &text);
        if new != text {
            notes.push(put(&path, &name, &text, &new));
        }
    }
    notes
}

/// Writes `new` over the draft read as `old`, unless it changed since: a `Posted:` line, or a
/// sentence, written while assemble ran is never overwritten.
fn put(path: &Path, name: &str, old: &str, new: &str) -> String {
    match fs::read_to_string(path) {
        Ok(now) if now == old => match fs::write(path, new) {
            Ok(()) => format!("draft: {name}, its mechanical lines rewritten from the records"),
            Err(e) => format!("draft: {name} not rewritten: {e}"),
        },
        _ => format!("draft: {name} left alone, since it changed while round assemble read it"),
    }
}

#[cfg(test)]
mod tests {
    use super::super::testutil::tmp;
    use super::*;

    #[test]
    fn a_model_reads_as_its_display_name_never_its_harness() {
        assert_eq!(display("claude-opus-5-5"), "Opus 5.5");
        assert_eq!(display("mistral-large-4-0"), "Mistral Large 4");
        assert_eq!(display("gpt-6.2-sol"), "GPT-6.2 Sol");
        assert_eq!(display("codex/gpt-6.2"), "GPT-6.2");
        assert_eq!(display("gemini-3-pro"), "Gemini 3 Pro");
    }

    #[test]
    fn the_status_line_says_the_state_and_whether_the_account_reviewed_the_head() {
        assert_eq!(status_of("me", "OPEN", "", "abc1234def"), "open, no review from me at abc1234de");
        assert_eq!(status_of("me", "OPEN", "0000000", "abc1234def"), "open, no review from me at abc1234de");
        assert_eq!(status_of("me", "OPEN", "abc1234def0", "abc1234def"), "open, reviewed by me at abc1234de");
        assert_eq!(status_of("me", "MERGED", "", "abc1234def"), "merged");
    }

    /// A round of one Warning three judges of three models read, one settling, and one Nit, on a
    /// security fix, every stage named in the records the runner writes.
    fn round(name: &str) -> std::path::PathBuf {
        let round = tmp(name).join("1-abc1234de");
        for d in ["candidates", "verdicts"] {
            fs::create_dir_all(round.join(d)).unwrap();
        }
        let write = |name: &str, body: &str| fs::write(round.join(name), body).unwrap();
        write("candidates/find-1.json", r#"{"share": {"model": "claude-opus-5-5", "effort": "high"}, "candidates": [
            {"index": 1, "file": "pkg/a.go", "line": 10, "band": "Warning", "summary": "zero ttl", "verify_by": "go test"},
            {"index": 2, "file": "pkg/a.go", "line": 20, "band": "Nit", "summary": "bad name"}]}"#);
        write("verdicts/judge-g1.json", r#"[
            {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "a zero TTL never expires", "how": "end-to-end", "where": "head and merge base", "head": "FAIL", "base": "PASS", "base_behaves_the_same": false},
            {"index": 2, "state": "CONFIRMED", "band": "Nit", "file": "pkg/a.go", "line": 20, "tldr": "the name shadows an import", "how": "read", "where": "head", "base_behaves_the_same": true}]"#);
        write("verdicts/second-judge-g1.json", r#"[{"index": 1, "state": "PLAUSIBLE", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "the clamp looks missing", "how": "read", "where": "head"}]"#);
        write("verdicts/settle-g1-1.json", r#"[{"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "a TTL of 0 keeps the entry", "how": "unit test", "where": "head and merge base", "head": "FAIL", "base": "PASS", "base_behaves_the_same": false}]"#);
        write("result.json", r#"{"target": "o/r#7", "reflector": "failed, exit 1",
            "judges": [{"label": "judge:a.go:1", "verdicts": "verdicts/judge-g1.json"}, {"label": "second:a.go:1", "verdicts": "verdicts/second-judge-g1.json"}, {"label": "settle:a.go:1", "verdicts": "verdicts/settle-g1-1.json"}, {"label": "judge:b.go:2", "verdicts": "verdicts/judge-g2.json"}],
            "judges_failed": [{"label": "judge:b.go:2", "verdicts": "verdicts/judge-g2.json", "candidates": [3], "exit": 1}]}"#);
        write("models.json", r#"{
            "find:pkg:A@opus-5-5/high": {"model": "claude-opus-5-5", "harness": "claude", "effort": "high", "code": 0},
            "find:pkg:mistral-A@mistral-large-4-0": {"model": "mistral-large-4-0", "harness": "vibe", "variant": "high", "code": 1, "status": "failed"},
            "judge:a.go:1@opus-5-5/high": {"model": "claude-opus-5-5", "harness": "claude", "effort": "high", "code": 0},
            "second:a.go:1@mistral-large-4-0": {"model": "mistral-large-4-0", "harness": "vibe", "code": 0},
            "settle:a.go:1@gpt-6.2-sol": {"model": "gpt-6.2-sol", "harness": "codex", "effective_effort": "high", "code": 0},
            "judge:b.go:2@opus-5-5/high": {"model": "claude-opus-5-5", "harness": "claude", "effort": "high", "code": 1},
            "reflect@gpt-6.2-sol": {"model": "gpt-6.2-sol", "harness": "codex", "code": 1, "status": "failed"}}"#);
        write("review-profile.json", r#"{"drafting": {"model": "claude-opus-5-5", "harness": "claude", "effort": "high"}}"#);
        write("launch.json", r#"{"args": {"critical_path": true}}"#);
        round
    }

    fn assemble(round: &Path) -> String {
        let args: Vec<String> = [round.to_str().unwrap(), "--sha", "abc1234def", "--url", "https://github.com/o/r/blob/abc1234def"].iter().map(|s| s.to_string()).collect();
        assert_eq!(super::super::assemble_cmd(&args), 0);
        fs::read_to_string(round.join("comment_claude-opus-5-5.md")).unwrap()
    }

    #[test]
    fn assemble_writes_every_mechanical_line_and_a_rerun_keeps_every_sentence() {
        let round = round("draft-rerun");
        let draft = assemble(&round);
        for line in [
            "# Review: [#7](https://github.com/o/r/pull/7)\nStatus: not read from the forge",
            "Event: REQUEST_CHANGES\nVerdict: REQUEST CHANGES.\nModel: claude-opus-5-5 · high effort\nCommit: abc1234de\n",
            "\n### Finders and judges\n\n**Round 1, at abc1234de**\n\n| Finder | Candidates |\n| --- | --- |\n| Opus 5.5, high | [2](candidates/find-1.json) |\n| Mistral Large 4, high | none: it exited 1 |\n| GPT-6.2 Sol, reflector | none: it failed, exit 1 |\n",
            "| Opus 5.5, high | [2 confirmed](verdicts/judge-g1.json) |\n| Mistral Large 4 | [1 plausible](verdicts/second-judge-g1.json) |\n| GPT-6.2 Sol, high | [1 confirmed](verdicts/settle-g1-1.json) |\n| Opus 5.5, high | none: it exited 1 |\n\n## Body\n",
            "<details><summary>Nits (1)</summary>\n\n- Related: [`a.go:20`](https://github.com/o/r/blob/abc1234def/pkg/a.go#L20) the name shadows an import\n\n</details>\n",
            "## pkg/a.go:10 [gh](https://github.com/o/r/blob/abc1234def/pkg/a.go#L10) · Warning\n\n> <details><summary>Warning · CONFIRMED: Opus 5.5 (e2e) · PLAUSIBLE: Mistral Large 4 (read) · Settled by GPT-6.2 Sol (unit test): CONFIRMED</summary>\n>\n> - Opus 5.5 (e2e): a zero TTL never expires\n> - Mistral Large 4 (read): the clamp looks missing\n> - GPT-6.2 Sol (unit test): a TTL of 0 keeps the entry\n>\n> </details>\n\n",
            "## SKIP pkg/a.go:20 [gh](https://github.com/o/r/blob/abc1234def/pkg/a.go#L20) · Nit\n\n> <details><summary>Nit - Related · CONFIRMED: Opus 5.5 (read)</summary>",
            "\n\nNot posted: in the Nits fold.\n",
        ] {
            assert!(draft.contains(line), "{line}\nnot in\n{draft}");
        }
        // The drafter rewords a judge's line, writes the finding's sentence and the Nit's bullet, and
        // types an old fold line with no check: a rerun keeps every word and writes the check.
        let edited = draft
            .replace("> - Opus 5.5 (e2e): a zero TTL never expires", "> - Opus 5.5 (e2e): a TTL of 0 keeps the entry alive at 5m.")
            .replace("> - Mistral Large 4 (read): the clamp looks missing", "> - Mistral Large 4: the setter has no clamp; not run, it needs Docker.")
            .replace("\na zero TTL never expires\n", "\nThis setter accepts a TTL of 0, so the entry never expires.\n")
            .replace("#L20) the name shadows an import", "#L20) shadows the `time` import.");
        fs::write(round.join("comment_claude-opus-5-5.md"), &edited).unwrap();
        let again = assemble(&round);
        let expected = edited.replace("> - Mistral Large 4: the setter", "> - Mistral Large 4 (read): the setter");
        assert_eq!(again, expected);
        assert_eq!(assemble(&round), expected, "a rerun changes nothing");
        assert!(mechanical_parts_clean(&round), "round check finds every mechanical line in place");
        // A posted draft goes back byte for byte to what went out.
        let posted = expected.replacen("\n", "\nPosted: https://github.com/o/r/pull/7#pullrequestreview-1\n", 1).replace("Settled by GPT-6.2 Sol (unit test)", "Settled by GPT-6.2 Sol");
        fs::write(round.join("comment_claude-opus-5-5.md"), &posted).unwrap();
        assert_eq!(assemble(&round), posted);
    }

    fn mechanical_parts_clean(round: &Path) -> bool {
        super::super::check_cmd(&[round.display().to_string()]);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        !table.contains("round assemble writes it")
    }

    #[test]
    fn a_round_with_no_pull_request_or_no_drafting_model_gets_no_skeleton() {
        let round = round("draft-no-pr");
        fs::write(round.join("result.json"), r#"{"target": "o/r@main"}"#).unwrap();
        let args = [round.display().to_string()];
        assert_eq!(super::super::assemble_cmd(&args), 0);
        assert!(!round.join("comment_claude-opus-5-5.md").exists());
    }

    const DRAFT: &str = "comment_claude-opus-5-5.md";

    /// The fixture's draft with `edit` applied, then assembled again.
    fn rerun(round: &Path, edit: impl Fn(String) -> String) -> (String, String) {
        let edited = edit(assemble(round));
        fs::write(round.join(DRAFT), &edited).unwrap();
        (edited, assemble(round))
    }

    #[test]
    fn a_hand_paragraph_under_the_judge_table_is_kept() {
        let round = round("draft-summary-hand");
        let (edited, again) = rerun(&round, |d| d.replace("| none: it exited 1 |\n\n## Body", "| none: it exited 1 |\n\nThe second judge's batch died on a timeout.\n\n## Body"));
        assert!(edited.contains("The second judge's batch died"));
        assert_eq!(again, edited);
        // A table of the drafter's own is never replaced or doubled, and a heading alone gets the tables.
        let (edited, again) = rerun(&round, |d| d.replace("| Finder | Candidates |\n| --- | --- |", "| Finder | Angle | Candidates |\n| --- | --- | --- |"));
        assert_eq!(again, edited);
        let start = edited.find("\n**Round 1").unwrap();
        let bare = format!("{}\n## Body{}", &edited[..start], edited.split_once("\n## Body").unwrap().1);
        fs::write(round.join(DRAFT), &bare).unwrap();
        let tables = edited.replace("| Finder | Angle | Candidates |\n| --- | --- | --- |", "| Finder | Candidates |\n| --- | --- |");
        assert_eq!(assemble(&round), tables.replace("The second judge's batch died on a timeout.\n\n", ""));
    }

    #[test]
    fn a_fold_keeps_its_hand_lines_and_a_judges_words_when_its_check_changes() {
        let round = round("draft-fold-hand");
        let run = "> - Opus 5.5 (e2e): the entry outlives its TTL:\n>   ```\n>   --- FAIL: TestTTL (0.01s)\n>   ```\n";
        let edited = assemble(&round).replace("> - Opus 5.5 (e2e): a zero TTL never expires\n", run).replace("> - Mistral Large 4 (read): the clamp looks missing\n", "> - Mistral Large 4 (read): the setter has no clamp.\n> Not run: it needs Docker.\n");
        fs::write(round.join(DRAFT), &edited).unwrap();
        let verdicts = round.join("verdicts/judge-g1.json");
        fs::write(&verdicts, fs::read_to_string(&verdicts).unwrap().replace("\"how\": \"end-to-end\"", "\"how\": \"unit test\"")).unwrap();
        // The judge table follows the verdict files' times, which the rewrite moved: the Body is what is read.
        let body = |d: &str| d.split_once("\n## Body").unwrap().1.to_string();
        assert_eq!(body(&assemble(&round)), body(&edited.replace("Opus 5.5 (e2e)", "Opus 5.5 (unit test)")));
    }

    #[test]
    fn a_fold_without_its_closing_line_is_left_alone() {
        let round = round("draft-fold-open");
        let first = "> - GPT-6.2 Sol (unit test): a TTL of 0 keeps the entry\n>\n> </details>\n";
        let (edited, again) = rerun(&round, |d| d.replacen(first, "> - GPT-6.2 Sol (unit test): a TTL of 0 keeps the entry\n", 1));
        assert_eq!(again, edited);
    }

    #[test]
    fn a_heading_inside_a_code_block_is_not_a_finding() {
        let round = round("draft-fenced");
        let (edited, again) = rerun(&round, |d| d.replace("\na zero TTL never expires\n", "\nRun it:\n\n```\n## pkg/a.go:10\ngo test ./pkg\n```\n"));
        assert_eq!(again, edited);
    }

    #[test]
    fn the_nits_fold_matches_each_bullet_by_its_exact_link_and_keeps_its_hand_lines() {
        let round = round("draft-nits");
        let write = |name: &str, body: &str| fs::write(round.join(name), body).unwrap();
        write("candidates/find-1.json", r#"{"share": {"model": "claude-opus-5-5"}, "candidates": [
            {"index": 1, "file": "pkg/a.go", "line": 2, "band": "Nit", "summary": "a"},
            {"index": 2, "file": "pkg/a.go", "line": 20, "band": "Nit", "summary": "b"},
            {"index": 3, "file": "a/config.go", "line": 10, "band": "Nit", "summary": "c"},
            {"index": 4, "file": "b/config.go", "line": 10, "band": "Nit", "summary": "d"}]}"#);
        let v = |i: usize, file: &str, line: usize| format!(r#"{{"index": {i}, "state": "CONFIRMED", "band": "Nit", "file": "{file}", "line": {line}, "tldr": "nit {i}", "how": "read", "where": "head", "base_behaves_the_same": false}}"#);
        write("verdicts/judge-g1.json", &format!("[{}, {}, {}, {}]", v(1, "pkg/a.go", 2), v(2, "pkg/a.go", 20), v(3, "a/config.go", 10), v(4, "b/config.go", 10)));
        for f in ["second-judge-g1.json", "settle-g1-1.json"] {
            fs::remove_file(round.join("verdicts").join(f)).unwrap();
        }
        let link = |file: &str, line: usize| format!("[`{}:{line}`](https://github.com/o/r/blob/abc1234def/{file}#L{line})", file.rsplit('/').next().unwrap());
        let (edited, again) = rerun(&round, |d| {
            d.replace(&format!("{} nit 2", link("pkg/a.go", 20)), &format!("{} HAND twenty.\n  It hides the outer `i`.", link("pkg/a.go", 20)))
                .replace(&format!("{} nit 4", link("b/config.go", 10)), &format!("{} HAND b.", link("b/config.go", 10)))
                .replace("<details><summary>Nits (4)</summary>\n", "<details><summary>Nits (4)</summary>\n\nAll four read at the head.\n")
        });
        for hand in ["#L20) HAND twenty.\n  It hides the outer `i`.\n", "b/config.go#L10) HAND b.\n", "#L2) nit 1\n", "a/config.go#L10) nit 3\n", "\nAll four read at the head.\n"] {
            assert!(edited.contains(hand), "{hand}\nnot in\n{edited}");
        }
        assert_eq!(again, edited);
    }

    #[test]
    fn two_findings_on_one_line_each_get_their_own_judges() {
        let round = round("draft-one-line");
        fs::write(round.join("candidates/find-1.json"), r#"{"share": {"model": "claude-opus-5-5"}, "candidates": [
            {"index": 1, "file": "pkg/a.go", "line": 10, "band": "Warning", "summary": "a"},
            {"index": 2, "file": "pkg/a.go", "line": 10, "band": "Warning", "summary": "b"}]}"#).unwrap();
        fs::write(round.join("verdicts/judge-g1.json"), r#"[
            {"index": 1, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "first", "how": "read", "where": "head", "head": "FAIL", "base": "PASS", "base_behaves_the_same": false},
            {"index": 2, "state": "CONFIRMED", "band": "Warning", "file": "pkg/a.go", "line": 10, "tldr": "second", "how": "unit test", "where": "head", "head": "FAIL", "base": "PASS", "base_behaves_the_same": false}]"#).unwrap();
        for f in ["second-judge-g1.json", "settle-g1-1.json"] {
            fs::remove_file(round.join("verdicts").join(f)).unwrap();
        }
        let draft = assemble(&round);
        assert!(draft.contains("> <details><summary>Warning · CONFIRMED: Opus 5.5 (read)</summary>\n>\n> - Opus 5.5 (read): first\n>\n> </details>\n\nfirst\n"), "{draft}");
        assert!(draft.contains("> <details><summary>Warning · CONFIRMED: Opus 5.5 (unit test)</summary>\n>\n> - Opus 5.5 (unit test): second\n>\n> </details>\n\nsecond\n"), "{draft}");
    }

    #[test]
    fn a_section_moved_a_few_lines_keeps_its_fold() {
        let round = round("draft-near");
        let draft = assemble(&round).replace("## pkg/a.go:10 [gh](https://github.com/o/r/blob/abc1234def/pkg/a.go#L10)", "## pkg/a.go:12 [gh](https://github.com/o/r/blob/abc1234def/pkg/a.go#L12)");
        let (s, e) = (draft.find("> <details><summary>Warning").unwrap(), draft.find("> </details>\n\na zero").unwrap() + "> </details>\n\n".len());
        fs::write(round.join(DRAFT), format!("{}{}", &draft[..s], &draft[e..])).unwrap();
        assert_eq!(assemble(&round), draft);
    }

    #[test]
    fn a_reflector_that_succeeded_on_its_retry_links_its_result() {
        let round = round("draft-reflect-retry");
        let models = fs::read_to_string(round.join("models.json")).unwrap().replace(
            r#""reflect@gpt-6.2-sol": {"model": "gpt-6.2-sol", "harness": "codex", "code": 1, "status": "failed"}"#,
            r#""reflect@gpt-6.2-sol": {"model": "gpt-6.2-sol", "code": 1, "status": "failed"}, "reflect@gpt-6.2-sol#2": {"model": "gpt-6.2-sol", "code": 0}"#,
        );
        fs::write(round.join("models.json"), models).unwrap();
        let result = fs::read_to_string(round.join("result.json")).unwrap().replace(r#""reflector": "failed, exit 1","#, "");
        fs::write(round.join("result.json"), result).unwrap();
        fs::write(round.join("verdicts/reflect.json"), r#"{"other_bugs": []}"#).unwrap();
        assert!(assemble(&round).contains("| GPT-6.2 Sol, reflector | [groups and leads](verdicts/reflect.json) |"));
    }

    fn bare(dir: &Path, status: &str) -> String {
        let (rows, map, hunks) = (Vec::new(), HashMap::new(), HashMap::new());
        let round = Round { dir, rows: &rows, judgements: &[], verdict_files: &[], cand_files: &[], url: "", sha: "", status: Some(status.into()), diff_files: &map, hunks: &hunks };
        let mut lines: Vec<String> = fs::read_to_string(dir.join(DRAFT)).unwrap().lines().map(String::from).collect();
        round.set_status(&mut lines);
        lines.join("\n")
    }

    #[test]
    fn a_refused_status_line_is_never_rewritten() {
        let dir = tmp("draft-status");
        fs::write(dir.join(DRAFT), "# Review: x\nStatus: refused 403, missing scope: gh api\nStatus: not read from the forge: x\nEvent: COMMENT\n").unwrap();
        assert_eq!(bare(&dir, "merged"), "# Review: x\nStatus: refused 403, missing scope: gh api\nStatus: merged\nEvent: COMMENT");
        fs::write(dir.join(DRAFT), "# Review: x\nStatus: refused 403, missing scope: gh api\nEvent: COMMENT\n").unwrap();
        assert_eq!(bare(&dir, "merged"), "# Review: x\nStatus: refused 403, missing scope: gh api\nEvent: COMMENT");
    }

    #[test]
    fn a_draft_that_changed_since_the_read_is_left_alone() {
        let dir = tmp("draft-race");
        let path = dir.join(DRAFT);
        let posted = "# Review: x\nPosted: https://x\nEvent: COMMENT\n";
        fs::write(&path, posted).unwrap();
        let note = put(&path, DRAFT, "# Review: x\nEvent: COMMENT\n", "# Review: x\nStatus: open\nEvent: COMMENT\n");
        assert!(note.contains("left alone"), "{note}");
        assert_eq!(fs::read_to_string(&path).unwrap(), posted);
    }

    #[test]
    fn a_source_only_round_gets_no_draft() {
        let round = round("draft-source-only");
        fs::write(round.join("launch.json"), r#"{"args": {"source_only": true}}"#).unwrap();
        let args: Vec<String> = [round.to_str().unwrap(), "--sha", "abc1234def"].iter().map(|s| s.to_string()).collect();
        assert_eq!(super::super::assemble_cmd(&args), 0);
        assert!(!round.join(DRAFT).exists());
    }
}
