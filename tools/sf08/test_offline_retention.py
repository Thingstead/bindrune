"""Inert fixtures only. No Actions, real executables, persistent custody or release."""
from dataclasses import replace
import io
import json
import unittest
import warnings
from unittest.mock import patch
from zipfile import ZipFile

from tools.sf08 import artifact_check, distribution, handoff, offline_retention as r
from tools.sf08.artifact_check import sha
from tools.sf08.test_distribution import ELF, LINUX, NAME, NOTICES, SOURCE, VENDOR, VERSION


def unpack(blob):
    # Only read our known-good test fixture.
    with ZipFile(io.BytesIO(blob)) as archive:
        return {name: archive.read(name) for name in archive.namelist()}


def inputs():
    return dict(binaries={LINUX: ELF}, guides={LINUX: b"guide"}, source=dict(SOURCE),
                vendor=dict(VENDOR), notices=NOTICES)


class Retention(unittest.TestCase):
    def setUp(self):
        self.plan = handoff.Plan("a"*40, VERSION, sha(ELF))
        self.inputs = inputs()
        self.repeat = inputs()
        self.repeat["source"] = dict(reversed(SOURCE.items()))
        self.expected = handoff.expect(self.plan, inputs()).original
        self.raw = r.produce(self.plan, 21, self.inputs, self.repeat, self.expected)
        self.inner = unpack(self.raw)["bindrune-rehearsal-v1.zip"]
        self.ticket = r.Pins(21, 17, 100, 100 + 604800, sha(self.raw), sha(self.inner))
        self.meta = dict(
            simulated=True, owner=22893356, repository="Thingstead/bindrune", repository_id=1503681681,
            head_owner=22893356, head_repository="Thingstead/bindrune", head_repository_id=1503681681,
            artifact_repository_id=1503681681, artifact_head_repository_id=1503681681,
            branch="main", artifact_branch="main", protected=True, tip="a"*40, checkout="a"*40,
            revision="a"*40, head_sha="a"*40, artifact_sha="a"*40,
            workflow=".github/workflows/retain-bindrune-linux-rehearsal.yml",
            event="workflow_dispatch", run=21, artifact_run=21, attempt=1, conclusion="success",
            compare_job="success", count=1, artifact=17, created=100, expires=604900, expired=False,
            name="bindrune-unqualified-linux-amd64-" + "a"*40 + "-21-1",
            size=len(self.raw), digest="sha256:" + sha(self.raw))

    def read(self, now=101):
        return r.compare(self.raw, self.meta, self.ticket, self.plan, self.expected, now)

    def reject(self):
        with patch.object(distribution, "_verify") as verify, self.assertRaises(RuntimeError):
            self.read()
        verify.assert_not_called()

    def repin(self, raw, inner):
        self.raw = raw
        self.ticket = replace(self.ticket, outer=sha(raw), inner=sha(inner))
        self.meta = r.snapshot(self.plan, self.ticket, len(raw))

    def test_roundtrip(self):
        self.assertEqual(self.raw, r.produce(self.plan, 21, self.repeat, self.inputs, self.expected))
        entries = unpack(self.inner)
        self.assertEqual(len(entries), 9)
        self.assertEqual(sum(k.startswith("candidate/assets/") for k in entries), 5)
        with patch.object(distribution, "TemporaryDirectory") as stage:
            result = self.read()
        stage.assert_not_called()
        self.assertTrue(result.simulated)
        self.assertFalse(result.eligible)
        self.assertEqual(result.outer, sha(self.raw))
        self.assertEqual(result.inner, sha(self.inner))
        self.assertEqual(len(result.inventory), 9)
        self.assertEqual(self.read(now=100), result)

    def test_producer_drift_and_untrusted_inputs(self):
        changed = dict(self.repeat, guides={LINUX: b"changed"})
        for first in (self.inputs, changed):
            with self.assertRaises(RuntimeError):
                r.produce(self.plan, 21, first, changed, self.expected)

    def test_wrong_reference(self):
        self.expected = artifact_check.reference(self.expected.profile,
                                                 **dict(self.inputs, guides={LINUX: b"other"}))
        self.reject()

    def test_origin_fields(self):
        with patch.dict(self.meta, unexpected=True):
            self.reject()
        for key, value in self.meta.items():
            with self.subTest(key=key), patch.dict(self.meta):
                del self.meta[key]
                self.reject()
                self.meta[key] = True if type(value) is int else 1 if type(value) is bool else "other"
                self.reject()
        for key, value in (("attempt", 2), ("count", 2), ("workflow", ".github/workflows/retain-linux-preview.yml"),
                           ("protected", False), ("conclusion", "skipped"), ("expired", True)):
            with self.subTest(key=key), patch.dict(self.meta, {key: value}):
                self.reject()

    def test_time_and_identity(self):
        for now in (99, 604900, True, 101.0):
            with self.assertRaises(RuntimeError):
                self.read(now)
        original = self.ticket
        for changes in (dict(run=True), dict(artifact=0), dict(created=-1), dict(expires=604901),
                        dict(inner="0"*64), dict(outer="0"*64)):
            self.ticket = replace(original, **changes)
            self.reject()

    def test_different_attempt_origin_even_with_matching_service_pins(self):
        self.ticket = replace(self.ticket, run=22)
        self.meta = r.snapshot(self.plan, self.ticket, len(self.raw))
        self.reject()

    def test_resealed_outer(self):
        for blob in (self.raw + b"x", self.raw[:-1], handoff.pack({"../bad": self.inner}),
                     handoff.pack({r.NAME: self.inner, "extra": b""}), self.inner):
            self.repin(blob, self.inner)
            self.reject()

    def test_resealed_inner(self):
        for key, value in unpack(self.inner).items():
            with self.subTest(key=key):
                entries = unpack(self.inner)
                entries[key] = bytes([value[0] ^ 1]) + value[1:]
                inner = handoff.pack(entries)
                self.repin(handoff.pack({r.NAME: inner}), inner)
                self.reject()

    def test_unapproved_inner_inventory(self):
        entries = unpack(self.inner)
        entries["../" + NAME] = entries.pop("candidate/assets/" + NAME)
        for inner in (handoff.pack(entries), self.inner + b"trailing", self.inner[:-1]):
            self.repin(handoff.pack({r.NAME: inner}), inner)
            self.reject()

    def test_independent_control_records(self):
        entries = unpack(self.inner)
        observation = json.loads(entries["observation.json"])
        self.assertEqual(observation, dict(transport="synthetic-retention-v1", run=21, attempt=1,
                         simulated=True, frozen=False, eligible=False, publication=False,
                         target="linux/amd64", revision="a"*40,
                         buildSha256=sha(entries["candidate/build.json"])))
        qualification = json.loads(entries["candidate/qualification.json"])
        self.assertEqual(qualification["status"], "pending")
        self.assertIs(qualification["reviewed"], False)
        self.assertIs(qualification["eligible"], False)
        self.assertEqual(qualification["executable"], sha(ELF))
        self.assertEqual(self.meta["name"], "bindrune-unqualified-linux-amd64-" + "a"*40 + "-21-1")
        self.assertEqual(self.meta["workflow"], ".github/workflows/retain-bindrune-linux-rehearsal.yml")
        self.assertEqual(self.meta["artifact_branch"], "main")

    def test_same_length_header_attacks(self):
        original = self.raw
        for offset in (8, 30, original.index(b"PK\x01\x02", len(original)-100)+38, -12):
            blob = bytearray(original)
            blob[offset] ^= 1
            self.repin(bytes(blob), self.inner)
            self.reject()
        # Change a member name in both local and central headers without changing its length.
        inner = self.inner.replace(b"candidate/recipe.json", b"candidate/recipE.json")
        self.repin(handoff.pack({r.NAME: inner}), inner)
        self.reject()

    def test_duplicate_outer_member(self):
        buffer = io.BytesIO()
        with ZipFile(buffer, "w") as archive, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            archive.writestr(r.NAME, self.inner)
            archive.writestr(r.NAME, self.inner)
        self.repin(buffer.getvalue(), self.inner)
        self.reject()

    def test_reader_rejects_legacy_policy(self):
        from tools.sf08.manifest import Policy
        self.expected = replace(self.expected, profile=replace(self.expected.profile, policy=Policy.HISTORICAL))
        self.reject()

    def test_wire_limits(self):
        with patch.object(r, "MAX_TRANSPORT", len(self.raw)):
            self.read()
        with patch.object(r, "MAX_TRANSPORT", len(self.raw)-1):
            self.reject()
            with self.assertRaises(RuntimeError):
                r.produce(self.plan, 21, self.inputs, self.repeat, self.expected)

    def test_sidecar_limits(self):
        largest = max(len(data) for key, data in unpack(self.inner).items()
                      if not key.startswith("candidate/assets/"))
        with patch.object(r, "MAX_SIDECAR", largest):
            self.read()
            self.assertEqual(r.produce(self.plan, 21, self.inputs, self.repeat, self.expected), self.raw)
        with patch.object(r, "MAX_SIDECAR", largest - 1):
            self.reject()
            with self.assertRaises(RuntimeError):
                r.produce(self.plan, 21, self.inputs, self.repeat, self.expected)
