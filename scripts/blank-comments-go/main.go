//
// The comment ranges of Go and Gno files, for scripts/blank-comments.py, read by go/scanner.
//
//	printf '%s\0' a.go b.gno | go run main.go
//
// Reads NUL-separated paths on stdin and prints one line per path, in order: each comment's
// byte range as <start>-<end>, space-separated, end exclusive, or !<error> where the file
// cannot be read. The scanner finds where each comment starts, so a // inside a string or a
// raw string is never one; the end is the line's end for a // comment and past the */ for a
// /* comment, the newline itself never inside the range.
//
// A directive is code, not a claim, so it is never listed: a //go:, // +build, //export or
// //line comment, and the cgo preamble, the comments above import "C", found by go/parser the
// way cgo finds them, the import's own doc, else its declaration's where it holds that import alone.
package main

import (
	"bufio"
	"bytes"
	"fmt"
	"go/ast"
	"go/parser"
	"go/scanner"
	"go/token"
	"io"
	"os"
	"strings"
)

var directives = []string{"//go:", "// +build", "//export ", "//line ", "/*line "}

// preamble returns the byte ranges of every cgo preamble in src.
func preamble(src []byte) [][2]int {
	fset := token.NewFileSet()
	f, _ := parser.ParseFile(fset, "", src, parser.ImportsOnly|parser.ParseComments)
	if f == nil {
		return nil
	}
	var out [][2]int
	for _, d := range f.Decls {
		g, ok := d.(*ast.GenDecl)
		if !ok || g.Tok != token.IMPORT {
			continue
		}
		for _, s := range g.Specs {
			spec := s.(*ast.ImportSpec)
			if spec.Path == nil || spec.Path.Value != `"C"` {
				continue
			}
			cg := spec.Doc
			if cg == nil && len(g.Specs) == 1 {
				cg = g.Doc
			}
			if cg != nil {
				out = append(out, [2]int{fset.Position(cg.Pos()).Offset, fset.Position(cg.End()).Offset})
			}
		}
	}
	return out
}

func ranges(src []byte) string {
	keep := preamble(src)
	fset := token.NewFileSet()
	file := fset.AddFile("", fset.Base(), len(src))
	var s scanner.Scanner
	// A lexical error goes on: the scanner resynchronises, and the comments past it still count.
	s.Init(file, src, func(token.Position, string) {}, scanner.ScanComments)
	var out []string
	for {
		pos, tok, _ := s.Scan()
		if tok == token.EOF {
			break
		}
		if tok != token.COMMENT {
			continue
		}
		start := file.Offset(pos)
		if kept(src[start:], start, keep) {
			continue
		}
		end := len(src)
		if src[start+1] == '/' {
			if i := bytes.IndexByte(src[start:], '\n'); i >= 0 {
				end = start + i
			}
		} else if i := bytes.Index(src[start+2:], []byte("*/")); i >= 0 {
			end = start + 2 + i + 2
		}
		out = append(out, fmt.Sprintf("%d-%d", start, end))
	}
	return strings.Join(out, " ")
}

// kept says whether the comment at start, rest being src from there, is a directive or inside a preamble.
func kept(rest []byte, start int, keep [][2]int) bool {
	for _, d := range directives {
		if bytes.HasPrefix(rest, []byte(d)) {
			return true
		}
	}
	for _, r := range keep {
		if start >= r[0] && start < r[1] {
			return true
		}
	}
	return false
}

func main() {
	in, err := io.ReadAll(os.Stdin)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	w := bufio.NewWriter(os.Stdout)
	defer w.Flush()
	for _, p := range strings.Split(string(in), "\x00") {
		if p == "" {
			continue
		}
		src, err := os.ReadFile(p)
		if err != nil {
			fmt.Fprintf(w, "!%s\n", strings.ReplaceAll(err.Error(), "\n", " "))
			continue
		}
		fmt.Fprintln(w, ranges(src))
	}
}
