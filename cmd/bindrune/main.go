package main

import (
	"os"

	"github.com/Thingstead/bindrune/internal/cli"
)

func main() {
	os.Exit(cli.RunNamed(os.Args[0], os.Args[1:], os.Stdout, os.Stderr))
}
