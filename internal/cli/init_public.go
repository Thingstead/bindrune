package cli

import (
	"context"
	"io"
	"os"
)

const initUsage = "Usage: thingstead-forge init --workspace DIR --name ID --repo ID=DIR [--repo ID=DIR ...] [--format text|json]"

func runInit(args []string, out, diag io.Writer, help string) int {
	if len(args) == 1 && (args[0] == "--help" || args[0] == "-h") {
		return writeInit(out, diag, help+"\n", 0)
	}
	return runInitWithSource(args, os.Stdin, out, diag, builtinInitSource)
}

func runInitWithSource(args []string, stdin *os.File, out, diag io.Writer, source initSource) int {
	in, exit := parseInitArgs(args, initDirectory)
	if exit != 0 {
		io.WriteString(diag, refused(exit).Stderr)
		return exit
	}
	var result reviewOutput
	if in.Format == "text" && initTerminal(out) && initTerminal(stdin) {
		result = guidedInit(in, stdin, out, source)
		if result.Stderr != "" {
			guidedDiagnostic(diag, result.Stderr)
		}
		return result.Exit
	} else {
		result = previewWithSource(context.Background(), in, reviewHost{}, source)
	}
	if result.Stderr != "" {
		io.WriteString(diag, result.Stderr)
	}
	return writeInit(out, diag, result.Stdout, result.Exit)
}

func writeInit(out, diag io.Writer, output string, exit int) int {
	if output != "" {
		if n, err := io.WriteString(out, output); err != nil || n != len(output) {
			io.WriteString(diag, refused(3).Stderr)
			return 3
		}
	}
	return exit
}
