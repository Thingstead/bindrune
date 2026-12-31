//go:build darwin || linux

package workspace

import (
	"io/fs"
	"os"
	"path/filepath"
	"slices"
	"testing"
)

func freshScope(t *testing.T, w, repo string) *OnboardingScope {
	t.Helper()
	s, err := bindOnboarding(w, []string{"app=" + repo}, bindruneScan)
	must(t, err)
	t.Cleanup(func() { must(t, s.Close()) })
	return s
}

func refuseFresh(t *testing.T, w, repo string) {
	t.Helper()
	s, err := bindOnboarding(w, []string{"app=" + repo}, bindruneScan)
	if s != nil {
		s.Close()
		t.Fatal("unsafe scope returned")
	}
	if err != errUnsafe {
		t.Fatalf("unexpected refusal: %v", err)
	}
}

func TestBindruneDestination(t *testing.T) {
	for _, name := range []string{".tforge", ".bind"} {
		for _, kind := range []string{"empty", "seed", "file", "link", "both"} {
			t.Run(name+"/"+kind, func(t *testing.T) {
				w, repo := t.TempDir(), t.TempDir()
				target := filepath.Join(w, name)
				switch kind {
				case "seed":
					put(t, target, "project.yaml", nil)
				case "file":
					must(t, os.WriteFile(target, nil, 0600))
				case "link":
					must(t, os.Symlink("missing", target))
				case "both":
					for _, n := range []string{".tforge", ".bind"} {
						must(t, os.Mkdir(filepath.Join(w, n), 0700))
					}
				default:
					must(t, os.Mkdir(target, 0700))
				}
				refuseFresh(t, w, repo)
			})
		}
	}
}

func TestBindruneRoutes(t *testing.T) {
	for _, layout := range []string{"parent", "independent"} {
		for _, name := range []string{".tforge", ".bind"} {
			t.Run(layout+"/"+name, func(t *testing.T) {
				w := t.TempDir()
				base := w
				if layout == "independent" {
					base = t.TempDir()
				}
				mid := filepath.Join(base, "selected")
				repo := filepath.Join(mid, "app")
				put(t, repo, "go.mod", []byte("visible"))
				for _, dir := range []string{".bind", ".tforge"} {
					put(t, repo, dir+"/project.yaml", nil)
					put(t, repo, dir+"/go.mod", nil)
				}
				put(t, base, "sibling/.bind/workspace.yaml", nil)
				if layout == "independent" {
					put(t, mid, name+"/workspace.yaml", nil)
				}
				s := freshScope(t, w, repo)
				if !s.FreshDestination() || s.ParentDestination() != (layout == "parent") {
					t.Fatal("bad layout")
				}
				got, err := s.ScanInputs(DefaultLimits())
				must(t, err)
				if len(got) != 1 || len(got[0].Files) != 1 || got[0].Files[0].Path != "go.mod" {
					t.Fatal("protected inputs exposed")
				}
				put(t, repo, name+"/workspace.yaml", nil)
				if s.Current() {
					t.Fatal("checkout marker ignored")
				}
				refuseFresh(t, w, repo)
				if layout == "parent" {
					must(t, os.Remove(filepath.Join(repo, name, "workspace.yaml")))
					put(t, mid, name+"/workspace.yaml", nil)
					refuseFresh(t, w, repo)
				}
			})
		}
	}
}

func TestBindruneProtectedPaths(t *testing.T) {
	w, base := t.TempDir(), t.TempDir()
	for _, name := range []string{".bind", ".BIND", ".tforge", ".TFORGE", ".B\u0130ND"} {
		root := filepath.Join(base, name)
		nested := filepath.Join(root, "app")
		must(t, os.MkdirAll(nested, 0700))
		for _, path := range []string{root, nested} {
			refuseFresh(t, w, path)
			refuseFresh(t, path, w)
		}
	}
}

func TestBindruneCollisionDuringScan(t *testing.T) {
	w, repo := t.TempDir(), t.TempDir()
	put(t, repo, "go.mod", nil)
	s := freshScope(t, w, repo)
	got, err := s.scanInputs(DefaultLimits(), func(_, path string) {
		if path == "go.mod" {
			must(t, os.Mkdir(filepath.Join(w, ".bind"), 0700))
		}
	})
	if err != errUnsafe || got != nil {
		t.Fatal("returned stale inventory")
	}
	must(t, os.Remove(filepath.Join(w, ".bind")))
	if s.Current() || s.FreshDestination() {
		t.Fatal("refused scope revived")
	}
	freshScope(t, w, repo)
}

func TestBindruneDestinationOrder(t *testing.T) {
	for _, tc := range []struct {
		first  error
		second error
		want   bool
		count  int
	}{
		{fs.ErrPermission, fs.ErrNotExist, false, 1},
		{fs.ErrNotExist, fs.ErrPermission, false, 2},
		{fs.ErrNotExist, fs.ErrNotExist, true, 2},
	} {
		var seen []string
		ok := freshBoundary(nil, func(_ *os.File, name string) (*os.File, error) {
			seen = append(seen, name)
			if len(seen) == 1 {
				return nil, tc.first
			}
			return nil, tc.second
		})
		if ok != tc.want || !slices.Equal(seen, []string{".tforge", ".bind"}[:tc.count]) {
			t.Fatalf("unexpected probes %v", seen)
		}
	}
}

func TestBindruneRouteRecheck(t *testing.T) {
	for _, change := range []string{"destination", "route", "checkout", "marker", "link"} {
		t.Run(change, func(t *testing.T) {
			w := filepath.Join(t.TempDir(), "workspace")
			mid := filepath.Join(w, "selected")
			repo := filepath.Join(mid, "app")
			put(t, repo, "go.mod", []byte("discoverable"))
			s := freshScope(t, w, repo)
			switch change {
			case "marker":
				put(t, mid, ".bind/workspace.yaml", nil)
			case "link":
				must(t, os.Symlink(t.TempDir(), filepath.Join(mid, ".bind")))
			default:
				target := map[string]string{"destination": w, "route": mid, "checkout": repo}[change]
				must(t, os.Rename(target, target+".old"))
				put(t, repo, "go.mod", []byte("discoverable"))
			}
			got, err := s.scanInputs(DefaultLimits(), func(_, path string) { t.Fatal("dispatched on stale scope", path) })
			if err != errUnsafe || got != nil || s.Current() {
				t.Fatal("stale scope survived")
			}
		})
	}
}

func TestBindruneScopeCompatibility(t *testing.T) {
	root := t.TempDir()
	w := filepath.Join(root, "workspace")
	repo := filepath.Join(w, "repo")
	must(t, os.MkdirAll(repo, 0700))
	refuseFresh(t, w, w)
	refuseFresh(t, w, root)
	if s, err := bindOnboarding(w, []string{"app=" + repo, "other=" + t.TempDir()}, bindruneScan); s != nil || err != errUnsafe {
		t.Fatal("mixed roots accepted")
	}
	put(t, w, ".bind/workspace.yaml", nil)
	legacy, err := BindOnboarding(w, []string{"app=" + repo})
	must(t, err)
	defer legacy.Close()
	if !legacy.FreshDestination() {
		t.Fatal("legacy destination scope changed")
	}
	refuseFresh(t, w, repo)
	put(t, w, ".tforge/project.yaml", nil)
	if !legacy.Current() || legacy.FreshDestination() {
		t.Fatal("legacy baseline behavior changed")
	}
}

func TestBindruneOccupiedStopsProbing(t *testing.T) {
	root := t.TempDir()
	must(t, os.Mkdir(filepath.Join(root, ".tforge"), 0700))
	dir, err := filepath.EvalSymlinks(root)
	must(t, err)
	parent, err := os.Open(dir)
	must(t, err)
	defer parent.Close()
	var opened *os.File
	if freshBoundary(parent, func(p *os.File, name string) (*os.File, error) {
		if p != parent || name != ".tforge" || opened != nil {
			t.Fatal("unexpected probe", name)
		}
		opened, err = onboardingChild(p, name)
		must(t, err)
		return opened, nil
	}) || opened == nil {
		t.Fatal("occupied destination accepted")
	}
	if _, err := opened.Stat(); err == nil {
		t.Fatal("child handle leaked")
	}
}

func TestBindruneMarkerProbeScope(t *testing.T) {
	for _, layout := range []string{"parent", "independent"} {
		t.Run(layout, func(t *testing.T) {
			base, err := filepath.EvalSymlinks(t.TempDir())
			must(t, err)
			w := base
			if layout == "independent" {
				w = t.TempDir()
			}
			mid := filepath.Join(base, "selected")
			repo := filepath.Join(mid, "app")
			put(t, repo, ".bind/project.yaml", nil)
			put(t, base, "sibling/.tforge/workspace.yaml", nil)
			s := freshScope(t, w, repo)
			want := []string{repo + "/.tforge", repo + "/.bind"}
			if layout == "parent" {
				want = append([]string{mid + "/.tforge", mid + "/.bind"}, want...)
			}
			for _, pins := range [][]os.FileInfo{nil, s.repositories[0].ancestors} {
				var seen []string
				checked, err := bindruneScan.walkRoute(repo, pins, &s.destination, func(parent *os.File, name string) bool {
					seen = append(seen, filepath.Join(parent.Name(), name))
					return noWorkspaceMarker(parent, name)
				})
				must(t, err)
				must(t, checked.root.Close())
				if !slices.Equal(seen, want) {
					t.Fatalf("unexpected marker probes %v", seen)
				}
			}
		})
	}
}

func TestBindruneScanFailureRetiresScope(t *testing.T) {
	w, repo := t.TempDir(), t.TempDir()
	put(t, repo, "go.mod", nil)
	s := freshScope(t, w, repo)
	marker := filepath.Join(repo, "nested/.bind/workspace.yaml")
	put(t, repo, "nested/.bind/workspace.yaml", nil)
	if !s.Current() {
		t.Fatal("route check inspected nested content")
	}
	if got, err := s.ScanInputs(DefaultLimits()); err != errUnsafe || got != nil {
		t.Fatal("nested marker admitted")
	}
	must(t, os.Remove(marker))
	if s.Current() || s.FreshDestination() {
		t.Fatal("failed selection revived")
	}
	if got, err := s.scanInputs(DefaultLimits(), func(_, path string) { t.Fatal("dispatched after refusal", path) }); err != errUnsafe || got != nil {
		t.Fatal("scan retried")
	}
	freshScope(t, w, repo)
}
