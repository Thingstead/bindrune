package cli

import (
	"context"
	"path/filepath"
	"slices"
	"strings"
	"unicode/utf8"

	"github.com/Thingstead/bindrune/internal/onboarding"
	"github.com/Thingstead/bindrune/internal/review"
	"github.com/Thingstead/bindrune/internal/workspace"
)

// parseInitArgs validates the entire grammar before looking up a base directory.
func parseInitArgs(args []string, getwd func() (string, error)) (reviewInput, int) {
	if len(args)%2 != 0 {
		return reviewInput{}, 2
	}
	var in reviewInput
	needsBase := false
	pathArg := func(name string) string {
		// Never clean away a link or missing directory before Havn sees it.
		if name == "" || !utf8.ValidString(name) || strings.ContainsRune(name, 0) || strings.Contains("/"+name+"/", "/../") {
			return ""
		}
		if !filepath.IsAbs(name) {
			needsBase = true
		}
		return filepath.Clean(name)
	}
	for len(args) > 0 {
		flag, value := args[0], args[1]
		args = args[2:]
		if value == "" || strings.HasPrefix(value, "--") {
			return reviewInput{}, 2
		}
		switch flag {
		case "--name":
			if in.Scope.Name != "" {
				return reviewInput{}, 2
			}
			in.Scope.Name = value
		case "--workspace":
			if in.Scope.Destination != "" {
				return reviewInput{}, 2
			}
			in.Scope.Destination = pathArg(value)
			if in.Scope.Destination == "" {
				return reviewInput{}, 2
			}
		case "--repo":
			id, root, ok := strings.Cut(value, "=")
			root = pathArg(root)
			if !ok || root == "" {
				return reviewInput{}, 2
			}
			in.Scope.Bindings = append(in.Scope.Bindings, review.Binding{ID: id, Root: root})
		case "--format":
			if in.Format != "" || (value != "text" && value != "json") {
				return reviewInput{}, 2
			}
			in.Format = value
		default:
			return reviewInput{}, 2
		}
	}
	if in.Scope.Destination == "" || !in.Scope.ValidIDs() {
		return reviewInput{}, 2
	}
	if needsBase {
		cwd, err := getwd()
		if err != nil || !filepath.IsAbs(cwd) || filepath.Clean(cwd) != cwd {
			return reviewInput{}, 3
		}
		if !filepath.IsAbs(in.Scope.Destination) {
			in.Scope.Destination = filepath.Join(cwd, in.Scope.Destination)
		}
		for i, b := range in.Scope.Bindings {
			if !filepath.IsAbs(b.Root) {
				in.Scope.Bindings[i].Root = filepath.Join(cwd, b.Root)
			}
		}
	}
	if in.Format == "" {
		in.Format = "text"
	}
	session, _ := review.Reduce(review.Start(), review.Select{Scope: in.Scope})
	view := session.View()
	if view.Phase == "stopped" {
		return reviewInput{}, view.Exit
	}
	in.Scope = view.Scope
	return in, 0
}

// The coordinator selects one policy for both binding and review. Neither
// command spelling nor the resource supplier selects the preview version.
type previewPolicy uint8

const (
	legacyPreview previewPolicy = iota
	bindrunePreview
)

func bindInit(scope review.Scope) (*workspace.OnboardingScope, error) {
	return legacyPreview.bind(scope)
}

func (policy previewPolicy) bind(scope review.Scope) (*workspace.OnboardingScope, error) {
	bindings := make([]string, len(scope.Bindings))
	for i, b := range scope.Bindings {
		bindings[i] = b.ID + "=" + b.Root
	}
	switch policy {
	case legacyPreview:
		return workspace.BindOnboarding(scope.Destination, bindings)
	case bindrunePreview:
		return workspace.BindFreshPreview(scope.Destination, bindings)
	default:
		return nil, workspace.ErrInvalidBinding
	}
}

// previewWithSource is the private composition root. The host supplies fresh
// offline resources on each observation. It cannot supply a plan or a writer.
func previewWithSource(ctx context.Context, in reviewInput, h reviewHost, resources initSource) reviewOutput {
	return legacyPreview.run(ctx, in, h, resources)
}

func (policy previewPolicy) run(ctx context.Context, in reviewInput, h reviewHost, resources initSource) (out reviewOutput) {
	var roots *workspace.OnboardingScope
	var choices []onboarding.ManagerSelection
	// Only known evaluation ticks advance this session's high-water mark.
	// Ravn treats unknown time as unverified, never a reset.
	var lastTick int64
	var haveTick bool
	defer func() {
		if roots != nil && roots.Close() != nil {
			out = refused(3)
		}
	}()
	h.previewOnly = true
	h.offer = nil
	h.observe = func(ctx context.Context, s review.Scope, selected selection) projection {
		incomplete := projection{snapshot: review.Snapshot{Safe: true}}
		if ctx.Err() != nil {
			return incomplete
		}
		if roots == nil {
			var err error
			roots, err = policy.bind(s)
			if err != nil {
				return projection{}
			}
		}
		if resources == nil {
			return incomplete
		}
		layout := "independent"
		if roots.ParentDestination() {
			layout = "parent"
		}
		r, ok := resources(ctx, initTarget{Workspace: s.Name, Layout: layout, Repositories: roots.IDs()})
		if !ok || ctx.Err() != nil {
			return incomplete
		}
		if r.Proofs.TimeKnown {
			if haveTick && r.Proofs.Now < lastTick {
				return projection{stale: true}
			}
			lastTick, haveTick = r.Proofs.Now, true
		}
		if selected != (selection{}) {
			choices = slices.DeleteFunc(choices, func(c onboarding.ManagerSelection) bool { return c.Component == selected.Component })
			choices = append(choices, onboarding.ManagerSelection{Component: selected.Component, Manager: selected.Manager})
		}
		x, pin, err := onboarding.FreshPreview(roots, s.Name, r, choices)
		if err == onboarding.ErrStaleReview {
			return projection{stale: true}
		}
		if err == workspace.ErrInvalidBinding {
			return projection{}
		}
		if err != nil {
			return incomplete
		}
		return projection{snapshot: x, pins: localPins{Resources: pin}}
	}
	return policy.runReview(ctx, in, h)
}
