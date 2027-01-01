"""D23 manifest compatibility checks using synthetic bytes only."""
from copy import deepcopy
import unittest

from jsonschema import ValidationError

from tools.sf08 import candidate
from tools.sf08.manifest import Policy, validate


LINUX = ("linux/amd64",)
MAC = ("darwin/arm64",)
BOTH = LINUX + MAC


def example(name="linux", folder="v1alpha2"):
    return (candidate.SPEC / "examples" / folder / (name + ".json")).read_bytes()


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.raw = example("linux-macos")
        self.doc = candidate.parse(self.raw)

    def reject(self, data, policy=Policy.BINDRUNE, targets=BOTH):
        raw = data if isinstance(data, bytes) else candidate.encode(data)
        with self.assertRaises((ValueError, ValidationError)):
            validate(raw, policy=policy, targets=targets)

    def test_profiles_are_explicit_and_disjoint(self):
        for name, targets in (("linux", LINUX), ("linux-macos", BOTH)):
            old, new = example(name, ""), example(name)
            validate(old, policy=Policy.HISTORICAL, targets=targets)
            validate(new, policy=Policy.BINDRUNE, targets=targets)
            self.reject(old, targets=targets)
            self.reject(new, Policy.HISTORICAL, targets)
            with self.assertRaises(ValidationError):
                candidate.validate(candidate.parse(new))
            for raw, other, policy in [(old, new, Policy.HISTORICAL),
                                       (new, old, Policy.BINDRUNE)]:
                doc, foreign = map(candidate.parse, (raw, other))
                for key in ("schemaVersion", "product"):
                    self.reject(dict(doc, **{key: foreign[key]}), policy, targets)
                for i, item in enumerate(foreign["artifacts"]):
                    mixed = deepcopy(doc)
                    mixed["artifacts"][i]["filename"] = item["filename"]
                    self.reject(mixed, policy, targets)
        for bad in (None, "v1alpha2", "promote"):
            self.reject(self.raw, bad)
        with self.assertRaises(TypeError):
            validate(self.raw, targets=BOTH)
        with self.assertRaises(TypeError):
            validate(self.raw, policy=Policy.BINDRUNE)

    def test_wire(self):
        for policy, folder in ((Policy.HISTORICAL, ""), (Policy.BINDRUNE, "v1alpha2")):
            raw = candidate.encode(candidate.parse(example("linux-macos", folder)))
            validate(raw, policy=policy, targets=BOTH)
            for bad in (raw[:-1], raw + b"\n", raw[:-1] + b"\r\n", raw + b"{}\n",
                        b"\xef\xbb\xbf" + raw, b"\xff" + raw,
                        raw.replace(b'"go":', b'"go":"1.26.12","go":'),
                        raw.replace(b'"bytes":6612700', b'"bytes":NaN')):
                with self.subTest(policy=policy, prefix=bad[:8]):
                    self.reject(bad, policy)

    def test_no_silent_target_changes(self):
        mac = dict(self.doc, artifacts=self.doc["artifacts"][1:])
        self.reject(mac, targets=LINUX)
        self.reject(mac, targets=BOTH)
        self.reject(example(), targets=BOTH)
        self.reject(self.raw, targets=LINUX)
        self.reject(self.raw, targets=())
        validate(candidate.encode(mac), policy=Policy.BINDRUNE, targets=MAC)

    def test_inventory_and_versions(self):
        items = self.doc["artifacts"]
        for bad in (items[2:], items[:-1], items[::-1], [items[0], *items],
                    [items[0], items[0], *items[2:]], [items[1], items[0], *items[2:]]):
            self.reject(dict(self.doc, artifacts=bad))
        for version in ("v0.1.0-alpha.1", "0.1.0", "0.1.0-alpha.0", "0.1.0-alpha.01",
                        "00.1.0-alpha.1", "0.1.0-alpha.1+build"):
            self.reject(candidate.encode(self.doc).replace(self.doc["version"].encode(), version.encode()))
        validate(candidate.encode(self.doc).replace(b"0.1.0-alpha.1", b"0.1.0-alpha.2"),
                 policy=Policy.BINDRUNE, targets=BOTH)
        self.reject(dict(self.doc, version="0.1.0-alpha.2"))
        for key, bad in (("channel", "stable"), ("approval", True),
                         ("toolchain", {"go": "1.26.11"}), ("recipeSha256", "A" * 64)):
            self.reject(dict(self.doc, **{key: bad}))
        for repo in ("Thingstead/thingstead-forge", "thingstead/bindrune", "Other/bindrune"):
            self.reject(dict(self.doc, source=dict(self.doc["source"], repository=repo)))

    def test_artifact_fields(self):
        for key, value in (("filename", "../archive"), ("qualificationSha256", ""),
                           ("sha256", "f" * 63), ("executableSha256", "x" * 64),
                           ("os", "windows"), ("architecture", "arm64"), ("extra", 1)):
            bad = deepcopy(self.doc)
            bad["artifacts"][0][key] = value
            self.reject(bad)
        for i in range(len(self.doc["artifacts"])):
            for size in (0, -1, True, 1.0, 1.5, 2**53, 1, 2**53 - 1):
                with self.subTest(index=i, size=size):
                    changed = deepcopy(self.doc)
                    changed["artifacts"][i]["bytes"] = size
                    if type(size) is int and size in (1, 2**53 - 1):
                        validate(candidate.encode(changed), policy=Policy.BINDRUNE, targets=BOTH)
                    else:
                        self.reject(changed)
