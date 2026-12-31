//go:build darwin || linux

package workspace

import (
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

// Exercise only the listing step on synthetic, explicitly selected checkouts.
// Public ScanInputs still uses the legacy policy.
func checkoutScan(t *testing.T, root string, limits Limits, before func(string, string)) ([]Inventory, error) {
	t.Helper()
	selection, err := Bind([]string{"app=" + root})
	must(t, err)
	return scanRoots(selection.roots, limits, before, bindruneScan)
}

func TestBindruneCheckoutSeeds(t *testing.T) {
	root := t.TempDir()
	for _, dir := range []string{".bind", ".tforge", "nested/.BIND", "nested/.TFORGE"} {
		put(t, root, dir+"/project.yaml", []byte("seed"))
		put(t, root, dir+"/assets/package.json", []byte("private"))
		must(t, os.Symlink("missing", filepath.Join(root, dir, "unreadable")))
	}
	put(t, root, "nested/go.mod", []byte("visible"))
	got, err := checkoutScan(t, root, DefaultLimits(), func(_, path string) {
		if path != "nested" && path != "nested/go.mod" {
			t.Fatalf("opened %s", path)
		}
	})
	must(t, err)
	if len(got) != 1 || got[0].Limit != nil || len(got[0].Files) != 1 || got[0].Files[0].Path != "nested/go.mod" || string(got[0].Files[0].Data) != "visible" {
		t.Fatalf("unexpected inventory %#v", got)
	}
}

func TestBindruneCheckoutRefusal(t *testing.T) {
	for _, dir := range []string{".bind", ".BIND", ".tforge", ".TFORGE"} {
		for _, kind := range []string{"marker", "directory-marker", "linked-marker", "file", "link"} {
			t.Run(dir+"/"+kind, func(t *testing.T) {
				root := t.TempDir()
				put(t, root, "!earlier/go.mod", nil)
				put(t, root, "nested/!first/go.mod", nil)
				other := ".bind"
				if strings.EqualFold(dir, other) {
					other = ".tforge"
				}
				put(t, root, "nested/"+other+"/project.yaml", nil)
				target := filepath.Join(root, "nested", dir)
				switch kind {
				case "file":
					must(t, os.WriteFile(target, nil, 0600))
				case "link":
					must(t, os.Symlink(t.TempDir(), target))
				case "marker":
					put(t, target, "workspace.yaml", nil)
				case "directory-marker":
					must(t, os.MkdirAll(filepath.Join(target, "workspace.yaml"), 0700))
				case "linked-marker":
					must(t, os.Mkdir(target, 0700))
					must(t, os.Symlink("missing", filepath.Join(target, "workspace.yaml")))
				}
				got, err := checkoutScan(t, root, DefaultLimits(), func(_, path string) {
					if strings.HasPrefix(path, "nested/") {
						t.Fatal("dispatched before refusal")
					}
				})
				if err != errUnsafe || got != nil {
					t.Fatal("unsafe checkout or partial inventory admitted")
				}
			})
		}
	}
}

func TestBindruneCheckoutCompatibility(t *testing.T) {
	root := t.TempDir()
	for _, dir := range []string{".bind", ".tforge"} {
		put(t, root, dir+"/package.json", nil)
	}
	regular, err := Scan([]string{"app=" + root}, DefaultLimits())
	must(t, err)
	legacy, err := bindReaderRoots(t, root).ScanInputs(DefaultLimits())
	must(t, err)
	if len(regular[0].Files) != 2 || len(legacy[0].Files) != 1 || legacy[0].Files[0].Path != ".bind/package.json" {
		t.Fatal("ordinary or legacy discovery changed")
	}
	limits := DefaultLimits()
	limits.Entries = 1
	got, err := checkoutScan(t, root, limits, func(_, path string) { t.Fatal("opened beyond budget", path) })
	must(t, err)
	checkLimit(t, got[0], "entry-limit", ".")
	limits.Entries = 2
	got, err = checkoutScan(t, root, limits, nil)
	must(t, err)
	if got[0].Limit != nil || len(got[0].Files) != 0 {
		t.Fatal("excluded content counted against budget")
	}
}

func TestBindruneCheckoutOrder(t *testing.T) {
	names := []string{".BIND", "!first", ".tforge"}
	var seen []string
	if err := bindruneScan.checkAuthority(names, func(name string) error {
		seen = append(seen, name)
		return errUnsafe
	}); err != errUnsafe || !slices.Equal(seen, []string{".tforge"}) {
		t.Fatal("continued after refusal", seen)
	}
	seen = nil
	must(t, bindruneScan.checkAuthority(names, func(name string) error {
		seen = append(seen, name)
		return nil
	}))
	if !slices.Equal(seen, []string{".tforge", ".BIND"}) {
		t.Fatal("wrong check order or spelling", seen)
	}
	if !slices.Equal(names, []string{".BIND", "!first", ".tforge"}) {
		t.Fatal("mutated listing")
	}
}

func TestBindruneCheckoutAmbiguousNames(t *testing.T) {
	if distinctNames([]string{".bind", ".BIND"}) {
		t.Fatal("case collision accepted")
	}
	if err := bindruneScan.checkAuthority([]string{".B\u0130ND"}, func(name string) error {
		t.Fatal("probed ambiguous name", name)
		return nil
	}); err != errUnsafe {
		t.Fatal("ambiguous spelling admitted")
	}
}

func TestBindruneCheckoutRefresh(t *testing.T) {
	root := t.TempDir()
	put(t, root, ".bind/project.yaml", nil)
	selection, err := Bind([]string{"app=" + root})
	must(t, err)
	_, err = scanRoots(selection.roots, DefaultLimits(), nil, bindruneScan)
	must(t, err)
	put(t, root, ".bind/workspace.yaml", nil)
	if got, err := scanRoots(selection.roots, DefaultLimits(), nil, bindruneScan); err != errUnsafe || got != nil {
		t.Fatal("reused stale marker check")
	}
}

func TestBindruneCheckoutIncompleteListing(t *testing.T) {
	root := t.TempDir()
	put(t, root, ".bind/workspace.yaml", nil)
	put(t, root, "!first/go.mod", nil)
	limits := DefaultLimits()
	limits.Entries = 1
	got, err := checkoutScan(t, root, limits, func(_, path string) { t.Fatal("dispatched partial listing", path) })
	must(t, err)
	checkLimit(t, got[0], "entry-limit", ".")
}

func TestBindruneCheckoutDiscardPreviousRoot(t *testing.T) {
	first, second := t.TempDir(), t.TempDir()
	put(t, first, "go.mod", []byte("earlier"))
	put(t, second, ".bind/workspace.yaml", nil)
	selection, err := Bind([]string{"b=" + second, "a=" + first})
	must(t, err)
	visited := false
	got, err := scanRoots(selection.roots, DefaultLimits(), func(id, path string) {
		if id == "a" && path == "go.mod" {
			visited = true
		}
	}, bindruneScan)
	if !visited || err != errUnsafe || got != nil {
		t.Fatal("missing first root or leaked earlier inventory")
	}
}

func TestBindruneCheckoutCaseCollision(t *testing.T) {
	root := t.TempDir()
	must(t, os.Mkdir(filepath.Join(root, ".bind"), 0700))
	if err := os.Mkdir(filepath.Join(root, ".BIND"), 0700); os.IsExist(err) {
		t.Skip("filesystem aliases case variants")
	} else {
		must(t, err)
	}
	put(t, root, "!first/go.mod", nil)
	got, err := checkoutScan(t, root, DefaultLimits(), func(_, path string) { t.Fatal("dispatch before case check", path) })
	if err != errUnsafe || got != nil {
		t.Fatal("case collision accepted")
	}
}
