"""SF-30B implementer replay of the explicit, unresolved public stream modes."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

from .observer import Observation, PreviewCoverage, controls, digest, trace_events
from .preview import Streams, _unique, matches_public, public_bytes, public_reference
from .rehearse import (CASES, DOCS, FIXTURE, FLAGS, HERE, IMAGE, PHASES, WORK, OpeningMismatch,
                       bound, capture_trial,
                       initial_state, pack, require, unpack_trial)

SOURCE = "11a3d00b1165b347fd9bc50c93dc5174b56571bf"
BINARY = "d96677c6dd4588ea98547de07caff2c9be6f9f0a7a65c78b7ff0d2547643f108"
PIPE_SOURCE = "374a872ff125f2ccffe60bc2bc71771e00302119"
PIPE_BINARY = "a5001e8692ffee37f2ab20eae1d112f01e7453d199c2155ca64c3463a5529be2"
PIPE_INPUTS = {"pipe-empty": b"", "pipe-yes": b"yes\n"}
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


def pipe_receipt(files, variant):
    nonce = files["binding"].split(b" ", 1)[0]
    trace = digest(files["candidate"])
    unread = digest(PIPE_INPUTS[variant])
    return nonce + f" {variant}\n".encode() + files["identity"] + f"{trace}  /tmp/candidate\n{unread}  -\n".encode()


def control_set(raw):
    try:
        return controls(raw.decode())
    except UnicodeDecodeError:
        return frozenset()


def observe(files, layout, args, *, pipe=None):
    # A missing control or receipt cannot erase a known state change or attempt.
    before, after = (control_set(files.get(key, b"")) for key in ("before", "after"))
    fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
    require(digest(fixture) == FIXTURE)
    coverage = PreviewCoverage(json.loads(fixture)["files"], files.get("out", b""))
    identity = files.get("identity", b"")
    target = None
    if pipe is not None:
        target = identity[:-1].decode() if re.fullmatch(rb"pipe:\[[1-9][0-9]*\]\n", identity) else ""
    trace = files.get("candidate", b"").decode(errors="replace")
    complete, unexpected = trace_events(trace, WORK[layout], preview=args, coverage=coverage, pipe=target)
    complete &= "\ufffd" not in trace
    stable = True
    for key in ("source", "state", "destination"):
        pre, post = files.get("pre."+key), files.get("post."+key)
        if pre and post:
            stable &= pre == post
        else:
            complete = False
    pin, extra = (PIPE_BINARY, ("identity", "pipe")) if pipe is not None else (BINARY, ())
    complete = (complete and files.keys() == {*PHASES, *extra, "seal"}
                and valid_environment(files["environment"])
                and bound(files, layout, pin, extra=extra) and files["status"] == b"5\n"
                and files["closing"] == b"0\n" and not files["err"])
    if complete and pipe is not None:
        complete = (pipe in PIPE_INPUTS and args[-1] == "text"
                    and files["pipe"] == pipe_receipt(files, pipe)
                    and files["out"] == public_bytes(layout)[0])
    return Observation(before, after, complete, unexpected, stable)


ERRORS = (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.SubprocessError)


def stop(key, verdict, stage, *, replay=False):
    action = ("Investigate the violation before retrying." if verdict == "failed"
              else "Check the evidence and retry in a new directory.")
    if replay and verdict == "blocked":
        action = "Investigate the original store and protected summary before repeating replay."
    raise SystemExit(f"SF-30B {key} {verdict} during {stage}. Retain the private store. {action}")


def trusted_records(path, keys):
    with path.open("rb") as stream:
        raw = stream.read(65537)
    require(len(raw) <= 65536)
    summary = json.loads(raw.decode(), object_pairs_hook=_unique)
    require(isinstance(summary, dict) and summary.keys() == {"unresolvedPipeCalibration"})
    records = summary["unresolvedPipeCalibration"]
    require(isinstance(records, dict) and records.keys() == keys)
    require(all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v) for v in records.values()))
    return records


def main(binary_path, private, *, pipes=False, reference=None):
    source, pin = (PIPE_SOURCE, PIPE_BINARY) if pipes else (SOURCE, BINARY)
    modes = tuple(PIPE_INPUTS) if pipes else ("text", "json")
    keys = {f"{layout}-{first}-{mode}" for layout in WORK for first in ("app", "api") for mode in modes}
    try:
        fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
        require(digest(fixture) == FIXTURE and digest((DOCS / "sf-30/cases.json").read_bytes()) == CASES)
        public_reference("parent")
        adapter = digest(b"".join((HERE / f).read_bytes() for f in
                                  ("linux.sh", "observer.py", "rehearse.py", "preview.py", "streams.py")))
        if reference is None:
            binary = binary_path.read_bytes()
            require(digest(binary) == pin)
            payload = pack(binary, fixture)
            private.mkdir(mode=0o700)
        else:
            require(pipes and not reference.resolve().is_relative_to(private.resolve()))
            trusted = trusted_records(reference, keys)
            require({p.stem for p in private.glob("*.tar")} == keys)
            require({p.stem for p in private.glob("*.json")} == keys)
    except ERRORS:
        if reference is not None:
            sys.exit("SF-30B replay blocked. Check the separate trusted summary and original store.")
        sys.exit("SF-30B preflight failed. Check the pinned inputs and use a new private directory.")
    records = {}
    nonces = set()
    for layout in WORK:
        for first in ("app", "api"):
            pair = []
            for mode in modes:
                key = f"{layout}-{first}-{mode}"
                args = invocation(layout, first, "text" if pipes else mode)
                command = [mode, *args] if pipes else args
                archive = private / (key + ".tar")
                local = private / (key + ".json")
                stage = "capture" if reference is None else "replay"
                try:
                    mismatch = False
                    if reference is None:
                        try:
                            files = capture_trial(layout, payload, archive, pin, command)
                        except OpeningMismatch as error:
                            # Release still requires calibrated controls before launch.
                            # A mismatched returned archive can fail but never pass.
                            files, mismatch = error.files, True
                    else:
                        with archive.open("rb") as stream:
                            files = unpack_trial(stream.read(2**20 + 1))
                    stage = "observation"
                    verdict = observe(files, layout, args, pipe=mode if pipes else None).verdict()
                    if mismatch:
                        stop(key, "failed" if verdict == "failed" else "blocked", "opening verification")
                    if verdict != "ready":
                        marker = files.get("pipe")
                        if pipes and marker in (b"interrupted readiness\n", b"interrupted capture\n"):
                            stage = "readiness" if marker == b"interrupted readiness\n" else "capture"
                        stop(key, verdict, stage, replay=reference is not None)
                    initial_state(files, layout, fixture)
                    nonce = files["binding"].split()[0]
                    require(nonce not in nonces)
                    nonces.add(nonce)
                    stage = "manifest"
                    manifest = [source, pin, FIXTURE, CASES, adapter, IMAGE, FLAGS, 100, "tmpfs",
                                command, digest(files["environment"]), digest(files["seal"])]
                    raw = json.dumps(manifest, separators=(",", ":")).encode()
                    if reference is None:
                        local.write_bytes(raw)
                    else:
                        require(digest(raw) == trusted[key])
                        with local.open("rb") as stream:
                            require(stream.read(len(raw)+1) == raw)
                    records[key] = digest(raw)
                    pair.append(Streams(int(files["status"]), files["out"], files["err"]))
                except ERRORS:
                    stop(key, "blocked", stage, replay=reference is not None)
            if not (pair[0] == pair[1] if pipes else matches_public(layout, *pair)):
                stop(key, "blocked", "comparison", replay=reference is not None)
    if reference is not None:
        print("All eight pipe trial manifests matched.")
    else:
        label = "unresolvedPipeCalibration" if pipes else "publicUnresolved"
        print(json.dumps({label: records}, sort_keys=True))


if __name__ == "__main__":
    pipes = sys.argv[1:2] == ["--pipes"]
    paths = sys.argv[2:] if pipes else sys.argv[1:]
    if pipes and len(paths) == 3 and paths[0] == "--replay":
        main(None, Path(paths[2]), pipes=True, reference=Path(paths[1]))
    elif len(paths) == 2 and paths[0] != "--replay":
        main(*map(Path, paths), pipes=pipes)
    else:
        sys.exit("expected [--pipes] BINARY NEW_STORE or --pipes --replay TRUSTED_SUMMARY STORE")
