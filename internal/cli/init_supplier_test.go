//go:build darwin || linux

package cli

import (
	"context"
	"errors"
	"reflect"
	"slices"
	"strings"
	"sync/atomic"
	"testing"

	"github.com/Thingstead/thingstead-forge/internal/onboarding"
)

// Existing planner fixtures also exercise unreviewed and built-in resources.
func runInitPreview(ctx context.Context, in reviewInput, h reviewHost, fixture func() onboarding.Resources) reviewOutput {
	return previewWithSource(ctx, in, h, func(context.Context, initTarget) (onboarding.Resources, bool) {
		if fixture == nil {
			return onboarding.Resources{}, false
		}
		return fixture(), true
	})
}

func fixtureSupplier(r onboarding.Resources) reviewedSupplier {
	return reviewedSupplier{
		practices: func(context.Context, initTarget) (initPractices, error) {
			return initPractices{Bundle: r.Bundle, PolicyDigest: r.PolicyDigest, AllowedNode: r.AllowedNode, Review: *r.Reviewed}, nil
		},
		evidence: func(context.Context, initTarget) (initEvidence, error) {
			return initEvidence{Workers: r.Workers, Routes: r.Routes, Proofs: r.Proofs}, nil
		},
	}
}

func TestInitSupplierFailure(t *testing.T) {
	in := planInput(t, planFixture(t, false), ".")
	in.Format = "json"
	for _, mode := range []string{"missing practices", "missing evidence", "partial practices", "partial evidence", "empty review", "cancel", "foreign"} {
		t.Run(mode, func(t *testing.T) {
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			r := trustedResources("parent")
			s := fixtureSupplier(r)
			p, e := s.practices, s.evidence
			failure := errors.New("private host diagnostic")
			calls := 0
			s.evidence = func(ctx context.Context, target initTarget) (initEvidence, error) {
				calls++
				v, err := e(ctx, target)
				if mode == "partial evidence" {
					return v, failure
				}
				return v, err
			}
			want := 4
			switch mode {
			case "missing practices":
				s.practices = nil
			case "missing evidence":
				s.evidence = nil
			case "foreign":
				r.Reviewed.Workspace = "other"
				want = 6
			case "cancel", "partial practices", "empty review":
				if mode == "cancel" {
					want = 130
				}
				s.practices = func(ctx context.Context, target initTarget) (initPractices, error) {
					v, _ := p(ctx, target)
					switch mode {
					case "cancel":
						cancel()
					case "partial practices":
						return v, failure
					case "empty review":
						v.Review = onboarding.ReviewedManagers{}
					}
					return v, nil
				}
			}
			if got := previewWithSource(ctx, in, reviewHost{}, s.load); got != refused(want) {
				t.Fatalf("exit %d, expected refusal %d", got.Exit, want)
			}
			if (mode == "cancel" || mode == "partial practices" || mode == "missing practices") && calls != 0 {
				t.Fatal("unexpected evidence read")
			}
		})
	}
}

func TestInitSupplierOwnership(t *testing.T) {
	r := trustedResources("parent")
	s := fixtureSupplier(r)
	target := initTarget{Workspace: "demo", Layout: "parent", Repositories: []string{"demo/api", "demo/app"}}
	p, e := s.practices, s.evidence
	s.practices = func(ctx context.Context, q initTarget) (initPractices, error) {
		q.Repositories[0] = "changed"
		return p(ctx, q)
	}
	s.evidence = func(ctx context.Context, q initTarget) (initEvidence, error) {
		if !slices.Equal(q.Repositories, []string{"demo/api", "demo/app"}) {
			t.Fatal("scope aliased")
		}
		q.Repositories[0] = "changed"
		r.AllowedNode[0] = "bad"
		r.Reviewed.Choices[0].Manager = "bad"
		return e(ctx, q)
	}
	got, ok := s.load(t.Context(), target)
	if !ok || target.Repositories[0] != "demo/api" {
		t.Fatal("target changed or unavailable")
	}
	r.Workers.Workers[0].Workspaces[0] = "bad"
	r.Workers.Workers[1].Providers[0] = "bad"
	r.Workers.Workers[0].Advertised[0] = "bad"
	r.Workers.Providers[0].ID = "bad"
	r.Routes[0].Workload.Required[0] = "bad"
	clear(r.Routes[0].Claims)
	clear(r.Proofs.Observations)
	if !reflect.DeepEqual(got, trustedResources("parent")) {
		t.Fatal("host changed previously supplied data")
	}
}

func TestInitSupplierRefresh(t *testing.T) {
	root := planFixture(t, false)
	before := snapshot(t, root)
	for _, tc := range []struct {
		name                      string
		practices, evidence, exit int
	}{
		{"decline", 0, 0, 130},
		{"edit failure", 2, 1, 4},
		{"finish failure", 3, 3, 4},
		{"review changed", 3, 3, 6},
		{"proof expired", 3, 3, 6},
		{"fresh", 3, 3, 0},
	} {
		t.Run(tc.name, func(t *testing.T) {
			in := planInput(t, root, "dest")
			in.InputTTY, in.OutputTTY = true, true
			keys := []string{"2", "1", "1", "D", "A", "2"}
			if tc.name == "decline" {
				keys = []string{"1"}
			}
			host := prepareReview(t, keys...)
			s := fixtureSupplier(trustedResources("independent"))
			p, e := s.practices, s.evidence
			np, ne := 0, 0
			checkTarget := func(q initTarget) {
				if q.Workspace != "demo" || q.Layout != "independent" || !slices.Equal(q.Repositories, []string{"demo/api", "demo/app"}) {
					t.Fatal("incorrect bound scope")
				}
			}
			s.practices = func(ctx context.Context, q initTarget) (initPractices, error) {
				np++
				checkTarget(q)
				v, err := p(ctx, q)
				if np == 2 && tc.name == "edit failure" {
					return v, errors.New("practice read failed")
				}
				if np == 3 && tc.name == "review changed" {
					v.Review.Workspace = "elsewhere"
				}
				return v, err
			}
			s.evidence = func(ctx context.Context, q initTarget) (initEvidence, error) {
				ne++
				checkTarget(q)
				v, err := e(ctx, q)
				if ne == 3 {
					switch tc.name {
					case "finish failure":
						return v, errors.New("evidence read failed")
					case "proof expired":
						v.Proofs.Now = 150
					}
				}
				return v, err
			}
			got := previewWithSource(t.Context(), in, host.host, s.load)
			if np != tc.practices || ne != tc.evidence || host.restored != 1 || len(host.offers) != 0 {
				t.Fatalf("exit %d, calls %d/%d, restores %d, offers %d", got.Exit, np, ne, host.restored, len(host.offers))
			}
			if tc.exit != 0 {
				if got != refused(tc.exit) {
					t.Fatalf("expected refusal %d, got exit %d", tc.exit, got.Exit)
				}
				return
			}
			fresh := prepareReview(t, "2", "1", "D", "A", "2")
			want := runInitPreview(t.Context(), in, fresh.host, initResources)
			if got.Exit != 0 || got != want {
				t.Fatal("edited preview differs from fresh npm choice")
			}
		})
	}
	if !reflect.DeepEqual(before, snapshot(t, root)) {
		t.Fatal("preview changed workspace")
	}
}

func TestInitSupplierBindingAndProofLoss(t *testing.T) {
	root := planFixture(t, false)
	in := planInput(t, root, ".")
	in.Format = "json"
	s := fixtureSupplier(trustedResources("parent"))
	p := s.practices
	calls := 0
	s.practices = func(ctx context.Context, q initTarget) (initPractices, error) {
		calls++
		return p(ctx, q)
	}
	bad := in
	bad.Scope.Destination = root + "/missing"
	if got := previewWithSource(t.Context(), bad, reviewHost{}, s.load); got != refused(3) || calls != 0 {
		t.Fatalf("binding failure exit %d, calls %d", got.Exit, calls)
	}
	r := trustedResources("parent")
	r.Routes[0].Claims = nil
	s.evidence = fixtureSupplier(r).evidence
	got := previewWithSource(t.Context(), in, reviewHost{}, s.load)
	want := runInitPreview(t.Context(), in, reviewHost{}, func() onboarding.Resources { return r })
	if got != want || got.Exit != 0 || calls != 1 || !strings.Contains(got.Stdout, `"local":"blocked"`) {
		t.Fatal("missing proof must block readiness without discarding the preview")
	}
}

// Model cancellation just after a successful check, without relying on
// clone duration or scheduling a timer in the middle of a copy.
type cancelAfterCheck struct {
	context.Context
	cancel context.CancelFunc
	armed  atomic.Bool
}

func (c *cancelAfterCheck) Err() error {
	err := c.Context.Err()
	if c.armed.Swap(false) {
		c.cancel()
	}
	return err
}

func TestInitSupplierCopyCancellation(t *testing.T) {
	for _, tc := range []struct{ stage, calls string }{
		{"before practices", ""}, {"before evidence", "P"}, {"before return", "PE"},
	} {
		t.Run(tc.stage, func(t *testing.T) {
			want := tc.calls
			base, cancel := context.WithCancel(t.Context())
			defer cancel()
			ctx := &cancelAfterCheck{Context: base, cancel: cancel}
			s := fixtureSupplier(trustedResources("parent"))
			p, e := s.practices, s.evidence
			trace := ""
			ctx.armed.Store(want == "")
			s.practices = func(c context.Context, q initTarget) (initPractices, error) {
				trace += "P"
				v, err := p(c, q)
				ctx.armed.Store(want == trace)
				return v, err
			}
			s.evidence = func(c context.Context, q initTarget) (initEvidence, error) {
				trace += "E"
				v, err := e(c, q)
				ctx.armed.Store(want == trace)
				return v, err
			}
			got, ok := s.load(ctx, initTarget{Workspace: "demo", Layout: "parent", Repositories: []string{"demo/api", "demo/app"}})
			if base.Err() != context.Canceled || trace != want || ok || !reflect.DeepEqual(got, onboarding.Resources{}) {
				t.Fatalf("expected calls %q and no resources, got calls %q, success %t", want, trace, ok)
			}
		})
	}
}

func TestInitSupplierPendingCancellation(t *testing.T) {
	in := planInput(t, planFixture(t, false), ".")
	in.InputTTY, in.OutputTTY = true, true
	for _, tc := range []struct {
		name    string
		cleanup error
		exit    int
	}{
		{"cancel", nil, 130},
		{"cleanup failure", errors.New("listener failed"), 3},
	} {
		t.Run(tc.name, func(t *testing.T) {
			h := prepareReview(t, "2")
			var interrupt func(string)
			stops := 0
			h.host.pending = func(_ string, key func(string)) (func() error, error) {
				interrupt = key
				return func() error { stops++; return tc.cleanup }, nil
			}
			s := fixtureSupplier(trustedResources("parent"))
			read := s.evidence
			calls := 0
			s.evidence = func(ctx context.Context, q initTarget) (initEvidence, error) {
				calls++
				v, _ := read(ctx, q)
				interrupt("Ctrl+C")
				if ctx.Err() != context.Canceled {
					t.Fatal("supplier did not receive cancellation")
				}
				return v, errors.New("private provider error")
			}
			got := previewWithSource(t.Context(), in, h.host, s.load)
			if got != refused(tc.exit) || calls != 1 || stops != 1 || h.restored != 1 || len(h.offers) != 0 {
				t.Fatalf("exit %d, calls %d, stops %d, restores %d, offers %d", got.Exit, calls, stops, h.restored, len(h.offers))
			}
		})
	}
}
