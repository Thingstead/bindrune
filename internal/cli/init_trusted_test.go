//go:build darwin || linux

package cli

import (
	"bytes"
	"encoding/json"
	"io"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/Thingstead/thingstead-forge/internal/onboarding"
	"github.com/Thingstead/thingstead-forge/internal/ravn/readiness"
	"github.com/Thingstead/thingstead-forge/internal/review"
)

func trustedResources(layout string) onboarding.Resources {
	r := initResources()
	web := review.Component{Repository: "demo/app", Stack: "node", Path: "web/package.json"}.ID()
	r.Reviewed = &onboarding.ReviewedManagers{
		Workspace: "demo", Layout: layout,
		InputsDigest: "6b1cb06a9dfdc2cc79a8e4477b1bdc1fb5b63efc65f229b2bf2edeaf0428ecad",
		Choices:      []onboarding.ManagerSelection{{Component: web, Manager: "pnpm"}},
	}
	return r
}

func TestTrustedInitStreams(t *testing.T) {
	const summary = `Preview only   demo   planned
create .tforge/catalog.yaml (catalog)
create .tforge/profiles/engineering.yaml (practices)
create .tforge/workspace.yaml (workspace)
demo/api 2648cf654deebf382a26ada5d12c07233b817325d1f5852bd5e9c094a25b273c   nuget (observed)
demo/app 05e944ce24ce6141b30a624c4853808093f8657068c2dbc13020e7a09db98435   pnpm (override)
Local ready   Deployment blocked
`
	root := planFixture(t, false)
	before := snapshot(t, root)
	for _, dest := range []string{".", "dest"} {
		layout := "parent"
		if dest == "dest" {
			layout = "independent"
		}
		r := trustedResources(layout)
		in := planInput(t, root, dest)
		in.InputTTY, in.OutputTTY = true, true
		host := prepareReview(t, "2", "2", "D", "A", "2")
		guided := runInitPreview(t.Context(), in, host.host, initResources)
		wire := planWire(t, guided, 0)
		if guided.Stdout != summary+wire+"\n" {
			t.Fatalf("%s: unexpected guided preview", layout)
		}
		if layout == "parent" {
			var plan map[string]any
			check(t, json.Unmarshal(shared(t, "review-plan"), &plan))
			raw, err := json.Marshal(plan)
			check(t, err)
			if wire != string(raw) {
				t.Fatal("different shared reviewed plan")
			}
		}
		for _, format := range []string{"json", "text"} {
			want := wire + "\n"
			if format == "text" {
				want = summary + want
			}
			a, b := "demo/app="+filepath.Join(root, "app"), "demo/api="+filepath.Join(root, "api")
			for range 2 {
				a, b = b, a
				args := []string{"--name", "demo", "--workspace", filepath.Join(root, dest), "--repo", a, "--repo", b, "--format", format}
				for _, line := range []string{"", "yes\n"} {
					rd, wr, err := os.Pipe()
					check(t, err)
					_, err = wr.WriteString(line)
					check(t, err)
					check(t, wr.Close())
					var out, diag bytes.Buffer
					code := runInitWithSource(args, rd, &out, &diag, func() onboarding.Resources { return r })
					left, err := io.ReadAll(rd)
					check(t, err)
					check(t, rd.Close())
					if code != 0 || diag.Len() != 0 || string(left) != line || out.String() != want {
						t.Fatalf("%s %s exit %d, incorrect preview or consumed input", layout, format, code)
					}
				}
			}
		}
	}
	if !reflect.DeepEqual(before, snapshot(t, root)) {
		t.Fatal("preview changed workspace")
	}
}

func TestTrustedInitComponentDiagnostic(t *testing.T) {
	in := planInput(t, planFixture(t, false), ".")
	for _, tc := range []struct {
		name, id string
		exit     int
	}{
		{"missing", "", 4},
		{"short", strings.Repeat("a", 63), 4},
		{"long", strings.Repeat("a", 65), 4},
		{"uppercase", strings.Repeat("A", 64), 4},
		{"nonhex", strings.Repeat("g", 64), 4},
		{"absent", strings.Repeat("a", 64), 6},
	} {
		t.Run(tc.name, func(t *testing.T) {
			src := func() onboarding.Resources {
				r := trustedResources("parent")
				r.Reviewed.Choices[0].Component = tc.id
				return r
			}
			for _, mode := range []string{"json", "text", "guided"} {
				q := in
				q.Format = mode
				h := reviewHost{}
				if mode == "guided" {
					q.Format = "text"
					q.InputTTY, q.OutputTTY = true, true
					h = prepareReview(t, "2").host
				}
				if got := runInitPreview(t.Context(), q, h, src); got != refused(tc.exit) {
					t.Errorf("%s: expected refusal %d, got exit %d", mode, tc.exit, got.Exit)
				}
			}
		})
	}
}

func TestTrustedInitRejectsForeignOrIncompleteReview(t *testing.T) {
	root := planFixture(t, false)
	in := planInput(t, root, ".")
	in.Format = "json"
	for _, tc := range []struct {
		name   string
		exit   int
		change func(*onboarding.Resources)
	}{
		{"wrong workspace", 6, func(r *onboarding.Resources) { r.Reviewed.Workspace = "elsewhere" }},
		{"wrong layout", 6, func(r *onboarding.Resources) { r.Reviewed.Layout = "independent" }},
		{"wrong digest", 6, func(r *onboarding.Resources) { r.Reviewed.InputsDigest = strings.Repeat("0", 64) }},
		{"different choice", 6, func(r *onboarding.Resources) { r.Reviewed.Choices[0].Manager = "npm" }},
		{"missing digest", 4, func(r *onboarding.Resources) { r.Reviewed.InputsDigest = "" }},
		{"missing manager", 4, func(r *onboarding.Resources) { r.Reviewed.Choices[0].Manager = "" }},
		{"stale before malformed", 4, func(r *onboarding.Resources) {
			r.Reviewed.Choices = []onboarding.ManagerSelection{{Component: strings.Repeat("a", 64), Manager: "pnpm"}, {Component: "bad", Manager: "npm"}}
		}},
		{"malformed before stale", 4, func(r *onboarding.Resources) {
			r.Reviewed.Choices = []onboarding.ManagerSelection{{Component: "bad", Manager: "npm"}, {Component: strings.Repeat("a", 64), Manager: "pnpm"}}
		}},
		{"empty choices", 4, func(r *onboarding.Resources) { r.Reviewed.Choices = nil }},
		{"duplicate", 4, func(r *onboarding.Resources) { r.Reviewed.Choices = append(r.Reviewed.Choices, r.Reviewed.Choices[0]) }},
		{"unobserved", 4, func(r *onboarding.Resources) { r.Reviewed.Choices[0].Manager = "bun" }},
		{"missing route", 4, func(r *onboarding.Resources) { r.Routes = r.Routes[1:] }},
		{"different valid policy", 6, func(r *onboarding.Resources) {
			r.AllowedNode = []string{"npm", "pnpm", "yarn"}
			r.PolicyDigest = "4af3f31ec41db0447870c4cf5338ad6940e923c26c5ca32e2887c8ebbe7fe3cc"
		}},
		{"wrong policy", 4, func(r *onboarding.Resources) { r.AllowedNode = []string{"npm"} }},
		{"builtin injection", 4, func(r *onboarding.Resources) {
			m := r.Reviewed
			*r = onboarding.BuiltinResources()
			r.Reviewed = m
		}},
	} {
		t.Run(tc.name, func(t *testing.T) {
			r := trustedResources("parent")
			tc.change(&r)
			if got := runInitPreview(t.Context(), in, reviewHost{}, func() onboarding.Resources { return r }); got != refused(tc.exit) {
				t.Fatal(got)
			}
		})
	}
	// A valid change to inventory invalidates the reviewed resolution.
	check(t, os.WriteFile(filepath.Join(root, "app/web/package.json"), []byte("{ }"), 0600))
	if got := runInitPreview(t.Context(), in, reviewHost{}, func() onboarding.Resources { return trustedResources("parent") }); got != refused(6) {
		t.Fatal(got)
	}
}

func TestTrustedInitSession(t *testing.T) {
	root := planFixture(t, true)
	in := planInput(t, root, ".")
	in.InputTTY, in.OutputTTY = true, true
	// Derive the extended pin through the existing interactive path.
	first := prepareReview(t, "2", "2", "D", "A", "2")
	expected := planWire(t, runInitPreview(t.Context(), in, first.host, initResources), 0)
	var original review.Plan
	check(t, json.Unmarshal([]byte(expected), &original))
	r := trustedResources("parent")
	r.Reviewed.InputsDigest = original.InputsDigest
	admin := review.Component{Repository: "demo/app", Stack: "node", Path: "admin/package.json"}.ID()
	foundAdmin := false
	for _, d := range original.Decisions {
		if d.ComponentDigest == admin && d.Effective != nil && *d.Effective == "npm" {
			foundAdmin = true
		}
	}
	if !foundAdmin {
		t.Fatal("missing admin npm decision")
	}
	calls := 0
	run := func(exit int, keys ...string) string {
		t.Helper()
		calls = 0
		host := prepareReview(t, keys...)
		out := runInitPreview(t.Context(), in, host.host, func() onboarding.Resources {
			calls++
			return r
		})
		if host.restored != 1 || len(host.offers) != 0 || len(host.keys) != 0 {
			t.Fatal("session failed to restore, offered a write or skipped input")
		}
		if exit == 130 {
			if out != refused(130) || calls != 0 {
				t.Fatal("decline reached provider", out, calls)
			}
			return ""
		}
		return planWire(t, out, exit)
	}
	run(130, "1")
	if run(0, "2", "D", "A", "2") != expected || calls != 2 {
		t.Fatal("reviewed choice was not refreshed")
	}
	var edited review.Plan
	check(t, json.Unmarshal([]byte(run(0, "2", "1", "1", "D", "A", "2")), &edited))
	if edited.InputsDigest == original.InputsDigest || len(edited.Decisions) != 3 || len(edited.Changes) != 3 {
		t.Fatal("incorrect replan")
	}
	for i, d := range edited.Decisions {
		if d.ComponentDigest == r.Reviewed.Choices[0].Component {
			if d.Effective == nil || *d.Effective != "npm" {
				t.Fatal("web edit lost")
			}
		} else if !reflect.DeepEqual(d, original.Decisions[i]) {
			t.Fatal("edit changed sibling")
		}
	}
	if run(0, "2", "D", "A", "2") != expected {
		t.Fatal("edit escaped session")
	}
}

func TestTrustedInitFreshness(t *testing.T) {
	in := planInput(t, planFixture(t, false), ".")
	in.Format = "json"
	r := trustedResources("parent")
	run := func() review.Plan {
		var p review.Plan
		wire := planWire(t, runInitPreview(t.Context(), in, reviewHost{}, func() onboarding.Resources { return r }), 0)
		check(t, json.Unmarshal([]byte(wire), &p))
		return p
	}
	expected := run()
	if expected.Readiness.Local != "ready" {
		t.Fatal(expected.Readiness)
	}
	expected.Readiness.Local = "blocked"
	r.Proofs.Now = 150
	if !reflect.DeepEqual(run(), expected) {
		t.Fatal("expiry changed practices or retained readiness")
	}
	r = trustedResources("parent")
	r.Routes[0].Claims = nil
	if !reflect.DeepEqual(run(), expected) {
		t.Fatal("proof loss changed practices or retained readiness")
	}
	r = trustedResources("parent")
	proof := r.Routes[0].Claims[readiness.Read]
	obs := r.Proofs.Observations[proof]
	obs.Status = readiness.Revoked
	r.Proofs.Observations[proof] = obs
	if !reflect.DeepEqual(run(), expected) {
		t.Fatal("proof revocation changed practices or retained readiness")
	}
	in.Format = "text"
	in.InputTTY, in.OutputTTY = true, true
	for _, kind := range []string{"expiry", "revoked review", "changed digest"} {
		host := prepareReview(t, "2", "D", "A", "2")
		calls := 0
		result := runInitPreview(t.Context(), in, host.host, func() onboarding.Resources {
			current := trustedResources("parent")
			calls++
			if calls == 2 {
				switch kind {
				case "expiry":
					current.Proofs.Now = 150
				case "revoked review":
					current.Reviewed = nil
				case "changed digest":
					current.Reviewed.InputsDigest = strings.Repeat("a", 64)
				}
			}
			return current
		})
		if result != refused(6) || calls != 2 || host.restored != 1 || len(host.offers) != 0 {
			t.Fatal(kind, result, calls)
		}
	}
}
