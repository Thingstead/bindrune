//go:build darwin || linux

package onboarding

import (
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"testing"

	"github.com/Thingstead/bindrune/internal/review"
	"github.com/Thingstead/bindrune/internal/workspace"
)

func plannerFile(t *testing.T, root, name string) {
	t.Helper()
	p := filepath.Join(root, name)
	if err := os.MkdirAll(filepath.Dir(p), 0700); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(p, []byte("{}"), 0600); err != nil {
		t.Fatal(err)
	}
}

func plannerScope(t *testing.T, dest, repo string, bind func(string, []string) (*workspace.OnboardingScope, error)) *workspace.OnboardingScope {
	t.Helper()
	s, err := bind(dest, []string{"demo/app=" + repo})
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		if err := s.Close(); err != nil {
			t.Error(err)
		}
	})
	return s
}

func checkBindruneFiles(t *testing.T, x review.Snapshot) {
	t.Helper()
	if !x.Safe || !x.Complete || x.Plan.APIVersion != "factory/v1alpha2" || x.Plan.Outcome != "planned" ||
		x.Details == nil || len(x.Plan.Changes) != 3 || len(x.Details.Files) != 3 {
		t.Fatalf("incomplete preview: version %q, outcome %q, %d changes", x.Plan.APIVersion, x.Plan.Outcome, len(x.Plan.Changes))
	}
	for i, name := range []string{"catalog.yaml", "profiles/engineering.yaml", "workspace.yaml"} {
		f, c := x.Details.Files[i], x.Plan.Changes[i]
		if f.Path != ".bind/"+name || c.Path != f.Path || c.Action != "create" || c.After == nil || *c.After != hashBytes([]byte(f.After)) {
			t.Fatalf("invalid creation or digest for %s", name)
		}
	}
}

func reviewPreview(t *testing.T, dest, repo string, x review.Snapshot) review.Session {
	t.Helper()
	scope := review.Scope{Destination: dest, Name: "demo", Bindings: []review.Binding{{ID: "demo/app", Root: repo}}}
	s, _ := review.Reduce(review.StartBindrunePreview(), review.Select{Scope: scope})
	s, req := review.Reduce(s, review.Confirm{Prompt: s.View().Prompt, Inspect: true})
	s, _ = review.Reduce(s, review.Result{Request: req, Snapshot: x})
	return s
}

func checkPreviewView(t *testing.T, s review.Session, x review.Snapshot) {
	t.Helper()
	v := s.View()
	raw, err := json.Marshal(x.Plan)
	if err != nil || v.Phase != "review" || v.Layout != x.Plan.Layout || v.PlanDigest != hashBytes(raw) || len(v.Diffs) != 3 {
		t.Fatalf("review phase %q, exit %d, diffs %d", v.Phase, v.Exit, len(v.Diffs))
	}
	for i, d := range v.Diffs {
		if d.Document != x.Details.Files[i] || d.Action != "create" {
			t.Fatalf("review changed file %d", i)
		}
	}
}

func TestBindrunePlanner(t *testing.T) {
	for _, layout := range []string{"parent", "independent"} {
		t.Run(layout, func(t *testing.T) {
			dest := t.TempDir()
			repo := filepath.Join(dest, "app")
			if layout == "independent" {
				repo = t.TempDir()
			}
			plannerFile(t, repo, "web/package.json")
			plannerFile(t, repo, "web/package-lock.json")
			r := BuiltinResources()
			old, oldPin, err := FreshPreview(plannerScope(t, dest, repo, workspace.BindOnboarding), "demo", r, nil)
			if err != nil || old.Plan.APIVersion != "factory/v1alpha1" || old.Details == nil || len(old.Details.Files) != 3 {
				t.Fatalf("legacy preview: %v", err)
			}
			plannerFile(t, repo, "web/pnpm-lock.yaml")
			legacy, _, err := FreshPreview(plannerScope(t, dest, repo, workspace.BindOnboarding), "demo", r, nil)
			if err != nil || legacy.Plan.APIVersion != "factory/v1alpha1" || legacy.Plan.Outcome != "needs_decision" ||
				len(legacy.Plan.Changes) != 0 || legacy.Details == nil || len(legacy.Details.Files) != 0 {
				t.Fatalf("legacy conflict: %v", err)
			}
			if err := os.Remove(filepath.Join(repo, "web/pnpm-lock.yaml")); err != nil {
				t.Fatal(err)
			}
			for _, root := range []string{".bind", ".tforge"} {
				plannerFile(t, repo, root+"/hidden/package.json")
			}
			s := plannerScope(t, dest, repo, workspace.BindFreshPreview)
			got, pin, err := FreshPreview(s, "demo", r, nil)
			if err != nil {
				t.Fatal(err)
			}
			checkBindruneFiles(t, got)
			checkPreviewView(t, reviewPreview(t, dest, repo, got), got)
			if pin == "" || pin != oldPin || got.Plan.Layout != layout {
				t.Fatal("unexpected layout or practice pin")
			}
			for i, name := range []string{"catalog.yaml", "profiles/engineering.yaml", "workspace.yaml"} {
				if old.Details.Files[i].Path != ".tforge/"+name || old.Details.Files[i].After != got.Details.Files[i].After {
					t.Fatalf("legacy document mismatch for %s", name)
				}
			}
			plannerFile(t, repo, "web/pnpm-lock.yaml")
			conflict, next, err := FreshPreview(s, "demo", r, nil)
			p := conflict.Plan
			if err != nil || next == pin || next == "" ||
				p.APIVersion != "factory/v1alpha2" || p.Outcome != "needs_decision" ||
				len(p.Decisions) != 1 || len(p.Changes) != 0 || conflict.Details == nil || len(conflict.Details.Files) != 0 {
				t.Fatalf("conflict: %v", err)
			}
			session := reviewPreview(t, dest, repo, conflict)
			v := session.View()
			if v.Phase != "practices" || v.Focus != p.Decisions[0].ComponentDigest || len(v.Diffs) != 0 {
				t.Fatal("expected only a manager question")
			}
			pending, req := session.Choose(review.Answer{Generation: v.Generation, PlanDigest: v.PlanDigest, Component: v.Focus, Manager: "npm"})
			choice := ManagerSelection{Component: req.Answer().Component, Manager: req.Answer().Manager}
			resolved, again, err := FreshPreview(s, "demo", r, []ManagerSelection{choice})
			checkBindruneFiles(t, resolved)
			done, _ := review.Reduce(pending, review.Replanned{Request: req, Snapshot: resolved})
			checkPreviewView(t, done, resolved)
			if err != nil || again != next {
				t.Fatalf("replan: %v", err)
			}
			for _, root := range []string{".bind", ".tforge"} {
				if _, err := os.Lstat(filepath.Join(dest, root)); !os.IsNotExist(err) {
					t.Fatalf("unexpected destination %s", root)
				}
			}
		})
	}
}

func TestBindrunePlannerRefusal(t *testing.T) {
	for _, layout := range []string{"parent", "independent"} {
		for _, root := range []string{".bind", ".tforge"} {
			for _, location := range []string{"destination", "checkout"} {
				t.Run(layout+"/"+location+"/"+root, func(t *testing.T) {
					dest := t.TempDir()
					repo := filepath.Join(dest, "app")
					if layout == "independent" {
						repo = t.TempDir()
					}
					dir, name := dest, root
					if location == "checkout" {
						dir, name = repo, root+"/workspace.yaml"
					}
					plannerFile(t, repo, "web/package.json")
					plannerFile(t, repo, "web/package-lock.json")
					s := plannerScope(t, dest, repo, workspace.BindFreshPreview)
					preview := func(s *workspace.OnboardingScope) (review.Snapshot, string, error) {
						return FreshPreview(s, "demo", BuiltinResources(), nil)
					}
					if _, _, err := preview(s); err != nil {
						t.Fatal(err)
					}
					plannerFile(t, dir, name)
					for _, removed := range []bool{false, true} {
						if removed {
							if err := os.Remove(filepath.Join(dir, name)); err != nil {
								t.Fatal(err)
							}
						}
						got, pin, err := preview(s)
						if err != workspace.ErrInvalidBinding || pin != "" || !reflect.DeepEqual(got, review.Snapshot{}) {
							t.Fatalf("leaked preview after refusal (removed=%v): %v", removed, err)
						}
					}
					if _, _, err := preview(plannerScope(t, dest, repo, workspace.BindFreshPreview)); err != nil {
						t.Fatal(err)
					}
				})
			}
		}
	}
}
