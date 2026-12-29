#!/bin/sh
# Build both direct command names without installing either one.
set -eu
export GOTOOLCHAIN=local GOWORK=off GOPROXY=off GONOPROXY=none
out=$(mktemp -d)
go build -o "$out/thingstead-forge" ./cmd/thingstead-forge
cp "$out/thingstead-forge" "$out/bindrune"
printf '%s\n' "$out"
