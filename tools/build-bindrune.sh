#!/bin/sh
# Build both direct command names without installing either one.
set -eu
export GOTOOLCHAIN=local GOWORK=off GOPROXY=off GONOPROXY=none
out=$(mktemp -d)
go build -o "$out/bindrune" ./cmd/bindrune
cp "$out/bindrune" "$out/thingstead-forge"
printf '%s\n' "$out"
