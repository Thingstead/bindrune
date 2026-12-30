package onboarding

import (
	"encoding/json"
	"os"
	"testing"

	"github.com/Thingstead/bindrune/internal/catalog"
	"github.com/Thingstead/bindrune/internal/presets"
	"github.com/Thingstead/bindrune/internal/review"
	"github.com/Thingstead/bindrune/internal/rune"
)

func previewFixture(t *testing.T, name string) []byte {
	t.Helper()
	raw, err := os.ReadFile("../../docs/bootstrap/m15-shared/" + name + ".json")
	if err != nil {
		t.Fatal(err)
	}
	return raw
}

func TestFreshPlanVersions(t *testing.T) {
	var reference review.Plan
	var vector struct {
		Spec struct{ Components []catalog.Component }
	}
	if err := json.Unmarshal(previewFixture(t, "review-plan"), &reference); err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(previewFixture(t, "catalog"), &vector); err != nil {
		t.Fatal(err)
	}
	bundle, err := presets.Compose(presets.BuiltinPin(), presets.Selection{NewUnconfigured: true})
	if err != nil {
		t.Fatal(err)
	}
	// Independent pins from sorted compact JSON of the shared plan without
	// planDigest. The conflict variant uses the unresolved resolution vector.
	for _, tc := range []struct {
		version, root string
		exit          int
		pin           string
	}{
		{"factory/v1alpha1", ".tforge/", 0, "e2caf0f1c7b9db23ea22aa2df486d724e5407eec35c88d921cc03c99b164367f"},
		{"factory/v1alpha2", ".bind/", 0, "16d2bfdcc3532c653c84fdfd0a02828500b9cfa93a006b19a57312dfad3bb6d4"},
		{"factory/v1alpha1", ".tforge/", 5, "c9ef5204bb1e061f19847843fc8f9a7aca12b4444f6556f249ae5ac8de3eadcb"},
		{"factory/v1alpha2", ".bind/", 5, "d8448745b48d35bc4087b57579a3490136e2ed79eab5d0ad69a120481d8d45f6"},
	} {
		p := reference
		p.APIVersion, p.Changes, p.Decisions, p.Outcome = tc.version, nil, nil, ""
		res := rune.ReviewResult{Exit: tc.exit}
		for _, m := range reference.Decisions {
			res.Managers = append(res.Managers, rune.PlanManager{Repository: m.Repository, ComponentDigest: m.ComponentDigest, Observed: m.Observed, Configured: m.Configured, Effective: m.Effective, Reason: m.Reason})
		}
		if tc.exit == 5 {
			p.InputsDigest = "b323d14d86de02bfe8e974b630741b54b3cb1974b03ce494711621ca8ad77b86"
			m := &res.Managers[1]
			m.Configured, m.Effective, m.Reason = nil, nil, "conflict"
		}
		var d review.Details
		if err := populateFreshPlan(&p, &d, res, vector.Spec.Components, bundle); err != nil {
			t.Fatal(err)
		}
		raw, err := json.Marshal(p)
		if err != nil || hashBytes(raw) != tc.pin {
			t.Fatalf("%s exit %d canonical mismatch: %s (%v)", tc.version, tc.exit, raw, err)
		}
		if tc.exit == 5 {
			if len(d.Files) != 0 {
				t.Fatal("unresolved plan exposed documents")
			}
			continue
		}
		if len(d.Files) != 3 {
			t.Fatal("incomplete file inventory")
		}
		for i, name := range []string{"catalog", "engineering", "configured"} {
			want := tc.root + []string{"catalog.yaml", "profiles/engineering.yaml", "workspace.yaml"}[i]
			f := d.Files[i]
			if f.Path != want || f.After != string(previewFixture(t, name)) || !f.Owned || !f.Cleared || f.Before != "" {
				t.Fatalf("unexpected candidate for %s", want)
			}
		}
	}
}

func TestFreshPlanRejectsInvalidInputs(t *testing.T) {
	for _, name := range []string{"unknown version", "wrong kind", "existing change", "existing decision", "existing file", "unresolved success", "missing conflict", "unexpected exit"} {
		t.Run(name, func(t *testing.T) {
			p := review.Plan{APIVersion: "factory/v1alpha2", Kind: "AdoptionPlan"}
			var d review.Details
			var result rune.ReviewResult
			switch name {
			case "unknown version":
				p.APIVersion = "factory/v1alpha3"
			case "wrong kind":
				p.Kind = "Workspace"
			case "existing change":
				p.Changes = []review.Change{{Path: "prior"}}
			case "existing decision":
				p.Decisions = []review.Decision{{Repository: "prior"}}
			case "existing file":
				d.Files = []review.Document{{Path: "prior"}}
			case "unresolved success":
				result.Managers = []rune.PlanManager{{Reason: "conflict"}}
			case "missing conflict":
				result.Exit = 5
			case "unexpected exit":
				result.Exit = 3
			}
			files, changes := len(d.Files), len(p.Changes)
			if populateFreshPlan(&p, &d, result, nil, presets.Preview{}) == nil || len(d.Files) != files || len(p.Changes) != changes || p.Outcome != "" {
				t.Fatal("invalid input accepted or produced output")
			}
		})
	}
}
