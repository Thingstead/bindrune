package onboarding

import (
	"errors"
	"regexp"
	"slices"

	"github.com/Thingstead/thingstead-forge/internal/rune"
)

// ErrStaleReview means the supplied review no longer describes this preview.
var ErrStaleReview = errors.New("reviewed inputs no longer match")

var reviewedComponentID = regexp.MustCompile("^[0-9a-f]{64}$")

// ReviewedManagers comes from the same trusted host as Resources. The digest
// covers the resolved inventory, policy and bundle before any session edits.
// It checks correspondence only. It is neither a credential nor a plan.
type ReviewedManagers struct {
	Workspace, Layout, InputsDigest string
	Choices                         []ManagerSelection
}

// Apply the reviewed choices first so a later session edit replaces only
// its own component. The input belongs to this observation alone.
func (m ReviewedManagers) resolve(input *rune.ReviewInput, base rune.ReviewResult, name, layout string) (rune.ReviewResult, error) {
	if m.Workspace == "" || m.Layout == "" || m.InputsDigest == "" || len(m.Choices) == 0 {
		return rune.ReviewResult{}, rune.ErrPin
	}
	if name != m.Workspace || layout != m.Layout {
		return rune.ReviewResult{}, ErrStaleReview
	}
	if len(m.Choices) > len(base.Traces) {
		return rune.ReviewResult{}, rune.ErrProfile
	}
	seen := make(map[string]bool)
	for _, choice := range m.Choices {
		if !reviewedComponentID.MatchString(choice.Component) || choice.Manager == "" || seen[choice.Component] {
			return rune.ReviewResult{}, rune.ErrProfile
		}
		seen[choice.Component] = true
	}
	// Only well-formed references can become stale.
	for _, choice := range m.Choices {
		if !slices.ContainsFunc(base.Traces, func(t rune.Trace) bool {
			return t.ComponentDigest == choice.Component && t.Stack == "node" && t.Manager.Conflict
		}) {
			return rune.ReviewResult{}, ErrStaleReview
		}
		if err := applyChoice(input, base, choice); err != nil {
			return rune.ReviewResult{}, err
		}
	}
	result, err := rune.Review(*input)
	if err != nil {
		return rune.ReviewResult{}, err
	}
	for _, choice := range m.Choices {
		if !slices.ContainsFunc(result.Managers, func(d rune.PlanManager) bool {
			return d.ComponentDigest == choice.Component &&
				d.Configured != nil && *d.Configured == choice.Manager &&
				d.Effective != nil && *d.Effective == choice.Manager
		}) {
			return rune.ReviewResult{}, rune.ErrProfile
		}
	}
	return result, nil
}
