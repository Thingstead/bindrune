package cli

import (
	"context"
	"maps"
	"slices"

	"github.com/Thingstead/thingstead-forge/internal/onboarding"
	"github.com/Thingstead/thingstead-forge/internal/presets"
	"github.com/Thingstead/thingstead-forge/internal/ravn/readiness"
)

// initTarget describes the bound scope without transferring local authority.
type initTarget struct {
	Workspace, Layout string
	Repositories      []string
}

// A false result withholds this observation, including any partial data.
type initSource func(context.Context, initTarget) (onboarding.Resources, bool)

func builtinInitSource(context.Context, initTarget) (onboarding.Resources, bool) {
	return onboarding.BuiltinResources(), true
}

type initPractices struct {
	Bundle       presets.Pin
	PolicyDigest string
	AllowedNode  []string
	Review       onboarding.ReviewedManagers
}

type initEvidence struct {
	Workers readiness.Inventory
	Routes  []readiness.Proposal
	Proofs  readiness.ProofContext
}

// The in-process host authenticates these sources independently. Neither
// callback can return a built-in fallback or a precomputed plan. Results
// must be stable while copied. Invoke both anew on every observation.
// Cancellation can race callback entry. Both callbacks must check the
// context before starting work and honor cancellation while waiting.
type reviewedSupplier struct {
	practices func(context.Context, initTarget) (initPractices, error)
	evidence  func(context.Context, initTarget) (initEvidence, error)
}

func (s reviewedSupplier) load(ctx context.Context, target initTarget) (onboarding.Resources, bool) {
	if ctx.Err() != nil || s.practices == nil || s.evidence == nil {
		return onboarding.Resources{}, false
	}
	request := target
	request.Repositories = slices.Clone(target.Repositories)
	if ctx.Err() != nil {
		return onboarding.Resources{}, false
	}
	p, err := s.practices(ctx, request)
	if err != nil || ctx.Err() != nil {
		return onboarding.Resources{}, false
	}
	p.Review.Choices = slices.Clone(p.Review.Choices)
	r := onboarding.Resources{Bundle: p.Bundle, PolicyDigest: p.PolicyDigest, AllowedNode: slices.Clone(p.AllowedNode), Reviewed: &p.Review}

	request.Repositories = slices.Clone(target.Repositories)
	if ctx.Err() != nil {
		return onboarding.Resources{}, false
	}
	e, err := s.evidence(ctx, request)
	if err != nil || ctx.Err() != nil {
		return onboarding.Resources{}, false
	}
	r.Workers.Providers = slices.Clone(e.Workers.Providers)
	r.Workers.Workers = slices.Clone(e.Workers.Workers)
	for i := range r.Workers.Workers {
		w := &r.Workers.Workers[i]
		w.Workspaces = slices.Clone(w.Workspaces)
		w.Providers = slices.Clone(w.Providers)
		w.Advertised = slices.Clone(w.Advertised)
	}
	r.Routes = slices.Clone(e.Routes)
	for i := range r.Routes {
		route := &r.Routes[i]
		route.Workload.Required = slices.Clone(route.Workload.Required)
		route.Claims = maps.Clone(route.Claims)
	}
	r.Proofs = e.Proofs
	r.Proofs.Observations = maps.Clone(e.Proofs.Observations)
	if ctx.Err() != nil {
		return onboarding.Resources{}, false
	}
	return r, true
}
