//go:build darwin || linux

package cli

import (
	"bytes"
	"context"
	"io"
	"os"
	"os/signal"
	"syscall"
	"time"

	"golang.org/x/sys/unix"
)

// Keep the terminal local to this preview. Never present scope on a
// different terminal from the one that supplies inspection consent.
func guidedInit(in reviewInput, input *os.File, output io.Writer, source initSource) (result reviewOutput) {
	out, ok := output.(*os.File)
	if !ok {
		return refused(3)
	}
	a, err := input.Stat()
	if err != nil {
		return refused(3)
	}
	b, err := out.Stat()
	if err != nil || !os.SameFile(a, b) {
		return refused(3)
	}
	t := &previewTTY{fd: int(input.Fd()), output: int(out.Fd())}
	original, err := unix.IoctlGetTermios(t.fd, termiosGet)
	if err != nil {
		return refused(3)
	}
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM,
		syscall.SIGHUP, syscall.SIGQUIT, syscall.SIGTSTP)
	defer stop()
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	t.ctx, t.cancel = ctx, cancel
	// stdin and stdout may be separate opens of the same terminal.
	// Restore shared file descriptions in reverse order.
	for _, fd := range []int{t.fd, t.output} {
		restoreFlags, err := nonblocking(fd)
		if err != nil {
			return refused(3)
		}
		defer func() {
			if restoreFlags() != nil {
				result = refused(3)
			}
		}()
	}
	h := reviewHost{width: t.columns(), columns: t.columns, readKey: t.readKey, pending: t.pending}
	var restoreErr error
	h.enter = func() (func(), error) {
		mode := *original
		mode.Lflag &^= unix.ECHO | unix.ECHONL | unix.ICANON | unix.ISIG | unix.IEXTEN
		mode.Iflag &^= unix.IXON | unix.IXOFF | unix.ICRNL | unix.INLCR | unix.IGNCR | unix.ISTRIP
		mode.Cc[unix.VMIN], mode.Cc[unix.VTIME] = 1, 0
		if err := flushInput(t.fd); err != nil {
			return nil, err
		}
		if err := unix.IoctlSetTermios(t.fd, termiosNow, &mode); err != nil {
			return nil, err
		}
		return func() {
			// Never wait for a stopped output queue to drain.
			for {
				restoreErr = unix.IoctlSetTermios(t.fd, termiosNow, original)
				if restoreErr != unix.EINTR {
					break
				}
			}
			// Returning to canonical mode can itself set PENDIN on Darwin.
			if restoreErr == nil {
				restoreErr = flushInput(t.fd)
			}
		}, nil
	}
	in.InputTTY, in.OutputTTY = true, true
	result = previewWithSource(ctx, in, h, source)
	return t.finish(result, restoreErr)
}

func (t *previewTTY) finish(result reviewOutput, restoreErr error) reviewOutput {
	// A signal cannot mask an unsafe result from listener or root cleanup.
	if restoreErr != nil || result.Exit == 3 {
		return refused(3)
	}
	// The terminal is restored. Keep the final output cancellable by signal.
	if result.Stdout != "" && t.ctx.Err() == nil {
		if err := t.send(result.Stdout, false); err != nil && t.ctx.Err() == nil {
			return refused(3)
		}
		result.Stdout = ""
	}
	if t.ctx.Err() != nil {
		return refused(130)
	}
	return result
}

type previewTTY struct {
	fd     int
	output int
	cancel context.CancelFunc
	ctx    context.Context
	width  int
	last   string
	wait   func([]unix.PollFd, int) (int, error)
}

func (t *previewTTY) columns() int {
	size, err := unix.IoctlGetWinsize(t.fd, unix.TIOCGWINSZ)
	if err != nil {
		return 0
	}
	if size.Col == 0 {
		return 80
	}
	return int(size.Col)
}

// File status flags may be shared with the invoking shell.
func nonblocking(fd int) (func() error, error) {
	flags, err := unix.FcntlInt(uintptr(fd), unix.F_GETFL, 0)
	if err != nil {
		return nil, err
	}
	if flags&unix.O_NONBLOCK != 0 {
		return func() error { return nil }, nil
	}
	if err := unix.SetNonblock(fd, true); err != nil {
		return nil, err
	}
	return func() error { return unix.SetNonblock(fd, false) }, nil
}

// A diagnostic on a stalled terminal or full pipe must not block cancellation either.
func guidedDiagnostic(w io.Writer, message string) {
	if f, ok := w.(*os.File); ok {
		fd := int(f.Fd())
		restore, err := nonblocking(fd)
		if err == nil {
			defer restore()
			_, _ = unix.Write(fd, []byte(message))
		}
		return
	}
	io.WriteString(w, message)
}

func isAnswer(key string) bool {
	return key == "Enter" || len(key) == 1 && key >= "1" && key <= "9"
}

func (t *previewTTY) discard() error {
	for t.ctx.Err() == nil {
		key, err := t.poll(0)
		if err != nil || key == "" {
			return err
		}
		if isAnswer(key) {
			t.last = key
		}
		if key == "Ctrl+C" || key == "Esc" {
			t.cancel()
			break
		}
	}
	return t.ctx.Err()
}

func (t *previewTTY) send(frame string, interactive bool) error {
	data := []byte(frame)
	for len(data) > 0 {
		if err := t.ctx.Err(); err != nil {
			return err
		}
		if interactive {
			if err := t.discard(); err != nil {
				return err
			}
		}
		n, err := unix.Write(t.output, data)
		if n > 0 {
			data = data[n:]
		}
		if err == unix.EINTR {
			continue
		}
		if err == unix.EAGAIN {
			fds := []unix.PollFd{{Fd: int32(t.output), Events: unix.POLLOUT}}
			if interactive {
				fds = append(fds, unix.PollFd{Fd: int32(t.fd), Events: unix.POLLIN})
			}
			if _, err = t.ready(fds, 30); err != nil {
				return err
			}
			continue
		}
		if err != nil {
			return err
		}
		if n == 0 {
			return io.ErrShortWrite
		}
	}
	return nil
}

func (t *previewTTY) present(frame string) error {
	t.width = t.columns()
	if t.width == 0 {
		return unix.EIO
	}
	return t.send("\n"+frame, true)
}

func terminalKey(raw []byte) (string, error) {
	if bytes.IndexByte(raw, 3) >= 0 {
		return "Ctrl+C", nil
	}
	switch string(raw) {
	case "\r", "\n":
		return "Enter", nil
	case "\t":
		return "Tab", nil
	case "\x1b":
		return "Esc", nil
	case "\x1b[A", "\x1bOA":
		return "Up", nil
	case "\x1b[B", "\x1bOB":
		return "Down", nil
	case "\x1b[C", "\x1bOC":
		return "Right", nil
	case "\x1b[D", "\x1bOD":
		return "Left", nil
	case "\x04":
		return "Ctrl+C", nil
	}
	// Never turn a paste or unknown control sequence into prompt answers.
	if len(raw) != 1 || raw[0] < 32 || raw[0] > 126 {
		return "", unix.EINVAL
	}
	return string(bytes.ToUpper(raw)), nil
}

// EINTR is never evidence of an empty queue, including the last
// nonblocking poll before the pending listener returns ownership.
func (t *previewTTY) ready(fds []unix.PollFd, timeout int) (int, error) {
	wait := t.wait
	if wait == nil {
		wait = unix.Poll
	}
	until := time.Now().Add(time.Duration(timeout) * time.Millisecond)
	for {
		n, err := wait(fds, timeout)
		if err != unix.EINTR {
			return n, err
		}
		if t.ctx.Err() != nil {
			return 0, nil
		}
		timeout = max(0, int(time.Until(until).Milliseconds()))
	}
}

// A short poll interval lets cancellation and pending-listener teardown
// interrupt an idle terminal without a blocked reader surviving its prompt.
func (t *previewTTY) poll(timeout int) (string, error) {
	fds := []unix.PollFd{{Fd: int32(t.fd), Events: unix.POLLIN}}
	n, err := t.ready(fds, timeout)
	if err != nil || n == 0 {
		return "", err
	}
	if fds[0].Revents != unix.POLLIN {
		return "", unix.EIO
	}
	var buf [32]byte
	n, err = readTTY(t.fd, buf[:])
	if err == unix.EAGAIN {
		// Another reader consumed the input after poll.
		return "", nil
	}
	if err != nil {
		return "", err
	}
	// Arrow sequences can arrive in multiple reads. An incomplete
	// sequence must never turn its trailing bytes into a later choice.
	for n > 0 && n < 3 && buf[0] == 27 {
		ready, err := t.ready(fds, 250)
		if err != nil {
			return "", err
		}
		if ready == 0 {
			break
		}
		if fds[0].Revents != unix.POLLIN {
			return "", unix.EIO
		}
		m, err := readTTY(t.fd, buf[n:])
		if err != nil || m == 0 {
			return "", unix.EIO
		}
		n += m
	}
	return terminalKey(buf[:n])
}

func readTTY(fd int, b []byte) (int, error) {
	for {
		n, err := unix.Read(fd, b)
		if err != unix.EINTR {
			return n, err
		}
	}
}

func (t *previewTTY) readKey(ctx context.Context, frame string) (string, bool, error) {
	if err := t.present(frame); err != nil {
		return "", false, err
	}
	// Drain input before arming this prompt. An answer typed while the
	// preceding frame was blocked cannot consent to inspection.
	if err := t.send("Ready > ", true); err != nil {
		return "", false, err
	}
	var confirm string
	for ctx.Err() == nil {
		key, err := t.poll(30)
		if err != nil {
			return "", false, err
		}
		if key != "" {
			// A conventional PTY has no key-up event. Require a distinct
			// action instead of guessing whether a second answer was held.
			if key == t.last && isAnswer(key) {
				if confirm == "" {
					confirm = key
					hint := "Repeated Enter. Use a number or move focus first."
					if key != "Enter" {
						hint = "Press Enter to confirm option " + key + " or choose another key."
					}
					if err := t.send("\n"+hint+"\nReady > ", true); err != nil {
						return "", false, err
					}
				}
				continue
			}
			t.last = key
			if key == "Enter" && confirm != "" {
				key = confirm
			}
			return key, false, nil
		}
		if t.columns() != t.width {
			return "", false, nil
		}
	}
	return "Ctrl+C", false, nil
}

func (t *previewTTY) pending(frame string, cancel func(string)) (func() error, error) {
	if err := t.present(frame); err != nil {
		return nil, err
	}
	return t.listen(cancel), nil
}

func (t *previewTTY) listen(cancel func(string)) func() error {
	stop := make(chan struct{})
	done := make(chan error, 1)
	go func() {
		for {
			timeout := 30
			select {
			case <-stop:
				timeout = 0
			case <-t.ctx.Done():
				done <- nil
				return
			default:
			}
			key, err := t.poll(timeout)
			if err != nil || key == "Ctrl+C" || key == "Esc" {
				cancel("Ctrl+C")
				done <- err
				return
			}
			// The listener exclusively owns input until stop joins it.
			if isAnswer(key) {
				t.last = key
			}
			if timeout == 0 && key == "" {
				done <- nil
				return
			}
		}
	}()
	return func() error { close(stop); return <-done }
}
