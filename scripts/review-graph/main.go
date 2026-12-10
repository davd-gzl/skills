// The dependency graph around a change's Go and Gno functions, grouped into review zones.
//
//	go run . [-budget <lines>] <head worktree> <base sha>
//
// Reads `git diff -U0 <base>` in the head worktree, its working tree against the merge base, and
// prints one JSON object: per zone, its changed functions, their files, and the counts a round
// sizes the zone by. Test files are left out, by scripts/review-slices.py's path rule.
//
// Four kinds of edge join two functions the worktree defines, a closure counting as the function
// holding it:
//   - call: golang.org/x/tools/go/callgraph/vta over the worktree's functions, seeded with cha,
//     plus each cha edge from an interface call site into a changed method, an implementer vta
//     drops where no value of its type reaches that site in the loaded code;
//   - state: two functions storing to the same package-level variable or the same struct field,
//     or to an element of a map, slice or array one holds, one of them changed, a store into a
//     value the function allocated itself left out;
//   - copy: a jscpd clone between a changed function and any other, Go and Gno read as one format;
//   - file: two changed functions of one file, the weakest, for what the three others leave apart.
//
// Go loads through go/packages, every package of each module holding a changed .go file. Gno loads
// the way gnovm/pkg/gnolang/gotypecheck.go type-checks it, go/parser and go/types with its shims,
// every package a gnomod.toml outside a test directory declares and the gnovm/stdlibs they import; a
// package failing to type-check, or importing one that does, keeps its types and loses its bodies,
// named under "skipped". Both languages go into one ssa.Program.
//
// Zones are gonum's Louvain communities over the changed functions and their neighbours, each
// edge weighing the sum of its kinds' weights; a community holding no changed function is no zone.
// Per zone: changed_functions; changed_lines, added plus removed; callers_in and dependencies_out,
// the worktree's functions outside the zone calling into it or called from it; shared_state, the
// variables and fields the zone writes that another function writes too; propagation_depth, how
// many caller hops the furthest function reaching the zone sits above it, by breadth-first search;
// copies, the functions holding a clone of one in it.
// A changed line no loaded function holds goes under "unplaced", for the directory rule to cover.
//
// Groups, per groups.go, are what one finder reads: zones and files of unplaced lines, at most
// -budget changed lines each, 400 by default, the most linked or most alike sharing one.
//
// jscpd runs as REVIEW_GRAPH_JSCPD where set, else `npx --yes --prefer-offline jscpd@5.4.3`;
// where it fails or passes five minutes, copies count nothing and "skipped" says so.
//
// Exit codes: 0, written; 2, nothing written: a usage error, or git or go/packages failing.
package main

import (
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"go/ast"
	"go/token"
	"go/types"
	"math/rand/v2"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"

	"golang.org/x/tools/go/callgraph/cha"
	"golang.org/x/tools/go/callgraph/vta"
	"golang.org/x/tools/go/packages"
	"golang.org/x/tools/go/ssa"
	"golang.org/x/tools/go/ssa/ssautil"
	"gonum.org/v1/gonum/graph/community"
	"gonum.org/v1/gonum/graph/simple"
)

// Each kind's weight on an edge, until the retro trains them. Sharing a file is the directory
// rule's fallback, a tenth of the others, so it joins only what no call, state or copy places.
const (
	callWeight  = 1.0
	stateWeight = 1.0
	copyWeight  = 1.0
	fileWeight  = 0.1
)

const jscpdDefault = "npx --yes --prefer-offline jscpd@5.4.3"

// jscpdDeadline bounds the copy pass, which scans the whole worktree.
var jscpdDeadline = 5 * time.Minute

var (
	testFile   = regexp.MustCompile(`(_test\.(go|gno)$|_filetest\.gno$|(^|/)tests?/|(^|/)testdata/)`)
	hunkHeader = regexp.MustCompile(`^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@`)
)

func isTest(rel string) bool { return testFile.MatchString(filepath.ToSlash(rel)) }

// A top-level function or method the worktree defines.
type node struct {
	id           int
	name         string
	file         string // relative to the worktree
	line, end    int
	changedLines int
}

type zone struct {
	Zone      int        `json:"zone"`
	Files     []string   `json:"files"`
	Functions []function `json:"functions"`
	Counts    counts     `json:"counts"`
	ids       []int
}

type function struct {
	Name         string `json:"name"`
	File         string `json:"file"`
	Line         int    `json:"line"`
	ChangedLines int    `json:"changed_lines"`
}

type counts struct {
	ChangedFunctions int `json:"changed_functions"`
	ChangedLines     int `json:"changed_lines"`
	CallersIn        int `json:"callers_in"`
	DependenciesOut  int `json:"dependencies_out"`
	SharedState      int `json:"shared_state"`
	PropagationDepth int `json:"propagation_depth"`
	Copies           int `json:"copies"`
}

type output struct {
	Base     string         `json:"base"`
	Head     string         `json:"head"`
	Zones    []zone         `json:"zones"`
	Groups   []group        `json:"groups"`
	Unplaced map[string]int `json:"unplaced"`
	Skipped  []string       `json:"skipped"`
}

func main() {
	budget := flag.Int("budget", 400, "the changed lines one finder reads, finder.bundle_lines of scripts/workflows/review-pipeline.json")
	flag.Parse()
	if flag.NArg() != 2 || *budget <= 0 {
		fail("usage: go run . [-budget <lines>] <head worktree> <base sha>")
	}
	root, err := filepath.Abs(flag.Arg(0))
	if err == nil {
		root, err = filepath.EvalSymlinks(root)
	}
	if err != nil {
		fail(err.Error())
	}
	base := flag.Arg(1)
	head, err := git(root, "rev-parse", "HEAD")
	if err != nil {
		fail(err.Error())
	}
	changed, removedFiles, err := changedLines(root, base)
	if err != nil {
		fail(err.Error())
	}
	out := output{Base: base, Head: strings.TrimSpace(head), Zones: []zone{}, Unplaced: removedFiles, Skipped: []string{}}

	fset := token.NewFileSet()
	prog, skipped, err := loadProgram(root, fset, changed)
	if err != nil {
		fail(err.Error())
	}
	out.Skipped = append(out.Skipped, skipped...)
	prog.Build()

	g := newGraph(root, prog)
	g.markChanged(changed, out.Unplaced)
	g.addCalls(prog)
	g.addState()
	if err := g.addCopies(root); err != nil {
		out.Skipped = append(out.Skipped, "copies: "+err.Error())
	}
	g.addSameFile()
	out.Zones = g.zones()
	out.Groups = g.groups(out.Zones, out.Unplaced, *budget)
	for i, s := range out.Skipped {
		out.Skipped[i] = strings.ReplaceAll(s, root+string(filepath.Separator), "")
	}

	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	enc.Encode(out)
}

func fail(msg string) {
	fmt.Fprintln(os.Stderr, "review-graph:", msg)
	os.Exit(2)
}

func git(dir string, args ...string) (string, error) {
	out, err := exec.Command("git", append([]string{"-C", dir}, args...)...).Output()
	if err != nil {
		if ee, ok := err.(*exec.ExitError); ok {
			return "", fmt.Errorf("git %s: %s", strings.Join(args, " "), strings.TrimSpace(string(ee.Stderr)))
		}
		return "", err
	}
	return string(out), nil
}

// changedLines maps each changed Go or Gno file outside the tests to its changed head lines, each
// line counting the lines added there plus the lines removed just after it, and each file the diff
// deletes to its removed line count.
func changedLines(root, base string) (map[string]map[int]int, map[string]int, error) {
	diff, err := git(root, "diff", "--no-ext-diff", "--no-color", "--no-relative", "--src-prefix=a/", "--dst-prefix=b/",
		"-U0", base, "--", "*.go", "*.gno")
	if err != nil {
		return nil, nil, err
	}
	changed, deleted := map[string]map[int]int{}, map[string]int{}
	var oldFile, file string
	body := 0 // the current hunk's content lines still to come, a '+++ x' among them no header
	for _, line := range strings.Split(diff, "\n") {
		if body > 0 && (strings.HasPrefix(line, "+") || strings.HasPrefix(line, "-")) {
			body--
			continue
		}
		switch {
		case strings.HasPrefix(line, "--- "):
			oldFile = strings.TrimPrefix(diffPath(line[4:]), "a/")
		case strings.HasPrefix(line, "+++ "):
			file = strings.TrimPrefix(diffPath(line[4:]), "b/")
			if file == "/dev/null" {
				file = ""
			}
		default:
			m := hunkHeader.FindStringSubmatch(line)
			if m == nil {
				continue
			}
			removed, start, added := count(m[1]), atoi(m[2]), count(m[3])
			body = removed + added
			if file == "" {
				if !isTest(oldFile) {
					deleted[oldFile] += removed
				}
				continue
			}
			if isTest(file) {
				continue
			}
			if changed[file] == nil {
				changed[file] = map[int]int{}
			}
			for i := 0; i < added; i++ {
				changed[file][start+i]++
			}
			if removed > 0 && added > 0 {
				changed[file][start] += removed
			} else if removed > 0 {
				// A pure deletion sits between head lines start and start+1, keyed by minus start.
				changed[file][-start] += removed
			}
		}
	}
	return changed, deleted, nil
}

// diffPath is the path a ---/+++ header names: git appends a tab to a path holding a space, and
// C-quotes one holding a quote, a backslash, a control or, under core.quotePath, a non-ASCII byte.
func diffPath(s string) string {
	s = strings.TrimSuffix(s, "\t")
	if strings.HasPrefix(s, `"`) {
		if u, err := strconv.Unquote(s); err == nil {
			return u
		}
	}
	return s
}

func count(s string) int {
	if s == "" {
		return 1
	}
	return atoi(s)
}

func atoi(s string) int {
	n, _ := strconv.Atoi(s)
	return n
}

// loadProgram creates one ssa.Program holding the Go modules and the Gno packages the changed files sit in.
func loadProgram(root string, fset *token.FileSet, changed map[string]map[int]int) (*ssa.Program, []string, error) {
	var skipped []string
	goDirs, anyGno := map[string][]string{}, false
	for file := range changed {
		abs := filepath.Join(root, file)
		switch filepath.Ext(file) {
		case ".gno":
			anyGno = true
		case ".go":
			dir, patterns := goLoadUnit(root, abs)
			goDirs[dir] = patterns
		}
	}
	var goPkgs []*packages.Package
	dirs := make([]string, 0, len(goDirs))
	for d := range goDirs {
		dirs = append(dirs, d)
	}
	sort.Strings(dirs)
	for _, dir := range dirs {
		cfg := &packages.Config{
			Mode: packages.NeedName | packages.NeedFiles | packages.NeedImports | packages.NeedDeps | packages.NeedTypes |
				packages.NeedSyntax | packages.NeedTypesInfo | packages.NeedTypesSizes,
			Dir:  dir,
			Fset: fset,
		}
		pkgs, err := packages.Load(cfg, goDirs[dir]...)
		if err != nil {
			return nil, nil, fmt.Errorf("go/packages in %s: %v", dir, err)
		}
		for _, p := range pkgs {
			// ssautil builds no ill-typed package, one failing only through an import included.
			if len(p.Errors) > 0 {
				skipped = append(skipped, p.PkgPath+": "+p.Errors[0].Msg)
			} else if p.IllTyped {
				skipped = append(skipped, p.PkgPath+": imports a package that fails to type-check")
			}
		}
		goPkgs = append(goPkgs, pkgs...)
	}
	var prog *ssa.Program
	if len(goPkgs) > 0 {
		prog, _ = ssautil.AllPackages(goPkgs, 0)
	} else {
		prog = ssa.NewProgram(fset, 0)
	}
	if anyGno {
		l := newGnoLoader(root, fset)
		l.loadAll()
		for file := range changed {
			if filepath.Ext(file) == ".gno" {
				if p := l.pathOf(filepath.Join(root, filepath.Dir(file))); p != "" {
					l.load(p)
				}
			}
		}
		paths := make([]string, 0, len(l.pkgs))
		for p := range l.pkgs {
			paths = append(paths, p)
		}
		sort.Strings(paths)
		for _, p := range paths {
			pkg := l.pkgs[p]
			// Not importable: a Gno stdlib shares its path with a Go one.
			if pkg.broken != "" {
				skipped = append(skipped, p+": "+pkg.broken)
				prog.CreatePackage(pkg.types, nil, nil, false)
			} else {
				prog.CreatePackage(pkg.types, pkg.files, pkg.info, false)
			}
		}
	}
	return prog, skipped, nil
}

// goLoadUnit is where go/packages loads a changed .go file from: its module's root and `./...`,
// or, with no go.mod above it, its directory and that directory's production .go files.
func goLoadUnit(root, abs string) (string, []string) {
	for dir := filepath.Dir(abs); strings.HasPrefix(dir, root); dir = filepath.Dir(dir) {
		if _, err := os.Stat(filepath.Join(dir, "go.mod")); err == nil {
			return dir, []string{"./..."}
		}
		if dir == root {
			break
		}
	}
	dir := filepath.Dir(abs)
	var files []string
	entries, _ := os.ReadDir(dir)
	for _, e := range entries {
		if strings.HasSuffix(e.Name(), ".go") && !isTest(e.Name()) {
			files = append(files, filepath.Join(dir, e.Name()))
		}
	}
	return dir, files
}

type pair struct{ a, b int }

func undirected(a, b int) pair {
	if a > b {
		a, b = b, a
	}
	return pair{a, b}
}

type graph struct {
	root      string
	fset      *token.FileSet
	nodes     []*node
	byFunc    map[*ssa.Function]*node // every function the worktree defines, closures included
	byFile    map[string][]*node
	calls     map[pair]bool // caller -> callee
	callers   map[int][]int
	weight    map[pair]float64
	kinds     map[pair]int
	writes    map[string]map[int]bool // variable or field -> the nodes storing to it
	writtenBy map[int][]string
	copies    map[int]map[int]bool
}

const (
	callKind = 1 << iota
	stateKind
	copyKind
	fileKind
)

// addSameFile links each two changed functions of one file, weakly, so the ones no other edge
// joins group by file rather than stand as one zone each.
func (g *graph) addSameFile() {
	for _, fns := range g.byFile {
		for i, a := range fns {
			for _, b := range fns[i+1:] {
				if a.changedLines > 0 && b.changedLines > 0 {
					g.link(a.id, b.id, fileKind, fileWeight)
				}
			}
		}
	}
}

// outermost is the declared function a closure or an instantiation belongs to.
func outermost(fn *ssa.Function) *ssa.Function {
	for {
		if p := fn.Parent(); p != nil {
			fn = p
		} else if o := fn.Origin(); o != nil {
			fn = o
		} else {
			return fn
		}
	}
}

func newGraph(root string, prog *ssa.Program) *graph {
	g := &graph{root: root, fset: prog.Fset, byFunc: map[*ssa.Function]*node{}, byFile: map[string][]*node{},
		calls: map[pair]bool{}, callers: map[int][]int{}, weight: map[pair]float64{}, kinds: map[pair]int{},
		writes: map[string]map[int]bool{}, writtenBy: map[int][]string{}, copies: map[int]map[int]bool{}}
	declared := map[*ssa.Function]*node{}
	// One node per declaration: a module two loads reach is type-checked once per load.
	atPos := map[string]*node{}
	for fn := range ssautil.AllFunctions(prog) {
		top := outermost(fn)
		n, seen := declared[top]
		if !seen {
			n = g.declaredNode(top)
			if n != nil {
				pos := n.file + ":" + strconv.Itoa(n.line)
				if prev := atPos[pos]; prev != nil {
					n = prev
				} else {
					atPos[pos] = n
				}
			}
			declared[top] = n
		}
		if n != nil {
			g.byFunc[fn] = n
		}
	}
	for _, n := range atPos {
		g.nodes = append(g.nodes, n)
	}
	sort.Slice(g.nodes, func(i, j int) bool {
		a, b := g.nodes[i], g.nodes[j]
		if a.file != b.file {
			return a.file < b.file
		}
		return a.line < b.line
	})
	for i, n := range g.nodes {
		n.id = i
		g.byFile[n.file] = append(g.byFile[n.file], n)
	}
	return g
}

// declaredNode is the node of a function declared in one of the worktree's production files, else nil.
func (g *graph) declaredNode(fn *ssa.Function) *node {
	decl, ok := fn.Syntax().(*ast.FuncDecl)
	if !ok || fn.Synthetic != "" {
		return nil
	}
	start, end := g.fset.Position(decl.Pos()), g.fset.Position(decl.End())
	rel, err := filepath.Rel(g.root, start.Filename)
	if err != nil || strings.HasPrefix(rel, "..") || isTest(rel) {
		return nil
	}
	name := fn.Name()
	if recv := fn.Signature.Recv(); recv != nil {
		name = types.TypeString(recv.Type(), func(*types.Package) string { return "" }) + "." + name
	}
	if fn.Pkg != nil {
		name = fn.Pkg.Pkg.Path() + "." + name
	}
	return &node{name: name, file: filepath.ToSlash(rel), line: start.Line, end: end.Line}
}

// markChanged counts each changed line into the function holding it, and the rest into unplaced.
func (g *graph) markChanged(changed map[string]map[int]int, unplaced map[string]int) {
	for file, lines := range changed {
		for line, n := range lines {
			// A pure deletion, keyed by minus the head line before it, belongs to a function only where
			// that line and the next both sit inside it.
			first, last := line, line
			if line <= 0 {
				first, last = -line, -line+1
			}
			held := false
			for _, fn := range g.byFile[file] {
				if first >= fn.line && last <= fn.end {
					fn.changedLines += n
					held = true
				}
			}
			if !held {
				unplaced[file] += n
			}
		}
	}
}

func (g *graph) link(a, b int, kind int, w float64) {
	if a == b {
		return
	}
	k := undirected(a, b)
	if g.kinds[k]&kind == 0 {
		g.kinds[k] |= kind
		g.weight[k] += w
	}
}

func (g *graph) addCall(a, b *node) {
	if a == b || g.calls[pair{a.id, b.id}] {
		return
	}
	g.calls[pair{a.id, b.id}] = true
	g.callers[b.id] = append(g.callers[b.id], a.id)
	g.link(a.id, b.id, callKind, callWeight)
}

func (g *graph) addCalls(prog *ssa.Program) {
	funcs := map[*ssa.Function]bool{}
	for fn := range g.byFunc {
		funcs[fn] = true
	}
	initial := cha.CallGraph(prog)
	for fn, cn := range vta.CallGraph(funcs, initial).Nodes {
		a := g.byFunc[fn]
		if a == nil {
			continue
		}
		for _, e := range cn.Out {
			if b := g.target(e.Callee.Func); b != nil {
				g.addCall(a, b)
			}
		}
	}
	for fn, cn := range initial.Nodes {
		b := g.byFunc[fn]
		if b == nil || b.changedLines == 0 {
			continue
		}
		for _, e := range cn.In {
			if a := g.byFunc[e.Caller.Func]; a != nil && e.Site != nil && e.Site.Common().IsInvoke() {
				g.addCall(a, b)
			}
		}
	}
}

// target is the node a callee stands for: its own, or, for a method value's bound wrapper or a
// method expression's thunk, the node of the method it calls.
func (g *graph) target(fn *ssa.Function) *node {
	if n := g.byFunc[fn]; n != nil || fn == nil || fn.Synthetic == "" {
		return n
	}
	for _, b := range fn.Blocks {
		for _, ins := range b.Instrs {
			if c, ok := ins.(ssa.CallInstruction); ok {
				if callee := c.Common().StaticCallee(); callee != nil {
					return g.byFunc[callee]
				}
			}
		}
	}
	return nil
}

// addState links each changed function to every other function storing to a variable or field it stores to.
func (g *graph) addState() {
	for fn, n := range g.byFunc {
		for _, b := range fn.Blocks {
			for _, ins := range b.Instrs {
				var k string
				switch st := ins.(type) {
				case *ssa.Store:
					k = stateKey(st.Addr)
				case *ssa.MapUpdate:
					k = stateKey(st.Map)
				}
				if k != "" {
					if g.writes[k] == nil {
						g.writes[k] = map[int]bool{}
					}
					if !g.writes[k][n.id] {
						g.writes[k][n.id] = true
						g.writtenBy[n.id] = append(g.writtenBy[n.id], k)
					}
				}
			}
		}
	}
	for _, writers := range g.writes {
		for a := range writers {
			if g.nodes[a].changedLines == 0 {
				continue
			}
			for b := range writers {
				g.link(a, b, stateKind, stateWeight)
			}
		}
	}
}

// stateKey names what a store or a map update writes, a package-level variable or a struct field,
// an element of an array, slice or map one of them holds counting as it, or "" for memory the
// function allocated itself.
func stateKey(addr ssa.Value) string {
	switch a := addr.(type) {
	case *ssa.Global:
		return a.String()
	case *ssa.IndexAddr:
		return stateKey(a.X)
	case *ssa.UnOp:
		if a.Op == token.MUL {
			switch a.X.(type) {
			case *ssa.Global, *ssa.FieldAddr:
				return stateKey(a.X)
			}
		}
	case *ssa.FieldAddr:
		if locallyAllocated(a.X) {
			return ""
		}
		ptr, ok := a.X.Type().Underlying().(*types.Pointer)
		if !ok {
			return ""
		}
		st, ok := ptr.Elem().Underlying().(*types.Struct)
		if !ok {
			return ""
		}
		return types.TypeString(ptr.Elem(), nil) + "." + st.Field(a.Field).Name()
	}
	return ""
}

func locallyAllocated(v ssa.Value) bool {
	for {
		switch x := v.(type) {
		case *ssa.Alloc:
			return true
		case *ssa.FieldAddr:
			v = x.X
		case *ssa.IndexAddr:
			v = x.X
		default:
			return false
		}
	}
}

type jscpdReport struct {
	Duplicates []struct {
		FirstFile  jscpdSide `json:"firstFile"`
		SecondFile jscpdSide `json:"secondFile"`
	} `json:"duplicates"`
}

type jscpdSide struct {
	Name  string `json:"name"`
	Start int    `json:"start"`
	End   int    `json:"end"`
}

// addCopies runs jscpd over the worktree and links each changed function to the functions holding a clone of it.
func (g *graph) addCopies(root string) error {
	tmp, err := os.MkdirTemp("", "review-graph-jscpd-")
	if err != nil {
		return err
	}
	defer os.RemoveAll(tmp)
	command := os.Getenv("REVIEW_GRAPH_JSCPD")
	if command == "" {
		command = jscpdDefault
	}
	args := append(strings.Fields(command), "--formats-exts", "go:go,gno", "--reporters", "json", "--output", tmp, "--silent",
		"--ignore", "**/*_test.go,**/*_test.gno,**/*_filetest.gno,**/testdata/**,**/tests/**,**/test/**", ".")
	ctx, cancel := context.WithTimeout(context.Background(), jscpdDeadline)
	defer cancel()
	cmd := exec.CommandContext(ctx, args[0], args[1:]...)
	cmd.Dir = root
	cmd.WaitDelay = 10 * time.Second // npx's node child can outlive npx and hold the output pipe
	if msg, err := cmd.CombinedOutput(); ctx.Err() != nil {
		return fmt.Errorf("%s: timed out after %s", command, jscpdDeadline)
	} else if err != nil {
		return fmt.Errorf("%s: %v: %s", command, err, strings.TrimSpace(string(msg)))
	}
	b, err := os.ReadFile(filepath.Join(tmp, "jscpd-report.json"))
	if err != nil {
		return err
	}
	var report jscpdReport
	if err := json.Unmarshal(b, &report); err != nil {
		return err
	}
	for _, d := range report.Duplicates {
		for _, a := range g.holding(d.FirstFile) {
			for _, b := range g.holding(d.SecondFile) {
				if a != b && (a.changedLines > 0 || b.changedLines > 0) {
					g.link(a.id, b.id, copyKind, copyWeight)
					g.addCopy(a.id, b.id)
					g.addCopy(b.id, a.id)
				}
			}
		}
	}
	return nil
}

func (g *graph) addCopy(a, b int) {
	if g.copies[a] == nil {
		g.copies[a] = map[int]bool{}
	}
	g.copies[a][b] = true
}

// holding is the functions overlapping one side of a clone.
func (g *graph) holding(s jscpdSide) []*node {
	var out []*node
	for _, n := range g.byFile[filepath.ToSlash(filepath.Clean(s.Name))] {
		if s.Start <= n.end && s.End >= n.line {
			out = append(out, n)
		}
	}
	return out
}

// zones groups the changed functions by Louvain communities over them and their neighbours.
func (g *graph) zones() []zone {
	in := map[int]bool{}
	for _, n := range g.nodes {
		if n.changedLines > 0 {
			in[n.id] = true
		}
	}
	if len(in) == 0 {
		return []zone{}
	}
	members := map[int]bool{}
	for id := range in {
		members[id] = true
	}
	for k := range g.weight {
		if in[k.a] || in[k.b] {
			members[k.a], members[k.b] = true, true
		}
	}
	wg := simple.NewWeightedUndirectedGraph(0, 0)
	for id := range members {
		wg.AddNode(simple.Node(id))
	}
	for k, w := range g.weight {
		if members[k.a] && members[k.b] {
			wg.SetWeightedEdge(wg.NewWeightedEdge(simple.Node(k.a), simple.Node(k.b), w))
		}
	}
	var zones []zone
	for _, community := range community.Modularize(wg, 1, rand.NewPCG(1, 1)).Communities() {
		var changed []int
		for _, n := range community {
			if in[int(n.ID())] {
				changed = append(changed, int(n.ID()))
			}
		}
		if len(changed) > 0 {
			sort.Ints(changed)
			zones = append(zones, g.zone(changed))
		}
	}
	sort.Slice(zones, func(i, j int) bool {
		if zones[i].Counts.ChangedLines != zones[j].Counts.ChangedLines {
			return zones[i].Counts.ChangedLines > zones[j].Counts.ChangedLines
		}
		return zones[i].Functions[0].Name < zones[j].Functions[0].Name
	})
	for i := range zones {
		zones[i].Zone = i + 1
	}
	return zones
}

func (g *graph) zone(changed []int) zone {
	z := zone{Files: []string{}, ids: changed}
	inZone := map[int]bool{}
	for _, id := range changed {
		inZone[id] = true
	}
	files := map[string]bool{}
	callersIn, depsOut, shared, copies := map[int]bool{}, map[int]bool{}, map[string]bool{}, map[int]bool{}
	for _, id := range changed {
		n := g.nodes[id]
		z.Functions = append(z.Functions, function{Name: n.name, File: n.file, Line: n.line, ChangedLines: n.changedLines})
		z.Counts.ChangedLines += n.changedLines
		files[n.file] = true
		for _, c := range g.callers[id] {
			if !inZone[c] {
				callersIn[c] = true
			}
		}
		for k := range g.calls {
			if k.a == id && !inZone[k.b] {
				depsOut[k.b] = true
			}
		}
		for _, k := range g.writtenBy[id] {
			if len(g.writes[k]) > 1 {
				shared[k] = true
			}
		}
		for c := range g.copies[id] {
			copies[c] = true
		}
	}
	for f := range files {
		z.Files = append(z.Files, f)
	}
	sort.Strings(z.Files)
	z.Counts.ChangedFunctions = len(changed)
	z.Counts.CallersIn = len(callersIn)
	z.Counts.DependenciesOut = len(depsOut)
	z.Counts.SharedState = len(shared)
	z.Counts.Copies = len(copies)
	z.Counts.PropagationDepth = g.depth(changed)
	return z
}

// depth is the longest shortest chain of callers from the zone upward, by breadth-first search.
func (g *graph) depth(start []int) int {
	seen := map[int]bool{}
	frontier := start
	for _, id := range start {
		seen[id] = true
	}
	depth := 0
	for {
		var next []int
		for _, id := range frontier {
			for _, c := range g.callers[id] {
				if !seen[c] {
					seen[c] = true
					next = append(next, c)
				}
			}
		}
		if len(next) == 0 {
			return depth
		}
		depth++
		frontier = next
	}
}
