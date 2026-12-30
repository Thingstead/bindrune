package review

import (
	"crypto/sha256"
	"fmt"
	"strings"
	"testing"
)

func bindruneSnapshot(t *testing.T) Snapshot {
	t.Helper()
	x := managerSnapshot(t, "pnpm")
	x.Plan.APIVersion = "factory/v1alpha2"
	for i, c := range x.Plan.Changes {
		path := strings.Replace(c.Path, ".tforge/", ".bind/", 1)
		x.Plan.Changes[i].Path = path
		x.Details.Files[i].Path = path
	}
	return x
}

func TestBindruneProjection(t *testing.T) {
	x := bindruneSnapshot(t)
	rows, ok := diffs(x.Plan, x.Details.Files)
	if !ok || len(rows) != 3 || digest(x.Plan) != "16d2bfdcc3532c653c84fdfd0a02828500b9cfa93a006b19a57312dfad3bb6d4" {
		t.Fatal("planned projection")
	}
	scope, _ := fixture(t)
	if display(t, scope, x).Phase != "stopped" {
		t.Fatal("unqualified session admitted")
	}
	x = unresolved(t, x)
	x.Plan.Changes = []Change{}
	x.Details.Files = nil
	if rows, ok := diffs(x.Plan, nil); !ok || len(rows) != 0 || digest(x.Plan) != "d8448745b48d35bc4087b57579a3490136e2ed79eab5d0ad69a120481d8d45f6" {
		t.Fatal("decision-only projection")
	}
	if display(t, scope, x).Phase != "stopped" {
		t.Fatal("unqualified decision session admitted")
	}
}

func TestBindruneProjectionRefusesSubstitution(t *testing.T) {
	for _, name := range []string{"nil changes", "nil decisions", "bad metadata", "bad spec", "mixed", "legacy as new", "relabeled", "unknown", "missing", "update", "document version", "document kind", "duplicate version", "unresolved", "spurious decision"} {
		t.Run(name, func(t *testing.T) {
			x := bindruneSnapshot(t)
			p, f := &x.Plan, x.Details.Files
			switch name {
			case "nil changes":
				p.Outcome = "needs_decision"
				p.Decisions[1].Effective = nil
				p.Changes = nil
				f = nil
			case "nil decisions":
				p.Decisions = nil
			case "bad metadata", "bad spec":
				meta, spec := "{}", "{}"
				if name == "bad metadata" {
					meta = "[]"
				} else {
					spec = "null"
				}
				f[0].After = fmt.Sprintf("{\n  \"apiVersion\": \"factory/v1alpha1\",\n  \"kind\": \"Catalog\",\n  \"metadata\": %s,\n  \"spec\": %s\n}\n", meta, spec)
				h := fmt.Sprintf("%x", sha256.Sum256([]byte(f[0].After)))
				p.Changes[0].After = &h
			case "mixed":
				p.Changes[1].Path = ".tforge/profiles/engineering.yaml"
				f[1].Path = p.Changes[1].Path
			case "legacy as new":
				for i := range f {
					f[i].Path = strings.Replace(f[i].Path, ".bind/", ".tforge/", 1)
					p.Changes[i].Path = f[i].Path
				}
			case "relabeled":
				p.APIVersion = "factory/v1alpha1"
			case "unknown":
				p.APIVersion = "factory/v1alpha3"
			case "missing":
				p.Changes = p.Changes[:2]
				f = f[:2]
			case "update":
				f[0].Before = "before"
				h := fmt.Sprintf("%x", sha256.Sum256([]byte(f[0].Before)))
				p.Changes[0].Before = &h
				p.Changes[0].Action = "update"
			case "document version", "document kind", "duplicate version":
				old, new := "factory/v1alpha1", "factory/v1alpha2"
				if name == "duplicate version" {
					old, new = `"apiVersion":`, `"apiVersion": "factory/v1alpha2", "apiVersion":`
				}
				if name == "document kind" {
					old, new = "Catalog", "Profile"
				}
				f[0].After = strings.Replace(f[0].After, old, new, 1)
				h := fmt.Sprintf("%x", sha256.Sum256([]byte(f[0].After)))
				p.Changes[0].After = &h
			case "unresolved":
				p.Decisions[1].Effective = nil
			case "spurious decision":
				p.Outcome = "needs_decision"
				p.Changes = []Change{}
				f = nil
			}
			if rows, ok := diffs(*p, f); ok || len(rows) != 0 {
				t.Fatal("exposed rejected plan")
			}
		})
	}
}
