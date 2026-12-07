// NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
//! One function per check. Each returns its finding or nothing, and `file::check_file` runs
//! them in order over one file. Nothing here reads the disk except `file_refs`, which asks
//! whether a pointed-at file exists.
use super::patterns::*;
use super::text::{has_sha, line_of, ProseLine};
use super::{Corpus, Finding, Kind, Level};
use std::path::Path;

/// A file has no word cap: a rule leaves for a reason, never for the count, and the word count
/// is printed so growth is seen. What catches bloat is the size of each rule: measured across
/// the corpus, a skill runs 23 to 38 words per rule.
pub const DENSITY_CAP: u64 = 75;

fn finding(level: Level, line: usize, code: &'static str, message: impl Into<String>) -> Finding {
    Finding {
        level,
        line,
        code,
        message: message.into(),
    }
}

/// A date or a sha in a log is a lead; in the core it is the staleness the lint catches.
fn lead_or_error(log: bool) -> Level {
    if log {
        Level::Warn
    } else {
        Level::Error
    }
}

fn is_heading(line: &ProseLine) -> bool {
    line.clean.trim_start().starts_with('#')
}

fn is_bullet(line: &ProseLine) -> bool {
    line.clean.trim_start().starts_with("- ")
}

fn is_list_item(line: &ProseLine) -> bool {
    let text = line.clean.trim_start();
    text.starts_with("- ") || text.starts_with("* ")
}

/// Every check that reads one line. `next_clean` is the line after it, for the dangling check;
/// `log` says the file is a measurement log, where a date or a sha is a lead and not a defect.
pub fn line_checks(line: &ProseLine, next_clean: &str, log: bool) -> Vec<Finding> {
    [
        frozen(line),
        dated(line, log),
        emdash(line),
        dangling(line, next_clean),
        sha(line, log),
        env_claim(line),
        paren(line),
    ]
    .into_iter()
    .flatten()
    .collect()
}

/// A rule that tells the reader to stop measuring.
fn frozen(line: &ProseLine) -> Option<Finding> {
    if !FROZEN.is_match(&line.clean) {
        return None;
    }
    Some(finding(
        Level::Error,
        line.number,
        "frozen",
        "tells the reader to stop measuring; state the command instead",
    ))
}

/// A date in a rule. A heading may date a block of measurements; a rule carries no date, it
/// applies whenever its trigger fires.
fn dated(line: &ProseLine, log: bool) -> Option<Finding> {
    if is_heading(line) {
        return None;
    }
    let clean = &line.clean;
    // A knowledge file's `Source:` line dates the published result, one of its conditions.
    if clean.trim_start().starts_with("Source:") {
        return None;
    }
    let dated = DATED.is_match(clean) || ISO_DATE.is_match(clean) || CLOCK.is_match(clean);
    if !dated {
        return None;
    }
    Some(finding(
        lead_or_error(log),
        line.number,
        "dated",
        "a rule carries no date; the incident belongs in the artifact",
    ))
}

/// An em-dash in prose. One separating a term from its definition, in a heading or near the
/// head of a list item, is structure and passes.
fn emdash(line: &ProseLine) -> Option<Finding> {
    let position = line.clean.chars().position(|c| c == EMDASH)?;
    let structural = is_heading(line) || (is_list_item(line) && position < 60);
    if structural {
        return None;
    }
    Some(finding(
        Level::Error,
        line.number,
        "emdash",
        "em-dash in prose",
    ))
}

/// A provenance word ends one line and punctuation opens the next: a clause was stripped and the
/// sentence not repaired.
fn dangling(line: &ProseLine, next_clean: &str) -> Option<Finding> {
    if !(DANGLE_TAIL.is_match(line.clean.trim_end()) && DANGLE_HEAD.is_match(next_clean)) {
        return None;
    }
    Some(finding(
        Level::Error,
        line.number,
        "dangling",
        "sentence ends on a provenance word and the next line opens on punctuation; a clause was cut and not repaired",
    ))
}

/// A bullet pinning a commit: a rule cites the behaviour, not the incident.
fn sha(line: &ProseLine, log: bool) -> Option<Finding> {
    if !(is_bullet(line) && has_sha(&line.clean)) {
        return None;
    }
    Some(finding(
        lead_or_error(log),
        line.number,
        "sha",
        "a rule pins no commit; cite the behaviour, not the incident",
    ))
}

/// An environment capability asserted as settled with no command beside it. The escape reads
/// the raw line, since the command usually sits in a code span the clean line blanks.
fn env_claim(line: &ProseLine) -> Option<Finding> {
    let claimed = ENV_NOUN.is_match(&line.clean) && ENV_ABSOLUTE.is_match(&line.clean);
    if !claimed || ENV_ESCAPE.is_match(&line.raw) {
        return None;
    }
    Some(finding(
        Level::Warn,
        line.number,
        "env-claim",
        "environment capability asserted without the command that reads it",
    ))
}

/// A parenthetical in prose. A heading, a table row, a numbered marker, a plural `(s)`, a
/// citation and a parenthesis inside a quotation, whose author is not the rule's, pass.
fn paren(line: &ProseLine) -> Option<Finding> {
    if is_heading(line) || line.clean.trim_start().starts_with('|') {
        return None;
    }
    let unquoted = QUOTATION.replace_all(&line.clean, "\"\"");
    let stripped = PAREN_EXEMPT.replace_all(&unquoted, "");
    if !stripped.contains('(') {
        return None;
    }
    Some(finding(
        Level::Warn,
        line.number,
        "paren",
        "parenthetical; rework into the sentence",
    ))
}

/// Every file a rule points at, over `bare`, the text with its fences blanked. A file inside
/// skills/ names its own repository's scripts by their path there, which renders on that
/// repository's page: the workspace's scripts/ is tried first, that one second, then the path
/// from the file's own directory, which a relative markdown link names, then, for a delta, from
/// its project's `checkout/`, where its own repository's paths live. A path that labels a link
/// to a web page is that page's, and the lint has no copy of it to read.
pub fn file_refs(path: &str, bare: &str, kind: Kind) -> Vec<Finding> {
    let mut out = Vec::new();
    for caps in FILE_REF.captures_iter(bare) {
        let whole = caps.get(0).unwrap();
        let target = &caps[1];
        let linked = bare[..whole.start()].ends_with('[') && bare[whole.end()..].starts_with("](http");
        if target.contains('<') || linked || file_exists(path, target) {
            continue;
        }
        out.push(finding(
            lead_or_error(kind.is_log()),
            line_of(bare, caps.get(0).unwrap().start()),
            "xref",
            format!("points at {target}, which does not exist"),
        ));
    }
    out
}

/// The three files a folder skill may name outside its folder, since they bind every agent, or every one that
/// publishes.
const BINDS_EVERY_AGENT: [&str; 3] = ["core.md", "consent.md", "claims.md"];

/// The folder skill a file belongs to: the nearest directory above it holding a `SKILL.md`, so
/// `SKILL.md` and every file beside it. None for a file of no folder skill.
fn skill_folder(path: &str) -> Option<&Path> {
    let parent = Path::new(path).parent()?;
    parent
        .ancestors()
        .filter(|dir| *dir == parent || !dir.as_os_str().is_empty())
        .find(|dir| dir.join("SKILL.md").is_file())
}

/// Every file a folder skill names outside its folder, but `core.md`, `consent.md` and `claims.md`, per
/// Invariant 13 in `core.md`: its agent loads no other skill, rule file or script. A path is
/// outside when it opens on `skills/` or `scripts/`, or when it resolves from the corpus root,
/// the nearest directory above the folder holding `core.md`, to a file outside the folder. A
/// placeholder, `<round dir>/claims.md`, and a name resolving nowhere, the work's own
/// `findings.md` or the project's `AGENTS.md`, are the work the agent acts on. Another folder
/// skill's `SKILL.md`, or its folder, which the pattern never takes, names the agent the skill
/// launches, and passes.
pub fn folder_refs(path: &str, bare: &str) -> Vec<Finding> {
    let Some(folder) = skill_folder(path) else {
        return Vec::new();
    };
    let root = folder
        .ancestors()
        .skip(1)
        .find(|dir| dir.join("core.md").is_file())
        .or_else(|| folder.parent())
        .unwrap_or(folder);
    let inside = |p: &Path| match (p.canonicalize(), folder.canonicalize()) {
        (Ok(p), Ok(f)) => p.starts_with(f),
        _ => false,
    };
    let mut out = Vec::new();
    for caps in FOLDER_REF.captures_iter(bare) {
        let target = caps.get(1).or_else(|| caps.get(2)).unwrap().as_str();
        let name = target.rsplit('/').next().unwrap_or(target);
        if target.contains('<') || BINDS_EVERY_AGENT.contains(&name) {
            continue;
        }
        let in_folder = folder.join(target);
        if in_folder.exists() && inside(&in_folder) {
            continue;
        }
        let named_outside = target.starts_with("skills/") || target.starts_with("scripts/");
        let from_root = root.join(target.strip_prefix("skills/").unwrap_or(target));
        // Another folder skill's `SKILL.md` is what the skill launches a fresh agent on, as
        // Invariant 13 asks; its side files stay that agent's own.
        if name == "SKILL.md" && (in_folder.is_file() || from_root.is_file()) {
            continue;
        }
        let outside = named_outside || (in_folder.exists() && !inside(&in_folder)) || (from_root.exists() && !inside(&from_root));
        if !outside {
            continue;
        }
        out.push(finding(
            Level::Fail,
            line_of(bare, caps.get(0).unwrap().start()),
            "folder",
            format!(
                "names {target}, outside the folder skill {}; it holds everything its agent reads but core.md, consent.md and claims.md, per Invariant 13 in core.md",
                folder.display()
            ),
        ));
    }
    out
}

fn file_exists(from: &str, target: &str) -> bool {
    Path::new(target).exists()
        || (from.starts_with("skills/") && Path::new("skills").join(target).exists())
        || Path::new(from).parent().is_some_and(|dir| {
            dir.join(target).exists() || (from.starts_with("projects/") && dir.join("checkout").join(target).exists())
        })
}

/// Every section a rule points at, `*Name*` alone or `*Name* in `file``. The star before the
/// name and the star after it stand alone: a bold label is not a reference. The target is the
/// file the reference names, else the file named on the same line, else the file itself; the
/// name matches a heading on prefix or a bold label, per `Corpus::has_heading`.
pub fn section_refs(path: &str, bare: &str, corpus: &Corpus) -> Vec<Finding> {
    let bytes = bare.as_bytes();
    let mut out = Vec::new();
    for caps in SECTION_REF.captures_iter(bare) {
        let whole = caps.get(0).unwrap();
        let name_match = caps.get(1).unwrap();
        let bold_before = whole.start() > 0 && bytes[whole.start() - 1] == b'*';
        let bold_after = bytes.get(name_match.end() + 1) == Some(&b'*');
        if bold_before || bold_after {
            continue;
        }
        let name = name_match.as_str().trim_end_matches(['.', ',']);
        let stated = caps.get(2).map(|m| m.as_str().to_string());
        let guessed = stated.is_none();
        let named = stated.or_else(|| file_named_near(bare, whole.start(), whole.end()));
        let target = match named {
            Some(file) if corpus.headings.contains_key(&file) => file,
            // A placeholder path, or a file outside the linted set, holds headings this run never read.
            Some(_) => continue,
            // `*Name* in the project's delta`: a place named in words, which no path resolves.
            None if PLACE_IN_WORDS.is_match(&bare[whole.end()..]) => continue,
            None => path.to_string(),
        };
        // A file guessed from the line that lacks the heading leaves the reference to its own file.
        if corpus.has_heading(&target, name) || (guessed && corpus.has_heading(path, name)) {
            continue;
        }
        out.push(finding(
            Level::Warn,
            line_of(bare, whole.start()),
            "xref",
            format!("*{name}* has no heading in {target}"),
        ));
    }
    out
}

/// The rule file named in a code span near `start..end`: the nearest one after the reference, to
/// the end of the next line since a wrapped `in the workspace `AGENTS.md`` lands there, which
/// `*A* and *B* in `file`` and `*A*, workspace `AGENTS.md`` both name; else the nearest one before
/// it on its own line. The next line counts only where it carries on the same paragraph, never a
/// blank line, a table row, a heading or a new list item.
fn file_named_near(bare: &str, start: usize, end: usize) -> Option<String> {
    let from = bare[..start].rfind('\n').map(|i| i + 1).unwrap_or(0);
    let line_end = |at: usize| bare[at..].find('\n').map(|i| i + at).unwrap_or(bare.len());
    let to = line_end(end);
    let to = if to < bare.len() && !LINE_START.is_match(&bare[to + 1..line_end(to + 1)]) {
        line_end(to + 1)
    } else {
        to
    };
    NAMED_FILE
        .captures(&bare[end..to])
        .or_else(|| NAMED_FILE.captures_iter(&bare[from..start]).last())
        .map(|c| c[1].to_string())
}

/// A CLAUDE.md exists so the harness finds the rules at all; it holds a pointer and nothing else.
pub fn layout(words: usize) -> Option<Finding> {
    if words <= 60 {
        return None;
    }
    Some(finding(
        Level::Error,
        1,
        "layout",
        format!("{words} words in a CLAUDE.md; the rules belong in AGENTS.md beside it, which this file imports"),
    ))
}

/// The median rule over the ceiling.
pub fn density(median: Option<u64>) -> Option<Finding> {
    let words = median?;
    if words <= DENSITY_CAP {
        return None;
    }
    Some(finding(
        Level::Warn,
        0,
        "density",
        format!("{words} words per rule against a {DENSITY_CAP} ceiling; cut the clause naming the session, not the rule"),
    ))
}
