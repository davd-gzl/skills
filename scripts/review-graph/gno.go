package main

import (
	"errors"
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"go/types"
	"io/fs"
	"os"
	"path"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
)

// The shims gnovm/pkg/gnolang/gotypecheck.go hands go/types, copied as they stand there: the
// gnobuiltins/gno0p9 package, and the file every Gno package gets beside its own.
const gno0p9Source = `package gno0p9
type realm interface {
    Address() address
    PkgPath() string
    Previous() realm
    IsCode() bool
    IsUser() bool
    IsUserCall() bool
    IsUserRun() bool
    IsEphemeral() bool
    IsCurrent() bool
    Sub(subpath string) realm
    Subpath() string
    String() string
}
type Realm = realm

type address string
func (a address) String() string { return string(a) }
func (a address) IsValid() bool { return false } // shim
type Address = address
`

const gnoBuiltinsSource = `package %s
import "gnobuiltins/gno0p9"

func istypednil(x any) bool { return false } // shim
func cross(rlm realm) realm { return rlm } // shim
func revive[F any](fn F) any { return nil } // shim
type realm = gno0p9.Realm
type address = gno0p9.Address
`

const gno0p9Path = "gnobuiltins/gno0p9"

// gnomod.toml's module and gno lines, and those of the deprecated gno.mod that gnovm/pkg/gnomod still reads.
var (
	gnoModule     = regexp.MustCompile(`(?m)^module\s*=\s*"([^"]+)"`)
	gnoVersion    = regexp.MustCompile(`(?m)^gno\s*=\s*"([^"]+)"`)
	gnoDotModule  = regexp.MustCompile(`(?m)^module\s+"?([^"\s]+)"?\s*$`)
	gnoDotVersion = regexp.MustCompile(`(?m)^gno\s+"?([^"\s]+)"?\s*$`)
)

// A Gno package type-checked from source. broken holds its own first error, or that of an import.
type gnoPkg struct {
	path   string
	types  *types.Package
	files  []*ast.File
	info   *types.Info
	broken string
}

// gnoLoader type-checks Gno packages, resolving an import to gnovm/stdlibs/<path> or to the
// directory whose gnomod.toml, or else gno.mod, declares it.
type gnoLoader struct {
	root string
	fset *token.FileSet
	dirs map[string]string // import path -> directory
	vers map[string]string // directory -> the gno version its module file declares, "0.0" where none
	pkgs map[string]*gnoPkg
}

func newGnoLoader(root string, fset *token.FileSet) *gnoLoader {
	l := &gnoLoader{root: root, fset: fset, dirs: map[string]string{}, vers: map[string]string{}, pkgs: map[string]*gnoPkg{}}
	filepath.WalkDir(root, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() && p != root && (strings.HasPrefix(d.Name(), ".") || d.Name() == "node_modules" || isTest(d.Name()+"/")) {
			return filepath.SkipDir
		}
		module, version := gnoModule, gnoVersion
		switch d.Name() {
		case "gnomod.toml":
		case "gno.mod":
			// gnomod.toml wins where a directory holds both, as gnomod.ParseDir has it.
			if _, err := os.Stat(filepath.Join(filepath.Dir(p), "gnomod.toml")); err == nil {
				return nil
			}
			module, version = gnoDotModule, gnoDotVersion
		default:
			return nil
		}
		b, err := os.ReadFile(p)
		if err != nil {
			return nil
		}
		if m := module.FindSubmatch(b); m != nil {
			if _, seen := l.dirs[string(m[1])]; !seen {
				l.dirs[string(m[1])] = filepath.Dir(p)
				l.vers[filepath.Dir(p)] = "0.0"
				if v := version.FindSubmatch(b); v != nil {
					l.vers[filepath.Dir(p)] = string(v[1])
				}
			}
		}
		return nil
	})
	return l
}

// pathOf is the import path of the Gno package in dir, or "" where none is known.
func (l *gnoLoader) pathOf(dir string) string {
	for p, d := range l.dirs {
		if d == dir {
			return p
		}
	}
	stdlibs := filepath.Join(l.root, "gnovm", "stdlibs")
	if rel, err := filepath.Rel(stdlibs, dir); err == nil && !strings.HasPrefix(rel, "..") && rel != "." {
		return filepath.ToSlash(rel)
	}
	return ""
}

func (l *gnoLoader) dirOf(importPath string) (string, bool) {
	if d, ok := l.dirs[importPath]; ok {
		return d, true
	}
	d := filepath.Join(l.root, "gnovm", "stdlibs", filepath.FromSlash(importPath))
	if st, err := os.Stat(d); err == nil && st.IsDir() {
		return d, true
	}
	return "", false
}

// loadAll type-checks every package a gnomod.toml or gno.mod declares, so a changed package's callers are loaded too.
func (l *gnoLoader) loadAll() {
	paths := make([]string, 0, len(l.dirs))
	for p := range l.dirs {
		paths = append(paths, p)
	}
	sort.Strings(paths)
	for _, p := range paths {
		l.load(p)
	}
}

func (l *gnoLoader) Import(importPath string) (*types.Package, error) {
	p := l.load(importPath)
	if p == nil {
		return nil, fmt.Errorf("unknown import path %q", importPath)
	}
	if p.types == nil {
		return nil, fmt.Errorf("import cycle through %q", importPath)
	}
	return p.types, nil
}

func (l *gnoLoader) load(importPath string) *gnoPkg {
	if p, ok := l.pkgs[importPath]; ok {
		return p
	}
	var files []*ast.File
	var parseErr error
	if importPath == gno0p9Path {
		f, err := parser.ParseFile(l.fset, path.Join(gno0p9Path, "gno0p9.gno"), gno0p9Source, parser.SkipObjectResolution)
		files, parseErr = []*ast.File{f}, err
	} else {
		dir, ok := l.dirOf(importPath)
		if !ok {
			return nil
		}
		// gotypecheck.go's makeGnoBuiltins has shims for 0.9 alone: older code is transpiled by gno lint first.
		if v, ok := l.vers[dir]; ok && v != "0.9" {
			p := &gnoPkg{path: importPath, types: types.NewPackage(importPath, path.Base(importPath)),
				broken: "gno version " + v + ", not 0.9: gno lint transpiles it first"}
			l.pkgs[importPath] = p
			return p
		}
		files, parseErr = l.parseDir(dir)
	}
	p := &gnoPkg{path: importPath}
	l.pkgs[importPath] = p
	if parseErr != nil || len(files) == 0 {
		p.types = types.NewPackage(importPath, path.Base(importPath))
		p.broken = fmt.Sprint("no Gno files to load: ", parseErr)
		return p
	}
	if importPath != gno0p9Path {
		name := files[0].Name.Name
		shim, err := parser.ParseFile(l.fset, path.Join(importPath, ".gnobuiltins.gno"), fmt.Sprintf(gnoBuiltinsSource, name), parser.SkipObjectResolution)
		if err != nil {
			panic(err)
		}
		files = append(files, shim)
	}
	p.files = files
	p.info = &types.Info{
		Types:      map[ast.Expr]types.TypeAndValue{},
		Defs:       map[*ast.Ident]types.Object{},
		Uses:       map[*ast.Ident]types.Object{},
		Implicits:  map[ast.Node]types.Object{},
		Instances:  map[*ast.Ident]types.Instance{},
		Scopes:     map[ast.Node]*types.Scope{},
		Selections: map[*ast.SelectorExpr]*types.Selection{},
	}
	conf := types.Config{
		GoVersion: "go1.18", // gotypecheck.go's floor
		Importer:  l,
		Error: func(err error) {
			if p.broken == "" {
				p.broken = err.Error()
			}
		},
	}
	p.types, _ = conf.Check(importPath, l.fset, files, p.info)
	for _, imp := range p.types.Imports() {
		if dep := l.pkgs[imp.Path()]; dep != nil && dep.broken != "" && p.broken == "" {
			p.broken = "imports broken " + imp.Path()
		}
	}
	return p
}

// parseDir parses the production .gno files of dir, rewriting init and main(cur realm) as gotypecheck.go does.
func (l *gnoLoader) parseDir(dir string) ([]*ast.File, error) {
	entries, err := os.ReadDir(dir)
	if err != nil {
		return nil, err
	}
	var files []*ast.File
	var errs []error
	for _, e := range entries {
		name := e.Name()
		if e.IsDir() || !strings.HasSuffix(name, ".gno") || isTest(name) {
			continue
		}
		f, err := parser.ParseFile(l.fset, filepath.Join(dir, name), nil, parser.ParseComments|parser.SkipObjectResolution)
		if err != nil {
			errs = append(errs, err)
			continue
		}
		dropCurParam(f)
		files = append(files, f)
	}
	return files, errors.Join(errs...)
}

// dropCurParam turns `func init(cur realm)` and `func main(cur realm)` into a body declaring `var cur realm; _ = cur`.
func dropCurParam(f *ast.File) {
	for _, d := range f.Decls {
		fd, ok := d.(*ast.FuncDecl)
		if !ok || fd.Recv != nil || fd.Body == nil || (fd.Name.Name != "init" && fd.Name.Name != "main") || len(fd.Type.Params.List) != 1 {
			continue
		}
		fd.Type.Params.List = nil
		at := fd.Type.End()
		decl := &ast.DeclStmt{Decl: &ast.GenDecl{Tok: token.VAR, TokPos: at, Specs: []ast.Spec{&ast.ValueSpec{
			Names: []*ast.Ident{{Name: "cur", NamePos: at}},
			Type:  &ast.Ident{Name: "realm", NamePos: at},
		}}}}
		use := &ast.AssignStmt{Lhs: []ast.Expr{&ast.Ident{Name: "_", NamePos: at}}, Tok: token.ASSIGN, TokPos: at,
			Rhs: []ast.Expr{&ast.Ident{Name: "cur", NamePos: at}}}
		fd.Body.List = append([]ast.Stmt{decl, use}, fd.Body.List...)
	}
}
