package onboarding

import (
	"encoding/json"

	"github.com/Thingstead/bindrune/internal/catalog"
	"github.com/Thingstead/bindrune/internal/presets"
	"github.com/Thingstead/bindrune/internal/review"
	"github.com/Thingstead/bindrune/internal/rune"
)

// Field order and final LF are significant in the SF-20 candidate byte pins.
type metadata struct {
	Name    string `json:"name"`
	Version string `json:"version"`
}
type candidate struct {
	API      string   `json:"apiVersion"`
	Kind     string   `json:"kind"`
	Metadata metadata `json:"metadata"`
	Spec     any      `json:"spec"`
}
type node struct {
	ID         string `json:"id"`
	Repository string `json:"repository"`
	Stack      string `json:"stack"`
	Path       string `json:"path"`
}
type override struct {
	Repository string   `json:"repository"`
	Path       string   `json:"path"`
	Manager    string   `json:"manager"`
	Tests      []string `json:"tests"`
}
type workspaceSpec struct {
	Mode         string   `json:"mode"`
	Repositories []string `json:"repositories"`
	Profile      string   `json:"profile"`
	Catalog      string   `json:"catalog"`
}

// Document versions are independent of the adoption plan envelope.
const documentVersion = "factory/v1alpha1"

// populateFreshPlan consumes trusted planner results, never serialized plans.
// It has no filesystem access and cannot establish destination eligibility.
func populateFreshPlan(p *review.Plan, d *review.Details, result rune.ReviewResult, components []catalog.Component, bundle presets.Preview) error {
	var root string
	switch p.APIVersion {
	case "factory/v1alpha1":
		root = ".tforge/"
	case "factory/v1alpha2":
		root = ".bind/"
	default:
		return ErrIncompleteInventory
	}
	if p.Kind != "AdoptionPlan" || len(p.Changes) != 0 || len(p.Decisions) != 0 || len(d.Files) != 0 {
		return ErrIncompleteInventory
	}
	p.Changes = []review.Change{}
	p.Decisions = []review.Decision{}
	unresolved := false
	for _, m := range result.Managers {
		unresolved = unresolved || m.Effective == nil
		p.Decisions = append(p.Decisions, review.Decision{Repository: m.Repository, ComponentDigest: m.ComponentDigest, Configured: m.Configured, Effective: m.Effective, Observed: m.Observed, Reason: m.Reason})
	}
	if result.Exit == 5 && unresolved {
		p.Outcome = "needs_decision"
		return nil
	}
	if result.Exit != 0 || unresolved {
		return ErrIncompleteInventory
	}
	p.Outcome = "planned"
	return documents(root, p, d, components, bundle)
}

func documents(root string, p *review.Plan, d *review.Details, components []catalog.Component, bundle presets.Preview) error {
	nodes := []node{}
	overrides := []override{}
	byID := map[string]catalog.Component{}
	for _, c := range components {
		nodes = append(nodes, node{c.ID, c.Repository, c.Stack, c.Path})
		byID[c.ID] = c
	}
	for _, m := range p.Decisions {
		if m.Configured != nil {
			c := byID[m.ComponentDigest]
			overrides = append(overrides, override{c.Repository, c.Path, *m.Configured, []string{}})
		}
	}
	meta := metadata{p.Workspace, bundle.Pin.Version}
	for _, f := range []struct {
		path, reason string
		value        candidate
	}{
		{root + "catalog.yaml", "catalog", candidate{documentVersion, "Catalog", meta, map[string]any{"components": nodes, "relationships": []string{}}}},
		{root + "profiles/engineering.yaml", "practices", candidate{documentVersion, "Profile", metadata{"engineering", meta.Version}, struct {
			Practices []string   `json:"practices"`
			Overrides []override `json:"overrides"`
		}{[]string{}, overrides}}},
		{root + "workspace.yaml", "workspace", candidate{documentVersion, "Workspace", meta, workspaceSpec{bundle.Base.Mode, p.Repositories, "engineering", p.Workspace}}},
	} {
		raw, err := json.MarshalIndent(f.value, "", "  ")
		if err != nil {
			return err
		}
		raw = append(raw, '\n')
		if len(raw) > 1<<20 {
			return ErrIncompleteInventory
		}
		after := hashBytes(raw)
		p.Changes = append(p.Changes, review.Change{Path: f.path, Reason: f.reason, Action: "create", After: &after})
		d.Files = append(d.Files, review.Document{Path: f.path, After: string(raw), Owned: true, Cleared: true})
	}
	return nil
}
