"""SF-30B implementer replay of the explicit, unresolved public stream modes."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

from .observer import Observation, PreviewCoverage, controls, digest, trace_events
from .preview import Streams, matches_public, public_reference
from .rehearse import (CASES, DOCS, FIXTURE, FLAGS, HERE, IMAGE, WORK, bound, capture_trial,
                       initial_state, pack, require)

SOURCE = "11a3d00b1165b347fd9bc50c93dc5174b56571bf"
BINARY = "d96677c6dd4588ea98547de07caff2c9be6f9f0a7a65c78b7ff0d2547643f108"
TRACER = b"5372f1e2489f4e12c7d081478f0f8dab95229b39af37307afee476bb1839c969"


def valid_environment(raw):
    # uname -srvm, filesystem and the tracer from the pinned ARM64 image.
    return re.fullmatch(rb"Linux [0-9]+\.[0-9]+\.[0-9]+[a-zA-Z0-9.+_-]* #[0-9]+[ -~]+ aarch64\n"
                        rb"tmpfs\n" + TRACER + rb"  /usr/bin/strace\n", raw) is not None


def invocation(layout, first, mode):
    require(layout in WORK and first in ("app", "api") and mode in ("text", "json"))
    second = "api" if first == "app" else "app"
    return ["init", "--workspace", WORK[layout], "--name", "demo",
            "--repo", f"demo/{first}=/tmp/demo/{first}",
            "--repo", f"demo/{second}=/tmp/demo/{second}", "--format", mode]


def observe(files, layout, args):
    before, after = (controls(files[key].decode()) for key in ("before", "after"))
    fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
    require(digest(fixture) == FIXTURE)
    coverage = PreviewCoverage(json.loads(fixture)["files"], files["out"])
    complete, unexpected = trace_events(files["candidate"].decode(), WORK[layout],
                                        preview=args, coverage=coverage)
    stable = all(files["pre."+k] and files["pre."+k] == files["post."+k]
                 for k in ("source", "state", "destination"))
    complete &= (valid_environment(files.get("environment", b""))
                 and bound(files, layout, BINARY) and files["status"] == b"5\n"
                 and files["closing"] == b"0\n" and not files["err"])
    return Observation(before, after, complete, unexpected, stable)


def main(binary_path, private):
    try:
        binary = binary_path.read_bytes()
        fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
        require(digest(binary) == BINARY and digest(fixture) == FIXTURE)
        require(digest((DOCS / "sf-30/cases.json").read_bytes()) == CASES)
        payload = pack(binary, fixture)
        public_reference("parent")  # Check reference pins before opening a store.
        adapter = digest(b"".join((HERE / f).read_bytes() for f in
                                  ("linux.sh", "observer.py", "rehearse.py", "preview.py", "streams.py")))
        private.mkdir(mode=0o700)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError):
        sys.exit("SF-30B preflight failed. Check the pinned inputs and use a new private directory.")
    records = {}
    for layout in WORK:
        for first in ("app", "api"):
            pair = []
            for mode in ("text", "json"):
                key = f"{layout}-{first}-{mode}"
                args = invocation(layout, first, mode)
                files = capture_trial(layout, payload, private / (key + ".tar"), BINARY, args)
                initial_state(files, layout, fixture)
                verdict = observe(files, layout, args).verdict()
                require(verdict == "ready")
                manifest = [SOURCE, BINARY, FIXTURE, CASES, adapter, IMAGE, FLAGS, 100, "tmpfs",
                            args, digest(files["environment"]), digest(files["seal"])]
                raw = json.dumps(manifest, separators=(",", ":")).encode()
                (private / (key + ".json")).write_bytes(raw)
                records[key] = digest(raw)
                pair.append(Streams(int(files["status"]), files["out"], files["err"]))
            require(matches_public(layout, *pair))
    print(json.dumps({"publicUnresolved": records}, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("expected pinned binary and new private evidence directory")
    try:
        main(*map(Path, sys.argv[1:]))
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.SubprocessError):
        sys.exit("SF-30B stream replay withheld. Check private evidence.")
