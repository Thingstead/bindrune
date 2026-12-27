// Command terminal drives the two cancellation gates in the isolated SF-30B image.
// The tracer follows the public executable, never this controller.
package main

import (
	"bytes"
	"context"
	"crypto/sha256"
	"fmt"
	"os"
	"os/exec"
	"strings"
	"time"

	"golang.org/x/sys/unix"
)

func main() {
	if os.Getuid() != 65534 || len(os.Args) != 14 || len(os.Args[1]) != 32 || os.Args[3] != "init" {
		os.Exit(125)
	}
	subject, err := os.ReadFile("/tmp/forge")
	if err != nil || fmt.Sprintf("%x", sha256.Sum256(subject)) != "a5001e8692ffee37f2ab20eae1d112f01e7453d199c2155ca64c3463a5529be2" {
		os.Exit(125)
	}
	challenge, mode, argv := os.Args[1], os.Args[2], os.Args[3:]
	if mode != "decline" && mode != "cancel" {
		os.Exit(125)
	}
	stage := trial(argv, mode == "cancel")
	if stage == "" {
		// strace has exited and the terminal has been restored.
		trace, err := os.ReadFile("/tmp/candidate")
		if err == nil && len(trace) > 0 && len(trace) <= 262144 {
			if os.WriteFile("/tmp/restored", receipt(challenge, mode, argv, trace), 0600) == nil {
				os.Exit(130)
			}
		}
		stage = "receipt"
	}
	// Only fixed stage names leave the controller. Never copy subject output.
	_ = os.WriteFile("/tmp/restored", []byte("interrupted "+stage+"\n"), 0600)
	os.Exit(125)
}

func receipt(challenge, mode string, argv []string, trace []byte) []byte {
	payload := challenge + "\x00" + strings.Join(argv, "\x00") + fmt.Sprintf("\x00%x", sha256.Sum256(trace))
	action := "Enter"
	if mode == "cancel" {
		action = "2 1 d Ctrl+C"
	}
	return []byte(fmt.Sprintf("%s restored %x\n", action, sha256.Sum256([]byte(payload))))
}

func expectedScreen(workspace string) []byte {
	var layout string
	switch workspace {
	case "/tmp/demo":
		layout = "parent"
	case "/tmp/workspace":
		layout = "independent"
	default:
		return nil
	}
	frame := "\n~/ Forge   demo\nScope\nDestination " + workspace + "\nLayout " + layout + "\n" +
		"Selected roots\ndemo/api = /tmp/demo/api\ndemo/app = /tmp/demo/app\n" +
		"Inspection requires consent.\nWriting needs separate approval.\n" +
		"Inspect these roots?\n> 1. No, cancel\n  2. Yes, inspect\n" +
		"Tab or arrows move focus\nNumber or Enter selects   ? Help\nReady > "
	return []byte(strings.ReplaceAll(frame, "\n", "\r\n"))
}

func trial(argv []string, cancelDiff bool) string {
	expected := expectedScreen(argv[2])
	if len(expected) == 0 {
		return "setup"
	}
	master, err := unix.Open("/dev/ptmx", unix.O_RDWR|unix.O_NOCTTY|unix.O_CLOEXEC|unix.O_NONBLOCK, 0)
	if err != nil {
		return "setup"
	}
	defer unix.Close(master)
	if unix.IoctlSetPointerInt(master, unix.TIOCSPTLCK, 0) != nil {
		return "setup"
	}
	id, err := unix.IoctlGetInt(master, unix.TIOCGPTN)
	if err != nil {
		return "setup"
	}
	tty, err := os.OpenFile(fmt.Sprintf("/dev/pts/%d", id), os.O_RDWR|unix.O_NOCTTY, 0)
	if err != nil {
		return "setup"
	}
	defer tty.Close()
	fd := int(tty.Fd())
	before, err := unix.IoctlGetTermios(fd, unix.TCGETS)
	if err != nil {
		return "setup"
	}
	flags, err := unix.FcntlInt(tty.Fd(), unix.F_GETFL, 0)
	if err != nil {
		return "setup"
	}

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	args := []string{"-f", "-yy", "-s", "256", "-e", "trace=%file,%network,%process,%desc", "-o", "/tmp/candidate", "/tmp/forge"}
	cmd := exec.CommandContext(ctx, "/usr/bin/strace", append(args, argv...)...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = tty, tty, os.Stderr
	cmd.Env = []string{}
	if cmd.Start() != nil {
		return "setup"
	}
	stage := drive(ctx, master, expected, cancelDiff)
	if stage != "" {
		cancel()
	}
	err = cmd.Wait()
	if stage != "" {
		return stage
	}
	if ctx.Err() != nil || err == nil || cmd.ProcessState.ExitCode() != 130 {
		return "exit"
	}
	var extra [1]byte
	if _, err = unix.Read(master, extra[:]); err != unix.EAGAIN {
		return "drain"
	}
	if !restoredTTY(fd, *before, flags) {
		return "restore"
	}
	return ""
}

func restoredTTY(fd int, before unix.Termios, flags int) bool {
	after, err := unix.IoctlGetTermios(fd, unix.TCGETS)
	if err != nil || before != *after {
		return false
	}
	restored, err := unix.FcntlInt(uintptr(fd), unix.F_GETFL, 0)
	return err == nil && restored == flags
}

// SHA-256 of each complete synthetic PTY screen including CRLF and Ready.
// The inspection and refresh screens include their pending frames.
var reviewSteps = []struct {
	pin string
	key byte
}{
	{"e1b6549bca6c4900439c936e98d7edfd3f00733db8a65d1316474e8f2cc5f513", '1'},
	{"cea6ee1d6b51682e80f9444f57c076e7ad95b6453b43468c1bc1e5d01d82eea2", 'd'},
	{"8a365167a44cc4bbbff58986c4af0b48a1eca7b9333244436243c04591e2df87", 3},
}

func drive(ctx context.Context, master int, expected []byte, cancelDiff bool) string {
	key := byte(13)
	if cancelDiff {
		key = '2'
	}
	if !answer(ctx, master, expected, "", key) {
		return "scope"
	}
	if cancelDiff {
		for i, step := range reviewSteps {
			if !answer(ctx, master, nil, step.pin, step.key) {
				return [...]string{"practices", "review", "diff"}[i]
			}
		}
	}
	return ""
}

func answer(ctx context.Context, master int, expected []byte, pin string, key byte) bool {
	var buf [1024]byte
	var screen []byte
	for ctx.Err() == nil && len(screen) < 8192 {
		n, err := unix.Poll([]unix.PollFd{{Fd: int32(master), Events: unix.POLLIN}}, 50)
		if err == unix.EINTR {
			continue
		}
		if err != nil {
			return false
		}
		if n == 0 {
			continue
		}
		n, err = unix.Read(master, buf[:])
		if err == unix.EINTR || err == unix.EAGAIN {
			continue
		}
		if err != nil || n <= 0 {
			return false
		}
		screen = append(screen, buf[:n]...)
		// Reject any divergence before issuing input, even if a stale
		// decline line and a second ready prompt are both visible.
		if expected != nil && !bytes.HasPrefix(expected, screen) {
			return false
		}
		if bytes.HasSuffix(screen, []byte("Ready > ")) {
			if expected != nil {
				if !bytes.Equal(expected, screen) {
					return false
				}
			} else if fmt.Sprintf("%x", sha256.Sum256(screen)) != pin {
				return false
			}
			// A second frame may already be queued at the read boundary.
			pending, err := unix.Poll([]unix.PollFd{{Fd: int32(master), Events: unix.POLLIN}}, 0)
			for err == unix.EINTR && ctx.Err() == nil {
				pending, err = unix.Poll([]unix.PollFd{{Fd: int32(master), Events: unix.POLLIN}}, 0)
			}
			if ctx.Err() != nil || err != nil || pending != 0 {
				return false
			}
			if _, err = os.Stdout.Write(screen); err != nil {
				return false
			}
			n, err = unix.Write(master, []byte{key})
			return err == nil && n == 1
		}
	}
	return false
}
