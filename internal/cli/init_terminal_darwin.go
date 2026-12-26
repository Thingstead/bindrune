package cli

import "golang.org/x/sys/unix"

const termiosGet = unix.TIOCGETA
const termiosNow = unix.TIOCSETA

func flushInput(fd int) error { return unix.IoctlSetPointerInt(fd, unix.TIOCFLUSH, unix.TCIFLUSH) }
