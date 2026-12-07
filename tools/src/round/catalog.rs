// NOT AUDITED — AI-generated tooling. Review before executing in any privileged context.
//! A project's review catalog, read as data, and `round sections`: the catalog's sections a diff
//! touches, each with its files and its lines, what breaks there.
//!
//! The format, a section's paths and then one line per thing that breaks there, an indented line
//! continuing the one above:
//!
//! ```text
//! ## <Section name>
//! Paths: `glob`, `glob`
//! - <what breaks here, in one line>
//!
//! ## Excluded
//! Paths: `glob`, `glob`
//! Reason: <why no finder reads them>
//! ```
//!
//! Sections run highest stakes first, and `## Excluded`, when present, is the last one: a file
//! it owns that no other section owns is listed as excluded, never as unmapped, and gets no line.
//! Text before the first section, and any other line, is prose and is skipped.
use super::risk::{hunks, kind_of, numstat};
use super::{Kind, USAGE};
use regex::Regex;
use serde_json::{json, Value};
use std::fs;

/// One section: the paths it owns and its lines.
#[derive(Debug, Clone)]
pub struct Section {
    pub name: String,
    pub globs: Vec<String>,
    /// Why the `## Excluded` section's files get no finder.
    pub reason: String,
    /// What breaks in the section, one line each.
    pub lines: Vec<String>,
    matchers: Vec<Regex>,
}

/// The name of the final section whose files no finder reads.
pub const EXCLUDED: &str = "Excluded";

impl Section {
    /// Whether this is the `## Excluded` section.
    pub fn excluded(&self) -> bool {
        self.name == EXCLUDED
    }

    /// Whether a repository path falls under one of the section's globs.
    pub fn owns(&self, path: &str) -> bool {
        self.matchers.iter().any(|m| m.is_match(path))
    }
}

/// A glob as an anchored regex: `**` crosses directories, `**/` matches none or several, `*` and
/// `?` stay inside one segment, `{a,b}` is either, and a glob ending in `/` owns its whole tree.
pub fn glob_regex(glob: &str) -> Result<Regex, String> {
    let glob = glob.trim().trim_start_matches("./");
    let glob = if glob.ends_with('/') { format!("{glob}**") } else { glob.to_string() };
    let chars: Vec<char> = glob.chars().collect();
    let mut out = String::from("^");
    let mut i = 0;
    let mut in_brace = false;
    while i < chars.len() {
        match chars[i] {
            '*' if chars.get(i + 1) == Some(&'*') => {
                if chars.get(i + 2) == Some(&'/') {
                    out.push_str("(?:.*/)?");
                    i += 1;
                } else {
                    out.push_str(".*");
                }
                i += 1;
            }
            '*' => out.push_str("[^/]*"),
            '?' => out.push_str("[^/]"),
            '{' if !in_brace => {
                in_brace = true;
                out.push_str("(?:");
            }
            '}' if in_brace => {
                in_brace = false;
                out.push(')');
            }
            ',' if in_brace => out.push('|'),
            c => out.push_str(&regex::escape(&c.to_string())),
        }
        i += 1;
    }
    if in_brace {
        return Err(format!("glob `{glob}` opens a brace it never closes"));
    }
    out.push('$');
    Regex::new(&out).map_err(|e| format!("glob `{glob}`: {e}"))
}

/// Every code span of a line.
fn spans(text: &str) -> Vec<String> {
    text.split('`').skip(1).step_by(2).map(|s| s.trim().to_string()).filter(|s| !s.is_empty()).collect()
}

/// The catalog's sections, in its order. A section with no `Paths:` glob, a section other than
/// `## Excluded` with no line, and two sections under one name are malformed, each named with
/// its line.
pub fn parse(text: &str) -> Result<Vec<Section>, String> {
    let mut sections: Vec<Section> = Vec::new();
    // What the last line opened, so an indented line continues it.
    let mut last: Option<&'static str> = None;
    let mut errors: Vec<String> = Vec::new();
    let mut opened_at: Vec<usize> = Vec::new();
    let mut in_fence = false;
    for (n, raw) in text.lines().enumerate() {
        let line_no = n + 1;
        if raw.trim_start().starts_with("```") {
            in_fence = !in_fence;
            continue;
        }
        if in_fence {
            continue;
        }
        if let Some(name) = raw.strip_prefix("## ") {
            let name = name.trim().to_string();
            if sections.iter().any(|s| s.name == name) {
                errors.push(format!("line {line_no}: a second section named {name}"));
            }
            sections.push(Section { name, globs: Vec::new(), reason: String::new(), lines: Vec::new(), matchers: Vec::new() });
            opened_at.push(line_no);
            last = None;
            continue;
        }
        let Some(section) = sections.last_mut() else { continue };
        let continued = (raw.starts_with("  ") || raw.starts_with('\t')) && !raw.trim().is_empty();
        if continued {
            let more = raw.trim();
            match last {
                Some("Paths") => section.globs.extend(spans(more)),
                Some("Reason") => section.reason = format!("{} {more}", section.reason).trim().to_string(),
                Some("-") => {
                    if let Some(l) = section.lines.last_mut() {
                        l.push(' ');
                        l.push_str(more);
                    }
                }
                _ => {}
            }
            continue;
        }
        if let Some(item) = raw.strip_prefix("- ") {
            section.lines.push(item.trim().to_string());
            last = Some("-");
        } else if let Some(v) = raw.strip_prefix("Paths:") {
            section.globs.extend(spans(v));
            last = Some("Paths");
        } else if let Some(v) = raw.strip_prefix("Reason:") {
            section.reason = v.trim().to_string();
            last = Some("Reason");
        } else {
            last = None;
        }
    }
    let count = sections.len();
    for (i, (section, at)) in sections.iter_mut().zip(&opened_at).enumerate() {
        if section.globs.is_empty() {
            errors.push(format!("line {at}: section {} has no Paths: glob", section.name));
        }
        if section.excluded() {
            if i + 1 != count {
                errors.push(format!("line {at}: ## {EXCLUDED} is not the last section"));
            }
            if section.reason.is_empty() {
                errors.push(format!("line {at}: ## {EXCLUDED} has no Reason:"));
            }
            if !section.lines.is_empty() {
                errors.push(format!("line {at}: ## {EXCLUDED} holds lines; its files get none"));
            }
        } else if section.lines.is_empty() {
            errors.push(format!("line {at}: section {} has no - line", section.name));
        }
        for g in &section.globs {
            match glob_regex(g) {
                Ok(m) => section.matchers.push(m),
                Err(e) => errors.push(format!("section {}: {e}", section.name)),
            }
        }
    }
    if sections.is_empty() {
        errors.push("no ## section".to_string());
    }
    if errors.is_empty() {
        Ok(sections)
    } else {
        Err(format!("malformed catalog: {}", errors.join("; ")))
    }
}

/// The catalog file, read and parsed.
pub fn read(path: &str) -> Result<Vec<Section>, String> {
    let text = fs::read_to_string(path).map_err(|e| format!("{path}: {e}"))?;
    parse(&text).map_err(|e| format!("{path}: {e}"))
}

/// The JSON `round sections` prints, and the code files no section owns. A section is touched when
/// a changed code file it owns is, and lists every changed code and test file it owns, in catalog
/// order; a section only tests touch is not listed. A code file no section owns is unmapped, and a
/// test file no section owns rides with its code and is no gap.
/// A file only `## Excluded` owns is listed under `excluded` with no line. Docs, config and
/// generated files are no section's.
pub fn map(sections: &[Section], changed: &[(String, Kind)]) -> (Value, Vec<String>) {
    let ours = |(_, k): &&(String, Kind)| matches!(k, Kind::Code | Kind::Test);
    let mapped = |p: &str| sections.iter().any(|s| !s.excluded() && s.owns(p));
    let mut touched = Vec::new();
    for s in sections.iter().filter(|s| !s.excluded()) {
        let owned: Vec<&(String, Kind)> = changed.iter().filter(ours).filter(|(p, _)| s.owns(p)).collect();
        // A section is touched by its code: a test, a fixture or a txtar alone touches none.
        if !owned.iter().any(|(_, k)| *k == Kind::Code) {
            continue;
        }
        let files: Vec<&str> = owned.iter().map(|(p, _)| p.as_str()).collect();
        touched.push(json!({"name": s.name, "files": files, "lines": s.lines}));
    }
    let excluded: Vec<&str> = changed
        .iter()
        .filter(ours)
        .filter(|(p, _)| !mapped(p) && sections.iter().any(|s| s.excluded() && s.owns(p)))
        .map(|(p, _)| p.as_str())
        .collect();
    let unmapped: Vec<String> = changed
        .iter()
        .filter(|(p, k)| *k == Kind::Code && !sections.iter().any(|s| s.owns(p)))
        .map(|(p, _)| p.clone())
        .collect();
    (json!({"sections": touched, "excluded": excluded, "unmapped": unmapped}), unmapped)
}

/// The command: `round sections --catalog <file> --diff <repo> <base> <head>`. Prints the JSON;
/// exits 0 when every changed code file maps to a section, 1 when one does not, 2 on usage, an
/// unreadable or malformed catalog, or a git failure.
pub fn sections_cmd(args: &[String]) -> i32 {
    match run(args) {
        Ok((value, unmapped)) => {
            println!("{}", serde_json::to_string_pretty(&value).unwrap_or_default());
            for p in &unmapped {
                eprintln!("unmapped: {p}");
            }
            i32::from(!unmapped.is_empty())
        }
        Err(why) => {
            eprintln!("{why}\n\n{USAGE}");
            2
        }
    }
}

fn run(args: &[String]) -> Result<(Value, Vec<String>), String> {
    let mut catalog = None;
    let mut diff = None;
    let mut i = 0;
    while i < args.len() {
        match args[i].as_str() {
            "--catalog" => {
                catalog = Some(args.get(i + 1).ok_or("--catalog takes a file")?.clone());
                i += 2;
            }
            "--diff" => {
                let three = args.get(i + 1..i + 4).ok_or("--diff takes <repo> <base> <head>")?;
                diff = Some((three[0].clone(), three[1].clone(), three[2].clone()));
                i += 4;
            }
            other => return Err(format!("unexpected argument {other}")),
        }
    }
    let catalog = catalog.ok_or("--catalog is required")?;
    let (repo, base, head) = diff.ok_or("--diff is required")?;
    let sections = read(&catalog)?;
    let lines = hunks(&repo, &base, &head)?;
    let changed: Vec<(String, Kind)> = numstat(&repo, &base, &head)?
        .into_iter()
        .map(|(path, _, _)| {
            let added: Vec<&str> = lines.added.get(&path).map(|v| v.iter().map(String::as_str).collect()).unwrap_or_default();
            let kind = kind_of(&path, &added);
            (path, kind)
        })
        .collect();
    Ok(map(&sections, &changed))
}

#[cfg(test)]
mod tests {
    use super::super::testutil::{git, tmp};
    use super::*;

    const CATALOG: &str = "# Catalog: gno\n\nProse the tool skips.\n- a bullet before any section is prose\n\n\
## Consensus\n\
Paths: `tm2/pkg/bft/consensus/**`, `tm2/pkg/bft/types/vote*.go`\n\
- a vote from an old round counted in the current one,\n  \
or twice in the same round\n\
- a peer growing the reactor queue without bound\n\n\
## VM\n\
Paths: `gnovm/`\n\
- a loop that runs without charging gas\n\n\
## Excluded\n\
Paths: `misc/**`, `gnovm/cmd/**`\n\
Reason: developer tools that ship to no node\n";

    #[test]
    fn globs_match_by_segment_tree_and_choice() {
        let m = |g: &str, p: &str| glob_regex(g).unwrap().is_match(p);
        assert!(m("tm2/pkg/bft/consensus/**", "tm2/pkg/bft/consensus/reactor.go"));
        assert!(m("tm2/pkg/bft/consensus/**", "tm2/pkg/bft/consensus/types/x.go"));
        assert!(m("**/keys/*.go", "tm2/pkg/crypto/keys/keybase.go") && m("**/keys/*.go", "keys/a.go"));
        assert!(!m("tm2/*.go", "tm2/pkg/a.go"), "* stays in one segment");
        assert!(m("gnovm/", "gnovm/pkg/doc/json_doc.go"), "a trailing slash owns the tree");
        assert!(m("x/{a,b}.go", "x/b.go") && !m("x/{a,b}.go", "x/c.go"));
        assert!(m("a?.go", "ab.go") && !m("a?.go", "a/.go"));
        assert!(glob_regex("x/{a,b").is_err());
    }

    #[test]
    fn the_catalog_parses_with_continuations() {
        let sections = parse(CATALOG).unwrap();
        assert_eq!(sections.len(), 3);
        assert!(sections[2].excluded() && sections[2].reason == "developer tools that ship to no node");
        let c = &sections[0];
        assert_eq!(c.name, "Consensus");
        assert_eq!(c.globs, vec!["tm2/pkg/bft/consensus/**", "tm2/pkg/bft/types/vote*.go"]);
        assert_eq!(c.lines, vec!["a vote from an old round counted in the current one, or twice in the same round", "a peer growing the reactor queue without bound"]);
        assert!(sections[1].owns("gnovm/cmd/gno/main.go") && sections[2].owns("gnovm/cmd/gno/main.go"));
    }

    #[test]
    fn a_malformed_catalog_names_each_fault() {
        let err = parse("## A\n- x\n## A\nPaths: `x/**`\n## B\nPaths: `y/**`\nprose\n").unwrap_err();
        for fault in ["a second section named A", "section A has no Paths: glob", "section B has no - line"] {
            assert!(err.contains(fault), "{fault}: {err}");
        }
        assert!(parse("prose only\n").unwrap_err().contains("no ## section"));
        let err = parse("## Excluded\nPaths: `misc/**`\n- x\n## A\nPaths: `a/**`\n- y\n").unwrap_err();
        for fault in ["## Excluded is not the last section", "## Excluded has no Reason:", "## Excluded holds lines"] {
            assert!(err.contains(fault), "{fault}: {err}");
        }
    }

    #[test]
    fn a_section_only_tests_touch_is_not_listed() {
        let sections = parse(CATALOG).unwrap();
        let changed = vec![
            ("tm2/pkg/bft/consensus/reactor_test.go".to_string(), Kind::Test),
            ("gnovm/pkg/a.go".to_string(), Kind::Code),
            ("gnovm/tests/files/x_filetest.gno".to_string(), Kind::Test),
        ];
        let (value, unmapped) = map(&sections, &changed);
        assert!(unmapped.is_empty());
        let names: Vec<&str> = value["sections"].as_array().unwrap().iter().map(|s| s["name"].as_str().unwrap()).collect();
        assert_eq!(names, vec!["VM"], "{value}");
        assert_eq!(value["sections"][0]["files"], json!(["gnovm/pkg/a.go", "gnovm/tests/files/x_filetest.gno"]), "a test rides with its section's code");
    }

    #[test]
    fn a_diff_maps_to_its_sections_and_names_the_unmapped() {
        let dir = tmp("sections-repo");
        git(&dir, &["init", "-q"]);
        let files = [
            "tm2/pkg/bft/consensus/reactor.go",
            "tm2/pkg/bft/consensus/reactor_test.go",
            "gnovm/pkg/doc/json_doc.go",
            "gnovm/cmd/gno/main.go",
            "tm2/pkg/p2p/switch.go",
            "tm2/pkg/p2p/switch_test.go",
            "docs/guide.md",
            "misc/loop/main.go",
        ];
        for f in files {
            let path = dir.join(f);
            fs::create_dir_all(path.parent().unwrap()).unwrap();
            fs::write(&path, "package x\n").unwrap();
        }
        git(&dir, &["add", "."]);
        git(&dir, &["commit", "-qm", "one"]);
        let base = git(&dir, &["rev-parse", "HEAD"]);
        for f in files {
            fs::write(dir.join(f), "package x\nvar y = 1\n").unwrap();
        }
        git(&dir, &["commit", "-qam", "two"]);
        let head = git(&dir, &["rev-parse", "HEAD"]);
        let catalog = tmp("sections-catalog").join("catalog.md");
        fs::write(&catalog, CATALOG).unwrap();
        let args = |extra: &[&str]| -> Vec<String> {
            let mut a = vec!["--catalog".to_string(), catalog.display().to_string(), "--diff".into(), dir.display().to_string(), base.clone(), head.clone()];
            a.extend(extra.iter().map(|s| s.to_string()));
            a
        };
        let (value, unmapped) = run(&args(&[])).unwrap();
        assert_eq!(unmapped, vec!["tm2/pkg/p2p/switch.go"], "a test no section owns is no gap, a doc is no section's");
        assert_eq!(value["sections"][0]["name"], "Consensus");
        assert_eq!(value["sections"][0]["files"], json!(["tm2/pkg/bft/consensus/reactor.go", "tm2/pkg/bft/consensus/reactor_test.go"]));
        assert_eq!(value["sections"][0]["lines"][1], "a peer growing the reactor queue without bound");
        assert_eq!(value["sections"][1]["files"], json!(["gnovm/cmd/gno/main.go", "gnovm/pkg/doc/json_doc.go"]), "a section beats Excluded, and a .go under doc/ is code");
        assert_eq!(value["unmapped"], json!(["tm2/pkg/p2p/switch.go"]));
        assert_eq!(value["excluded"], json!(["misc/loop/main.go"]), "excluded, never unmapped, and no section entry");
        assert_eq!(value["sections"].as_array().unwrap().len(), 2, "{value}");
        assert_eq!(sections_cmd(&args(&[])), 1);
        // A higher-stakes section placed first keeps its place in the output.
        fs::write(&catalog, CATALOG.replace("## Consensus", "## P2P\nPaths: `tm2/pkg/p2p/`\n- a peer slot never freed\n\n## Consensus")).unwrap();
        let (value, unmapped) = run(&args(&[])).unwrap();
        assert!(unmapped.is_empty(), "{value}");
        let order: Vec<&str> = value["sections"].as_array().unwrap().iter().map(|s| s["name"].as_str().unwrap()).collect();
        assert_eq!(order, vec!["P2P", "Consensus", "VM"]);
        assert_eq!(sections_cmd(&args(&[])), 0, "an excluded file alone exits 0");
        fs::write(&catalog, "## Broken\n").unwrap();
        assert_eq!(sections_cmd(&args(&[])), 2, "a malformed catalog");
        assert_eq!(sections_cmd(&["--catalog".into(), catalog.display().to_string()]), 2, "--diff is required");
        assert_eq!(sections_cmd(&args(&["--stray"])), 2);
    }
}
