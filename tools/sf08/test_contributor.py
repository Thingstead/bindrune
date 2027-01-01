"""SF-08B synthetic transport and simulated executor only. No Go or network calls."""
from base64 import b64encode
from dataclasses import replace
from pathlib import Path
import unittest
from unittest.mock import patch

from tools.sf08 import artifact_check as a, contributor as c, distribution as d
from tools.sf08.manifest import Policy
from tools.sf08.test_distribution import MAC, MACH, SOURCE, VERSION, reseal

REV = "a" * 40
TOOL = "d" * 64
SDK = "github.com/modelcontextprotocol/go-sdk"
MODULE = "github.com/Thingstead/bindrune"
CHECKSUM = "h1:" + b64encode(bytes(32)).decode("ascii")
NATIVE = MACH + b"native"
REBUILT = MACH + b"contributor"
DIAGNOSTIC = (f"internal/transport/mcp/stdio.go:13:2: cannot find module providing package "
              f"{SDK}/mcp: import lookup disabled by -mod=vendor\n").encode()
TESTS = (f"?\t{MODULE}/cmd/bindrune\t[no test files]\n"
         f"?\t{MODULE}/cmd/thingstead-forge\t[no test files]\n"
         f"ok\t{MODULE}/internal/cli\t1.012s\n").encode()
METADATA = (f"bindrune: go1.26.12\n\tpath\t{MODULE}/cmd/bindrune\n"
            f"\tmod\t{MODULE}\t(devel)\t\n\tdep\t{SDK}\tv1.9.1\t\n"
            "\tbuild\tGOOS=darwin\n\tbuild\tGOARCH=arm64\n\tbuild\tCGO_ENABLED=1\n").encode()


class Simulator:
    def __init__(self):
        self.jobs = []

    def prepare(self, job):
        observer = a.sha(f"synthetic {job.phase} {job.challenge}".encode())
        return c.Guard(job.challenge, MAC, "go1.26.12", TOOL, observer, True, True, True)

    def execute(self, job, guard):
        self.jobs.append(job)
        code, out, err, metadata, digest = 0, b"", b"", b"", ""
        if job.phase == "missing":
            code, err = 1, DIAGNOSTIC
        elif job.phase == "build":
            output = job.scratch / "bindrune"
            output.write_bytes(REBUILT)
            output.chmod(0o755)
            metadata, digest = METADATA, a.sha(REBUILT)
        else:
            out = TESTS
        return c.Result(guard, code, out, err, 0, 0, True, metadata, digest)


class Contributor(unittest.TestCase):
    def setUp(self):
        self.profile = d.Profile(Policy.BINDRUNE, (MAC,), VERSION, REV, "b"*64,
                                 {MAC: "c"*64}, {MAC: a.sha(NATIVE)})
        self.plan = c.Plan(REV, MAC, self.profile.recipe, TOOL, ("internal/cli",))
        notice = f"| {SDK} | v1.9.1 | Terms |".encode()
        license_path = f"vendor/{SDK}/LICENSE"
        self.inputs = dict(
            source={**SOURCE, "THIRD_PARTY_NOTICES.md": (0o644, notice),
                    "go.mod": (0o644, f"module {MODULE}\n\ngo 1.26.12\n\nrequire {SDK} v1.9.1\n".encode()),
                    "go.sum": (0o644, f"{SDK} v1.9.1 {CHECKSUM}\n{SDK} v1.9.1/go.mod {CHECKSUM}\n".encode())},
            vendor={"vendor/modules.txt": (0o644, f"# {SDK} v1.9.1\n{SDK}/mcp\n".encode()),
                    license_path: (0o644, b"license"),
                    f"vendor/{SDK}/mcp/mcp.go": (0o644, b"synthetic SDK")},
            notices=notice + f"\n## {license_path}\n\nlicense\n".encode(),
            guides={MAC: b"fixture"}, binaries={MAC: NATIVE})
        self.files = d.build(self.profile, c.LIMITS, **self.inputs)
        self.reference = a.reference(self.profile, **self.inputs)
        self.runner = Simulator()

    def run_fixture(self):
        return c.rehearse(self.files, self.reference, self.plan, boundary=self.runner)

    def test_missing_external_controller_blocks(self):
        with self.assertRaisesRegex(RuntimeError, "external"):
            c.rehearse(self.files, self.reference, self.plan)

    def test_isolation_order_and_distinct_evidence(self):
        original = self.runner.execute

        def inspect(job, guard):
            e = dict(job.environment)
            self.assertFalse((job.root / ".git").exists())
            self.assertEqual((job.root / "vendor" / SDK / "mcp").exists(), job.phase != "missing")
            self.assertEqual(job.root.name, "bindrune-offline-source")
            self.assertEqual(e["GOFLAGS"], "")
            self.assertNotIn("GITHUB_TOKEN", e)
            for key in ("GOWORK", "GOENV", "GOPROXY"):
                self.assertEqual(e[key], "off")
            for key in ("GOCACHE", "GOMODCACHE", "GOPATH", "TMPDIR", "HOME"):
                path = Path(e[key])
                self.assertEqual(path.parent, job.scratch)
                self.assertEqual(path.exists(), key in ("TMPDIR", "HOME"))
            if job.phase == "test":
                self.assertEqual(job.argv, ("go", "test", "-mod=vendor", "-count=1", "./..."))
            else:
                self.assertEqual(job.argv, ("go", "build", "-mod=vendor", "-o",
                                            str(job.scratch / "bindrune"), "./cmd/bindrune"))
            return original(job, guard)

        with patch.object(self.runner, "execute", inspect):
            report = self.run_fixture()
        self.assertEqual([j.phase for j in self.runner.jobs], ["missing", "build", "test"])
        for field in ("scratch", "root", "challenge"):
            self.assertEqual(len({getattr(j, field) for j in self.runner.jobs}), 3)
        self.assertTrue(all(not j.root.exists() and not j.scratch.exists() for j in self.runner.jobs))
        self.assertFalse(report["eligible"])
        self.assertTrue(report["simulated"])
        self.assertEqual(report["distributionSha256"], a.sha(NATIVE))
        self.assertEqual(report["contributorSha256"], a.sha(REBUILT))
        self.assertEqual(len(report["sources"]), 2)
        self.assertEqual(len({r["observer"] for r in report["receipts"]}), 3)

    def test_bad_sources_or_reference_never_prepare(self):
        with patch.object(self.runner, "prepare") as start:
            for suffix in ("source", "source-offline"):
                name = f"bindrune_{VERSION}_{suffix}.tar.gz"
                with self.assertRaises(RuntimeError):
                    c.rehearse(reseal(self.files, name, b"substitute"), self.reference, self.plan,
                                boundary=self.runner)
            for bad in (dict(target="linux/amd64"), dict(revision="f"*40), dict(recipe="e"*64),
                        dict(packages=()), dict(packages=("internal/cli",)*2)):
                with self.assertRaises(RuntimeError):
                    c.rehearse(self.files, self.reference, replace(self.plan, **bad), boundary=self.runner)
            start.assert_not_called()

    def test_guard_must_match_before_each_invocation(self):
        for bad in (dict(target="linux/amd64"), dict(challenge="old"), dict(toolchain="1"*64),
                    dict(go="go1.26.4"), dict(denied=False), dict(calibrated=False), dict(observer="")):
            runner = Simulator()
            prepare = runner.prepare
            with patch.object(runner, "prepare", side_effect=lambda j: replace(prepare(j), **bad)):
                with self.subTest(bad=bad), self.assertRaises(RuntimeError):
                    c.rehearse(self.files, self.reference, self.plan, boundary=runner)
            self.assertEqual(runner.jobs, [])

    def reject(self, phase, change):
        runner = Simulator()
        execute = runner.execute

        def altered(job, guard):
            result = execute(job, guard)
            return change(job, result) if job.phase == phase else result

        with patch.object(runner, "execute", altered), self.assertRaises(RuntimeError):
            c.rehearse(self.files, self.reference, self.plan, boundary=runner)
        self.assertEqual(runner.jobs[-1].phase, phase)
        self.assertTrue(all(not j.root.exists() and not j.scratch.exists() for j in runner.jobs))

    def test_missed_controls_or_loss_stop(self):
        for bad in (dict(code=0), dict(stderr=b"failed"), dict(stderr=DIAGNOSTIC+b"other failure\n"),
                    dict(stderr=DIAGNOSTIC.replace(b"mcp:", b"mcpx:")), dict(attempts=1),
                    dict(downloads=1), dict(complete=False)):
            self.reject("missing", lambda j, r: replace(r, **bad))
        self.reject("build", lambda j, r: replace(r, guard=replace(r.guard, challenge="old")))

    def test_malformed_rebuild_and_incomplete_tests(self):
        for metadata in (b"", METADATA.replace(b"darwin", b"linux"), METADATA.replace(b"v1.9.1", b"v2.0.0"),
                         METADATA + b"\tbuild\tvcs.modified=false\n"):
            self.reject("build", lambda j, r: replace(r, metadata=metadata))
        self.reject("build", lambda j, r: replace(r, digest=a.sha(NATIVE)))
        for lines in (b"", TESTS*2, TESTS.replace(b"1.012s", b"(cached)"),
                      TESTS.replace(b"internal/cli", b"internal/other"), TESTS+b"FAIL\n"):
            self.reject("test", lambda j, r: replace(r, stdout=lines))

    def test_detect_source_drift_and_cache_pollution(self):
        def drift(job, result):
            (job.root / "go.mod").write_bytes(b"changed")
            return result

        def download(job, result):
            cache = Path(dict(job.environment)["GOMODCACHE"])
            cache.mkdir()
            (cache / "unexpected.zip").write_bytes(b"unexpected")
            return result

        self.reject("build", drift)
        self.reject("test", download)

    def test_baseline_digests_and_module_drift(self):
        profile = replace(self.profile, revision=c.BASE)
        with patch.object(self.runner, "prepare") as prepare:
            with self.assertRaisesRegex(RuntimeError, "source drift"):
                c.rehearse(d.build(profile, c.LIMITS, **self.inputs),
                            a.reference(profile, **self.inputs), replace(self.plan, revision=c.BASE),
                            boundary=self.runner)
            for name in ("go.mod", "go.sum"):
                source = dict(self.inputs["source"])
                source[name] = (0o644, source[name][1].replace(b"v1.9.1", b"v1.9.2"))
                changed = dict(self.inputs, source=source)
                with self.subTest(name=name), self.assertRaisesRegex(RuntimeError, "dependency"):
                    c.rehearse(d.build(self.profile, c.LIMITS, **changed),
                                a.reference(self.profile, **changed), self.plan, boundary=self.runner)
            prepare.assert_not_called()

    def test_preseeded_cache_cannot_start(self):
        prepare = self.runner.prepare

        def polluted(job):
            (job.scratch / "build").mkdir()
            return prepare(job)

        with patch.object(self.runner, "prepare", polluted), self.assertRaisesRegex(RuntimeError, "scratch"):
            self.run_fixture()
        self.assertEqual(self.runner.jobs, [])

    def test_cleanup_after_boundary_failure(self):
        def timeout(job, guard):
            self.runner.jobs.append(job)
            raise TimeoutError

        with patch.object(self.runner, "execute", timeout), self.assertRaises(TimeoutError):
            self.run_fixture()
        self.assertEqual(len(self.runner.jobs), 1)
        self.assertFalse(self.runner.jobs[0].root.exists())
        self.assertFalse(self.runner.jobs[0].scratch.exists())

    def test_replayed_observation_stops_before_second_execution(self):
        prepare = self.runner.prepare
        with patch.object(self.runner, "prepare",
                          side_effect=lambda j: replace(prepare(j), observer="e"*64)):
            with self.assertRaisesRegex(RuntimeError, "reused observer"):
                self.run_fixture()
        self.assertEqual([j.phase for j in self.runner.jobs], ["missing"])

    def test_malformed_go_checksums_never_reach_controller(self):
        for value in ("h1:", "h1:fixture", "h1:" + "!"*43 + "=", "h1:YQ==",
                      "h1:" + b64encode(bytes(31)).decode(), CHECKSUM[:-2] + "B="):
            with self.subTest(value=value), patch.object(self.runner, "prepare") as prepare:
                source = dict(self.inputs["source"])
                source["go.sum"] = 0o644, source["go.sum"][1].replace(CHECKSUM.encode(), value.encode(), 1)
                changed = dict(self.inputs, source=source)
                with self.assertRaisesRegex(RuntimeError, "dependency checksum"):
                    c.rehearse(d.build(self.profile, c.LIMITS, **changed),
                                a.reference(self.profile, **changed), self.plan, boundary=self.runner)
                prepare.assert_not_called()
