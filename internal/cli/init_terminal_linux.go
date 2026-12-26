package cli

import "golang.org/x/sys/unix"

const termiosGet = unix.TCGETS
const termiosNow = unix.TCSETS

func flushInput(fd int) error { return unix.IoctlSetInt(fd, unix.TCFLSH, unix.TCIFLUSH) }
