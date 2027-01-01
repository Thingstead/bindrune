"""Synthetic distributions and documentation examples only. Never execute inputs."""
from dataclasses import replace
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch

from . import artifact_check as a, demos, distribution as d, offline_verify as v
from .manifest import Policy
from .test_distribution import ELF, LINUX, MAC, MANIFEST, NAME, NOTICES, SOURCE, VENDOR, VERSION


class OfflineVerification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name).resolve()
        self.folder, self.scratch = root / "assets", root / "stage"
        for path in (self.folder, self.scratch):
            path.mkdir(mode=0o700)
        self.keep = self.scratch / "unrelated"
        self.keep.write_bytes(b"preserve")
        profile = d.Profile(Policy.BINDRUNE, (LINUX,), VERSION, "a"*40, "b"*64,
                            {LINUX: "c"*64}, {LINUX: a.sha(ELF)})
        inputs = dict(binaries={LINUX: ELF}, guides={LINUX: b"guide"}, source=SOURCE,
                      vendor=VENDOR, notices=NOTICES)
        self.expected = a.reference(profile, **inputs)
        self.limits = d.Limits(65536, 65536, 20, 2048)
        self.assets = d.build(profile, self.limits, **inputs)
        for name, data in self.assets.items():
            (self.folder / name).write_bytes(data)

    def compare(self, **changes):
        args = dict(folder=self.folder, scratch=self.scratch, target=LINUX,
                    expected=self.expected, limits=self.limits)
        return v.compare(**(args | changes))

    def tearDown(self):
        self.assertEqual(list(self.scratch.iterdir()), [self.keep])
        self.assertEqual(self.keep.read_bytes(), b"preserve")

    def reject(self, **changes):
        with patch.object(d, "TemporaryDirectory") as stage:
            with self.assertRaises(RuntimeError):
                self.compare(**changes)
            stage.assert_not_called()

    def install(self, root):
        # Exclusive temporary parent. Never execute the installed inert header.
        self.assertFalse(self.compare().eligible)
        if os.path.lexists(root):
            raise FileExistsError(root.name)
        with d.extract(self.assets, self.scratch, select=LINUX,
                       profile=self.expected.profile, pins=self.expected.pins,
                       members=self.expected.members, limits=self.limits) as staged:
            staged.rename(root)
        return self.inventory(root)

    def inventory(self, root):
        expected = self.expected.members[LINUX]
        a.check_tree(root, expected)
        return {path: v._stamp(path.lstat()) for path in [root, *(root / n for n in expected)]}

    def uninstall(self, root, record):
        if self.inventory(root) != record:
            raise RuntimeError("replacement")
        for name in self.expected.members[LINUX]:
            (root / name).unlink()
        root.rmdir()

    def test_private_install_rollback_and_reinstall(self):
        parent = self.folder.parent
        root = parent / "bindrune"
        knowledge = parent / "knowledge"
        shutil.copytree(demos.KNOWLEDGE / "knowledge", knowledge)

        def preserved():
            return {p: (v._stamp(p.lstat()), p.read_bytes()) for base in (knowledge, self.folder)
                    for p in base.rglob("*") if p.is_file()}

        before = preserved()
        for _ in range(2):
            record = self.install(root)
            with self.assertRaises(FileExistsError):
                self.install(root)
            self.uninstall(root, record)
            self.assertFalse(os.path.lexists(root))
            self.assertEqual(preserved(), before)

    def test_interrupted_install_preserves_unrecorded_tree(self):
        root = self.folder.parent / "bindrune"
        with patch.object(self, "inventory", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                self.install(root)
        # No trusted installation record exists. Leave it for inspection.
        a.check_tree(root, self.expected.members[LINUX])
        before = self.inventory(root)
        with self.assertRaises(FileExistsError):
            self.install(root)
        with self.assertRaises(RuntimeError):
            self.uninstall(root, {})
        self.assertEqual(self.inventory(root), before)
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, self.assets)
        self.assertEqual(self.keep.read_bytes(), b"preserve")

    def test_refuse_removal_before_first_unlink(self):
        for change in ("extra", "directory", "replacement", "mode", "bytes", "link", "alias"):
            with self.subTest(change=change), tempfile.TemporaryDirectory(dir=self.scratch) as tmp:
                parent = Path(tmp)
                root = parent / "bindrune"
                record = self.install(root)
                guide = root / "README.md"
                if change == "extra":
                    (root / "unowned").write_bytes(b"keep")
                elif change == "directory":
                    old = root.rename(parent / "old")
                    root.mkdir(mode=0o755)
                    for item in old.iterdir():
                        item.rename(root / item.name)
                elif change == "replacement":
                    old = guide.rename(parent / "old")
                    guide.write_bytes(old.read_bytes())
                    guide.chmod(0o644)
                elif change == "mode":
                    guide.chmod(0o600)
                elif change == "bytes":
                    guide.write_bytes(b"other")
                elif change == "link":
                    guide.unlink()
                    guide.symlink_to(self.keep)
                else:
                    os.link(guide, parent / "alias")
                before = {p: v._stamp(p.lstat()) for p in parent.rglob("*")}
                with self.assertRaises(RuntimeError):
                    self.uninstall(root, record)
                self.assertEqual(before, {p: v._stamp(p.lstat()) for p in parent.rglob("*")})

    def test_bound_install_and_removal(self):
        seen = []
        check = a.check_tree

        def inspect(root, expected):
            check(root, expected)
            seen.append(root.name)
            if root.name == "bindrune":
                self.assertEqual({p.name for p in root.iterdir()},
                                 {"LICENSE", "README.md", "THIRD_PARTY_NOTICES.md", "bindrune"})
                self.assertEqual((root / "bindrune").read_bytes(), ELF)

        size = sum(map(len, self.assets.values()))
        with patch.object(a, "check_tree", inspect):
            result = self.compare(limits=replace(self.limits, stored=size))
        self.assertEqual(seen, ["bindrune", "bindrune-source", "bindrune-offline-source"])
        self.assertEqual(result, v.Comparison(LINUX, "a"*40, a.sha(self.assets[MANIFEST]),
                                              a.sha(ELF), True, False))
        self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, self.assets)
        self.reject(limits=replace(self.limits, stored=size-1))
        for key in vars(v.LIMITS):
            self.reject(limits=replace(v.LIMITS, **{key: getattr(v.LIMITS, key)+1}))

    def test_policy_and_independent_expectations(self):
        self.reject(target=MAC)
        self.reject(scratch=self.folder)
        self.reject(scratch=self.folder.parent)
        for change in (dict(policy=Policy.HISTORICAL), dict(targets=(LINUX, MAC)),
                       dict(revision="f"*40), dict(recipe="f"*64),
                       dict(qualifications={LINUX: "f"*64}), dict(executables={LINUX: "f"*64})):
            self.reject(expected=replace(self.expected, profile=replace(self.expected.profile, **change)))
        bad = dict(self.expected.members)
        bad["source-offline"] = bad["source"]
        self.reject(expected=replace(self.expected, members=bad))
        self.reject(expected=replace(self.expected, pins=self.expected.pins | {"../asset": (1, "d"*64)}))

    def test_resealed_archive_with_unapproved_member(self):
        from .test_distribution import reseal, pins
        # Exercise deep checks even after transport checksums have been replaced.
        altered = d.build(self.expected.profile, self.limits, binaries={LINUX: ELF},
                          guides={LINUX: b"altered"}, source=SOURCE, vendor=VENDOR, notices=NOTICES)
        files = reseal(self.assets, NAME, altered[NAME])
        for name, data in files.items():
            (self.folder / name).write_bytes(data)
        self.reject(expected=replace(self.expected, pins=pins(files)))

    def test_missing_extra_changed_or_truncated(self):
        extra = self.folder / "receipt.json"
        extra.touch()
        self.reject()
        extra.unlink()
        for name, data in self.assets.items():
            path = self.folder / name
            path.unlink()
            self.reject()
            for blob in (data[:-1], data+b"x", bytes([data[0] ^ 1])+data[1:]):
                path.write_bytes(blob)
                self.reject()
            path.write_bytes(data)

    def test_nonregular_inputs_and_root_alias(self):
        path = self.folder / NAME
        outside = self.folder.parent / "outside"
        path.rename(outside)
        path.symlink_to(outside)
        self.reject()
        path.unlink()
        path.hardlink_to(outside)
        self.reject()
        path.unlink()
        os.mkfifo(path)
        self.reject()
        path.unlink()
        outside.rename(path)
        alias = self.folder.parent / "alias"
        alias.symlink_to(self.folder)
        self.reject(folder=alias)
        self.folder.chmod(0o755)
        self.reject()

    def test_disjoint_resolved_private_roots(self):
        self.reject(folder=Path(os.path.relpath(self.folder)))
        self.reject(scratch=Path(os.path.relpath(self.scratch)))
        with tempfile.TemporaryDirectory() as other:
            alias = Path(other).resolve() / "alias"
            alias.symlink_to(self.folder.parent)
            self.reject(folder=alias / self.folder.name)
            self.reject(scratch=alias / self.scratch.name)
        self.scratch.chmod(0o755)
        self.reject()
        self.scratch.chmod(0o700)
        nested = self.folder / "scratch"
        nested.mkdir(mode=0o700)
        with patch.object(v, "_inventory") as scan:
            self.reject(scratch=nested)
            scan.assert_not_called()

    def test_replacement_and_late_insert(self):
        read = v._read
        def substitute(directory, name, stamp, pin):
            path = self.folder / name
            other = self.folder.parent / "copy"
            other.write_bytes(path.read_bytes())
            other.replace(path)
            return read(directory, name, stamp, pin)
        with patch.object(v, "_read", substitute):
            self.reject()

        def insert(*args):
            (self.folder / "late").touch()
            return read(*args)
        with patch.object(v, "_read", insert):
            self.reject()

    def test_cleanup_after_staged_check_failure(self):
        check = a.check_tree
        for stop in (1, 2, 3):
            paths = []

            def interrupt(root, expected):
                paths.append(root)
                check(root, expected)
                if len(paths) == stop:
                    raise RuntimeError("abort")

            with patch.object(a, "check_tree", interrupt):
                with self.assertRaisesRegex(RuntimeError, "abort"):
                    self.compare()
            self.assertEqual(len(paths), stop)
            self.assertTrue(all(not path.exists() for path in paths))
            self.assertEqual(list(self.scratch.iterdir()), [self.keep])
            self.assertEqual({p.name: p.read_bytes() for p in self.folder.iterdir()}, self.assets)


class Walkthrough(unittest.TestCase):
    def test_documented_recovery(self):
        # Read Markdown as data, never as a shell script.
        guide = (demos.KNOWLEDGE.parent / "sf-16/README.md").read_text()
        formula = guide.split("<<'FORMULA'\n", 1)[1].split("\nFORMULA\n", 1)[0] + "\n"
        self.assertEqual(formula, demos.FORMULAS["matching"])
        self.assertIn('printf \'# review\\n\' >> "$demo/changed/Formula/git-shelf.rb"', guide)
        self.assertEqual(re.findall(r'^recall_tap "\$demo/(.+)"$', guide, re.M),
                         ["recovery/distributor", "changed", "missing", "never-created"])
        self.assertEqual(re.findall(r"^\| V(\d+) ·", guide, re.M), list("123456789"))
        self.assertIn("./bindrune --help", guide)
        self.assertIn('discover --repo "demo/app=$demo/app" --repo "homebrew-tap=$demo/tap"', guide)
        self.assertIn('--profile "$examples/sf-05/reviewed.json" --format json', guide)
        self.assertIn('--source Thingstead/git-shelf --format json', guide)
        self.assertIn('"$exe" recall D-001 --knowledge "$knowledge"', guide)
        self.assertIn('--repo "git-shelf=$demo/recovery/producer" --repo "homebrew-tap=$1"', guide)
        self.assertIn("`unavailable` with `unreadable`", guide)
        self.assertEqual(demos.discovery(True, False),
                         json.loads((demos.PRACTICES / "resolved.json").read_text()))
        self.assertIn('mv "$demo/app" "$demo/recovery/producer"', guide)
        self.assertIn('mv "$demo/tap" "$demo/recovery/distributor"', guide)
        self.assertIn('cp -R "$examples/sf-07/knowledge" "$demo/recovery/knowledge"', guide)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixture"
            root.mkdir()
            demos.stage(root, False)
            moved = root / "relocated/decisions/D-001"
            for item in ("decision.yaml", "rationale.md"):
                original = demos.KNOWLEDGE / "knowledge/decisions/D-001" / item
                self.assertEqual((moved / item).read_bytes(), original.read_bytes())
            self.assertFalse((root / "derived").exists())
            cases = [doc for args, doc in demos.examples() if args[0] == "recall"]
            self.assertEqual([doc["verification"]["reason"] for doc in cases],
                             ["unbound", "identical", "content_changed", "missing"])
            self.assertTrue(all(doc["authority"]["grantsRestored"] is False for doc in cases))
            for tap, doc in zip(("homebrew-tap", "changed"), cases[1:3], strict=True):
                content = (root / tap / "Formula/git-shelf.rb").read_bytes()
                evidence = doc["current"]["relationships"][0]["evidence"][0]
                self.assertEqual(evidence["sha256"], a.sha(content))
            self.assertFalse((root / "missing/Formula/git-shelf.rb").exists())
            definitions = json.loads((demos.KNOWLEDGE / "verification.schema.json").read_text())
            self.assertEqual(definitions["$defs"]["unreadable"]["const"]["status"], "unavailable")
