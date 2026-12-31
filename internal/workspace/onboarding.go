package workspace

import (
	"errors"
	"io/fs"
	"maps"
	"os"
	"path/filepath"
	"runtime"
	"slices"
	"strings"
	"sync/atomic"
)

// OnboardingScope pins local directory identities. Binding grants neither
// permission to write the destination nor permission to inspect siblings.
type OnboardingScope struct {
	destination  route
	repositories []route
	mode         scanMode
	refused      atomic.Bool
}

// A route contains the traversed identities from / through the explicit root.
// Keep the final handle live for the lifetime of the selection.
type route struct {
	id        string
	root      *os.File
	ancestors []os.FileInfo
}

func (r route) contains(info os.FileInfo) bool {
	for _, ancestor := range r.ancestors {
		if os.SameFile(info, ancestor) {
			return true
		}
	}
	return false
}

func (r route) identity() os.FileInfo { return r.ancestors[len(r.ancestors)-1] }

// BindOnboarding checks syntax before opening any directory. The caller
// must close a successful selection. SF-05 selection remains independent.
func BindOnboarding(destination string, bindings []string) (*OnboardingScope, error) {
	return bindOnboarding(destination, bindings, legacyScan)
}

// BindFreshPreview pins both protected names for isolated Bindrune previews.
// The caller owns the scope. Public init continues to use BindOnboarding.
func BindFreshPreview(destination string, bindings []string) (*OnboardingScope, error) {
	return bindOnboarding(destination, bindings, bindruneScan)
}

// UsesBindruneBoundaries reports the binding policy, not current eligibility.
func (s *OnboardingScope) UsesBindruneBoundaries() bool {
	return s.mode == bindruneScan
}

func bindOnboarding(destination string, bindings []string, mode scanMode) (*OnboardingScope, error) {
	if mode != legacyScan && mode != bindruneScan {
		return nil, errUnsafe
	}
	if destination == "" || len(bindings) == 0 {
		return nil, ErrInvalidBinding
	}
	paths := map[string]string{}
	for _, raw := range bindings {
		id, name, ok := strings.Cut(raw, "=")
		if !ok || name == "" || !repoID.MatchString(id) || paths[id] != "" {
			return nil, ErrInvalidBinding
		}
		paths[id] = name
	}
	if !supported {
		return nil, errUnsafe
	}
	w, err := mode.openRoute(destination, nil)
	if err != nil {
		return nil, errUnsafe
	}
	s := &OnboardingScope{destination: w, mode: mode}
	var workspace *route
	if mode == bindruneScan {
		if !freshBoundary(w.root, onboardingChild) {
			s.Close()
			return nil, errUnsafe
		}
		workspace = &w
	}
	for _, id := range slices.Sorted(maps.Keys(paths)) {
		r, err := mode.openRoute(paths[id], workspace)
		if err != nil {
			s.Close()
			return nil, errUnsafe
		}
		r.id = id
		s.repositories = append(s.repositories, r)
	}
	if !s.Current() {
		s.Close()
		return nil, errUnsafe
	}
	return s, nil
}

// IDs returns the portable binding order, without local names or handles.
func (s *OnboardingScope) IDs() []string {
	ids := make([]string, len(s.repositories))
	for i, r := range s.repositories {
		ids[i] = r.id
	}
	return ids
}

func (s *OnboardingScope) Close() error {
	var err error
	for _, r := range s.repositories {
		err = errors.Join(err, r.root.Close())
	}
	return errors.Join(err, s.destination.root.Close())
}

// Current repeats physical containment checks and marker probes before use.
// Legacy binding permits a baseline. A fresh Bindrune refusal retires the scope.
func (s *OnboardingScope) Current() bool {
	if s == nil || len(s.repositories) == 0 {
		return false
	}
	if s.refused.Load() {
		return false
	}
	ok := s.current()
	if !ok && s.mode == bindruneScan {
		s.refused.Store(true)
	}
	return ok
}

func (s *OnboardingScope) current() bool {
	w := s.destination
	if !w.current(nil, s.mode) {
		return false
	}
	var output os.FileInfo
	if s.mode == bindruneScan {
		if !freshBoundary(w.root, onboardingChild) {
			return false
		}
	} else {
		c, err := onboardingChild(w.root, ".tforge")
		if err != nil && !errors.Is(err, fs.ErrNotExist) {
			return false
		}
		if err == nil {
			defer c.Close()
			output, err = c.Stat()
			if err != nil {
				return false
			}
		}
	}
	parent := s.repositories[0].contains(w.identity())
	for i, r := range s.repositories {
		if w.contains(r.identity()) || r.contains(w.identity()) != parent || output != nil && r.contains(output) {
			return false
		}
		for _, other := range s.repositories[:i] {
			if r.contains(other.identity()) || other.contains(r.identity()) {
				return false
			}
		}
		if !r.current(&w, s.mode) {
			return false
		}
	}
	return true
}

// Only a definite absence permits the next probe. Never inspect contents
// to decide whether an occupied destination can be used.
func freshBoundary(root *os.File, open func(*os.File, string) (*os.File, error)) bool {
	for _, name := range bindruneScan.protected() {
		child, err := open(root, name)
		if err == nil {
			child.Close()
			return false
		}
		if !errors.Is(err, fs.ErrNotExist) {
			return false
		}
	}
	return true
}

func (mode scanMode) openRoute(name string, workspace *route) (route, error) {
	// Avoid silently cleaning away a selected link or missing component.
	for _, part := range strings.Split(name, "/") {
		if part == ".." {
			return route{}, errUnsafe
		}
	}
	path, err := filepath.Abs(name)
	if err != nil {
		return route{}, errUnsafe
	}
	// Match the standard system aliases allowed by plainPath on macOS.
	if runtime.GOOS == "darwin" {
		for _, prefix := range []string{"/var", "/tmp"} {
			if path == prefix || strings.HasPrefix(path, prefix+"/") {
				if target, err := os.Readlink(prefix); err == nil && target == "private"+prefix {
					path = "/private" + path
				}
			}
		}
	}
	// Reject the whole explicit path before descending through a protected
	// component, including one supplied by the current working directory.
	if mode == bindruneScan {
		for part := range strings.SplitSeq(path, "/") {
			for _, protected := range mode.protected() {
				if strings.EqualFold(part, protected) || strings.ToLower(part) == protected {
					return route{}, errUnsafe
				}
			}
		}
	}
	return mode.walkRoute(path, nil, workspace, noWorkspaceMarker)
}

func (r route) current(workspace *route, mode scanMode) bool {
	if _, err := r.root.Stat(); err != nil {
		return false
	}
	checked, err := mode.walkRoute(r.root.Name(), r.ancestors, workspace, noWorkspaceMarker)
	if err != nil {
		return false
	}
	checked.root.Close()
	return true
}

// Walk only explicit components. For a parent layout, check every selected
// directory below W for competing authority. For disjoint roots check only
// the checkout itself. Never probe arbitrary ancestors for metadata.
func (mode scanMode) walkRoute(path string, expected []os.FileInfo, workspace *route, clear func(*os.File, string) bool) (route, error) {
	var r route
	var below bool
	for part := range strings.SplitSeq(path, "/") {
		if part == "" && r.root != nil {
			continue
		}
		child, err := onboardingChild(r.root, part)
		if r.root != nil {
			r.root.Close()
		}
		if err != nil {
			return route{}, errUnsafe
		}
		r.root = child
		info, err := child.Stat()
		i := len(r.ancestors)
		if err != nil || expected != nil && (i >= len(expected) || !os.SameFile(expected[i], info)) {
			child.Close()
			return route{}, errUnsafe
		}
		if workspace != nil {
			last := i == len(expected)-1 || expected == nil && child.Name() == path
			if last && mode == bindruneScan && workspace.contains(info) {
				child.Close()
				return route{}, errUnsafe
			}
			if below || last {
				for _, name := range mode.protected() {
					if !clear(child, name) {
						child.Close()
						return route{}, errUnsafe
					}
				}
			}
			below = below || os.SameFile(workspace.identity(), info)
		}
		r.ancestors = append(r.ancestors, info)
	}
	return r, nil
}

func noWorkspaceMarker(root *os.File, name string) bool {
	config, err := onboardingChild(root, name)
	if err != nil {
		return errors.Is(err, fs.ErrNotExist)
	}
	defer config.Close()
	// Directory-only opens reject files and special entries without reading
	// them. Only definite absence permits the checkout to participate.
	marker, err := onboardingChild(config, "workspace.yaml")
	if err == nil {
		marker.Close()
	}
	return errors.Is(err, fs.ErrNotExist)
}

// FreshDestination verifies absence through the pinned handle. Existing
// state requires a separate ownership review, even for an empty directory.
func (s *OnboardingScope) FreshDestination() bool {
	if !s.Current() {
		return false
	}
	if s.mode == bindruneScan {
		return true
	}
	child, err := onboardingChild(s.destination.root, ".tforge")
	if err == nil {
		child.Close()
		return false
	}
	return errors.Is(err, fs.ErrNotExist) && s.Current()
}

// ParentDestination describes the pinned relation, independent of path spelling.
func (s *OnboardingScope) ParentDestination() bool {
	return s.repositories[0].contains(s.destination.identity())
}
