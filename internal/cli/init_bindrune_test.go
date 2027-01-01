//go:build darwin || linux

package cli

import (
	"context"
	"crypto/sha256"
	"encoding/json"
	"flag"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"

	"github.com/Thingstead/bindrune/internal/onboarding"
	"github.com/Thingstead/bindrune/internal/review"
)

var syntheticStream = flag.String("sf30b-stream", "", "emit one frozen synthetic preview for isolated tests")

func TestBindruneOutputParity(t *testing.T) {
	for _, layout := range []string{"parent", "independent"} {
		t.Run(layout, func(t *testing.T) {
			root := planFixture(t, false)
			dest := "."
			if layout == "independent" {
				dest = "dest"
			}
			before := snapshot(t, root)
			base := planInput(t, root, dest)
			for _, exit := range []int{0, 5} {
				stream := func(format string) reviewOutput {
					in := base
					in.Format = format
					h := prepareReview(t)
					source := func(context.Context, initTarget) (onboarding.Resources, bool) {
						if exit == 0 {
							return trustedResources(layout), true
						}
						return initResources(), true
					}
					got := bindrunePreview.run(t.Context(), in, h.host, source)
					if h.entered != 0 || len(h.offers) != 0 || h.reads != 0 {
						t.Fatal("stream entered terminal or used host observer or writer")
					}
					return got
				}
				out := stream("json")
				wire := planWire(t, out, exit)
				frozen, err := os.ReadFile(fmt.Sprintf("testdata/sf30b/%s-%d.json", layout, exit))
				check(t, err)
				if string(frozen) != out.Stdout {
					t.Fatal("writer rehearsal bytes differ from preview")
				}
				if out.Stdout != wire+"\n" || strings.Contains(wire, root) || strings.Contains(wire, ".tforge") {
					t.Fatal("unexpected stream content")
				}
				if *syntheticStream == fmt.Sprintf("%s-%d", layout, exit) {
					fmt.Print(out.Stdout)
				}
				var p review.Plan
				check(t, json.Unmarshal([]byte(wire), &p))
				if p.APIVersion != "factory/v1alpha2" || p.Layout != layout {
					t.Fatal("wrong plan version or layout")
				}
				var fields map[string]json.RawMessage
				check(t, json.Unmarshal([]byte(wire), &fields))
				delete(fields, "planDigest")
				raw, err := json.Marshal(fields)
				check(t, err)
				pin := fmt.Sprintf("%x", sha256.Sum256(raw))
				if wire != canonical(p, pin) {
					t.Fatal("noncanonical plan or digest")
				}
				text := stream("text")
				if planWire(t, text, exit) != wire {
					t.Fatal("text plan mismatch")
				}
				keys := []string{"2", "3"}
				if exit == 0 {
					keys = []string{"2", "2", "D", "A", "2"}
					if p.Outcome != "planned" || len(p.Changes) != 3 {
						t.Fatal("missing creations")
					}
					for i, name := range []string{"catalog.yaml", "profiles/engineering.yaml", "workspace.yaml"} {
						c := p.Changes[i]
						if c.Path != ".bind/"+name || c.Action != "create" || !strings.Contains(text.Stdout, "create "+c.Path+" (") {
							t.Fatal("wrong change summary")
						}
					}
				} else if p.Outcome != "needs_decision" || p.Changes == nil || len(p.Changes) != 0 || strings.Contains(text.Stdout, "create ") {
					t.Fatal("decision exposed changes")
				}
				in := base
				in.InputTTY, in.OutputTTY = true, true
				host := prepareReview(t, keys...)
				guided := bindrunePreview.run(t.Context(), in, host.host, func(context.Context, initTarget) (onboarding.Resources, bool) { return initResources(), true })
				if guided != text || host.restored != 1 || len(host.keys) != 0 || len(host.offers) != 0 {
					t.Fatalf("guided mismatch, exit %d want %d", guided.Exit, exit)
				}
				frames := strings.Join(host.frames, "\n") + "\n" + strings.Join(host.pendingFrames, "\n")
				if exit == 5 && (strings.Contains(frames, ".bind/") || strings.Contains(frames, "factory/v1alpha1") || strings.Contains(frames, `"metadata"`)) {
					t.Fatal("unresolved preview exposed document data")
				}
				if strings.Contains(frames, ".tforge/") || strings.Contains(frames, "Write workspace") || strings.Contains(frames, "request write") {
					t.Fatal("unexpected guided output")
				}
				if exit == 0 && !strings.Contains(frames, ".bind/workspace.yaml") {
					t.Fatal("missing proposed workspace")
				}
			}
			if !reflect.DeepEqual(before, snapshot(t, root)) {
				t.Fatal("checkout changed")
			}
		})
	}
}

func TestBindruneOutputRefusal(t *testing.T) {
	for _, tc := range []struct {
		name        string
		exit, calls int
	}{
		{"decline", 130, 0}, {"cancel", 130, 0}, {"external", 2, 0},
		{"cancel inspection", 130, 1}, {"cancel replan", 130, 2}, {"cancel finish", 130, 3},
		{"occupied", 3, 0}, {"legacy", 3, 0}, {"supplier", 4, 1},
		{"replan", 3, 2}, {"finish", 3, 3}, {"stale", 6, 3},
	} {
		t.Run(tc.name, func(t *testing.T) {
			root := planFixture(t, false)
			in := planInput(t, root, ".")
			in.InputTTY, in.OutputTTY = true, true
			keys := []string{"2", "2", "D", "A", "2"}
			switch tc.name {
			case "decline":
				keys = []string{"1"}
			case "cancel":
				keys = []string{"Ctrl+C"}
			case "external":
				in.ExternalPlan = []byte("{}")
			case "occupied":
				check(t, os.Mkdir(filepath.Join(root, ".bind"), 0700))
			case "legacy":
				check(t, os.Mkdir(filepath.Join(root, ".tforge"), 0700))
			}
			h := prepareReview(t, keys...)
			calls := 0
			ctx, cancel := context.WithCancel(t.Context())
			defer cancel()
			out := bindrunePreview.run(ctx, in, h.host, func(context.Context, initTarget) (onboarding.Resources, bool) {
				calls++
				if calls == tc.calls {
					switch tc.name {
					case "cancel inspection", "cancel replan", "cancel finish":
						cancel()
					case "replan", "finish":
						check(t, os.Mkdir(filepath.Join(root, ".bind"), 0700))
					case "stale":
						check(t, os.WriteFile(filepath.Join(root, "app/web/package.json"), []byte("{ }"), 0600))
					case "supplier":
						return onboarding.Resources{}, false
					}
				}
				return initResources(), true
			})
			if out != refused(tc.exit) || calls != tc.calls || len(h.offers) != 0 || h.entered != h.restored || (tc.exit == 130 && h.restored != 1) {
				t.Fatalf("exit %d, calls %d, offers %d", out.Exit, calls, len(h.offers))
			}
		})
	}
}

func TestBindruneOutputEvidence(t *testing.T) {
	for _, mode := range []string{"file", "source", "revision", "writer", "not preview", "unknown"} {
		t.Run(mode, func(t *testing.T) {
			h := prepareReview(t, "2", "D", "A", "2")
			h.host.previewOnly = mode != "not preview"
			if mode != "writer" {
				h.host.offer = nil
			}
			policy := bindrunePreview
			want := 6
			if mode == "writer" || mode == "not preview" {
				want = 3
			}
			if mode == "unknown" {
				policy = previewPolicy(255)
				want = 2
			}
			calls := 0
			h.host.observe = func(context.Context, review.Scope, selection) projection {
				calls++
				p := proposalFixture(t, false)
				p.snapshot.Plan.APIVersion = "factory/v1alpha2"
				for i, c := range p.snapshot.Plan.Changes {
					path := strings.Replace(c.Path, ".tforge/", ".bind/", 1)
					p.snapshot.Plan.Changes[i].Path = path
					p.snapshot.Details.Files[i].Path = path
				}
				if calls == 2 {
					switch mode {
					case "file":
						p.snapshot.Details.Files[0].After += " "
					case "source":
						p.snapshot.Details.Sources[0].Path = "Other.csproj"
					case "revision":
						p.snapshot.Revision = p.snapshot.Plan.InputsDigest
					}
				}
				return p
			}
			got := policy.runReview(t.Context(), h.input, h.host)
			if got != refused(want) || len(h.offers) != 0 || h.restored != h.entered || (want == 6 && calls != 2) || (want != 6 && calls != 0) {
				t.Fatalf("exit %d calls %d", got.Exit, calls)
			}
		})
	}
}
