package main

import (
	"bytes"
	"context"
	"fmt"
	"testing"
	"time"

	"golang.org/x/sys/unix"
)

func must(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

func TestDrive(t *testing.T) {
	for _, work := range []string{"/tmp/demo", "/tmp/workspace"} {
		screen := expectedScreen(work)
		for name, raw := range map[string][]byte{
			"valid":         screen,
			"wrong binding": bytes.Replace(screen, []byte("demo/api = /tmp/demo/api"), []byte("demo/api = /tmp/demo/app"), 1),
			"duplicate":     append(bytes.Clone(screen), screen...),
			"stale":         append([]byte("> 1. No, cancel\r\n"), screen...),
			"conflicting":   bytes.Replace(screen, []byte("  2. Yes"), []byte("> 2. Yes"), 1),
			"short":         []byte("> 1. No, cancel\r\nReady > "),
		} {
			t.Run(work+"/"+name, func(t *testing.T) {
				// Preserve packet boundaries so the valid screen always needs two reads.
				pair, err := unix.Socketpair(unix.AF_UNIX, unix.SOCK_SEQPACKET|unix.SOCK_NONBLOCK, 0)
				must(t, err)
				defer unix.Close(pair[0])
				defer unix.Close(pair[1])
				split := 8
				if name == "duplicate" {
					split = len(screen)
				}
				for _, part := range [][]byte{raw[:split], raw[split:]} {
					n, err := unix.Write(pair[0], part)
					must(t, err)
					if n != len(part) {
						t.Fatal("short packet")
					}
				}
				ctx, cancel := context.WithTimeout(t.Context(), time.Second)
				defer cancel()
				sent := drive(ctx, pair[1], screen)
				var buf [2]byte
				n, err := unix.Read(pair[0], buf[:])
				if name == "valid" {
					if !sent || err != nil || n != 1 || buf[0] != 13 {
						t.Fatal("missing single Enter")
					}
				} else if sent || err != unix.EAGAIN {
					t.Fatal("unexpected input")
				}
			})
		}
	}
}

func TestRestoration(t *testing.T) {
	master, err := unix.Open("/dev/ptmx", unix.O_RDWR|unix.O_NOCTTY, 0)
	must(t, err)
	defer unix.Close(master)
	must(t, unix.IoctlSetPointerInt(master, unix.TIOCSPTLCK, 0))
	id, err := unix.IoctlGetInt(master, unix.TIOCGPTN)
	must(t, err)
	fd, err := unix.Open(fmt.Sprintf("/dev/pts/%d", id), unix.O_RDWR|unix.O_NOCTTY, 0)
	must(t, err)
	defer unix.Close(fd)
	before, err := unix.IoctlGetTermios(fd, unix.TCGETS)
	must(t, err)
	flags, err := unix.FcntlInt(uintptr(fd), unix.F_GETFL, 0)
	must(t, err)
	changed := *before
	changed.Lflag ^= unix.ECHO
	must(t, unix.IoctlSetTermios(fd, unix.TCSETS, &changed))
	if restoredTTY(fd, *before, flags) {
		t.Fatal("accepted changed echo")
	}
	must(t, unix.IoctlSetTermios(fd, unix.TCSETS, before))
	must(t, unix.SetNonblock(fd, true))
	if restoredTTY(fd, *before, flags) {
		t.Fatal("accepted changed flags")
	}
	must(t, unix.SetNonblock(fd, false))
	if !restoredTTY(fd, *before, flags) {
		t.Fatal("rejected restoration")
	}
}
