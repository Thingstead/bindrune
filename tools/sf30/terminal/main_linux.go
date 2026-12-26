// Command terminal drives only the default refusal in the isolated SF-30B image.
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
	if os.Getuid() != 65534 || len(os.Args) != 13 || len(os.Args[1]) != 32 || os.Args[2] != "init" {
		os.Exit(125)
	}
	subject, err := os.ReadFile("/tmp/forge")
	if err != nil || fmt.Sprintf("%x", sha256.Sum256(subject)) != "a5001e8692ffee37f2ab20eae1d112f01e7453d199c2155ca64c3463a5529be2" {
		os.Exit(125)
	}
	challenge, argv := os.Args[1], os.Args[2:]
	if decline(argv) {
		// Separate from the two subject channels. Only attest after teardown.
		if err := os.WriteFile("/tmp/restored", receipt(challenge, argv), 0600); err == nil {
			os.Exit(130)
		}
	}
	os.Exit(125)
}

func receipt(challenge string, argv []string) []byte {
	payload := challenge + "\x00" + strings.Join(argv, "\x00")
	return []byte(fmt.Sprintf("Enter restored %x\n", sha256.Sum256([]byte(payload))))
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

func decline(argv []string) bool {
	expected := expectedScreen(argv[2])
	if len(expected) == 0 {
		return false
	}
	master, err := unix.Open("/dev/ptmx", unix.O_RDWR|unix.O_NOCTTY|unix.O_CLOEXEC|unix.O_NONBLOCK, 0)
	if err != nil {
		return false
	}
	defer unix.Close(master)
	if unix.IoctlSetPointerInt(master, unix.TIOCSPTLCK, 0) != nil {
		return false
	}
	id, err := unix.IoctlGetInt(master, unix.TIOCGPTN)
	if err != nil {
		return false
	}
	tty, err := os.OpenFile(fmt.Sprintf("/dev/pts/%d", id), os.O_RDWR|unix.O_NOCTTY, 0)
	if err != nil {
		return false
	}
	defer tty.Close()
	fd := int(tty.Fd())
	before, err := unix.IoctlGetTermios(fd, unix.TCGETS)
	if err != nil {
		return false
	}
	flags, err := unix.FcntlInt(tty.Fd(), unix.F_GETFL, 0)
	if err != nil {
		return false
	}

	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	args := []string{"-f", "-yy", "-s", "256", "-e", "trace=%file,%network,%process,%desc", "-o", "/tmp/candidate", "/tmp/forge"}
	cmd := exec.CommandContext(ctx, "/usr/bin/strace", append(args, argv...)...)
	cmd.Stdin, cmd.Stdout, cmd.Stderr = tty, tty, os.Stderr
	cmd.Env = []string{}
	if cmd.Start() != nil {
		return false
	}
	answered := drive(ctx, master, expected)
	if !answered {
		cancel()
	}
	err = cmd.Wait()
	if !answered || ctx.Err() != nil || err == nil || cmd.ProcessState.ExitCode() != 130 {
		return false
	}
	var extra [1]byte
	if _, err = unix.Read(master, extra[:]); err != unix.EAGAIN {
		return false
	}
	return restoredTTY(fd, *before, flags)
}

func restoredTTY(fd int, before unix.Termios, flags int) bool {
	after, err := unix.IoctlGetTermios(fd, unix.TCGETS)
	if err != nil || before != *after {
		return false
	}
	restored, err := unix.FcntlInt(uintptr(fd), unix.F_GETFL, 0)
	return err == nil && restored == flags
}

func drive(ctx context.Context, master int, expected []byte) bool {
	var buf [1024]byte
	var screen []byte
	for ctx.Err() == nil && len(screen) < len(expected) {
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
		if !bytes.HasPrefix(expected, screen) {
			return false
		}
		if len(screen) == len(expected) {
			// A second frame may already be queued at the read boundary.
			if pending, err := unix.Poll([]unix.PollFd{{Fd: int32(master), Events: unix.POLLIN}}, 0); err != nil || pending != 0 {
				return false
			}
			if _, err = os.Stdout.Write(screen); err != nil {
				return false
			}
			n, err = unix.Write(master, []byte{13})
			return err == nil && n == 1
		}
	}
	return false
}
