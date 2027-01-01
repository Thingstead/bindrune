"""Local v1alpha2 handoff exercises. No Actions calls, native builds or launches."""
from dataclasses import replace
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import warnings
from zipfile import ZipFile, ZipInfo

from tools.sf08 import handoff as h, distribution as d, candidate, artifact_check as a
from tools.sf08 import contributor, test_contributor as fixture
from tools.sf08.manifest import Policy
from tools.sf08.test_distribution import ELF, LINUX, MAC, MANIFEST, NAME, NOTICES, SOURCE, VENDOR, VERSION


class Handoff(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name).resolve()
        self.inputs = dict(binaries={LINUX: ELF}, guides={LINUX: b"guide"}, source=SOURCE,
                           vendor=VENDOR, notices=NOTICES)
        self.repeat = dict(self.inputs, source=dict(reversed(SOURCE.items())))
        self.plan = h.Plan("a"*40, VERSION, a.sha(ELF))
        self.limits = d.Limits(65536, 65536, 20, 2048)
        self.expected = h.expect(self.plan, self.inputs)
        self.raw = h.produce(self.plan, self.limits, self.inputs, self.repeat)
        self.transport = h.Transport(17, 21, 2, a.sha(self.raw))
        repo = dict(full_name="Thingstead/bindrune", id=1503681681, owner=dict(id=22893356))
        self.run = dict(id=21, run_attempt=2, head_sha=self.plan.revision, head_branch="main",
                        event="workflow_dispatch", conclusion="success", repository=repo,
                        head_repository=repo, path=".github/workflows/retain-linux-preview.yml")
        self.meta = dict(id=17, expired=False, digest="sha256:" + a.sha(self.raw),
                         size_in_bytes=len(self.raw), name=f"unsigned-linux-{self.plan.revision}-21-2",
                         workflow_run=dict(id=21, head_branch="main", head_sha=self.plan.revision,
                                           repository_id=1503681681, head_repository_id=1503681681))

    def receive(self):
        return h.receive(self.raw, self.meta, self.run, self.transport, self.expected, self.limits, self.parent)

    def reject(self):
        with patch.object(d, "TemporaryDirectory") as stage, self.assertRaises(RuntimeError):
            self.receive()
        stage.assert_not_called()
        self.assertEqual(list(self.parent.iterdir()), [])

    def repin(self, raw):
        self.raw = raw
        self.meta.update(size_in_bytes=len(raw), digest="sha256:" + a.sha(raw))
        self.transport = replace(self.transport, digest=a.sha(raw))

    def entries(self):
        with ZipFile(io.BytesIO(self.raw)) as z:
            return {name: z.read(name) for name in z.namelist()}

    def test_roundtrip_and_inventory(self):
        self.assertEqual(self.raw, h.produce(self.plan, self.limits, self.repeat, self.inputs))
        original = self.entries()
        self.assertEqual(len(original), 9)
        result = self.receive()
        self.assertTrue(result.simulated)
        self.assertFalse(result.eligible)
        self.assertEqual(len(result.pins), 8)
        self.assertEqual(len(result.assets), 5)
        self.assertEqual(result.pins, self.expected.final_pins)
        self.assertEqual(self.entries(), original)
        self.assertEqual(list(self.parent.iterdir()), [])
        for name, data in result.assets.items():
            initial = original["candidate/assets/" + name]
            if name.endswith(".tar.gz"):
                self.assertEqual(data, initial)
            else:
                self.assertNotEqual(data, initial)
        doc = candidate.parse(result.assets[MANIFEST])
        self.assertEqual((doc["schemaVersion"], doc["product"]), ("v1alpha2", "bindrune"))
        self.assertEqual(doc["artifacts"][0]["filename"], NAME)
        self.assertEqual(doc["artifacts"][0]["qualificationSha256"],
                         result.pins["linux_amd64-qualification.json"])
        self.assertEqual(self.expected.final.members[LINUX]["bindrune"], (0o755, len(ELF), a.sha(ELF)))

    def test_generations_must_match(self):
        with self.assertRaisesRegex(RuntimeError, "generation"):
            h.produce(self.plan, self.limits, self.inputs, dict(self.repeat, guides={LINUX: b"drift"}))

    def test_origin_and_freshness(self):
        for obj, edits in ((self.meta, dict(id=18, expired=True, size_in_bytes=True, name="wrong",
                                          digest="sha256:"+"0"*64)),
                           (self.run, dict(id=22, run_attempt=1, conclusion="failure", event="push",
                                           path="other", head_branch="fork", head_sha="b"*40)),
                           (self.meta["workflow_run"], dict(repository_id=1, head_repository_id=1,
                                                           id=20, head_sha="c"*40))):
            for key, value in edits.items():
                with self.subTest(key=key), patch.dict(obj, {key: value}):
                    self.reject()
        for key in ("repository", "head_repository"):
            for change in (dict(id=0), dict(owner=dict(id=1)), dict(full_name="Thingstead/thingstead-forge")):
                with patch.dict(self.run, {key: dict(self.run[key], **change)}):
                    self.reject()

    def test_consistent_but_unapproved_run_or_artifact(self):
        with patch.dict(self.run, run_attempt=3), patch.dict(self.meta, name=f"unsigned-linux-{self.plan.revision}-21-3"):
            self.reject()
        with patch.dict(self.meta, id=19):
            self.reject()
        self.raw += b"extra"
        self.reject()

    def test_wrong_trusted_profile_or_final_pins(self):
        initial = self.expected
        for change in (dict(targets=(MAC,)), dict(policy=Policy.HISTORICAL), dict(targets=(LINUX, MAC))):
            bad = replace(initial.final, profile=replace(initial.final.profile, **change))
            self.expected = replace(initial, final=bad)
            self.reject()
        for change in ({"recipe.json": "0"*64}, {"extra": "0"*64}):
            self.expected = replace(initial, final_pins={**initial.final_pins, **change})
            self.reject()

    def test_each_transport_entry_tampered_but_zip_repinned(self):
        entries = self.entries()
        for name, data in entries.items():
            with self.subTest(name=name):
                self.repin(h.pack({**entries, name: bytes([data[0] ^ 1])+data[1:]}))
                self.reject()

    def test_unsafe_duplicate_and_wrong_basename(self):
        entries = self.entries()
        original = "candidate/assets/" + NAME
        for name in ("../escape", "/absolute", original.replace("bindrune", "thingstead-forge"),
                     "candidate/assets/SHA256SUMS", "other"):
            buffer = io.BytesIO()
            with warnings.catch_warnings(), ZipFile(buffer, "w") as z:
                warnings.simplefilter("ignore", UserWarning)
                for key, data in entries.items():
                    z.writestr(ZipInfo(name if key == original else key), data)
            self.repin(buffer.getvalue())
            self.reject()

    def test_noncanonical_suffix_or_oversize(self):
        original = self.raw
        self.repin(original + b"trailing")
        self.reject()
        self.repin(original)
        with patch.object(h, "MAX_TRANSPORT", len(original)-1):
            self.reject()
        self.limits = replace(self.limits, stored=10)
        self.reject()

    def test_independent_snapshot_disagrees_with_both_generations(self):
        wrong = dict(self.inputs, guides={LINUX: b"wrong"})
        self.repin(h.produce(self.plan, self.limits, wrong, wrong))
        self.reject()

    def test_same_length_zip_header_and_member_mode_changes(self):
        # Valid file bytes with only local-header or central-directory metadata changed.
        original = self.raw
        for offset in (10, original.index(b"PK\x01\x02") + 40):
            altered = bytearray(original)
            altered[offset] ^= 1
            self.repin(bytes(altered))
            self.reject()

    def test_malformed_or_missing_origin_fields(self):
        for key in ("workflow_run", "size_in_bytes", "expired", "digest"):
            with patch.dict(self.meta, {}):
                del self.meta[key]
                self.reject()
        with patch.dict(self.run, run_attempt=True):
            self.reject()
        with patch.dict(self.meta, expired=0):
            self.reject()

    def test_independent_transport_digest_before_staging(self):
        self.transport = replace(self.transport, digest="0"*64)
        with patch.object(d, "TemporaryDirectory") as stage, self.assertRaisesRegex(
                RuntimeError, "transport digest or size"):
            self.receive()
        stage.assert_not_called()

    def test_transport_bound_exact_and_one_over(self):
        with patch.object(h, "MAX_TRANSPORT", len(self.raw)):
            self.assertEqual(self.raw, h.produce(self.plan, self.limits, self.inputs, self.repeat))
            self.receive()
        with patch.object(h, "MAX_TRANSPORT", len(self.raw)-1), self.assertRaisesRegex(RuntimeError, "limit"):
            h.produce(self.plan, self.limits, self.inputs, self.repeat)

    def test_verified_bytes_feed_contributor_simulation(self):
        source = fixture.Contributor()
        source.setUp()
        inputs = dict(source.inputs, binaries={LINUX: ELF}, guides={LINUX: b"synthetic"})
        self.expected = h.expect(self.plan, inputs)
        self.repin(h.produce(self.plan, self.limits, inputs, dict(inputs)))
        result = self.receive()
        plan = replace(source.plan, target=LINUX, recipe=self.expected.final.profile.recipe)
        with self.assertRaisesRegex(RuntimeError, "external denial controller"):
            contributor.rehearse(result.assets, self.expected.final, plan)
        metadata = (fixture.METADATA.replace(b"darwin", b"linux").replace(b"arm64", b"amd64")
                    .replace(b"CGO_ENABLED=1", b"CGO_ENABLED=0"))
        with patch.multiple(fixture, MAC=LINUX, REBUILT=ELF+b"rebuilt", METADATA=metadata):
            report = contributor.rehearse(result.assets, self.expected.final, plan, boundary=source.runner)
        self.assertEqual([job.phase for job in source.runner.jobs], ["missing", "build", "test"])
        self.assertTrue(report["simulated"])
        self.assertFalse(report["eligible"])
        self.assertEqual(report["manifestSha256"], result.pins["assets/release-manifest.json"])
        self.assertEqual(report["distributionSha256"], self.plan.executable)
        self.assertNotEqual(report["distributionSha256"], report["contributorSha256"])

    def test_consistently_resealed_legacy_member_fails_before_staging(self):
        from tools.sf08 import packaging
        from tools.sf08.test_distribution import pins, reseal

        entries = self.entries()
        managed = {key.removeprefix("candidate/assets/"): data for key, data in entries.items()
                   if key.startswith("candidate/assets/")}
        archive = packaging.pack("bindrune", {"thingstead-forge": (0o755, ELF),
                                 "README.md": (0o644, b"guide"), "LICENSE": SOURCE["LICENSE"],
                                 "THIRD_PARTY_NOTICES.md": (0o644, NOTICES)})
        changed = reseal(managed, NAME, archive)
        entries.update({"candidate/assets/" + k: data for k, data in changed.items()})
        self.repin(h.pack(entries))
        # Deliberately refresh the raw pins too. The trusted member inventory still disagrees.
        self.expected = replace(self.expected, original=replace(self.expected.original, pins=pins(changed)))
        with patch.object(d, "TemporaryDirectory") as stage, self.assertRaisesRegex(RuntimeError, "tar member"):
            self.receive()
        stage.assert_not_called()
