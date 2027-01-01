"""Synthetic D23 distributions. No executable is built, invoked or approved."""
from dataclasses import replace
import gzip
import io
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from jsonschema import ValidationError

from spikes.sf09e import package as qualification
from tools.sf08 import candidate, distribution as d, packaging
from tools.sf08.manifest import Policy

LINUX, MAC = "linux/amd64", "darwin/arm64"
ELF = b"\x7fELF\x02\x01\x01" + bytes(9) + b"\x02\x00\x3e\x00" + bytes(44)
MACH = bytes.fromhex("cffaedfe 0c000001 00000000 02000000") + bytes(16)
SOURCE = {"LICENSE": (0o644, b"license"), "THIRD_PARTY_NOTICES.md": (0o644, b"| example.org/lib | v1.0.0 | Terms |"),
          "go.mod": (0o644, b"module example"), "go.sum": (0o644, b"pins"),
          "scripts/" + "x" * 110: (0o755, b"script")}
VENDOR = {"vendor/modules.txt": (0o644, b"# example.org/lib v1.0.0\n"),
          "vendor/example.org/lib/LICENSE": (0o644, b"library license")}
NOTICES = SOURCE[packaging.NOTICES][1] + b"\n## vendor/example.org/lib/LICENSE\n\nlibrary license\n"
VERSION = "0.1.0-alpha.1"
NAME = "bindrune_0.1.0-alpha.1_linux_amd64.tar.gz"
MANIFEST = "release-manifest.json"


def pins(assets):
    return {name: (len(data), packaging.sha(data)) for name, data in assets.items()}


def member_pins(tree):
    return {name: (mode, len(data), packaging.sha(data)) for name, (mode, data) in tree.items()}


def reseal(assets, name, blob):
    """Refresh transport and metadata so a negative reaches the member checks."""
    doc = candidate.parse(assets[MANIFEST])
    for row in doc["artifacts"]:
        if row["filename"] == name:
            row.update(bytes=len(blob), sha256=packaging.sha(blob))
    result = {**assets, name: blob, MANIFEST: candidate.encode(doc)}
    del result["SHA256SUMS"]
    result["SHA256SUMS"] = candidate.checksums(result)
    return result


class Distribution(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.parent = Path(temp.name).resolve()
        self.profile = d.Profile(Policy.BINDRUNE, (LINUX,), VERSION, "a"*40, "b"*64,
                                 {LINUX: "c"*64}, {LINUX: packaging.sha(ELF)})
        self.limits = d.Limits(stored=65536, expanded=65536, members=20, member_bytes=2048)
        self.inputs = dict(binaries={LINUX: ELF}, guides={LINUX: b"guide"},
                           source=SOURCE, vendor=VENDOR, notices=NOTICES)
        self.native = {"bindrune": (0o755, ELF), "LICENSE": SOURCE["LICENSE"],
                       "README.md": (0o644, b"guide"), "THIRD_PARTY_NOTICES.md": (0o644, NOTICES)}
        self.trees = {LINUX: self.native, "source": SOURCE, "source-offline": SOURCE | VENDOR}
        self.assets = d.build(self.profile, self.limits, **self.inputs)
        self.expected = {key: member_pins(tree) for key, tree in self.trees.items()}

    def stage(self, assets, *, select=LINUX, profile=None, limits=None, trusted=None, expected=None):
        return d.extract(assets, self.parent, select=select, profile=profile or self.profile,
                         limits=limits or self.limits, pins=pins(assets) if trusted is None else trusted,
                         members=self.expected if expected is None else expected)

    def reject(self, assets, **kwargs):
        with patch.object(d, "TemporaryDirectory") as create:
            with self.assertRaises((RuntimeError, ValueError, ValidationError)):
                with self.stage(assets, **kwargs):
                    self.fail("unverified bytes reached staging")
            create.assert_not_called()

    def test_two_generations_and_exact_extraction(self):
        second = dict(self.inputs, source=dict(reversed(SOURCE.items())),
                      vendor=dict(reversed(VENDOR.items())))
        self.assertEqual(self.assets, d.build(self.profile, self.limits, **second))
        self.assertEqual(set(self.assets), {NAME, "bindrune_0.1.0-alpha.1_source.tar.gz",
                         "bindrune_0.1.0-alpha.1_source-offline.tar.gz", MANIFEST, "SHA256SUMS"})
        with tarfile.open(fileobj=io.BytesIO(self.assets[NAME])) as archive:
            self.assertEqual(archive.getnames(), ["bindrune/" + k for k in sorted(self.native)])
            for m in archive:
                self.assertEqual((m.uid, m.gid, m.mtime, m.uname, m.gname), (0, 0, 0, "", ""))
        for key, tree in self.trees.items():
            with self.stage(self.assets, select=key) as root:
                self.assertEqual(root.name, {LINUX: "bindrune", "source": "bindrune-source",
                                              "source-offline": "bindrune-offline-source"}[key])
                self.assertEqual(root.parent.stat().st_mode & 0o777, 0o700)
                actual = {p.relative_to(root).as_posix(): (p.stat().st_mode & 0o777, p.read_bytes())
                          for p in root.rglob("*") if p.is_file()}
                self.assertEqual(actual, tree)
            self.assertFalse(root.exists())

    def test_targets_and_trust_are_external(self):
        for profile in (replace(self.profile, policy=Policy.HISTORICAL),
                        replace(self.profile, targets=(MAC,)), replace(self.profile, revision="d"*40),
                        replace(self.profile, recipe="e"*64), replace(self.profile, version="0.2.0-alpha.1"),
                        replace(self.profile, qualifications={LINUX: "f"*64}),
                        replace(self.profile, executables={LINUX: "0"*64})):
            self.reject(self.assets, profile=profile)
        with self.assertRaises(RuntimeError):
            d.build(replace(self.profile, policy=Policy.HISTORICAL), self.limits, **self.inputs)
        self.reject(self.assets, select=MAC)
        self.reject(self.assets, trusted={})
        self.reject(self.assets, expected={})
        for key in self.assets:
            self.reject({**self.assets, key: self.assets[key]+b"x"}, trusted=pins(self.assets))
            self.reject({k: v for k, v in self.assets.items() if k != key})
        self.reject(dict(self.assets, extra=b"extra"))
        self.reject(dict(self.assets, SHA256SUMS=self.assets["SHA256SUMS"] * 2))

    def test_native_and_qualification_are_distinct(self):
        cli, one = self.parent / "cli", self.parent / "one.tar.gz"
        cli.write_bytes(ELF)
        qualification.create(cli, one)
        self.reject(reseal(self.assets, NAME, one.read_bytes()))
        other = self.parent / "four.tar.gz"
        other.write_bytes(self.assets[NAME])
        with self.assertRaises(RuntimeError):
            qualification.extract(other, self.parent, packaging.sha(other.read_bytes()), packaging.sha(ELF))
        self.assertFalse((self.parent / "thingstead-forge").exists())

    def test_bad_streams_and_late_source_failure(self):
        data = self.assets[NAME]
        for bad in (data[:-1], data+b"x", data+data, b"garbage", gzip.compress(bytes(100000)),
                    gzip.compress(gzip.decompress(data) + b"hidden", mtime=0)):
            self.reject(reseal(self.assets, NAME, bad))
        offline = "bindrune_0.1.0-alpha.1_source-offline.tar.gz"
        self.reject(reseal(self.assets, offline, self.assets[NAME]))

    def test_unsafe_tar_with_recomputed_transport_pins(self):
        for name, kind in (("../escape", b"0"), ("/abs", b"0"), ("bindrune/../x", b"0"),
                           ("bindrune/README.md", b"0"), ("bindrune/license", b"0"),
                           ("bindrune/extra", b"0"), ("thingstead-forge/LICENSE", b"0"),
                           *(("bindrune/LICENSE", kind) for kind in (b"1", b"2", b"3", b"5", b"6"))):
            with self.subTest(name=name, kind=kind):
                buf = io.BytesIO()
                with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz:
                    with tarfile.open(fileobj=gz, mode="w") as archive:
                        for key, (mode, data) in sorted(self.native.items()):
                            m = tarfile.TarInfo("bindrune/"+key)
                            if key == "LICENSE":
                                m.name, m.type = name, kind
                            m.mode, m.size = mode, len(data)
                            archive.addfile(m, io.BytesIO(data))
                self.reject(reseal(self.assets, NAME, buf.getvalue()))
        for key, entry in (("bindrune", (0o644, ELF)), ("README.md", (0o755, b"guide")),
                           ("bindrune", (0o755, ELF+b"!")), ("LICENSE", (0o644, b"changed"))):
            bad = packaging.pack("bindrune", {**self.native, key: entry})
            self.reject(reseal(self.assets, NAME, bad))

    def test_limits_are_inclusive(self):
        exact = d.Limits(sum(map(len, self.assets.values())),
                         sum(len(gzip.decompress(v)) for k, v in self.assets.items() if k.endswith(".gz")),
                         sum(map(len, self.trees.values())), max(len(b) for t in self.trees.values()
                                                                 for _, b in t.values()))
        with self.stage(self.assets, limits=exact):
            pass
        for key, value in vars(exact).items():
            self.reject(self.assets, limits=replace(exact, **{key: value-1}))

    def test_two_targets_require_both_independent_rows(self):
        profile = replace(self.profile, targets=(LINUX, MAC),
                          qualifications={LINUX: "c"*64, MAC: "d"*64},
                          executables={LINUX: packaging.sha(ELF), MAC: packaging.sha(MACH)})
        inputs = dict(self.inputs, binaries={MAC: MACH, LINUX: ELF},
                      guides={MAC: b"mac guide", LINUX: b"guide"})
        assets = d.build(profile, self.limits, **inputs)
        expected = dict(self.expected)
        expected[MAC] = member_pins(dict(self.native, bindrune=(0o755, MACH),
                                         **{"README.md": (0o644, b"mac guide")}))
        self.reject(assets, expected=expected)
        self.reject(assets, profile=profile)
        with self.stage(assets, select=MAC, profile=profile, expected=expected) as root:
            self.assertEqual((root / "bindrune").read_bytes(), MACH)
        with self.assertRaisesRegex(RuntimeError, "header"):
            d.build(replace(profile, executables=dict(profile.executables, **{MAC: packaging.sha(ELF)})),
                    self.limits, **dict(inputs, binaries={LINUX: ELF, MAC: ELF}))

    def test_untrusted_metadata_even_under_fresh_outer_pins(self):
        for key, value in (("product", "thingstead-forge"), ("schemaVersion", "v1alpha1"),
                           ("recipeSha256", "d"*64), ("approval", True)):
            changed = candidate.parse(self.assets[MANIFEST])
            changed[key] = value
            assets = dict(self.assets)
            assets[MANIFEST] = candidate.encode(changed)
            del assets["SHA256SUMS"]
            assets["SHA256SUMS"] = candidate.checksums(assets)
            self.reject(assets)
        stale = dict(self.expected)
        stale[LINUX] = dict(stale[LINUX], bindrune=(0o755, len(ELF), "0"*64))
        self.reject(self.assets, expected=stale)
        for name in ("../file", "/absolute", ".git/HEAD", "license", "LICENSE/file",
                     "Scripts/b", "back\\slash", "a//b"):
            with self.subTest(name=name), self.assertRaises(RuntimeError):
                d.build(self.profile, self.limits,
                        **dict(self.inputs, source={**SOURCE, name: (0o644, b"x")}))

    def test_semantic_checks_after_valid_transport(self):
        # Even independent descriptors matching the malformed input cannot waive D23.
        for key, name, root, tree in [
            (LINUX, NAME, "bindrune", dict(self.native, bindrune=(0o644, ELF))),
            (LINUX, NAME, "bindrune", dict(self.native, other=(0o755, ELF))),
            ("source-offline", "bindrune_0.1.0-alpha.1_source-offline.tar.gz",
             "bindrune-offline-source", {**SOURCE, **VENDOR, "go.mod": (0o644, b"drift")}),
        ]:
            bad = reseal(self.assets, name, packaging.pack(root, tree))
            self.reject(bad, expected={**self.expected, key: member_pins(tree)})
        for changes in (dict(vendor={}), dict(vendor={"vendor/modules.txt": VENDOR["vendor/modules.txt"]}),
                        dict(notices=b"missing licenses"), dict(guides={LINUX: b""}),
                        dict(source={**SOURCE, "vendor/extra": (0o644, b"data")})):
            with self.assertRaises(RuntimeError):
                d.build(self.profile, self.limits, **dict(self.inputs, **changes))

    def test_private_retry_preserves_existing_files_and_rechecks_bytes(self):
        sentinel = self.parent / "bindrune"
        sentinel.write_bytes(b"user state")
        alias = self.parent / "alias"
        alias.symlink_to(self.parent, target_is_directory=True)
        parent = self.parent
        self.parent = alias
        self.reject(self.assets)
        self.parent = parent
        original = Path.open

        def substituted(path, mode="r", *args, **kwargs):
            if mode == "rb" and path.name == "bindrune":
                return io.BytesIO(b"x"*len(ELF))
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", substituted), self.assertRaisesRegex(RuntimeError, "staged"):
            with self.stage(self.assets):
                self.fail("substitution reached caller")
        with self.stage(self.assets) as retry:
            self.assertEqual((retry / "bindrune").read_bytes(), ELF)
        self.assertEqual(set(parent.iterdir()), {sentinel, alias})
        self.assertEqual(sentinel.read_bytes(), b"user state")

    def test_dependency_inventory_is_closed_and_unique(self):
        header = VENDOR["vendor/modules.txt"][1]
        row = SOURCE[packaging.NOTICES][1]
        for module, notice in [
            (b"# example.org/other v1.0.0 => example.org/fork v1.0.1\n", b""),
            (b"", b"\n| example.org/other | invalid | Terms |"),
            (b"", b"\n" + row),
            (header, b"\n" + row),
            (header.replace(b"v1.", b"v2."), b"\n" + row.replace(b"v1.", b"v2.")),
        ]:
            with self.subTest(module=module, notice=notice):
                vendor = {**VENDOR, "vendor/modules.txt": (0o644, header + module)}
                source = {**SOURCE, packaging.NOTICES: (0o644, row + notice)}
                notices = row + notice + NOTICES[len(row):]
                inputs = dict(self.inputs, vendor=vendor, source=source, notices=notices)
                with self.assertRaisesRegex(RuntimeError, "module"):
                    d.build(self.profile, self.limits, **inputs)
                trees = {LINUX: {**self.native, packaging.NOTICES: (0o644, notices)},
                         "source": source, "source-offline": source | vendor}
                assets = self.assets
                for key, tree in trees.items():
                    root = "bindrune" if key == LINUX else "bindrune-" + key
                    name = NAME if key == LINUX else f"bindrune_{VERSION}_{key}.tar.gz"
                    assets = reseal(assets, name, packaging.pack(root, tree))
                self.reject(assets, expected={k: member_pins(t) for k, t in trees.items()})
        vendor = {**VENDOR, "vendor/modules.txt": (
            0o644, header + b"## explicit; go 1.23.0\nexample.org/lib/subpackage\n")}
        d.build(self.profile, self.limits, **dict(self.inputs, vendor=vendor))

    def test_mac_only_with_explicit_selection(self):
        profile = replace(self.profile, targets=(MAC,), qualifications={MAC: "d"*64},
                          executables={MAC: packaging.sha(MACH)})
        inputs = dict(self.inputs, binaries={MAC: MACH}, guides={MAC: b"guide"})
        assets = d.build(profile, self.limits, **inputs)
        expected = dict(self.expected)
        del expected[LINUX]
        expected[MAC] = member_pins(dict(self.native, bindrune=(0o755, MACH)))
        with self.stage(assets, profile=profile, select=MAC, expected=expected) as root:
            self.assertEqual((root / "bindrune").read_bytes(), MACH)
        self.reject(assets, expected=expected)

    def test_oversize_deflate_reaches_bounded_reader(self):
        buffer = io.BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, compresslevel=9) as stream:
            stream.write(bytes(100000))
        bad = reseal(self.assets, NAME, buffer.getvalue())
        with patch.object(d, "TemporaryDirectory") as create, self.assertRaisesRegex(
                RuntimeError, "gzip framing or size"):
            with self.stage(bad):
                self.fail("oversize content staged")
        create.assert_not_called()

    def test_permission_drift_and_write_failure_remove_only_this_attempt(self):
        sentinel = self.parent / "previous"
        sentinel.write_bytes(b"keep")
        original = Path.open

        def failed_write(path, mode="r", *args, **kwargs):
            if mode == "xb" and path.name == "README.md":
                raise OSError("simulated staging failure")
            return original(path, mode, *args, **kwargs)

        with patch.object(Path, "open", failed_write), self.assertRaisesRegex(OSError, "simulated"):
            with self.stage(self.assets):
                self.fail("partial stage")
        with patch.object(d.os, "fchmod"), self.assertRaisesRegex(RuntimeError, "staged entry"):
            with self.stage(self.assets):
                self.fail("incorrect mode")
        self.assertEqual(list(self.parent.iterdir()), [sentinel])
        self.assertEqual(sentinel.read_bytes(), b"keep")
