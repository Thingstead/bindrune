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

func bindruneInspect(t *testing.T, s Session) (Session, Inspection) {
	t.Helper()
	scope, _ := fixture(t)
	s, _ = Reduce(s, Select{scope})
	s, r := Reduce(s, Confirm{s.View().Prompt, true})
	if _, ok := s.ScopeFor(r); !ok {
		t.Fatal("missing confirmed scope")
	}
	return s, r
}

func bindruneConflict(t *testing.T) Snapshot {
	t.Helper()
	x := unresolved(t, bindruneSnapshot(t))
	x.Plan.Changes = []Change{}
	x.Details.Files = nil
	return x
}

func TestBindruneSession(t *testing.T) {
	s, req := bindruneInspect(t, StartBindrunePreview())
	s, _ = Reduce(s, Result{req, bindruneConflict(t)})
	v := s.View()
	if v.Phase != "practices" || len(v.Diffs) != 0 || v.PlanDigest != "d8448745b48d35bc4087b57579a3490136e2ed79eab5d0ad69a120481d8d45f6" {
		t.Fatal("decision projection")
	}
	a := Answer{Generation: v.Generation, PlanDigest: v.PlanDigest, Component: v.Focus, Manager: "pnpm"}
	pending, r := s.Choose(a)
	if r == (Replan{}) {
		t.Fatal("missing request")
	}
	done, _ := Reduce(pending, Replanned{r, bindruneSnapshot(t)})
	out := done.View()
	if out.Phase != "review" || len(out.Diffs) != 3 || out.PlanDigest != "16d2bfdcc3532c653c84fdfd0a02828500b9cfa93a006b19a57312dfad3bb6d4" {
		t.Fatalf("resolved phase %s exit %d", out.Phase, out.Exit)
	}
	for _, mode := range []string{"legacy", "policy", "owner"} {
		x := bindruneSnapshot(t)
		switch mode {
		case "legacy":
			x = managerSnapshot(t, "pnpm")
		case "policy":
			x.Plan.PolicyDigest = strings.Repeat("0", 64)
		case "owner":
			x.Plan.Decisions[1].Repository = "demo/api"
		}
		bad, _ := Reduce(pending, Replanned{r, x})
		if bad.View().Phase != "stopped" || len(bad.View().Diffs) != 0 {
			t.Fatalf("accepted %s replan", mode)
		}
	}
	fresh, next := bindruneInspect(t, done)
	fresh, _ = Reduce(fresh, Result{req, bindruneSnapshot(t)})
	if fresh.View().Phase != "inspecting" {
		t.Fatal("replayed inspection")
	}
	fresh, _ = Reduce(fresh, Result{next, bindruneConflict(t)})
	if fresh.View().Phase != "practices" {
		t.Fatal("lost binding policy")
	}
	if _, stale := fresh.Choose(a); stale != (Replan{}) {
		t.Fatal("accepted stale answer")
	}
	fresh, _ = Reduce(fresh, Replanned{r, bindruneSnapshot(t)})
	if fresh.View().Phase != "practices" {
		t.Fatal("accepted stale replan")
	}
	a.Generation = fresh.View().Generation
	current, active := fresh.Choose(a)
	current, _ = Reduce(current, Replanned{r, bindruneSnapshot(t)})
	if current.View().Phase != "replanning" {
		t.Fatal("old result consumed current request")
	}
	current, _ = Reduce(current, Replanned{active, bindruneSnapshot(t)})
	if current.View().Phase != "review" {
		t.Fatal("current request lost")
	}
}

func TestBindruneLegacyReplanRefusal(t *testing.T) {
	scope, _ := fixture(t)
	s, req := inspect(t, scope)
	x := unresolved(t, managerSnapshot(t, "pnpm"))
	x.Plan.Changes = []Change{}
	x.Details.Files = nil
	s, _ = Reduce(s, Result{req, x})
	v := s.View()
	pending, r := s.Choose(Answer{Generation: v.Generation, PlanDigest: v.PlanDigest, Component: v.Focus, Manager: "pnpm"})
	if r == (Replan{}) {
		t.Fatal("expected legacy request")
	}
	bad, _ := Reduce(pending, Replanned{r, bindruneSnapshot(t)})
	if bad.View().Phase != "stopped" || len(bad.View().Diffs) != 0 {
		t.Fatal("legacy session admitted alpha2")
	}
}

func TestBindruneSessionRefusal(t *testing.T) {
	s, req := bindruneInspect(t, StartBindrunePreview())
	initial, _ := Reduce(s, Result{req, bindruneConflict(t)})
	v := initial.View()
	pending, r := initial.Choose(Answer{Generation: v.Generation, PlanDigest: v.PlanDigest, Component: v.Focus, Manager: "pnpm"})
	for _, name := range []string{"legacy", "unknown", "missing", "verified", "revision", "baseline", "no details", "hash", "mixed", "decision changes", "decision nil", "decision details", "foreign component"} {
		t.Run(name, func(t *testing.T) {
			x := bindruneSnapshot(t)
			switch name {
			case "legacy":
				x = managerSnapshot(t, "pnpm")
			case "unknown":
				x.Plan.APIVersion = "factory/v1alpha3"
			case "missing":
				x.Baseline = "missing"
			case "verified":
				x.Baseline = "verified"
				x.Revision = x.Plan.InputsDigest
			case "revision":
				x.Revision = x.Plan.InputsDigest
			case "baseline":
				x.Plan.BaselineDigest = x.Plan.InputsDigest
			case "no details":
				x.Details = nil
			case "hash":
				x.Plan.Changes[2].After = &x.Plan.InputsDigest
			case "mixed":
				x.Plan.Changes[1].Path = ".tforge/profiles/engineering.yaml"
				x.Details.Files[1].Path = x.Plan.Changes[1].Path
			case "decision changes":
				x = unresolved(t, x)
				x.Details.Files = nil
			case "decision nil":
				x = bindruneConflict(t)
				x.Plan.Changes = nil
			case "decision details":
				x = bindruneConflict(t)
				x.Details = nil
			case "foreign component":
				x.Components[0].Repository = "foreign"
			}
			bad, _ := Reduce(s, Result{req, x})
			retry, _ := Reduce(pending, Replanned{r, x})
			for _, v := range []View{bad.View(), retry.View()} {
				if v.Phase != "stopped" || v.PlanDigest != "" || v.Generation != nil || len(v.Diffs)+len(v.Sources)+len(v.Managers) != 0 {
					t.Fatal("unsafe disclosure")
				}
			}
		})
	}
}

func TestBindruneReviewRoots(t *testing.T) {
	for _, root := range []string{".bind", ".TFORGE", ".BiNd", ".tFoRgE"} {
		for _, suffix := range []string{"", "/nested"} {
			for _, dest := range []bool{false, true} {
				scope, _ := fixture(t)
				if dest {
					scope.Destination = "/other/" + root + suffix
				} else {
					scope.Bindings[0].Root = "/demo/app/" + root + suffix
				}
				s, _ := Reduce(StartBindrunePreview(), Select{scope})
				if s.View().Exit != 3 || s.View().Prompt != nil {
					t.Fatal("protected scope offered")
				}
			}
		}
	}
}
