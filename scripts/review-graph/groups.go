package main

import "sort"

// Zones go to finders in groups of at most -budget changed lines, the unit finder.bundle_lines of
// scripts/workflows/review-pipeline.json counts. The zones most linked or most alike share a group
// while they fit; each group left goes, in path order, into the first one with room.

// A set of zones or parts of zones, and of files holding unplaced lines, one finder reads.
type group struct {
	Group     int      `json:"group"`
	Zones     []int    `json:"zones"`
	Functions []string `json:"functions"`
	Unplaced  []string `json:"unplaced"`
	Lines     int      `json:"lines"` // changed lines
}

type pending struct {
	group
	ids     map[int]bool    // the changed functions of its zones
	callees map[int]bool    // the functions they call
	files   map[string]bool // the files it holds lines of
	first   string          // its first file in path order
}

// groups starts from one group per zone, a zone over the budget cut into parts of consecutive
// functions in file order, and one per file of unplaced lines. It merges, while one exists, the
// most linked pair that fits the budget, then packs the rest, first fit in path order. A function,
// or one file's unplaced lines, over the budget stays a group of its own.
func (g *graph) groups(zones []zone, unplaced map[string]int, budget int) []group {
	var ps []*pending
	for _, z := range zones {
		var part []int
		lines := 0
		for i, id := range z.ids { // in file and line order, as the nodes are numbered
			part = append(part, id)
			lines += g.nodes[id].changedLines
			if i+1 == len(z.ids) || lines+g.nodes[z.ids[i+1]].changedLines > budget {
				ps = append(ps, g.part(z.Zone, part))
				part, lines = nil, 0
			}
		}
	}
	for f, n := range unplaced {
		ps = append(ps, &pending{group: group{Zones: []int{}, Functions: []string{}, Unplaced: []string{f}, Lines: n},
			ids: map[int]bool{}, callees: map[int]bool{}, files: map[string]bool{f: true}})
	}
	for _, p := range ps {
		p.first = firstFile(p.files)
	}
	sort.SliceStable(ps, func(i, j int) bool { return ps[i].first < ps[j].first })
	for {
		best, bi, bj := 0.0, -1, -1
		for i := range ps {
			for j := i + 1; j < len(ps); j++ {
				if ps[i].Lines+ps[j].Lines > budget {
					continue
				}
				if l := g.groupLink(ps[i], ps[j]); l > best {
					best, bi, bj = l, i, j
				}
			}
		}
		if bi < 0 {
			break
		}
		ps[bi].absorb(ps[bj])
		ps = append(ps[:bj], ps[bj+1:]...)
	}
	sort.SliceStable(ps, func(i, j int) bool { return ps[i].first < ps[j].first })
	var packed []*pending
next:
	for _, p := range ps {
		for _, q := range packed {
			if q.Lines+p.Lines <= budget {
				q.absorb(p)
				continue next
			}
		}
		packed = append(packed, p)
	}
	out := make([]group, len(packed))
	for i, p := range packed {
		out[i] = p.group
		out[i].Group = i + 1
		out[i].Zones = distinct(p.Zones) // two parts of one zone can share a group
	}
	return out
}

func distinct(ids []int) []int {
	sort.Ints(ids)
	out := []int{}
	for i, id := range ids {
		if i == 0 || id != ids[i-1] {
			out = append(out, id)
		}
	}
	return out
}

// part is the pending group of the zone's functions ids.
func (g *graph) part(zone int, ids []int) *pending {
	p := &pending{group: group{Zones: []int{zone}, Unplaced: []string{}},
		ids: map[int]bool{}, callees: map[int]bool{}, files: map[string]bool{}}
	for _, id := range ids {
		p.ids[id] = true
		p.Functions = append(p.Functions, g.nodes[id].name)
		p.Lines += g.nodes[id].changedLines
		p.files[g.nodes[id].file] = true
	}
	for k := range g.calls {
		if p.ids[k.a] && !p.ids[k.b] {
			p.callees[k.b] = true
		}
	}
	return p
}

func (a *pending) absorb(b *pending) {
	a.Zones = append(a.Zones, b.Zones...)
	a.Functions = append(a.Functions, b.Functions...)
	a.Unplaced = append(a.Unplaced, b.Unplaced...)
	a.Lines += b.Lines
	for id := range b.ids {
		a.ids[id] = true
		delete(a.callees, id)
	}
	for id := range b.callees {
		if !a.ids[id] {
			a.callees[id] = true
		}
	}
	for f := range b.files {
		a.files[f] = true
	}
	a.first = firstFile(a.files)
}

func firstFile(files map[string]bool) string {
	first := ""
	for f := range files {
		if first == "" || f < first {
			first = f
		}
	}
	return first
}

// groupLink is the weight of the edges between two groups' functions, a file's weight for each file
// both hold lines of, and the share of the functions either calls that both call: six readers each
// calling the same two helpers look alike.
func (g *graph) groupLink(a, b *pending) float64 {
	w := 0.0
	for x := range a.ids {
		for y := range b.ids {
			w += g.weight[undirected(x, y)]
		}
	}
	for f := range a.files {
		if b.files[f] {
			w += fileWeight
		}
	}
	both, either := 0, len(a.callees)
	for c := range b.callees {
		if a.callees[c] {
			both++
		} else {
			either++
		}
	}
	if either > 0 {
		w += float64(both) / float64(either)
	}
	return w
}
