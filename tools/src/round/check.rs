//! `round check`: the mechanical checks over a round's draft and overview, so the master's final
//! check keeps only the judgement. An em-dash outside a fence, a visible sentence ending in a
//! question mark, a finding header without its `[gh]` link, a phrase that points at the page
//! instead of the code, a `Full review:` line, a bullet above the draft's first section, which
//! post-review.sh never sends, and, over the draft, `claims.md`, `findings.md`,
//! `candidates/` and `verdicts/`, an absolute path outside the reviewed repo, which a judge
//! quoting its own command line carries in. A draft with no `Event:` line, posted text naming
//! CI, a flake or a rebase, a verdict or a sha in `overview.md`, and an `overview.md` without its
//! `## TLDR` section are hits too, and so is a review draft whose line 1 is not its title, whose
//! event is not the verdict's default, or whose Body names an anchored `path:line`, and one missing
//! a line `round assemble` writes, per `mechanical_parts`. A round with
//! no draft, an Own PR round, gets the record checks alone. A line of `claims.md` from its
//! `## Completeness` heading on naming a defect
//! older than the branch with no issue, no pull request and no disclosure beside it is a hit, since
//! a row there is where such a finding dies, per *Disclosures and older defects* in review.md. One row per hit
//! into `<round dir>/check.md`,
//! exit 1 when any hit.

use std::fs;
use std::path::Path;

use std::sync::LazyLock;

use regex::Regex;

use super::{options, USAGE};
use crate::lint::text::unfenced;

/// Phrases that point at the page instead of the code; each is a reader sent elsewhere.
const POINTERS: [&str; 6] = [
    "see below",
    "see above",
    "as mentioned",
    "the section above",
    "the section below",
    "as noted above",
];

/// One hit: the file, the line, what was found.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Hit {
    pub file: String,
    pub line: usize,
    pub what: String,
}

/// The lines of a file with fenced blocks blanked, so a dash or a question inside code never counts.
fn prose_lines(text: &str) -> Vec<(usize, String)> {
    unfenced(text).lines().enumerate().map(|(i, line)| (i + 1, line.to_string())).collect()
}

/// Every hit in one file: `draft` says whether it is the comment draft, whose finding headers must
/// carry the link and whose sentences must not ask.
fn check_text(name: &str, text: &str, draft: bool) -> Vec<Hit> {
    let header = Regex::new(r"^## (SKIP )?\S+:\d+(-\d+)?( |$)").unwrap();
    // The band tag ./scripts/post-review.sh --band selects on, at the header's end. Without it the
    // section is invisible to every selection flag and posting means editing the draft by hand.
    // post-review.sh appends ` [posted](<url>)` after the tag once the section is up, so the tag may
    // sit before that link rather than at the very end.
    let band = Regex::new(r"(·|\|)\s*(Critical|Warning|Missing test|Nit|Suggestion|Refactor|Test)\s*(\[posted\]\([^)]*\)\s*)?$").unwrap();
    let question = Regex::new(r"\?\s*$").unwrap();
    // What the author reads never names CI, a flake or a rebase: the red job speaks for itself and
    // the base is the author's to merge, per *Body rules* in review-comment.md.
    let ci = Regex::new(r"\bCI\b|(?i)\b(flak(e|y|iness)|rebas(e|ed|ing))\b").unwrap();
    let (mut posted, mut skip) = (false, false);
    let mut hits = Vec::new();
    let hit = |hits: &mut Vec<Hit>, line: usize, what: &str| {
        hits.push(Hit {
            file: name.to_string(),
            line,
            what: what.to_string(),
        })
    };
    // The Body holds one bullet per unanchored finding, each with its own link, and at most one plain
    // line, the submit sentence or the stale-base line *Body rules* in review-comment.md allows: a
    // second plain line is a paragraph, an affirmation or a re-described change.
    let (mut in_body, mut details, mut plain) = (false, 0i32, 0usize);
    for (line, content) in prose_lines(text) {
        // A bullet above the first section sits in the header, which post-review.sh never sends.
        if draft && !posted && (content.starts_with("- ") || content.starts_with("* ")) {
            hit(&mut hits, line, "a bullet above the first section, which never posts; it goes under ## Body");
        }
        if content.starts_with("## ") {
            in_body = content.trim_end() == "## Body";
            posted = true;
            skip = content.starts_with("## SKIP ");
        }
        let t = content.trim_start();
        // A fold opened and closed on one line leaves the depth where it was.
        let opens = t.matches("<details").count() as i32;
        let closes = t.matches("</details").count() as i32;
        if opens > 0 || closes > 0 {
            details = (details + opens - closes).max(0);
        } else if draft && in_body && details == 0 && !t.is_empty() && !content.starts_with("## ")
            && !t.starts_with(['<', '>', '!', '['])
        {
            let numbered = content.split_once(". ").is_some_and(|(n, _)| !n.is_empty() && n.chars().all(|c| c.is_ascii_digit()));
            if !(content.starts_with("- ") || content.starts_with("* ") || numbered || content.starts_with(' ')) {
                plain += 1;
                if plain > 1 {
                    hit(&mut hits, line, "a second Body line outside a bullet");
                }
            } else if !content.starts_with(' ') && !content.contains("](") {
                hit(&mut hits, line, "Body bullet without its own link");
            }
        }
        if content.is_empty() {
            continue;
        }
        if content.contains('\u{2014}') {
            hit(&mut hits, line, "em-dash");
        }
        let lower = content.to_lowercase();
        for p in POINTERS {
            if lower.contains(p) {
                hit(&mut hits, line, &format!("points at the page: \"{p}\""));
            }
        }
        if draft {
            if content.starts_with("## ") && header.is_match(&content) && !content.contains("[gh](")
            {
                hit(&mut hits, line, "finding header without its [gh] link");
            }
            if content.starts_with("## ") && header.is_match(&content) && !band.is_match(&content) {
                hit(
                    &mut hits,
                    line,
                    "finding header without its band tag, ' · <Band>' at the end",
                );
            }
            if !content.starts_with('#')
                && !content.starts_with('>')
                && !content.starts_with('|')
                && !content.starts_with('<')
                && question.is_match(content.trim_end())
            {
                hit(&mut hits, line, "a visible sentence ending in a question");
            }
            if content.starts_with("Full review:") {
                hit(&mut hits, line, "a Full review: line");
            }
            if posted && !skip && details == 0 && !content.starts_with("## ") && ci.is_match(&content) {
                hit(&mut hits, line, "posted text names CI, a flake or a rebase");
            }
        }
    }
    hits
}

/// The table `check.md` holds, and the summary line.
fn table(hits: &[Hit]) -> String {
    let mut out = String::from("| File | Line | Found |\n| --- | --- | --- |\n");
    for h in hits {
        out.push_str(&format!("| {} | {} | {} |\n", h.file, h.line, h.what));
    }
    out
}

/// The command: every `comment_*.md` in the round directory as the draft, the `overview.md` beside
/// the directory as prose; `check.md` written, the hits printed, exit 1 on any.
pub fn check_cmd(args: &[String]) -> i32 {
    match run(args) {
        Ok(hits) => {
            for h in &hits {
                println!("{}:{}: {}", h.file, h.line, h.what);
            }
            println!(
                "{} hit{}",
                hits.len(),
                if hits.len() == 1 { "" } else { "s" }
            );
            if hits.is_empty() {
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

/// The work of `check_cmd`.
fn run(args: &[String]) -> Result<Vec<Hit>, String> {
    let round = Path::new(&args[0]);
    let opts = options(args)?;
    let mut hits = Vec::new();
    let mut drafts = 0;
    let entries = fs::read_dir(round).map_err(|e| format!("{}: {e}", round.display()))?;
    let mut names: Vec<_> = entries
        .flatten()
        .map(|e| e.file_name().to_string_lossy().into_owned())
        .collect();
    names.sort();
    for name in names {
        if name.starts_with("comment_") && name.ends_with(".md") {
            drafts += 1;
            let text = fs::read_to_string(round.join(&name)).map_err(|e| format!("{name}: {e}"))?;
            hits.extend(check_text(&name, &text, true));
            if !text.lines().take_while(|l| !l.starts_with("## ")).any(|l| l.starts_with("Event:")) {
                hits.push(Hit { file: name.clone(), line: 1, what: "draft header without its Event: line".into() });
            }
            hits.extend(review_shape(&name, &text));
            let records = round.join("candidates").is_dir() || round.join("verdicts").is_dir();
            hits.extend(mechanical_parts(&name, &text, records));
            hits.extend(inline_nits(round, &name, &text));
        }
    }
    // An Own PR round stops at findings.md and writes no draft; its record is still checked.
    if drafts == 0 && record_files(round).is_empty() {
        return Err(format!("{}: no comment_*.md and no record: claims.md, findings.md, candidates/, verdicts/ or tests/", round.display()));
    }
    let overview = match opts.get("overview") {
        Some(p) => Path::new(p).to_path_buf(),
        None => round.join("..").join("overview.md"),
    };
    if let Ok(text) = fs::read_to_string(&overview) {
        hits.extend(check_text("overview.md", &text, false));
        hits.extend(overview_state(&text));
        hits.extend(overview_tldr(&text));
    }
    if let Some(list) = opts.get("private") {
        hits.extend(private_names(round, list)?);
    }
    hits.extend(absolute_paths(round, &overview));
    for file in round.read_dir().into_iter().flatten().flatten().map(|e| e.path()).chain([overview.clone()]) {
        let name = file.file_name().map(|n| n.to_string_lossy().into_owned()).unwrap_or_default();
        // The draft posts to the target, where a bare number resolves; these two render only here.
        let wanted = name == "claims.md" || name == "overview.md";
        if let (true, Ok(text)) = (wanted, fs::read_to_string(&file)) {
            hits.extend(bare_refs(&name, &text));
            if name == "claims.md" {
                hits.extend(older_defects(&text));
            }
        }
    }
    let out = opts
        .get("out")
        .map(|p| Path::new(p).to_path_buf())
        .unwrap_or_else(|| round.join("check.md"));
    fs::write(&out, table(&hits)).map_err(|e| format!("{}: {e}", out.display()))?;
    Ok(hits)
}

/// The event a verdict defaults to, per *General rules* in review-comment.md; `None` for a verdict
/// word the table does not name.
fn default_event(verdict: &str) -> Option<&'static str> {
    let v = verdict.trim().to_uppercase().replace('_', " ");
    // Earlier drafts used NEEDS DISCUSSION for the COMMENT verdict.
    [("APPROVE", "APPROVE"), ("REQUEST CHANGES", "REQUEST_CHANGES"), ("COMMENT", "COMMENT"), ("CLOSE", "COMMENT"), ("NEEDS DISCUSSION", "COMMENT")]
        .into_iter()
        .find(|(word, _)| v.starts_with(word))
        .map(|(_, event)| event)
}

/// A `path:line` written in prose, the path as written.
static CITED_LINE: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"([\w./-]+):(\d+)").unwrap());
/// A link's target, which cites a line as evidence and names no finding.
static LINK_TARGET: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\]\([^)]*\)").unwrap());

/// The shape a pull-request review draft owes post-review.sh and the forge, where `Event:` names a
/// review: line 1 is the `# ` title, the event is the verdict's default, and the Body names no
/// anchored finding's `path:line` outside a link target, which posts the finding twice. An issue
/// or a reply draft is left alone.
fn review_shape(name: &str, text: &str) -> Vec<Hit> {
    let header: Vec<&str> = text.lines().take_while(|l| !l.starts_with("## ")).collect();
    let field = |key: &str| header.iter().find_map(|l| l.strip_prefix(key)).map(str::trim);
    let event = field("Event:").and_then(|e| e.split_whitespace().next()).unwrap_or("").to_uppercase();
    if !["APPROVE", "REQUEST_CHANGES", "COMMENT"].contains(&event.as_str()) {
        return Vec::new();
    }
    let mut hits = Vec::new();
    let mut hit = |line: usize, what: String| hits.push(Hit { file: name.to_string(), line, what });
    // A project delta may name its own title, `# PR [#<n>](<url>): <title>` for one; the header
    // post-review.sh reads sits under whichever line 1 holds.
    if !text.starts_with("# ") {
        hit(1, "line 1 is not the draft's # title, which post-review.sh reads the header under".into());
    }
    if let Some(default) = field("Verdict:").and_then(default_event) {
        // A lighter event is the user's call, per review-comment.md; a heavier one is the stale default.
        if event != default && event != "COMMENT" {
            let line = header.iter().position(|l| l.starts_with("Event:")).unwrap_or(0) + 1;
            hit(line, format!("Event: {event} under a verdict whose default is {default}"));
        }
    }
    let anchor = Regex::new(r"^## (\S+):(\d+)(?:-(\d+))?( |$)").unwrap();
    let anchors: Vec<(String, usize, usize)> = text
        .lines()
        .filter_map(|l| anchor.captures(l))
        .map(|c| {
            let start: usize = c[2].parse().unwrap_or(0);
            let end = c.get(3).and_then(|m| m.as_str().parse().ok()).unwrap_or(start);
            (c[1].to_string(), start, end)
        })
        .collect();
    // A security fix's Nits fold is Body prose, so its bullets are read like the Body's own.
    let (mut in_body, mut details, mut nits) = (false, 0i32, false);
    for (line, content) in prose_lines(text) {
        if content.starts_with("## ") {
            in_body = content.trim_end() == "## Body";
            continue;
        }
        if in_body && details == 0 && content.starts_with("<details><summary>Nits (") {
            nits = true;
            continue;
        }
        if nits && content.trim() == "</details>" {
            nits = false;
            continue;
        }
        details = (details + content.matches("<details").count() as i32 - content.matches("</details").count() as i32).max(0);
        if !in_body || details > 0 {
            continue;
        }
        let prose = LINK_TARGET.replace_all(&content, "]");
        for c in CITED_LINE.captures_iter(&prose) {
            let (cited, n): (&str, usize) = (&c[1], c[2].parse().unwrap_or(0));
            let named = anchors.iter().find(|(path, start, end)| {
                let same = path == cited || path.ends_with(&format!("/{cited}")) || cited.ends_with(&format!("/{path}"));
                same && (*start..=*end).contains(&n)
            });
            if let Some((path, start, _)) = named {
                hit(line, format!("Body names the anchored finding at {path}:{start}"));
                break;
            }
        }
    }
    hits
}

/// The lines `round assemble` writes into a review draft, missing: its `Status:` line, its
/// `### Finders and judges` section where the round ran finders or judges, a finding's judges' fold,
/// a model a CONFIRMED or PLAUSIBLE fold names without the check it ran, `(<how>)`, and a Nits fold
/// whose count is not the number of sections marked `Not posted: in the Nits fold.`
fn mechanical_parts(name: &str, text: &str, records: bool) -> Vec<Hit> {
    static SECTION: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^## (SKIP )?\S+:\d+(-\d+)?( |$)").unwrap());
    static HOW: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\S \([^()]+\)$").unwrap());
    let header: Vec<&str> = text.lines().take_while(|l| !l.starts_with("## ") && !l.starts_with("### ")).collect();
    let event = header.iter().find_map(|l| l.strip_prefix("Event:")).and_then(|e| e.split_whitespace().next()).unwrap_or("");
    if !["APPROVE", "REQUEST_CHANGES", "COMMENT"].contains(&event) {
        return Vec::new();
    }
    let mut hits = Vec::new();
    let mut hit = |line: usize, what: String| hits.push(Hit { file: name.to_string(), line, what });
    if !header.iter().any(|l| l.starts_with("Status:")) {
        hit(1, "draft header without its Status: line; round assemble writes it".into());
    }
    let lines = prose_lines(text);
    match lines.iter().position(|(_, l)| l.trim_end() == "### Finders and judges") {
        None if records => hit(1, "no ### Finders and judges section; round assemble writes it".into()),
        Some(k) if !lines[k + 1..].iter().take_while(|(_, l)| !l.starts_with("## ") && !l.starts_with("### ")).any(|(_, l)| l.starts_with('|')) => {
            hit(lines[k].0, "### Finders and judges without its tables; round assemble writes them".into())
        }
        _ => {}
    }
    let (mut marked, mut fold) = (0, None);
    for (k, (line, content)) in lines.iter().enumerate() {
        if content.trim() == "Not posted: in the Nits fold." {
            marked += 1;
        }
        if let Some(rest) = content.strip_prefix("<details><summary>Nits (") {
            fold = Some((*line, rest.split(')').next().and_then(|n| n.parse::<usize>().ok()).unwrap_or(0)));
        }
        if SECTION.is_match(content) {
            let first = lines[k + 1..].iter().take_while(|(_, l)| !l.starts_with("## ")).find(|(_, l)| !l.trim().is_empty());
            if !first.is_some_and(|(_, l)| l.starts_with("> <details><summary>")) {
                hit(*line, "finding without its judges' fold; round assemble writes it".into());
            }
        }
        let Some(summary) = content.strip_prefix("> <details><summary>").and_then(|s| s.split("</summary>").next()) else { continue };
        for part in summary.split(" · ") {
            let Some(models) = part.strip_prefix("CONFIRMED: ").or_else(|| part.strip_prefix("PLAUSIBLE: ")) else { continue };
            for model in models.split(", ").filter(|m| !HOW.is_match(m)) {
                hit(*line, format!("the fold names {model} without the check it ran, (<how>); round assemble writes it"));
            }
        }
    }
    match fold {
        None if marked > 0 => hit(1, format!("{marked} sections say in the Nits fold and the Body has none; round assemble writes it")),
        Some((line, n)) if n != marked => hit(line, format!("Nits ({n}) over {marked} sections that say in the Nits fold; round assemble writes it")),
        _ => {}
    }
    hits
}

/// On a security fix, launch.json's `critical_path`, a section posting a Nit inline that rows.json
/// ships CONFIRMED: every such Nit goes in the Body's Nits fold, and `round assemble` never moves
/// one, since that rewrites the drafter's header.
fn inline_nits(round: &Path, name: &str, text: &str) -> Vec<Hit> {
    static NIT: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"^## (\S+):(\d+)(?:-(\d+))?\s.*·\s*Nit\b").unwrap());
    let json = |f: &str| fs::read_to_string(round.join(f)).ok().and_then(|s| serde_json::from_str::<serde_json::Value>(&s).ok()).unwrap_or_default();
    if json("launch.json")["args"]["critical_path"].as_bool() != Some(true) {
        return Vec::new();
    }
    let rows = json("rows.json");
    let confirmed: Vec<(&str, u64)> = rows
        .as_array()
        .into_iter()
        .flatten()
        .filter(|r| r["band"] == "Nit" && r["state"] == "CONFIRMED")
        .filter_map(|r| Some((r["file"].as_str()?, r["line"].as_u64()?)))
        .collect();
    let mut hits = Vec::new();
    for (line, content) in prose_lines(text) {
        let Some(c) = NIT.captures(&content) else { continue };
        let start: u64 = c[2].parse().unwrap_or(0);
        let end: u64 = c.get(3).and_then(|e| e.as_str().parse().ok()).unwrap_or(start);
        if confirmed.iter().any(|(f, l)| *f == &c[1] && (start..=end).contains(l)) {
            hits.push(Hit { file: name.to_string(), line, what: "a confirmed Nit posted inline on a security fix; SKIP it and write 'Not posted: in the Nits fold.' under it, and round assemble folds it".into() });
        }
    }
    hits
}

/// Review state in the overview, which explains the subject and never the round: a verdict line or
/// word, and a commit sha, a word of seven to forty hex digits holding a digit and a letter.
fn overview_state(text: &str) -> Vec<Hit> {
    static VERDICT: LazyLock<Regex> =
        LazyLock::new(|| Regex::new(r"(?i)^verdict:|\brequest(ed)? changes\b|\bapproved?\b").unwrap());
    static SHA: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\b[0-9a-f]{7,40}\b").unwrap());
    // A link pins the head sha by rule, so its target is never review state: only the visible text is read.
    static TARGET: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"\]\([^)\s]*\)|https?://\S+").unwrap());
    let mut hits = Vec::new();
    for (line, content) in prose_lines(text) {
        if VERDICT.is_match(&content) {
            hits.push(Hit { file: "overview.md".into(), line, what: "review state in the overview: a verdict".into() });
        }
        let visible = TARGET.replace_all(&content, "");
        let sha = SHA.find_iter(&visible).any(|m| {
            let w = m.as_str();
            w.bytes().any(|b| b.is_ascii_digit()) && w.bytes().any(|b| b.is_ascii_alphabetic())
        });
        if sha {
            hits.push(Hit { file: "overview.md".into(), line, what: "review state in the overview: a sha".into() });
        }
    }
    hits
}

/// The overview's `## TLDR` section, which the skeleton in review/overview.md opens on: a reader
/// who stops there has the whole answer, and a writer sizing the file to a short change drops it.
fn overview_tldr(text: &str) -> Vec<Hit> {
    if prose_lines(text).iter().any(|(_, l)| l.trim_end() == "## TLDR") {
        return Vec::new();
    }
    vec![Hit { file: "overview.md".into(), line: 1, what: "overview without its ## TLDR section".into() }]
}

/// Every whole-word hit of a name in `list` over the round's draft, claims.md, candidates/ and
/// verdicts/: a private repository name reaches a public artifact through the target's own body,
/// and nothing between the finder and the commit reads the round against the list otherwise.
fn private_names(round: &Path, list: &str) -> Result<Vec<Hit>, String> {
    let names: Vec<String> = fs::read_to_string(list)
        .map_err(|e| format!("{list}: {e}"))?
        .lines()
        .map(str::trim)
        .filter(|l| !l.is_empty())
        .map(String::from)
        .collect();
    let mut hits = Vec::new();
    for f in record_files(round) {
        let text = fs::read_to_string(&f).unwrap_or_default();
        let short = short_name(round, &f);
        for (i, line) in text.lines().enumerate() {
            for name in &names {
                let re = Regex::new(&format!(r"(?i)(^|[^A-Za-z0-9_-]){}([^A-Za-z0-9_-]|$)", regex::escape(name))).unwrap();
                if re.is_match(line) {
                    hits.push(Hit { file: short.clone(), line: i + 1, what: format!("private name: {name}") });
                }
            }
        }
    }
    Ok(hits)
}

/// A local path a verifier quoted from its own command line: a home directory, the scratch
/// directory, a worktree. The reviewed repo's own paths are relative and never match.
/// A `#<number>` with nothing before it but a space, a bracket's opening or punctuation: GitHub
/// links it to the repository the file renders in, the workspace, never the target.
static BARE_REF: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"(^|[\s(,;:])#\d+\b").unwrap());
static CODE_SPAN: LazyLock<Regex> = LazyLock::new(|| Regex::new(r"`[^`]*`|\[[^\]]*\]\([^)]*\)").unwrap());

/// Every bare `#<number>` in prose, outside fences, code spans and links.
fn bare_refs(name: &str, text: &str) -> Vec<Hit> {
    prose_lines(text)
        .into_iter()
        .filter(|(_, content)| BARE_REF.is_match(&CODE_SPAN.replace_all(content, "")))
        .map(|(line, _)| Hit {
            file: name.to_string(),
            line,
            what: "bare #<number>: it links to the repository the file renders in; write <owner>/<repo>#<number> or a link".to_string(),
        })
        .collect()
}

/// A bullet saying a defect is older than the branch, and what accounts for one: its issue draft,
/// its issue, the pull request fixing it, a disclosure, or the word that none was found.
static OLDER_DEFECT: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)older than the branch|predates? the (branch|diff|change)|pre-existing|no issue draft").unwrap()
});
static ACCOUNTED: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(?i)\bnone\b|disclosure|issue\.md|/issues/\d+|/pull/\d+|[\w-]+/[\w-]+#\d+").unwrap()
});

/// Every bullet of `claims.md` naming an older defect that nothing accounts for. What sits above
/// `## Completeness` is `round assemble`'s, the judges' own words that review.md keeps as written, so
/// only the master's lines from that heading on are read; a file without the heading is read whole.
fn older_defects(text: &str) -> Vec<Hit> {
    let lines = prose_lines(text);
    let from = lines.iter().position(|(_, c)| c.trim_end() == "## Completeness").unwrap_or(0);
    lines
        .into_iter()
        .skip(from)
        .filter(|(_, c)| c.starts_with("- ") && OLDER_DEFECT.is_match(c) && !ACCOUNTED.is_match(c))
        .map(|(line, _)| Hit {
            file: "claims.md".to_string(),
            line,
            what: "a defect older than the branch with no issue: draft issue.md, or link the pull request fixing it".to_string(),
        })
        .collect()
}

static LOCAL_PATH: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"(^|[^A-Za-z0-9_./-])((/home/|/Users/|/root/|/tmp/claude|(/[^\s"'`)]*)?/\.worktrees/)[^\s"'`)]*)"#).unwrap()
});

/// Every absolute path outside the reviewed repo over the round's record and the overview.
fn absolute_paths(round: &Path, overview: &Path) -> Vec<Hit> {
    let mut files = record_files(round);
    if overview.is_file() {
        files.push(overview.to_path_buf());
    }
    let mut hits = Vec::new();
    for f in files {
        let text = fs::read_to_string(&f).unwrap_or_default();
        let short = short_name(round, &f);
        for (i, line) in text.lines().enumerate() {
            if let Some(m) = LOCAL_PATH.captures(line) {
                let path: String = m[2].chars().take(60).collect();
                hits.push(Hit { file: short.clone(), line: i + 1, what: format!("absolute path: {path}") });
            }
        }
    }
    hits
}

/// The file's name relative to the round, for the table.
fn short_name(round: &Path, f: &Path) -> String {
    f.strip_prefix(round)
        .map(|p| p.to_string_lossy().into_owned())
        .unwrap_or_else(|_| f.to_string_lossy().into_owned())
}

/// The round's record: the draft, `claims.md`, `findings.md`, `candidates/` and `verdicts/`.
fn record_files(round: &Path) -> Vec<std::path::PathBuf> {
    let mut files: Vec<std::path::PathBuf> = Vec::new();
    if let Ok(entries) = fs::read_dir(round) {
        for e in entries.flatten() {
            let p = e.path();
            let name = e.file_name().to_string_lossy().into_owned();
            if p.is_file() && (name.starts_with("comment_") || name == "claims.md" || name == "findings.md") {
                files.push(p);
            } else if p.is_dir() && (name == "candidates" || name == "verdicts" || name == "tests") {
                if let Ok(inner) = fs::read_dir(&p) {
                    files.extend(inner.flatten().map(|f| f.path()).filter(|f| f.is_file()));
                }
            }
        }
    }
    files.sort();
    files
}

#[cfg(test)]
mod tests {
    use super::super::testutil::tmp;
    use super::*;

    #[test]
    fn a_bare_number_reference_is_a_hit_and_a_qualified_or_linked_one_is_not() {
        let round = round_with("check-bare", "# Review: [#160](https://github.com/o/r/pull/160)\nStatus: open\nEvent: COMMENT\n\n## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning\n\n> <details><summary>Warning · CONFIRMED: Opus 5.5 (read)</summary>\n> </details>\n\nPR #160's bound, posted where it resolves.\n", "# S\n\n[Issue #159](https://x) and o/r#12 and `#9`.\n\n## TLDR\n");
        fs::write(round.join("claims.md"), "# Claims: #160 round 1\n").unwrap();
        let code = check_cmd(&[round.display().to_string()]);
        assert_eq!(code, 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        assert!(table.contains("claims.md") && table.contains("bare #<number>"), "{table}");
        assert!(!table.contains("comment_x.md") && !table.contains("overview.md"), "a draft, a link, a qualified or a code-span number is not a hit: {table}");
    }

    #[test]
    fn an_older_defect_with_nothing_accounting_for_it_is_a_hit() {
        let what: Vec<_> = older_defects(
            "- Found while judging, older than the branch: a repr overflows. No issue draft was written.\n\
             - Pre-existing defects: none.\n\
             - Predates the diff, drafted in [`issue.md`](issue.md).\n\
             - Pre-existing, fixed by [the fix](https://x/pull/12).\n\
             - Candidate 1 predates the branch, so it goes to the disclosure path.\n\
             | 1 | CONFIRMED | Warning | a table row predates the branch |\n",
        )
        .into_iter()
        .map(|h| h.line)
        .collect();
        assert_eq!(what, vec![1]);
    }

    #[test]
    fn an_older_defect_in_the_tool_s_rows_above_completeness_is_not_a_hit_and_one_below_it_is() {
        let what: Vec<_> = older_defects(
            "## Findings\n\n\
             - Check: Render it at the head and the merge base; the same output marks it pre-existing.\n\
             \n## Completeness\n\n\
             - A cached closer predates the branch.\n",
        )
        .into_iter()
        .map(|h| h.line)
        .collect();
        assert_eq!(what, vec![7]);
    }

    #[test]
    fn a_posted_link_after_the_band_tag_keeps_the_tag_and_a_posted_header_without_one_is_a_hit() {
        let tagged = check_text("comment_x.md", "## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning [posted](https://x/pull/1#discussion_r1)\nFine.\n", true);
        assert!(!tagged.iter().any(|h| h.what.contains("band tag")), "a tag before [posted] still counts");
        let untagged = check_text("comment_x.md", "## pkg/a.go:10 [gh](https://x/a.go#L10) [posted](https://x/pull/1#discussion_r1)\nFine.\n", true);
        assert!(untagged.iter().any(|h| h.what.contains("band tag")), "no tag at all is still a hit");
    }

    #[test]
    fn a_private_name_in_a_candidate_is_a_hit() {
        let round = round_with("check-private", "# Review\n\n## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning\nFine.\n", "# S\n\nOk.\n\n## TLDR\n");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::write(round.join("candidates").join("find-1.json"), "{\"summary\": \"tracked in acme/secret-fixes#12\"}\n").unwrap();
        let list = round.join("names.txt");
        fs::write(&list, "secret-fixes\nacme/secret-fixes\n").unwrap();
        let code = check_cmd(&[round.display().to_string(), "--private".into(), list.display().to_string()]);
        assert_eq!(code, 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        assert!(table.contains("private name: secret-fixes"), "{table}");
    }

    #[test]
    fn an_absolute_path_in_the_record_is_a_hit_and_a_repo_path_is_not() {
        let round = round_with("check-abs", "# Review\n\n## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning\nRun `go test ./pkg` from the clone.\n", "# S\n\nOk.\n\n## TLDR\n");
        fs::create_dir_all(round.join("verdicts")).unwrap();
        fs::write(round.join("verdicts").join("judge-1.json"), "{\"evidence\": \"grep -n Foo /home/someone/work/.worktrees/repo-1/pkg/a.go: 12\"}\n").unwrap();
        fs::write(round.join("claims.md"), "| 1 | CONFIRMED | Warning | pkg/a.go:10 | grep -n Foo pkg/a.go | 12 | | hot |\n").unwrap();
        let code = check_cmd(&[round.display().to_string()]);
        assert_eq!(code, 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        assert!(table.contains("verdicts/judge-1.json") && table.contains("absolute path: /home/someone/work/.worktrees/repo-1/pkg/a.go"), "{table}");
        assert!(!table.contains("claims.md"), "a relative path is not a hit: {table}");
    }

    #[test]
    fn a_scratch_path_in_a_test_artifact_is_a_hit_and_a_repro_path_is_not() {
        let round = round_with("check-tests", "# Review\n\n## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning\nFine.\n", "# S\n\nOk.\n\n## TLDR\n");
        fs::create_dir_all(round.join("tests")).unwrap();
        fs::write(round.join("tests").join("judge-1-x.patch"), "--- a/pkg/a.go\n+++ /tmp/claude-1/s/work/judge-1/pkg/a.go\n").unwrap();
        fs::write(round.join("tests").join("find-2-y.sh"), "go build -o /tmp/gnopreview .\n").unwrap();
        assert_eq!(check_cmd(&[round.display().to_string()]), 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        assert!(table.contains("tests/judge-1-x.patch | 2 | absolute path: /tmp/claude-1/s"), "{table}");
        assert!(!table.contains("find-2-y.sh"), "a repro's own /tmp output is not a hit: {table}");
    }

    fn round_with(name: &str, draft: &str, overview: &str) -> std::path::PathBuf {
        let slug = tmp(name);
        let round = slug.join("1-abc");
        fs::create_dir_all(&round).unwrap();
        fs::write(round.join("comment_x.md"), draft).unwrap();
        fs::write(slug.join("overview.md"), overview).unwrap();
        round
    }

    #[test]
    fn a_clean_draft_has_no_hits() {
        let round = round_with(
            "check-clean",
            "# Review: [#1](https://x/pull/1)\nStatus: open\nEvent: COMMENT\nVerdict: COMMENT, the clamp.\n\n## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning\n> <details><summary>Warning · CONFIRMED: Opus 5.5 (e2e)</summary>\n> </details>\n\nThe clamp is missing.\n\n```go\n// a — dash in code is fine?\n```\n",
            "# Subject\n\nWhat it is for.\n\n## TLDR\n",
        );
        assert_eq!(check_cmd(&[round.display().to_string()]), 0);
        assert_eq!(
            fs::read_to_string(round.join("check.md"))
                .unwrap()
                .lines()
                .count(),
            2
        );
    }

    #[test]
    fn dashes_questions_missing_links_and_pointers_are_hits() {
        let round = round_with(
            "check-dirty",
            "# Review\n\n## SKIP pkg/a.go:10\nIs the clamp missing?\nFull review: elsewhere\n\n## pkg/b.go:4-6 [gh](https://x)\nSee below — the guard.\n",
            "# Subject\n\nAs mentioned, the tree — see above.\n\n## TLDR\n",
        );
        assert_eq!(check_cmd(&[round.display().to_string()]), 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        for what in [
            "finding header without its [gh] link",
            "a visible sentence ending in a question",
            "a Full review: line",
            "em-dash",
            "points at the page: \"see below\"",
            "points at the page: \"as mentioned\"",
            "points at the page: \"see above\"",
            "finding header without its band tag",
        ] {
            assert!(table.contains(what), "{what} missing in\n{table}");
        }
        assert!(table.contains("| overview.md | 3 |"), "{table}");
    }

    #[test]
    fn a_bullet_above_the_first_section_is_a_hit_and_one_under_body_is_not() {
        let header = check_text("comment_x.md", "# Review\nEvent: COMMENT\n- [`f`](https://x) can overflow.\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nThe clamp is missing.\n", true);
        assert_eq!(header.iter().map(|h| (h.line, h.what.as_str())).collect::<Vec<_>>(), vec![(3, "a bullet above the first section, which never posts; it goes under ## Body")]);
        let body = check_text("comment_x.md", "# Review\nEvent: COMMENT\n\n## Body\n- [`f`](https://x) can overflow.\n", true);
        assert!(body.is_empty(), "{:?}", body.iter().map(|h| &h.what).collect::<Vec<_>>());
    }

    #[test]
    fn a_numbered_body_list_is_bullets_and_a_one_line_fold_closes() {
        let numbered = check_text("comment_x.md", "# Review\n\n## Body\nOne sentence.\n1. [f](https://x) is dead.\n2. [g](https://x) is dead.\n", true);
        assert!(numbered.is_empty(), "{:?}", numbered.iter().map(|h| &h.what).collect::<Vec<_>>());
        let folded = check_text("comment_x.md", "# Review\n\n## Body\n<details><summary>s</summary>x</details>\nFirst.\nSecond.\n", true);
        assert_eq!(folded.iter().map(|h| (h.line, h.what.as_str())).collect::<Vec<_>>(), vec![(6, "a second Body line outside a bullet")]);
    }

    #[test]
    fn a_second_plain_body_line_and_an_unlinked_bullet_are_hits() {
        let hits = check_text(
            "comment_x.md",
            "# Review\n\n## Body\nOne true sentence.\n- [`f`](https://x) is never called.\n- `g` is dead.\nComment-only in Go: `pipe.go` changes no statement.\n\n<details>\n<summary>Sweep</summary>\nprose in details\n</details>\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nThe clamp is missing.\n",
            true,
        );
        let what: Vec<_> = hits.iter().map(|h| (h.line, h.what.as_str())).collect();
        assert_eq!(what, vec![(6, "Body bullet without its own link"), (7, "a second Body line outside a bullet")]);
    }

    #[test]
    fn a_missing_event_ci_words_and_overview_state_are_hits() {
        let round = round_with(
            "check-state",
            "# Review\nVerdict: CI is red.\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nMerged with develop the job fails; rebase onto it.\n\n<details><summary>repro</summary>\n\nthe CI log\n</details>\n\n## SKIP pkg/b.go:4 [gh](https://x) \u{b7} Nit\nA flaky test.\n",
            "# Subject\n\nVerdict: approve at 3f680fa12.\n\n## TLDR\n",
        );
        assert_eq!(check_cmd(&[round.display().to_string()]), 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        for what in [
            "| comment_x.md | 1 | draft header without its Event: line |",
            "| comment_x.md | 5 | posted text names CI, a flake or a rebase |",
            "| overview.md | 3 | review state in the overview: a verdict |",
            "| overview.md | 3 | review state in the overview: a sha |",
        ] {
            assert!(table.contains(what), "{what} missing in\n{table}");
        }
        assert_eq!(table.matches("names CI").count(), 1, "the header, the fold and the SKIP section never count: {table}");
    }

    #[test]
    fn a_sha_inside_a_link_target_is_not_overview_state() {
        let hits = overview_state(
            "# Subject\n\nThe [cap](https://github.com/o/r/blob/3f680fa12/a.go#L19) bounds one expression.\nPinned at <https://github.com/o/r/tree/3f680fa12/dir>.\nReviewed at 3f680fa12.\n",
        );
        let what: Vec<_> = hits.iter().map(|h| (h.line, h.what.as_str())).collect();
        assert_eq!(what, vec![(5, "review state in the overview: a sha")]);
    }

    #[test]
    fn an_overview_without_its_tldr_is_a_hit() {
        let round = round_with("check-tldr", "# Review\nEvent: COMMENT\n\n## pkg/a.go:10 [gh](https://x/a.go#L10) \u{b7} Warning\nThe clamp is missing.\n", "# Subject\n\n## What it is for\nIt caches.\n");
        assert_eq!(check_cmd(&[round.display().to_string()]), 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        assert!(table.contains("| overview.md | 1 | overview without its ## TLDR section |"), "{table}");
    }

    #[test]
    fn comment_and_its_legacy_verdict_have_the_same_event() {
        assert_eq!(default_event("COMMENT. One follow-up."), Some("COMMENT"));
        assert_eq!(default_event("NEEDS DISCUSSION. One follow-up."), Some("COMMENT"));
    }

    #[test]
    fn a_review_draft_without_its_title_its_default_event_or_a_body_clear_of_anchors_is_a_hit() {
        let draft = "Event: APPROVE\nVerdict: REQUEST CHANGES, the clamp.\n\n## Body\n- The clamp at `a.go:12` is missing, per [the guard](https://github.com/o/r/blob/abc1234/pkg/b.go#L4).\n- [`h`](https://x) is dead.\n\n<details><summary>repro</summary>\npkg/a.go:10 in the log\n</details>\n\n## pkg/a.go:10-14 [gh](https://x) \u{b7} Warning\nThe clamp is missing.\n\n## pkg/b.go:4 [gh](https://x) \u{b7} Nit\nThe guard is dead.\n";
        let what: Vec<_> = review_shape("comment_x.md", draft).into_iter().map(|h| (h.line, h.what)).collect();
        assert_eq!(
            what,
            vec![
                (1, "line 1 is not the draft's # title, which post-review.sh reads the header under".to_string()),
                (1, "Event: APPROVE under a verdict whose default is REQUEST_CHANGES".to_string()),
                (5, "Body names the anchored finding at pkg/a.go:10".to_string()),
            ]
        );
        let clean = "# PR [#1](https://x/pull/1): a title\nEvent: REQUEST_CHANGES\nVerdict: REQUEST CHANGES: the clamp.\n\n## Body\n- [`h`](https://github.com/o/r/blob/abc1234/pkg/a.go#L10) calls it, and `pkg/a.go:20` is dead.\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nThe clamp is missing.\n";
        assert!(review_shape("comment_x.md", clean).is_empty(), "a delta's own title, a link target and a line outside every anchor are not hits");
        let lighter = "# Review: x\nEvent: COMMENT\nVerdict: APPROVE, nothing open.\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Nit\nOdd.\n";
        assert!(review_shape("comment_x.md", lighter).is_empty(), "a lighter event is the user's call");
        let nits = "# Review: x\nEvent: COMMENT\nVerdict: COMMENT: odd.\n\n## Body\n\n<details><summary>Nits (1)</summary>\n\n- `pkg/a.go:10` is odd.\n\n</details>\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nOdd.\n";
        let what: Vec<_> = review_shape("comment_x.md", nits).into_iter().map(|h| (h.line, h.what)).collect();
        assert_eq!(what, vec![(9, "Body names the anchored finding at pkg/a.go:10".to_string())], "the Nits fold is read as the Body");
        let issue = "# Site review: x\n\nTarget: o/r\nEvent: ISSUE\n\n## Body\nSee pkg/a.go:10.\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nOdd.\n";
        assert!(review_shape("comment_x.md", issue).is_empty(), "an issue draft keeps its own title");
    }

    #[test]
    fn a_fold_naming_a_model_without_its_check_is_a_hit() {
        let draft = "# Review: x\nStatus: open\nEvent: COMMENT\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\n\n> <details><summary>Warning - Related · CONFIRMED: Opus 5.5 (e2e), Mistral Large 4 · PLAUSIBLE: GPT-6.2 Sol · Settled by Opus 5.5 (read): CONFIRMED</summary>\n>\n> - Opus 5.5 (e2e): it fails.\n>\n> </details>\n\nOdd.\n";
        let what: Vec<_> = mechanical_parts("comment_x.md", draft, false).into_iter().map(|h| (h.line, h.what)).collect();
        assert_eq!(
            what,
            vec![
                (7, "the fold names Mistral Large 4 without the check it ran, (<how>); round assemble writes it".to_string()),
                (7, "the fold names GPT-6.2 Sol without the check it ran, (<how>); round assemble writes it".to_string()),
            ]
        );
        let named = draft.replace("Mistral Large 4 ·", "Mistral Large 4 (unit test) ·").replace("GPT-6.2 Sol ·", "GPT-6.2 Sol (read) ·");
        assert!(mechanical_parts("comment_x.md", &named, false).is_empty(), "every model with its check");
    }

    #[test]
    fn a_draft_missing_its_status_summary_fold_or_nits_fold_is_a_hit() {
        let draft = "# Review: x\nEvent: COMMENT\n\n## Body\n\nSummary.\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\n\nOdd.\n\n## SKIP pkg/b.go:4 [gh](https://x) \u{b7} Nit\n\n> <details><summary>Nit · CONFIRMED: Opus 5.5 (read)</summary>\n> </details>\n\nOdd.\n\nNot posted: in the Nits fold.\n";
        let what: Vec<_> = mechanical_parts("comment_x.md", draft, true).into_iter().map(|h| (h.line, h.what)).collect();
        assert_eq!(
            what,
            vec![
                (1, "draft header without its Status: line; round assemble writes it".to_string()),
                (1, "no ### Finders and judges section; round assemble writes it".to_string()),
                (8, "finding without its judges' fold; round assemble writes it".to_string()),
                (1, "1 sections say in the Nits fold and the Body has none; round assemble writes it".to_string()),
            ]
        );
        let counted = draft.replace("Summary.\n", "Summary.\n\n<details><summary>Nits (2)</summary>\n\n- [`b.go:4`](https://x) is odd.\n\n</details>\n");
        assert!(mechanical_parts("comment_x.md", &counted, false).iter().any(|h| h.what.starts_with("Nits (2) over 1 sections")));
        let issue = "# Site review: x\nTarget: o/r\nEvent: ISSUE\n\n## pkg/a.go:10 [gh](https://x) \u{b7} Warning\nOdd.\n";
        assert!(mechanical_parts("comment_x.md", issue, true).is_empty(), "an issue draft is left alone");
    }

    #[test]
    fn a_finders_and_judges_heading_without_its_tables_is_a_hit() {
        let draft = "# Review: x\nStatus: open\nEvent: COMMENT\n\n### Finders and judges\n\n**Round 1, at abc**\n\n## Body\n\nSummary.\n";
        let what: Vec<_> = mechanical_parts("comment_x.md", draft, true).into_iter().map(|h| (h.line, h.what)).collect();
        assert_eq!(what, vec![(5, "### Finders and judges without its tables; round assemble writes them".to_string())]);
        let tabled = draft.replace("**\n\n## Body", "**\n\n| Judge | Result |\n| --- | --- |\n| Opus 5.5 | [1 confirmed](verdicts/j.json) |\n\n## Body");
        assert!(mechanical_parts("comment_x.md", &tabled, true).is_empty());
    }

    #[test]
    fn a_confirmed_nit_posted_inline_on_a_security_fix_is_a_hit() {
        let round = tmp("check-inline-nit");
        fs::write(round.join("launch.json"), r#"{"args": {"critical_path": true}}"#).unwrap();
        fs::write(round.join("rows.json"), r#"[{"file": "pkg/a.go", "line": 20, "band": "Nit", "state": "CONFIRMED"}, {"file": "pkg/a.go", "line": 30, "band": "Nit", "state": "PLAUSIBLE"}]"#).unwrap();
        let draft = "# Review: x\n\n## pkg/a.go:20 [gh](https://x) · Nit\n\nOdd.\n\n## pkg/a.go:30 [gh](https://x) · Nit\n\n## SKIP pkg/a.go:20 [gh](https://x) · Nit\n";
        let what: Vec<_> = inline_nits(&round, "comment_x.md", draft).into_iter().map(|h| h.line).collect();
        assert_eq!(what, vec![3]);
        fs::write(round.join("launch.json"), r#"{"args": {}}"#).unwrap();
        assert!(inline_nits(&round, "comment_x.md", draft).is_empty(), "only a security fix folds its Nits");
    }

    #[test]
    fn a_round_without_a_draft_still_checks_its_record() {
        let slug = tmp("check-own-pr");
        let round = slug.join("1-abc");
        fs::create_dir_all(round.join("candidates")).unwrap();
        fs::write(round.join("findings.md"), "## pkg/a.go:10 \u{b7} Warning\nThe clamp is missing.\n").unwrap();
        fs::write(round.join("candidates").join("find-1.json"), "{\"summary\": \"tracked in acme/secret-fixes#12\"}\n").unwrap();
        let list = slug.join("names.txt");
        fs::write(&list, "secret-fixes\n").unwrap();
        assert_eq!(check_cmd(&[round.display().to_string(), "--private".into(), list.display().to_string()]), 1);
        let table = fs::read_to_string(round.join("check.md")).unwrap();
        assert!(table.contains("| candidates/find-1.json | 1 | private name: secret-fixes |"), "{table}");
    }

    #[test]
    fn a_directory_with_neither_draft_nor_record_is_an_error() {
        let round = tmp("check-empty");
        assert_eq!(check_cmd(&[round.display().to_string()]), 2);
    }
}
