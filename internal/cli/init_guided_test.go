//go:build darwin || linux

package cli

import (
	"context"
	"os"
	"strings"
	"testing"
	"time"

	"golang.org/x/sys/unix"
)

func TestGuidedKeys(t *testing.T) {
	for raw, expected := range map[string]string{
		"\t": "Tab", "\r": "Enter", "\n": "Enter", "\x1b": "Esc", "\x03": "Ctrl+C",
		"\x1b[A": "Up", "\x1bOB": "Down", "\x1b[C": "Right", "\x1b[D": "Left",
		"d": "D", "2": "2", "a": "A", "?": "?", "22\x03": "Ctrl+C",
	} {
		if key, err := terminalKey([]byte(raw)); err != nil || key != expected {
			t.Errorf("key %q became %q, %v", raw, key, err)
		}
	}
	for _, raw := range []string{"", "22", "2\n", "\x1b[", "\x1b[200~", "\x00", "\xff"} {
		if key, err := terminalKey([]byte(raw)); err == nil || key != "" {
			t.Errorf("accepted %q", raw)
		}
	}
}

func TestGuidedListener(t *testing.T) {
	for _, tc := range []struct {
		raw          string
		cancel, fail bool
	}{
		{"", false, false}, {"2", false, false}, {"\x1b", true, false}, {"\x03", true, false}, {"22", true, true},
	} {
		in, w, err := os.Pipe()
		check(t, err)
		t.Cleanup(func() { in.Close(); w.Close() })
		tty := previewTTY{fd: int(in.Fd()), ctx: t.Context()}
		cancelled := false
		stop := tty.listen(func(string) { cancelled = true })
		_, err = w.WriteString(tc.raw)
		check(t, err)
		if err := stop(); (err != nil) != tc.fail || cancelled != tc.cancel {
			t.Fatalf("pending %q: %v %v", tc.raw, err, cancelled)
		}
		// The detached listener cannot answer a new prompt or steal a reply.
		_, err = w.WriteString("1")
		check(t, err)
		if key, err := tty.poll(100); err != nil || key != "1" {
			t.Fatalf("next key %q: %v", key, err)
		}
	}
}

func TestGuidedRefusesNonTerminal(t *testing.T) {
	in, out, err := os.Pipe()
	check(t, err)
	defer in.Close()
	defer out.Close()
	if got := guidedInit(reviewInput{}, in, out, nil); got != refused(3) {
		t.Fatal(got)
	}
}

func TestGuidedInterruptedFinalPoll(t *testing.T) {
	for _, key := range []string{"2", "\x03"} {
		t.Run(key, func(t *testing.T) { checkInterruptedPoll(t, key) })
	}
}

func checkInterruptedPoll(t *testing.T, raw string) {
	in, w, err := os.Pipe()
	check(t, err)
	defer in.Close()
	defer w.Close()
	started, release := make(chan struct{}), make(chan struct{})
	first, interrupted := true, 0
	tty := previewTTY{fd: int(in.Fd()), ctx: t.Context()}
	tty.wait = func(fds []unix.PollFd, timeout int) (int, error) {
		if first {
			first = false
			close(started)
			<-release
			return 0, nil
		}
		if timeout == 0 && interrupted < 2 {
			interrupted++
			if interrupted == 1 {
				return -1, unix.EINTR
			}
			_, err := w.WriteString(raw)
			if err != nil {
				return 0, err
			}
			return -1, unix.EINTR
		}
		return unix.Poll(fds, timeout)
	}
	cancelled := false
	stop := tty.listen(func(string) { cancelled = true })
	<-started
	close(release)
	check(t, stop())
	tty.wait = nil
	key, err := tty.poll(0)
	check(t, err)
	if interrupted != 2 || key != "" || cancelled != (raw == "\x03") || (raw == "2" && tty.last != "2") {
		t.Fatalf("pending reply leaked: key %q last %q", key, tty.last)
	}
}

func TestGuidedDiscardDuringFrame(t *testing.T) {
	in, w, err := os.Pipe()
	check(t, err)
	defer in.Close()
	defer w.Close()
	tty := previewTTY{fd: int(in.Fd()), ctx: t.Context()}
	_, err = w.WriteString("2")
	check(t, err)
	check(t, tty.discard())
	if tty.last != "2" {
		t.Fatal("held key could authorize inspection")
	}
	key, err := tty.poll(0)
	check(t, err)
	if key != "" {
		t.Fatal("queued answer survived")
	}
}

func TestGuidedReadinessLost(t *testing.T) {
	in, w, err := os.Pipe()
	check(t, err)
	defer in.Close()
	defer w.Close()
	tty := previewTTY{fd: int(in.Fd()), ctx: t.Context()}
	restore, err := nonblocking(tty.fd)
	check(t, err)
	defer restore()
	tty.wait = func(fds []unix.PollFd, _ int) (int, error) {
		fds[0].Revents = unix.POLLIN
		return 1, nil
	}
	key, err := tty.poll(0)
	check(t, err)
	if key != "" {
		t.Fatal(key)
	}
}

func TestGuidedStalledDiff(t *testing.T) {
	in, w, err := os.Pipe()
	check(t, err)
	defer in.Close()
	defer w.Close()
	r, out, err := os.Pipe()
	check(t, err)
	defer r.Close()
	defer out.Close()
	ctx, cancel := context.WithTimeout(t.Context(), 3*time.Second)
	defer cancel()
	tty := previewTTY{fd: int(in.Fd()), output: int(out.Fd()), ctx: ctx, cancel: cancel}
	restore, err := nonblocking(tty.output)
	check(t, err)
	defer restore()
	done := make(chan error, 1)
	go func() { done <- tty.send(strings.Repeat("Local diff\n", 1<<18), true) }()
	n, err := tty.ready([]unix.PollFd{{Fd: int32(r.Fd()), Events: unix.POLLIN}}, 1000)
	check(t, err)
	if n != 1 {
		t.Fatal("no diff output")
	}
	_, err = w.WriteString("\x03")
	check(t, err)
	if err := <-done; err != context.Canceled {
		t.Fatalf("blocked diff: %v", err)
	}
}

func TestGuidedCleanupPrecedence(t *testing.T) {
	ctx, cancel := context.WithCancel(t.Context())
	cancel()
	tty := previewTTY{ctx: ctx}
	for _, tc := range []struct {
		name       string
		result     reviewOutput
		restoreErr error
		exit       int
	}{
		{"pending or root cleanup", refused(3), nil, 3},
		{"terminal restoration", refused(130), unix.EIO, 3},
		{"incomplete", refused(4), nil, 130},
		{"pending output", reviewOutput{Stdout: "preview"}, nil, 130},
	} {
		t.Run(tc.name, func(t *testing.T) {
			if got := tty.finish(tc.result, tc.restoreErr); got != refused(tc.exit) {
				t.Fatalf("expected refusal %d, got exit %d", tc.exit, got.Exit)
			}
		})
	}
}
