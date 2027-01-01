"""Offline control cases. No build or execution in the unit suite."""
from dataclasses import replace
import os
import stat
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.sf08 import artifact_check as a, distribution as d, native_rehearsal as n
from tools.sf08.manifest import Policy
from tools.sf08.test_distribution import ELF, LINUX, MAC, SOURCE, VENDOR, NOTICES, VERSION, NAME, reseal

REV = "a" * 40
STAMP = """binary: go1.26.12
    path    github.com/Thingstead/bindrune/cmd/bindrune
    build   -trimpath=true
    build   CGO_ENABLED=0
    build   GOARCH=amd64
    build   GOOS=linux
    build   vcs=git
    build   vcs.revision=%s
    build   vcs.modified=false""" % REV


class NativeChecks(unittest.TestCase):
    def test_metadata_rejects_stale_wrong_or_ambiguous_build(self):
        a.check_stamp(STAMP, REV, LINUX)
        for field in ("go1.26.12", "cmd/bindrune", "-trimpath=true", "CGO_ENABLED=0",
                      "GOARCH=amd64", "GOOS=linux", "vcs=git", REV, "vcs.modified=false"):
            with self.subTest(field=field), self.assertRaises(RuntimeError):
                a.check_stamp(STAMP.replace(field, "wrong"), REV, LINUX)
        with self.assertRaises(RuntimeError):
            a.check_stamp(STAMP + "\n build vcs.modified=true", REV, LINUX)

    def test_darwin_stamp(self):
        darwin = STAMP.replace("linux", "darwin").replace("amd64", "arm64").replace("ENABLED=0", "ENABLED=1")
        a.check_stamp(darwin, REV, MAC)
        for wrong in (darwin.replace("ENABLED=1", "ENABLED=0"), darwin.replace("arm64", "amd64")):
            with self.assertRaises(RuntimeError):
                a.check_stamp(wrong, REV, MAC)

    def test_invalid_selection_stops_before_build(self):
        with patch.object(n, "generate") as generate, patch.object(n, "command", return_value=REV), \
             patch.object(n.packaging, "recipe", return_value={"target": LINUX}):
            for revision, target in (("HEAD", LINUX), (REV, "windows/amd64"), ("0"*40, MAC), (REV, MAC)):
                with self.assertRaises(RuntimeError):
                    n.run(revision, target)
            generate.assert_not_called()

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.profile = d.Profile(Policy.BINDRUNE, (LINUX,), VERSION, REV, "b"*64,
                                 {LINUX: "c"*64}, {LINUX: a.sha(ELF)})
        self.inputs = dict(source=SOURCE, vendor=VENDOR, binaries={LINUX: ELF},
                           guides={LINUX: b"guide"}, notices=NOTICES)
        self.files = d.build(self.profile, n.LIMITS, **self.inputs)
        self.reference = a.reference(self.profile, **self.inputs)

    def test_verify_read_only_and_reject_changed_bytes(self):
        before = self.files.copy()
        a.verify(self.files, self.reference, n.LIMITS, self.parent)
        self.assertEqual(before, self.files)
        self.assertEqual(list(self.parent.iterdir()), [])
        for key in self.files:
            bad = dict(self.files)
            bad[key] += b"x"
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                a.verify(bad, self.reference, n.LIMITS, self.parent)
        for bad in (dict(self.files, unexpected=b"extra"), reseal(self.files, NAME, b"wrong")):
            with self.assertRaises(RuntimeError):
                a.verify(bad, self.reference, n.LIMITS, self.parent)

    def test_expectations_do_not_come_from_packager(self):
        with patch.object(d, "build", side_effect=AssertionError), \
             patch.object(d.packaging, "pack", side_effect=AssertionError):
            expected = a.reference(self.profile, **self.inputs)
        self.assertEqual(expected, self.reference)
        changed = dict(self.inputs, guides={LINUX: b"substitute"})
        other = d.build(self.profile, n.LIMITS, **changed)
        with self.assertRaises(RuntimeError):
            a.verify(other, expected, n.LIMITS, self.parent)
        with self.assertRaises(RuntimeError):
            a.reference(replace(self.profile, executables={LINUX: "0"*64}), **self.inputs)

    def test_cache_is_limited_to_pinned_module_files(self):
        src = self.parent / "shared"
        dest = self.parent / "isolated"
        version = "v1.0.0"
        folder = src / "cache/download/example.org/lib/@v"
        folder.mkdir(parents=True)
        for extension in ("info", "zip", "mod", "ziphash", "lock"):
            (folder / f"{version}.{extension}").write_text(extension)
        n.seed_cache(src, dest, b"example.org/lib v1.0.0 h1:fixture\n")
        copied = dest / folder.relative_to(src)
        self.assertEqual({f.suffix for f in copied.iterdir()}, {".info", ".mod", ".zip", ".ziphash"})
        (copied / "v1.0.0.mod").write_text("changed")
        self.assertEqual((folder / "v1.0.0.mod").read_text(), "mod")
        for name in ("../lib", "/absolute", "module/../lib", "lib//name"):
            with self.assertRaises(RuntimeError):
                n.seed_cache(src, dest, f"{name} v1.0.0 h1:test".encode())

    def test_differing_generations_never_launch(self):
        record = dict(cliSHA256=a.sha(ELF), archiveSHA256="f"*64)
        with patch.object(n, "command", return_value=REV), \
             patch.object(n.packaging, "recipe", return_value={"target": LINUX}), \
             patch.object(n, "generate", side_effect=[(record, self.inputs),
                          (dict(record, archiveSHA256="1"*64), self.inputs)]), \
             patch.object(n, "_help") as launch:
            with self.assertRaisesRegex(RuntimeError, "generations disagree"):
                n.run(REV, LINUX)
            launch.assert_not_called()

    def test_changed_producer_assets_never_launch(self):
        record = dict(cliSHA256=a.sha(ELF), archiveSHA256="f"*64)
        changed = dict(self.inputs, guides={LINUX: b"substitute"})
        with patch.object(n, "command", return_value=REV), \
             patch.object(n.packaging, "recipe", return_value={"target": LINUX}), \
             patch.object(n, "generate", side_effect=[(record, self.inputs), (record, changed)]), \
             patch.object(n, "_help") as launch:
            with self.assertRaisesRegex(RuntimeError, "independent pin mismatch"):
                n.run(REV, LINUX)
            launch.assert_not_called()

    def test_independent_stage_rejects_extra_directory_and_links(self):
        with d.extract(self.files, self.parent, select=LINUX, profile=self.profile, limits=n.LIMITS,
                       members=self.reference.members, pins=self.reference.pins) as root:
            extra = root / "extra"
            extra.mkdir()
            with self.assertRaisesRegex(RuntimeError, "independent directory"):
                a.check_tree(root, self.reference.members[LINUX])
            extra.rmdir()
            exe = root / "bindrune"
            other = self.parent / "copy"
            exe.rename(other)
            for target in (other, self.parent / "missing"):
                exe.symlink_to(target)
                with self.assertRaisesRegex(RuntimeError, "independent file"):
                    a.check_tree(root, self.reference.members[LINUX])
                exe.unlink()
            other.rename(exe)
            original = Path.lstat

            def changed(path):
                info = original(path)
                if path == exe:
                    return os.stat_result([info.st_mode | stat.S_ISUID, *info[1:]])
                return info

            with patch.object(Path, "lstat", changed), self.assertRaisesRegex(RuntimeError, "independent file"):
                a.check_tree(root, self.reference.members[LINUX])

    def test_help_rechecks_before_launch(self):
        with patch.object(n, "command", return_value="bad stamp"), patch.object(subprocess, "run") as launch:
            with self.assertRaises(RuntimeError):
                n._help(self.files, self.reference, self.parent)
            launch.assert_not_called()
        with patch.object(n, "command", return_value=STAMP), patch.object(subprocess, "run") as launch:
            with patch.object(Path, "read_bytes", return_value=b"changed"), self.assertRaises(RuntimeError):
                n._help(self.files, self.reference, self.parent)
            launch.assert_not_called()
            good = b"Bindrune by Thingstead\n\n" + 5*b"Usage: bindrune example\n"
            for code, out, err in ((1, good, b""), (0, good, b"unexpected"), (0, b"bad", b"")):
                launch.return_value = subprocess.CompletedProcess([], code, out, err)
                with self.assertRaisesRegex(RuntimeError, "Bindrune help"):
                    n._help(self.files, self.reference, self.parent)
            launch.side_effect = subprocess.TimeoutExpired("help", 20)
            with self.assertRaises(subprocess.TimeoutExpired):
                n._help(self.files, self.reference, self.parent)
        self.assertEqual(list(self.parent.iterdir()), [])

    def test_missing_or_linked_cache_and_changed_checkout(self):
        src = self.parent / "shared"
        folder = src / "cache/download/example.org/lib/@v"
        folder.mkdir(parents=True)
        for dest in ("missing", "linked"):
            if dest == "linked":
                (folder / "v1.0.0.info").symlink_to(Path(__file__).resolve())
            with self.assertRaisesRegex(RuntimeError, "incomplete prepared cache"):
                n.seed_cache(src, self.parent / dest, b"example.org/lib v1.0.0 h1:fixture\n")
        with patch.object(n, "command", side_effect=[REV, " M go.mod"]):
            with self.assertRaisesRegex(RuntimeError, "dirty"):
                n._clean(self.parent, REV, {})
        (self.parent / "go.mod").write_bytes(b"altered")
        with patch.object(n, "command", return_value=f"100644 blob {REV}\tgo.mod"):
            with self.assertRaisesRegex(RuntimeError, "reference checkout"):
                n._reference_source(self.parent)
