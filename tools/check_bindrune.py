"""Compare trusted source builds on disposable Unix fixtures, without PATH lookup."""
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import sys
import tempfile
import time

from check_guided import FIXTURE, session, snapshot

BOOTSTRAP = FIXTURE.parents[1]


def initialize(command, root):
    request = {"jsonrpc": "2.0", "id": 1, "method": "initialize",
               "params": {"protocolVersion": "2025-11-25", "capabilities": {},
                          "clientInfo": {"name": "test", "version": "1"}}}
    with subprocess.Popen(command, cwd=root, env={}, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            child.stdin.write(json.dumps(request).encode() + b"\n")
            child.stdin.flush()
            # Keep stdin open until the server replies.
            deadline = time.monotonic() + 10
            reply = b""
            while not reply.endswith(b"\n"):
                remaining = deadline - time.monotonic()
                assert remaining > 0 and select.select([child.stdout], [], [], remaining)[0], "MCP timeout"
                chunk = os.read(child.stdout.fileno(), 4096)
                assert chunk and len(reply) + len(chunk) <= 65536, "Invalid MCP reply"
                reply += chunk
            out, err = child.communicate(timeout=10)
            assert child.returncode == 0 and not out and not err
            result = json.loads(reply)["result"]
            assert result["protocolVersion"] == "2025-11-25"
            assert result["serverInfo"] == {"name": "thingstead-forge", "version": "v1alpha1"}
            return reply
        finally:
            if child.poll() is None:
                child.kill()


def check(pair, root):
    binaries = [pair / name for name in ("thingstead-forge", "bindrune")]
    for binary in binaries:
        assert binary.is_file() and not binary.is_symlink() and os.access(binary, os.X_OK)
    forge, bindrune = binaries
    assert forge.stat().st_mode == bindrune.stat().st_mode
    assert not forge.samefile(bindrune)
    assert len({hashlib.sha256(b.read_bytes()).digest() for b in binaries}) == 1

    def compare(args, status=0, error=b""):
        results = []
        for binary in binaries:
            run = subprocess.run([binary, *args], cwd=root, env={}, input=b"",
                                 capture_output=True, timeout=15)
            assert (run.returncode, run.stderr) == (status, error), (binary.name, args, run.returncode)
            assert bool(run.stdout) == (not error), args
            results.append(run.stdout)
        assert results[0] == results[1], args
        return results[0]

    for name, data in json.loads(FIXTURE.read_bytes())["files"].items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
    (root / "dest").mkdir()
    (root / "git-shelf").mkdir()
    formula = root / "homebrew-tap/Formula/git-shelf.rb"
    formula.parent.mkdir(parents=True)
    cases = json.loads((BOOTSTRAP / "sf-04/cases.json").read_bytes())
    formula.write_text(next(case["formula"] for case in cases if case["id"] == "matching"))
    shutil.copytree(BOOTSTRAP / "sf-07/knowledge", root / "knowledge")
    before = snapshot(root)

    # Explicit help is the only stream that varies by command name.
    def help_output(binary, args, argv0=None):
        run = subprocess.run([argv0 or binary, *args], executable=binary, cwd=root, env={}, input=b"",
                             capture_output=True, timeout=15, check=True)
        assert not run.stderr, args
        return run.stdout

    commands = [["explain"], ["discover"], ["mcp", "serve"], ["recall"], ["init"]]
    legacy = help_output(forge, ["--help"]).splitlines(keepends=True)
    assert len(legacy) == len(commands)
    branded = []
    for command, line in zip(commands, legacy):
        assert line.startswith(b"Usage: thingstead-forge " + " ".join(command).encode() + b" ")
        branded.append(line.replace(b"thingstead-forge", b"bindrune", 1))
        for flag in ("-h", "--help"):
            assert help_output(forge, command + [flag]) == line
            assert help_output(bindrune, command + [flag]) == branded[-1]
        if command != ["init"]:
            compare(command, 2, line)
    for flag in ("-h", "--help"):
        assert help_output(forge, [flag]) == b"".join(legacy)
        assert help_output(bindrune, [flag]) == b"Bindrune by Thingstead\n\n" + b"".join(branded)
    for name in ("tforge", "bind", "Bindrune", "bindrune/", "bindrune/forge", "bindrune\x1b[2J"):
        assert help_output(bindrune, ["--help"], name) == b"".join(legacy)
        for command, line in zip(commands, legacy):
            assert help_output(bindrune, command + ["-h"], name) == line
    compare(["bogus"], 2, legacy[0])
    subject = ["git-shelf", "--repo", "git-shelf=./git-shelf",
               "--repo", "homebrew-tap=./homebrew-tap", "--source", "Thingstead/git-shelf"]
    fmt = ["--format", "json"]
    explanation = compare(["explain", *subject, *fmt])
    assert json.loads(explanation) == json.loads((BOOTSTRAP / "sf-04/matched.json").read_bytes())
    discovery = json.loads(compare(["discover", "--repo", "demo/app=app", *fmt]))
    assert discovery["complete"] and discovery["repositories"][0]["id"] == "demo/app"
    recall = compare(["recall", "D-001", "--knowledge", "knowledge", *fmt])
    assert json.loads(recall) == json.loads((BOOTSTRAP / "sf-07/unbound.json").read_bytes())
    assert len({initialize([b, "mcp", "serve", *subject], root) for b in binaries}) == 1

    compare(["init"], 2, b"invalid_input\n")
    refusal = b"unsafe_or_unreadable\n"
    for dest in (".", "dest"):
        init = ["init", "--workspace", dest, "--name", "demo",
                "--repo", "demo/app=app", "--repo", "demo/api=api"]
        wire = compare(init + fmt, 5)
        assert json.loads(wire)["readiness"] == {"local": "unknown", "deployment": "unknown"}
        assert compare(init, 5).endswith(wire)
        compare(init[:-1] + ["demo/api=missing"], 3, refusal)
        cancelled = [session([b, *init], root, [(b"Yes, inspect", b"\x03")], 130) for b in binaries]
        assert cancelled[0] == cancelled[1]
    assert snapshot(root) == before

    # Exercise an actual denial, then a successful preview and an occupied destination.
    app = root / "app"
    mode = app.stat().st_mode
    try:
        app.chmod(0)
        compare(init, 3, refusal)
    finally:
        app.chmod(mode)
    assert snapshot(root) == before
    (app / "web/pnpm-lock.yaml").unlink()
    before = snapshot(root)
    plan = json.loads(compare(init + fmt))
    assert len(plan["changes"]) == 3
    assert snapshot(root) == before
    (root / "dest/.tforge").mkdir()
    before = snapshot(root)
    compare(init, 3, refusal)
    assert snapshot(root) == before


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("Supply a trusted build directory with Python assertions enabled.")
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
    print("Forge and Bindrune source command checks passed.")
