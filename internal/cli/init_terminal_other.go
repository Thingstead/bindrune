//go:build !darwin && !linux

package cli

import (
	"io"
	"os"
)

func initDirectory() (string, error) { return os.Getwd() }

// Unsupported platforms refuse workspace binding.
func initTerminal(io.Writer) bool { return false }

func guidedInit(reviewInput, *os.File, io.Writer, initSource) reviewOutput { return refused(4) }

func guidedDiagnostic(w io.Writer, msg string) { io.WriteString(w, msg) }
